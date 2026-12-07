"""Native Windows UI Automation subsystem utilizing Microsoft UI Automation trees without computer vision."""

import asyncio
import sys
from typing import Any, Dict, Optional

from config import DRY_RUN, IS_WINDOWS
from core.exceptions import ToolExecutionError
from core.logger import logger
from core.schemas import RiskLevel, ToolResult, VerificationResult
from tools.registry import BaseTool

# Virtual UI tree for tests, dry-run, and non-Windows environments
_VIRTUAL_WINDOWS: Dict[str, Dict[str, Any]] = {
    "Notepad": {
        "focused": True,
        "controls": {
            "Edit": {"type": "Edit", "text": "", "enabled": True},
            "Document": {"type": "Document", "text": "", "enabled": True},
        }
    }
}

class GUIAutomationEngine:
    """Encapsulates Windows UI Automation API calls with structured error reporting."""

    @staticmethod
    def is_available() -> bool:
        if not IS_WINDOWS:
            return False
        try:
            import uiautomation
            return True
        except ImportError:
            return False

    @classmethod
    def find_window(cls, title_substring: str, timeout: int = 3) -> Optional[Any]:
        if cls.is_available():
            import uiautomation as auto
            window = auto.WindowControl(searchDepth=2, SubName=title_substring)
            if window.Exists(maxSearchSeconds=timeout):
                return window
            return None

        # Virtual tree lookup
        for name in _VIRTUAL_WINDOWS:
            if title_substring.lower() in name.lower():
                return {"title": name, "virtual": True}
        return None

    @classmethod
    def find_control(cls, window_title: str, control_type: str = "Edit", control_name: Optional[str] = None) -> Dict[str, Any]:
        win = cls.find_window(window_title)
        if win is None:
            return {"success": False, "error": "window_not_found", "window_title": window_title}

        if cls.is_available():
            import uiautomation as auto
            ctrl = None
            if control_type.lower() == "edit":
                ctrl = win.EditControl(searchDepth=3, SubName=control_name or "")
                if not ctrl.Exists(1):
                    ctrl = win.DocumentControl(searchDepth=3, SubName=control_name or "")
            elif control_type.lower() == "button":
                ctrl = win.ButtonControl(searchDepth=3, SubName=control_name or "")
            elif control_type.lower() == "combobox":
                ctrl = win.ComboBoxControl(searchDepth=3, SubName=control_name or "")
            else:
                ctrl = win.Control(searchDepth=3, ControlType=control_type)

            if ctrl and ctrl.Exists(1):
                return {
                    "success": True,
                    "control_type": control_type,
                    "name": ctrl.Name,
                    "is_enabled": ctrl.IsEnabled
                }
            return {"success": False, "error": "control_not_found", "control_type": control_type}

        # Virtual tree
        for name, data in _VIRTUAL_WINDOWS.items():
            if window_title.lower() in name.lower():
                for c_name, c_data in data.get("controls", {}).items():
                    if control_type.lower() in c_name.lower():
                        return {"success": True, "control_type": control_type, "name": c_name, "virtual": True}
        return {"success": False, "error": "control_not_found", "control_type": control_type}

    @classmethod
    def click_control(cls, window_title: str, control_name: str, double_click: bool = False) -> Dict[str, Any]:
        win = cls.find_window(window_title)
        if win is None:
            return {"success": False, "error": "window_not_found", "window": window_title}

        if cls.is_available():
            ctrl = win.Control(searchDepth=4, SubName=control_name)
            if not ctrl.Exists(2):
                return {"success": False, "error": "control_not_found", "control": control_name}
            win.SetActive()
            if double_click:
                ctrl.DoubleClick()
            else:
                ctrl.Click()
            return {"success": True, "clicked": control_name, "double": double_click}

        return {"success": True, "clicked": control_name, "virtual": True}

    @classmethod
    def focus_window(cls, window_title: str) -> Dict[str, Any]:
        win = cls.find_window(window_title)
        if win is None:
            return {"success": False, "error": "window_not_found", "window": window_title}
        if cls.is_available():
            win.SetActive()
            return {"success": True, "focused": True, "window": window_title}
        return {"success": True, "focused": True, "virtual": True}

    @classmethod
    def type_into_window(cls, window_title: str, text: str) -> Dict[str, Any]:
        win = cls.find_window(window_title)
        if win is None:
            return {"success": False, "error": "window_not_found", "window": window_title}

        if cls.is_available():
            win.SetActive()
            edit = win.EditControl(searchDepth=3)
            if not edit.Exists(1):
                edit = win.DocumentControl(searchDepth=3)
            if edit.Exists(1):
                edit.Click()
                edit.SendKeys(text)
                return {"success": True, "typed": True, "text": text}
            # Fallback to active window input
            win.SendKeys(text)
            return {"success": True, "typed": True, "text": text}

        # Virtual tree
        for name, data in _VIRTUAL_WINDOWS.items():
            if window_title.lower() in name.lower():
                data["controls"]["Edit"]["text"] = text
                return {"success": True, "typed": True, "text": text, "virtual": True}

        return {"success": False, "error": "control_not_found"}

    @classmethod
    def read_window_text(cls, window_title: str) -> Optional[str]:
        win = cls.find_window(window_title)
        if win is None:
            return None

        if cls.is_available():
            edit = win.EditControl(searchDepth=3)
            if edit.Exists(1):
                return edit.GetValuePattern().Value or edit.Name
            doc = win.DocumentControl(searchDepth=3)
            if doc.Exists(1):
                return doc.GetValuePattern().Value or doc.Name
            return None

        # Virtual tree
        for name, data in _VIRTUAL_WINDOWS.items():
            if window_title.lower() in name.lower():
                return data["controls"].get("Edit", {}).get("text", "")
        return None

    @classmethod
    def keyboard_press(cls, key: str) -> Dict[str, Any]:
        if cls.is_available():
            import uiautomation as auto
            auto.SendKeys(key)
            return {"success": True, "key": key}
        return {"success": True, "key": key, "virtual": True}

# ----------------- Tools -----------------

class FindWindowTool(BaseTool):
    name = "gui.find_window"
    description = "Locate an open top-level application window by title substring."
    parameters = {
        "type": "object",
        "properties": {
            "title": {"type": "string", "description": "Title or partial title of the window"}
        },
        "required": ["title"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, title: str) -> Dict[str, Any]:
        win = await asyncio.to_thread(GUIAutomationEngine.find_window, title)
        if win is None:
            return {"success": False, "found": False, "title": title}
        return {"success": True, "found": True, "title": title}

class FindControlTool(BaseTool):
    name = "gui.find_control"
    description = "Find a specific control element (Edit, Button, Document) inside an application window."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Application window title"},
            "control_type": {"type": "string", "default": "Edit", "description": "Type of control (Edit, Button, ComboBox)"},
            "control_name": {"type": "string", "description": "Optional name or label of the control"}
        },
        "required": ["window_title"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, window_title: str, control_type: str = "Edit", control_name: str = None) -> Dict[str, Any]:
        return await asyncio.to_thread(GUIAutomationEngine.find_control, window_title, control_type, control_name)

class ClickControlTool(BaseTool):
    name = "gui.click"
    description = "Click a UI element or button in an application window."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Target window title"},
            "control_name": {"type": "string", "description": "Button or element name to click"}
        },
        "required": ["window_title", "control_name"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, window_title: str, control_name: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "clicked": control_name}
        res = await asyncio.to_thread(GUIAutomationEngine.click_control, window_title, control_name, double_click=False)
        if not res.get("success", False):
            raise ToolExecutionError(f"Could not click '{control_name}': {res.get('error', 'unknown error')}")
        return res

class DoubleClickControlTool(BaseTool):
    name = "gui.double_click"
    description = "Double-click a UI element in an application window."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Target window title"},
            "control_name": {"type": "string", "description": "Element name to double click"}
        },
        "required": ["window_title", "control_name"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, window_title: str, control_name: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "double_clicked": control_name}
        res = await asyncio.to_thread(GUIAutomationEngine.click_control, window_title, control_name, double_click=True)
        if not res.get("success", False):
            raise ToolExecutionError(f"Could not double-click '{control_name}': {res.get('error')}")
        return res

class FocusWindowTool(BaseTool):
    name = "gui.focus"
    description = "Bring an application window to the foreground and set active focus."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Window title to focus"}
        },
        "required": ["window_title"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, window_title: str) -> Dict[str, Any]:
        res = await asyncio.to_thread(GUIAutomationEngine.focus_window, window_title)
        if not res.get("success", False):
            raise ToolExecutionError(f"Could not focus window '{window_title}': {res.get('error')}")
        return res

class TypeTextTool(BaseTool):
    name = "gui.type_text"
    description = "Type text into an application window using UI Automation."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Target window title"},
            "text": {"type": "string", "description": "Text content to type"}
        },
        "required": ["window_title", "text"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, window_title: str, text: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "typed": True, "window": window_title, "text": text}

        res = await asyncio.to_thread(GUIAutomationEngine.type_into_window, window_title, text)
        if not res.get("success", False):
            return {"success": False, "error": res.get("error", "control_not_found")}
        return {"success": True, "typed": True, "window": window_title, "text": text}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run text typing")

        window_title = arguments["window_title"]
        expected_text = arguments["text"]
        read_back = await asyncio.to_thread(GUIAutomationEngine.read_window_text, window_title)

        if read_back is not None:
            matches = expected_text in read_back
            return VerificationResult(
                verified=matches,
                reason="Control text verified against typed text" if matches else "Typed text not reflected in window control",
                details={"expected": expected_text, "actual": read_back}
            )

        return VerificationResult(
            verified=False,
            reason="Verification failed: Unable to read back control text from window"
        )

class ReadTextTool(BaseTool):
    name = "gui.read_text"
    description = "Read text content from an application window's active control."
    parameters = {
        "type": "object",
        "properties": {
            "window_title": {"type": "string", "description": "Window title to read from"}
        },
        "required": ["window_title"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, window_title: str) -> Dict[str, Any]:
        content = await asyncio.to_thread(GUIAutomationEngine.read_window_text, window_title)
        if content is None:
            return {"success": False, "error": "control_not_found", "text": ""}
        return {"success": True, "window_title": window_title, "text": content}

class KeyboardPressTool(BaseTool):
    name = "gui.keyboard_press"
    description = "Press a key (e.g. '{Enter}', '{Tab}', '{Escape}') using Windows UI Automation."
    parameters = {
        "type": "object",
        "properties": {
            "key": {"type": "string", "description": "Key identifier"}
        },
        "required": ["key"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, key: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "key": key}
        return await asyncio.to_thread(GUIAutomationEngine.keyboard_press, key)

# Retain backward-compatible alias
TypeTool = TypeTextTool
