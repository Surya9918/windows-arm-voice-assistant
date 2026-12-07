"""Verification module enforcing that task outcomes match physical system realities without silent success fallback."""

import json
from typing import Any, Dict
from core.logger import logger
from core.schemas import ToolResult, VerificationResult
from ai.llm_client import LLMClient

class ExecutionVerifier:
    """Verifies that an action altered system state as expected using deterministic and semantic checks."""

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def verify(
        self,
        user_request: str,
        tool,
        arguments: Dict[str, Any],
        tool_result: ToolResult
    ) -> VerificationResult:
        """Evaluates whether the tool execution successfully altered system state. Never defaults to True."""
        # Phase 1: If execution failed, verification automatically fails
        if not tool_result.success:
            return VerificationResult(
                verified=False,
                reason=tool_result.error or "Tool reported unsuccessful execution",
                details={"error": tool_result.error}
            )

        # Phase 2: Deterministic programmatic verification if tool provides verify()
        if hasattr(tool, "verify") and callable(tool.verify):
            try:
                deterministic_check = await tool.verify(arguments, tool_result)
                if isinstance(deterministic_check, VerificationResult):
                    logger.debug(f"Deterministic verification check: {deterministic_check}")
                    if not deterministic_check.verified:
                        return deterministic_check
                    # Deterministic verification passed
                    return deterministic_check
                elif isinstance(deterministic_check, bool):
                    if not deterministic_check:
                        return VerificationResult(
                            verified=False,
                            reason=f"Programmatic verification failed for {tool.name}",
                            details={"deterministic": False}
                        )
                    return VerificationResult(
                        verified=True,
                        reason=f"Programmatic verification confirmed {tool.name} success"
                    )
            except Exception as e:
                logger.error(f"Error during programmatic verification for {tool.name}: {e}")
                return VerificationResult(
                    verified=False,
                    reason=f"Verification routine encountered error: {e}",
                    details={"error": str(e)}
                )

        # Phase 3: Semantic LLM verification check
        try:
            llm_check = await self.llm.verify(
                user_request=user_request,
                tool_name=tool.name,
                arguments=arguments,
                execution_output=json.dumps(tool_result.data or {}),
                verification_result="No deterministic check provided"
            )

            # Strict: Default to False if 'verified' key is missing
            is_verified = bool(llm_check.get("verified", False))
            reason = llm_check.get("reason", "Verification check completed")

            return VerificationResult(
                verified=is_verified,
                reason=reason if is_verified else f"Verification failed: {reason}",
                details=llm_check
            )
        except Exception as e:
            logger.error(f"Verification could not be established: {e}")
            return VerificationResult(
                verified=False,
                reason=f"Verification unavailable: {e}",
                details={"error": str(e)}
            )
