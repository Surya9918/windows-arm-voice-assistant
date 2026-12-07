"""Tool executor orchestrating permission assertions, execution, and verification."""

import time
from typing import Any, Dict
from ai.verifier import ExecutionVerifier
from core.exceptions import ConfirmationDeniedError, DangerousCommandError, ToolError, ToolNotFoundError
from core.logger import logger
from core.schemas import RiskLevel, ToolResult, VerificationResult
from core.state import state
from security.audit import SecurityAuditor
from tools.registry import registry
from agent.permissions import PermissionEvaluator

class ToolExecutor:
    """Executes registered tools through security gates and verifies post-conditions."""

    def __init__(self, verifier: ExecutionVerifier):
        self.verifier = verifier

    async def execute(self, tool_name: str, arguments: Dict[str, Any], user_request: str = "") -> ToolResult:
        start_time = time.time()
        tool = registry.get(tool_name)
        risk = RiskLevel.LOW
        confirmed = False
        error_msg = None
        data = None
        verification = None

        try:
            # 1. Assert permission and require confirmation for HIGH/CRITICAL
            risk = await PermissionEvaluator.assert_permission(tool_name, arguments, user_request)
            confirmed = risk in (RiskLevel.HIGH, RiskLevel.CRITICAL)

            # 2. Execute tool
            logger.info(f"Executing tool '{tool_name}' with args {arguments} [Risk: {risk.value}]")
            data = await tool.execute(**arguments)
            success = True
        except (ConfirmationDeniedError, DangerousCommandError) as e:
            logger.warning(f"Tool execution blocked by security: {e}")
            error_msg = str(e)
            success = False
        except Exception as e:
            logger.error(f"Error during tool execution '{tool_name}': {e}")
            error_msg = str(e)
            success = False

        duration_ms = (time.time() - start_time) * 1000.0

        tool_result = ToolResult(
            success=success,
            tool=tool_name,
            data=data,
            error=error_msg,
            execution_time_ms=duration_ms
        )

        # 3. Post-execution verification
        if success:
            verification = await self.verifier.verify(user_request, tool, arguments, tool_result)
            tool_result.verification = verification
            if not verification.verified:
                tool_result.success = False
                tool_result.error = f"Verification failed: {verification.reason}"

        # 4. Record action in session state & audit log
        state.record_action(tool_name, arguments, tool_result.success)
        state.last_tool_result = tool_result.dict()

        SecurityAuditor.log_execution(
            user_request=user_request,
            action="execute_tool",
            tool=tool_name,
            arguments=arguments,
            risk_level=risk,
            confirmed=confirmed,
            result=data,
            verified=verification.verified if verification else False,
            duration_ms=duration_ms,
            error=error_msg or (verification.reason if verification and not verification.verified else None)
        )

        return tool_result
