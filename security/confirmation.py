"""Interactive and programmatic confirmation subsystem for elevated risk actions."""

import asyncio
from typing import Callable, Optional
from config import AUTO_CONFIRM_HIGH_RISK
from core.exceptions import ConfirmationDeniedError
from core.logger import logger
from core.schemas import ConfirmationRequest, RiskLevel

VALID_CONFIRMATION_PHRASES = {"yes", "y", "confirm", "proceed", "i confirm"}
AMBIGUOUS_REJECTED_PHRASES = {"okay", "ok", "sure", "fine", "go ahead", "yep", "maybe"}

def is_explicit_confirmation(response_text: str) -> bool:
    """Strictly validates user confirmation input, rejecting ambiguous affirmations."""
    cleaned = response_text.strip().lower()
    if cleaned in VALID_CONFIRMATION_PHRASES:
        return True
    if cleaned in AMBIGUOUS_REJECTED_PHRASES:
        logger.warning(f"Rejected ambiguous user response: '{response_text}'. Explicit confirmation ('yes'/'confirm'/'proceed') is required.")
        return False
    return False

ConfirmationHandler = Callable[[ConfirmationRequest], asyncio.Future]

class ConfirmationManager:
    """Coordinates explicit user confirmations before executing HIGH or CRITICAL operations."""

    def __init__(self):
        self._custom_handler: Optional[Callable[[ConfirmationRequest], bool]] = None
        self._active_request: Optional[ConfirmationRequest] = None

    def set_custom_handler(self, handler: Callable[[ConfirmationRequest], bool]):
        """Sets an external handler (e.g. GUI dialog, test harness, or voice confirmation loop)."""
        self._custom_handler = handler

    async def verify_authorization(self, request: ConfirmationRequest) -> bool:
        """Determines if operation is authorized by policy and user."""
        if request.risk_level in (RiskLevel.LOW, RiskLevel.MEDIUM):
            return True

        if AUTO_CONFIRM_HIGH_RISK:
            logger.warning(f"AUTO_CONFIRM_HIGH_RISK is enabled. Automatically approving {request.tool_name}")
            return True

        logger.info(f"Explicit authorization requested for: {request.tool_name} (Risk: {request.risk_level.value})")
        self._active_request = request

        try:
            # Delegate to custom handler if registered
            if self._custom_handler:
                if asyncio.iscoroutinefunction(self._custom_handler):
                    confirmed = await self._custom_handler(request)
                else:
                    confirmed = self._custom_handler(request)

                if isinstance(confirmed, str):
                    confirmed = is_explicit_confirmation(confirmed)

                if not confirmed:
                    raise ConfirmationDeniedError(
                        f"User declined authorization for {request.tool_name}",
                        details={"action_id": request.action_id}
                    )
                return True

            # Default CLI prompt
            confirmed = await self._cli_prompt(request)
            if not confirmed:
                raise ConfirmationDeniedError(
                    f"Action '{request.tool_name}' was aborted by user",
                    details={"action_id": request.action_id}
                )
            return True
        finally:
            self._active_request = None

    async def _cli_prompt(self, request: ConfirmationRequest) -> bool:
        """Prompts user on the terminal and enforces explicit keyword validation."""
        def _ask():
            print("\n" + "=" * 60)
            print(f"SECURITY AUTHORIZATION REQUIRED [{request.risk_level.value}]")
            print(f"Action:      {request.tool_name}")
            print(f"Description: {request.description}")
            if request.warning:
                print(f"Warning:     {request.warning}")
            print("=" * 60)
            try:
                response = input("Do you confirm this action? [yes/confirm/proceed or NO]: ").strip()
                return is_explicit_confirmation(response)
            except (EOFError, KeyboardInterrupt):
                return False

        return await asyncio.to_thread(_ask)

confirmation_manager = ConfirmationManager()
