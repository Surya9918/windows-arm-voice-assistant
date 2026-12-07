"""Audit module integrating security checks and logging."""

from typing import Any, Dict
from core.logger import log_audit_event
from core.schemas import RiskLevel

class SecurityAuditor:
    """Facilitates recording and verifying audit logs."""

    @staticmethod
    def log_execution(
        user_request: str,
        action: str,
        tool: str,
        arguments: Dict[str, Any],
        risk_level: RiskLevel,
        confirmed: bool,
        result: Any,
        verified: bool,
        duration_ms: float,
        error: str = None
    ):
        log_audit_event(
            user_request=user_request,
            action=action,
            tool=tool,
            arguments=arguments,
            risk_level=risk_level.value,
            confirmed=confirmed,
            result=result,
            verified=verified,
            duration_ms=duration_ms,
            error=error
        )
