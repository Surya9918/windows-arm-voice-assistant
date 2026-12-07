"""Short-term conversational context, anaphora resolution, and recency window manager."""

from typing import Any, Dict, List, Optional
from config import MAX_CONTEXT_TURNS
from core.state import state

class ConversationTurn:
    def __init__(self, role: str, content: str, tool_used: Optional[str] = None):
        self.role = role
        self.content = content
        self.tool_used = tool_used

class ConversationContextManager:
    """Maintains a bounded window of recent interactions for anaphora and workflow continuity."""

    def __init__(self, max_turns: int = MAX_CONTEXT_TURNS):
        self.max_turns = max_turns
        self.turns: List[ConversationTurn] = []
        self.current_task: Optional[str] = None
        self.current_project_dir: Optional[str] = None
        self.recent_files: List[str] = []

    def add_user_message(self, message: str):
        self.turns.append(ConversationTurn(role="user", content=message))
        self.current_task = message
        self._trim()

    def add_assistant_message(self, message: str, tool_used: Optional[str] = None):
        self.turns.append(ConversationTurn(role="assistant", content=message, tool_used=tool_used))
        self._trim()

    def record_file_access(self, file_path: str):
        if file_path not in self.recent_files:
            self.recent_files.append(file_path)
            if len(self.recent_files) > 5:
                self.recent_files.pop(0)

    def set_project_context(self, project_dir: str):
        self.current_project_dir = project_dir

    def _trim(self):
        if len(self.turns) > self.max_turns * 2:
            self.turns = self.turns[-self.max_turns * 2:]

    def format_context_for_prompt(self) -> str:
        lines = []
        if state.last_opened_app:
            lines.append(f"Currently open / most recently launched application: {state.last_opened_app}")

        if self.current_project_dir:
            lines.append(f"Active project directory: {self.current_project_dir}")

        if self.recent_files:
            lines.append(f"Recent files: {', '.join(self.recent_files[-3:])}")

        if self.turns:
            lines.append("Recent conversation turns:")
            for turn in self.turns[-6:]:
                tool_note = f" [tool: {turn.tool_used}]" if turn.tool_used else ""
                lines.append(f"  {turn.role.capitalize()}: {turn.content}{tool_note}")

        return "\n".join(lines)

    def clear(self):
        self.turns.clear()
        self.current_task = None
        self.current_project_dir = None
        self.recent_files.clear()

context_manager = ConversationContextManager()
