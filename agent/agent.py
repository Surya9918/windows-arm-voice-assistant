import config
"""Autonomous execution agent managing planning, execution, verification, replanning, and recovery."""

import json
import time
from typing import List, Optional

from config import MAX_AGENT_STEPS, MAX_EXECUTION_TIME, MAX_RETRIES
from core.exceptions import MaxStepsExceededError
from core.logger import logger
from core.schemas import (
    ClarificationResponse,
    ConversationalResponse,
    PlanResponse,
    StructuredAIOutput,
    ToolCallResponse,
    ToolResult,
)
from core.state import state
from ai.llm_client import LLMClient
from ai.parser import StructuredOutputParser
from ai.planner import Planner
from ai.prompts import REPLAN_PROMPT
from ai.verifier import ExecutionVerifier
from agent.context import context_manager
from agent.executor import ToolExecutor
from tools.registry import registry

class AutonomousAgent:
    """Core autonomous agent coordinating LLM planning, safe tool execution, verification, and dynamic replanning."""

    def __init__(self, llm_client: LLMClient = None):
        self.llm = llm_client or LLMClient()
        self.planner = Planner(self.llm)
        self.verifier = ExecutionVerifier(self.llm)
        self.executor = ToolExecutor(self.verifier)

    async def handle(self, user_request: str) -> ConversationalResponse:
        """Main entrypoint: receives speech or text transcription and runs autonomous loop."""
        start_time = time.time()
        state.is_thinking = True
        state.last_user_query = user_request
        context_manager.add_user_message(user_request)

        logger.info(f"Agent received user command: '{user_request}'")

        try:
            # 1. Planning & Understanding
            context_str = context_manager.format_context_for_prompt()
            plan_output: StructuredAIOutput = await self.planner.create_plan(
                user_request=user_request,
                tool_registry=registry,
                context=context_str
            )

            state.is_thinking = False
            state.is_executing = True

            # 2. Case: Pure Conversational Response
            if isinstance(plan_output, ConversationalResponse):
                context_manager.add_assistant_message(plan_output.message)
                return plan_output

            # 3. Case: Clarification Needed
            if isinstance(plan_output, ClarificationResponse):
                context_manager.add_assistant_message(plan_output.message)
                return ConversationalResponse(message=plan_output.message)

            # 4. Case: Single Tool Call
            if isinstance(plan_output, ToolCallResponse):
                tool_result = await self.executor.execute(
                    tool_name=plan_output.tool,
                    arguments=plan_output.arguments,
                    user_request=user_request
                )

                # Real replanning if single tool failed
                if not tool_result.success:
                    tool_result = await self._replan_and_recover(
                        user_request=user_request,
                        failed_tool=plan_output.tool,
                        failed_args=plan_output.arguments,
                        failure_reason=tool_result.error or "Tool returned success=False",
                        start_time=start_time
                    )

                response = self._synthesize_response(user_request, [tool_result])
                context_manager.add_assistant_message(response.message, tool_used=plan_output.tool)
                return response

            # 5. Case: Multi-Step Plan
            if isinstance(plan_output, PlanResponse):
                step_results: List[ToolResult] = []
                step_count = 0

                for step in plan_output.steps:
                    step_count += 1
                    if step_count > MAX_AGENT_STEPS:
                        raise MaxStepsExceededError(f"Task exceeded maximum step threshold ({MAX_AGENT_STEPS})")

                    if time.time() - start_time > MAX_EXECUTION_TIME:
                        return ConversationalResponse(
                            message="The task took longer than the configured execution limit and was stopped."
                        )

                    logger.info(f"Executing step {step_count}/{len(plan_output.steps)}: {step.tool}")
                    result = await self.executor.execute(
                        tool_name=step.tool,
                        arguments=step.arguments,
                        user_request=user_request
                    )

                    # Dynamic replanning upon step failure
                    if not result.success:
                        logger.warning(f"Step failed ({result.error}). Attempting dynamic replanning...")
                        result = await self._replan_and_recover(
                            user_request=user_request,
                            failed_tool=step.tool,
                            failed_args=step.arguments,
                            failure_reason=result.error or "Step failed verification",
                            start_time=start_time
                        )

                    step_results.append(result)

                    if not result.success:
                        # Replan also could not succeed
                        err_reason = result.error or "Unknown failure"
                        msg = f"I was unable to complete the step '{step.tool}'. Reason: {err_reason}"
                        context_manager.add_assistant_message(msg, tool_used=step.tool)
                        return ConversationalResponse(message=msg)

                response = self._synthesize_response(user_request, step_results)
                context_manager.add_assistant_message(response.message)
                return response

            return ConversationalResponse(message="I processed your request.")

        except Exception as e:
            logger.error(f"Agent execution encountered an unhandled error: {e}", exc_info=True)
            return ConversationalResponse(
                message=f"I encountered an issue processing your request: {str(e)}"
            )
        finally:
            state.is_thinking = False
            state.is_executing = False

    async def _replan_and_recover(
        self,
        user_request: str,
        failed_tool: str,
        failed_args: dict,
        failure_reason: str,
        start_time: float,
        retry_count: int = 1
    ) -> ToolResult:
        """Invokes LLM to analyze the failure and generate an alternative execution plan."""
        if retry_count > MAX_RETRIES or (time.time() - start_time > MAX_EXECUTION_TIME):
            logger.warning(f"Replanning retries exhausted ({retry_count}/{MAX_RETRIES}). Reporting failure.")
            return ToolResult(
                success=False,
                tool=failed_tool,
                error=f"Execution failed after {retry_count} attempts: {failure_reason}"
            )

        logger.info(f"Invoking LLM replanner (attempt {retry_count}/{MAX_RETRIES}) for failure: {failure_reason}")

        try:
            tools_schema = registry.get_tools_schema_description()
            replan_prompt = REPLAN_PROMPT.format(
                user_request=user_request,
                failed_action=f"{failed_tool}({json.dumps(failed_args)})",
                failure_reason=failure_reason,
                environment_state=f"Last opened app: {state.last_opened_app}, Dry Run: {config.DRY_RUN}",
                tools_schema=tools_schema
            )

            raw_replan = await self.llm.chat(replan_prompt)
            new_plan = StructuredOutputParser.parse(raw_replan)

            if isinstance(new_plan, ToolCallResponse):
                logger.info(f"Replan generated alternative tool call: {new_plan.tool}")
                new_result = await self.executor.execute(
                    tool_name=new_plan.tool,
                    arguments=new_plan.arguments,
                    user_request=user_request
                )
                if not new_result.success:
                    return await self._replan_and_recover(
                        user_request=user_request,
                        failed_tool=new_plan.tool,
                        failed_args=new_plan.arguments,
                        failure_reason=new_result.error or "Alternative plan failed verification",
                        start_time=start_time,
                        retry_count=retry_count + 1
                    )
                return new_result

            elif isinstance(new_plan, PlanResponse) and new_plan.steps:
                first_step = new_plan.steps[0]
                logger.info(f"Replan generated alternative multi-step plan, starting with: {first_step.tool}")
                new_result = await self.executor.execute(
                    tool_name=first_step.tool,
                    arguments=first_step.arguments,
                    user_request=user_request
                )
                return new_result

        except Exception as e:
            logger.error(f"Error during replanning invocation: {e}")

        return ToolResult(
            success=False,
            tool=failed_tool,
            error=failure_reason
        )

    def _synthesize_response(self, user_request: str, results: list) -> ConversationalResponse:
        """Formulates honest, verified feedback based strictly on verified execution data."""
        if not results:
            return ConversationalResponse(message="No actions were performed.")

        failed = [r for r in results if not r.success]
        if failed:
            first_fail = failed[0]
            return ConversationalResponse(
                message=f"I was unable to complete the action with {first_fail.tool}. Error: {first_fail.error}"
            )

        if len(results) == 1:
            res: ToolResult = results[0]
            data = res.data or {}

            if res.tool == "system.get_storage_info":
                summary = data.get("formatted_summary")
                if summary:
                    return ConversationalResponse(message=summary)
                free = data.get("free_gb", "unknown")
                total = data.get("total_gb", "unknown")
                return ConversationalResponse(message=f"You have {free} GB free storage out of {total} GB total.")

            if res.tool == "system.get_system_info":
                return ConversationalResponse(
                    message=f"Running {data.get('os')} on {data.get('architecture')} architecture with Python {data.get('python_version')}."
                )

            if res.tool == "system.get_ram_info":
                return ConversationalResponse(message=data.get("summary", "RAM statistics retrieved."))

            if res.tool == "filesystem.create_directory":
                path = data.get("path", "the requested directory")
                return ConversationalResponse(message=f"Done. I created the folder at {path}.")

            if res.tool == "filesystem.create_file":
                path = data.get("path", "the file")
                return ConversationalResponse(message=f"Created file at {path}.")

            if res.tool == "filesystem.delete":
                path = data.get("path", "the target")
                return ConversationalResponse(message=f"Successfully deleted {path}.")

            if res.tool == "filesystem.copy":
                return ConversationalResponse(message=f"Copied file to {data.get('destination', 'destination')}.")

            if res.tool == "filesystem.move":
                return ConversationalResponse(message=f"Moved file to {data.get('destination', 'destination')}.")

            if res.tool == "filesystem.rename":
                return ConversationalResponse(message=f"Renamed file to {data.get('new', 'new name')}.")

            if res.tool == "applications.launch":
                app = data.get("application", "the application")
                return ConversationalResponse(message=f"Launched {app}.")

            if res.tool == "applications.close":
                app = data.get("application", "the application")
                return ConversationalResponse(message=f"Closed {app}.")

            if res.tool == "processes.find":
                running = data.get("is_running", False)
                name = data.get("name", "Process")
                status = "is currently running" if running else "is not running"
                return ConversationalResponse(message=f"{name} {status}.")

            if res.tool == "browser.search":
                return ConversationalResponse(message=f"Opened browser and searched for '{data.get('query', 'your query')}'.")

            if res.tool.startswith("browser."):
                return ConversationalResponse(message=f"Browser action completed: {res.tool}.")

        return ConversationalResponse(
            message=f"Completed task successfully across {len(results)} verified steps."
        )
