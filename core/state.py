"""Session state and context tracking for the assistant."""

import uuid
import time
from typing import Any, Dict, List, Optional

class AssistantState:
    """Tracks global and conversational state across the execution pipeline."""
    def __init__(self):
        self.session_id: str = str(uuid.uuid4())
        self.is_listening: bool = False
        self.is_thinking: bool = False
        self.is_executing: bool = False
        self.is_speaking: bool = False
        self.is_cancelled: bool = False

        # Context trackers for conversational anaphora resolution
        self.last_opened_app: Optional[str] = None
        self.last_target_file: Optional[str] = None
        self.last_tool_result: Optional[Dict[str, Any]] = None
        self.last_user_query: Optional[str] = None
        self.recent_actions: List[Dict[str, Any]] = []

        self.start_time: float = time.time()

    def reset_session(self):
        """Reinitialize session identifiers and flags while preserving preferences."""
        self.session_id = str(uuid.uuid4())
        self.is_listening = False
        self.is_thinking = False
        self.is_executing = False
        self.is_speaking = False
        self.is_cancelled = False
        self.recent_actions.clear()

    def record_action(self, tool_name: str, args: dict, success: bool):
        self.recent_actions.append({
            "tool": tool_name,
            "args": args,
            "success": success,
            "timestamp": time.time()
        })
        if len(self.recent_actions) > 20:
            self.recent_actions.pop(0)

# Global singleton
state = AssistantState()
