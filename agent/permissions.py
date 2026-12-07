"""Permission evaluator mediating security policies and user confirmation workflows."""

import uuid
from typing import Any, Dict
from core.exceptions import SecurityError
from core.logger import logger
from core.schemas import ConfirmationRequest, RiskLevel
from security.confirmation import confirmation_manager
from security.policy import SecurityPolicy

class PermissionEvaluator:
    """Evaluates whether an action requires confirmation and asserts authorization."""

    @staticmethod
    async def assert_permission(tool_name: str, arguments: Dict[str, Any], user_request: str = "") -> RiskLevel:
        # 1. Classify risk level
        risk = SecurityPolicy.classify_tool_risk(tool_name, arguments)

        # 2. If LOW or MEDIUM, permitted without interactive interruption
        if risk in (RiskLevel.LOW, RiskLevel.MEDIUM):
            return risk

        # 3. For HIGH and CRITICAL, demand explicit user confirmation
        req = ConfirmationRequest(
            action_id=str(uuid.uuid4())[:8],
            tool_name=tool_name,
            arguments=arguments,
            risk_level=risk,
            description=f"Action '{tool_name}' with args {arguments} requested during '{user_request}'",
            warning="This operation has elevated system impact." if risk == RiskLevel.HIGH else "CRITICAL: This operation modifies protected settings or permanently deletes data."
        )

        # Triggers interactive CLI prompt or registered UI callback
        await confirmation_manager.verify_authorization(req)
        return risk
