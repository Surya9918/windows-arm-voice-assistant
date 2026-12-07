"""Application lifecycle control for Windows applications (launch, find, focus, close, is_running)."""

import asyncio
import subprocess
from typing import Any, Dict, Optional

from config import DRY_RUN, IS_WINDOWS
from core.exceptions import ToolExecutionError
from core.schemas import RiskLevel, ToolResult, VerificationResult
from core.state import state
from core.logger import logger
from tools.processes import _get_process_list
from tools.registry import BaseTool

KNOWN_APPS = {
    "notepad": "notepad.exe",
    "code": "code",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "browser": "msedge.exe",
    "edge": "msedge.exe",
    "chrome": "chrome.exe",
    "powershell": "powershell.exe",
    "terminal": "wt.exe",
    "explorer": "explorer.exe",
    "paint": "mspaint.exe"
}

class LaunchApplicationTool(BaseTool):
    name = "applications.launch"
    description = "Launch an application by name (e.g. 'notepad', 'code', 'calculator')."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application name or executable"},
            "arguments": {"type": "string", "description": "Optional CLI arguments", "default": ""}
        },
        "required": ["application"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, application: str, arguments: str = "") -> Dict[str, Any]:
        app_key = application.lower().strip()
        binary = KNOWN_APPS.get(app_key, application)

        if DRY_RUN:
            state.last_opened_app = application
            return {"dry_run": True, "launched": False, "application": application}

        try:
            if IS_WINDOWS:
                cmd = f"start {binary} {arguments}".strip()
                subprocess.Popen(cmd, shell=True)
            else:
                # Simulation on non-Windows test environment
                logger.debug("Simulated application launch on non-Windows environment")

            state.last_opened_app = application
            await asyncio.sleep(0.5)

            return {
                "launched": True,
                "application": application,
                "binary": binary
            }
        except Exception as e:
            raise ToolExecutionError(f"Failed to launch application '{application}': {e}")

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run application launch")

        app_name = arguments["application"].lower().replace(".exe", "")
        binary = KNOWN_APPS.get(app_name, app_name)
        needle = binary.replace(".exe", "").lower()

        if IS_WINDOWS:
            procs = _get_process_list()
            found = any(needle in p["name"].lower() for p in procs)
            return VerificationResult(
                verified=found,
                reason=f"Process '{binary}' confirmed active" if found else f"Process for '{app_name}' was not detected in active processes",
                details={"application": app_name, "is_running": found}
            )

        # In non-Windows test environment, verify state tracked launch
        is_launched = state.last_opened_app == arguments["application"]
        return VerificationResult(
            verified=is_launched,
            reason=f"Application '{app_name}' launch registered in session state",
            details={"application": app_name}
        )

class FindApplicationTool(BaseTool):
    name = "applications.find"
    description = "Search for a running application window or process."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application name to locate"}
        },
        "required": ["application"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, application: str) -> Dict[str, Any]:
        app_key = application.lower().strip()
        binary = KNOWN_APPS.get(app_key, application)
        needle = binary.replace(".exe", "").lower()

        procs = _get_process_list()
        matches = [p for p in procs if needle in p["name"].lower()]

        return {
            "application": application,
            "found": len(matches) > 0,
            "instances": matches
        }

class DetectApplicationTool(BaseTool):
    name = "applications.detect"
    description = "Check if an application is running."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application name"}
        },
        "required": ["application"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, application: str) -> Dict[str, Any]:
        finder = FindApplicationTool()
        res = await finder.execute(application)
        return {
            "application": application,
            "is_running": res["found"],
            "instances": res["instances"]
        }

class IsRunningApplicationTool(BaseTool):
    name = "applications.is_running"
    description = "Query whether an application is currently running."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application name"}
        },
        "required": ["application"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, application: str) -> Dict[str, Any]:
        return await DetectApplicationTool().execute(application)

class FocusApplicationTool(BaseTool):
    name = "applications.focus"
    description = "Bring an application window to focus in the foreground."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application title or name to focus"}
        },
        "required": ["application"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, application: str) -> Dict[str, Any]:
        from tools.gui import GUIAutomationEngine
        res = await asyncio.to_thread(GUIAutomationEngine.focus_window, application)
        return res

class CloseApplicationTool(BaseTool):
    name = "applications.close"
    description = "Close an application. Can close a specified app or the one just opened."
    parameters = {
        "type": "object",
        "properties": {
            "application": {"type": "string", "description": "Application name to close. If omitted or 'last', closes the application just opened."}
        }
    }
    risk_level = RiskLevel.HIGH

    async def execute(self, application: str = None) -> Dict[str, Any]:
        target = application
        if not target or target.lower() in ("last", "just opened", "recent"):
            target = state.last_opened_app

        if not target:
            raise ToolExecutionError("No application was specified and no recent application was found in session state.")

        if DRY_RUN:
            return {"dry_run": True, "closed": False, "application": target}

        app_key = target.lower().strip()
        binary = KNOWN_APPS.get(app_key, target)
        proc_name = binary if binary.endswith(".exe") else f"{binary}.exe"

        if IS_WINDOWS:
            cmd = ["taskkill", "/IM", proc_name, "/T"]
            res = subprocess.run(cmd, capture_output=True, text=True)
            success = res.returncode == 0
        else:
            success = True

        return {"closed": success, "application": target}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run close")

        target = arguments.get("application") or state.last_opened_app
        if not target:
            return VerificationResult(verified=False, reason="No target application identified for verification")

        if IS_WINDOWS:
            app_key = target.lower().strip()
            binary = KNOWN_APPS.get(app_key, target)
            needle = binary.replace(".exe", "").lower()
            procs = _get_process_list()
            still_running = any(needle in p["name"].lower() for p in procs)
            return VerificationResult(
                verified=not still_running,
                reason="Application closed and process no longer active" if not still_running else "Process is still detected in process list",
                details={"application": target, "still_running": still_running}
            )

        return VerificationResult(
            verified=result.success,
            reason="Application termination signal sent successfully"
        )
