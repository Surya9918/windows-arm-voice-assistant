"""Planner engine decomposing goals into validated steps."""

from typing import Optional
from core.exceptions import ToolNotFoundError
from core.logger import logger
from core.schemas import PlanResponse, StructuredAIOutput, ToolCallResponse
from ai.llm_client import LLMClient

class Planner:
    """Orchestrates goal understanding, plan formation, and tool validation."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def create_plan(
        self,
        user_request: str,
        tool_registry,
        context: Optional[str] = None
    ) -> StructuredAIOutput:
        """Invokes LLM to construct a plan and validates that all proposed tools are registered."""
        tools_schema = tool_registry.get_tools_schema_description()
        output = await self.llm.plan(user_request, tools_schema, context)

        # Validate tool existence
        if isinstance(output, ToolCallResponse):
            if not tool_registry.has_tool(output.tool):
                raise ToolNotFoundError(f"Plan proposed unregistered tool: '{output.tool}'")
        elif isinstance(output, PlanResponse):
            for idx, step in enumerate(output.steps):
                if not tool_registry.has_tool(step.tool):
                    raise ToolNotFoundError(f"Plan step {idx+1} proposed unregistered tool: '{step.tool}'")

        logger.info(f"Generated valid plan of type '{output.type}'")
        return output
