"""Process management tools: list, inspect, launch, and terminate processes."""

import subprocess
import sys
from typing import Any, Dict, List
from config import DRY_RUN, IS_WINDOWS
from core.exceptions import ToolExecutionError
from core.schemas import RiskLevel, ToolResult, VerificationResult
from tools.registry import BaseTool

def _get_process_list() -> List[Dict[str, Any]]:
    """Fetches running processes using standard native system utilities."""
    processes = []
    if IS_WINDOWS:
        try:
            # tasklist in CSV format
            out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"], text=True, timeout=5)
            for line in out.strip().splitlines():
                parts = [p.strip(' "') for p in line.split('","')]
                if len(parts) >= 2:
                    processes.append({
                        "name": parts[0],
                        "pid": parts[1],
                        "session": parts[2] if len(parts) > 2 else "",
                        "mem_kb": parts[4] if len(parts) > 4 else ""
                    })
        except Exception:
            pass
    else:
        try:
            out = subprocess.check_output(["ps", "-eo", "pid,comm"], text=True, timeout=5)
            for line in out.strip().splitlines()[1:]:
                parts = line.strip().split(None, 1)
                if len(parts) == 2:
                    processes.append({"pid": parts[0], "name": parts[1]})
        except Exception:
            pass
    return processes

class ListProcessesTool(BaseTool):
    name = "processes.list"
    description = "List currently running system processes."
    parameters = {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "default": 25}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, limit: int = 25) -> Dict[str, Any]:
        procs = _get_process_list()
        return {"processes": procs[:limit], "total_count": len(procs)}

class FindProcessTool(BaseTool):
    name = "processes.find"
    description = "Check if a process is running by name."
    parameters = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Process executable name (e.g. 'code', 'notepad')"}
        },
        "required": ["name"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, name: str) -> Dict[str, Any]:
        needle = name.lower().replace(".exe", "")
        procs = _get_process_list()
        matches = [p for p in procs if needle in p["name"].lower()]
        return {
            "name": name,
            "is_running": len(matches) > 0,
            "instances": matches,
            "count": len(matches)
        }

class StartProcessTool(BaseTool):
    name = "processes.start"
    description = "Start a process in the background."
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Executable name or command line"}
        },
        "required": ["command"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, command: str) -> Dict[str, Any]:
        if DRY_RUN:
            return {"dry_run": True, "started": False, "command": command}

        try:
            proc = subprocess.Popen(command, shell=True)
            return {"started": True, "pid": proc.pid, "command": command}
        except Exception as e:
            raise ToolExecutionError(f"Failed to start process '{command}': {e}")

class TerminateProcessTool(BaseTool):
    name = "processes.terminate"
    description = "Terminate a running process by name or PID. High risk."
    parameters = {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Process name to terminate"},
            "pid": {"type": "integer", "description": "PID to terminate"}
        }
    }
    risk_level = RiskLevel.HIGH

    async def execute(self, name: str = None, pid: int = None) -> Dict[str, Any]:
        if not name and not pid:
            raise ToolExecutionError("Either 'name' or 'pid' must be supplied to terminate a process.")

        if DRY_RUN:
            return {"dry_run": True, "terminated": False, "target": name or pid}

        if IS_WINDOWS:
            cmd = ["taskkill", "/F"]
            if pid:
                cmd.extend(["/PID", str(pid)])
            else:
                proc_name = name if name.endswith(".exe") else f"{name}.exe"
                cmd.extend(["/IM", proc_name])
            res = subprocess.run(cmd, capture_output=True, text=True)
            success = res.returncode == 0
            return {"terminated": success, "output": res.stdout or res.stderr}
        else:
            cmd = ["pkill", "-f", name] if name else ["kill", "-9", str(pid)]
            res = subprocess.run(cmd, capture_output=True, text=True)
            return {"terminated": res.returncode == 0}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run process termination")
        name = arguments.get("name")
        if name:
            needle = name.lower().replace(".exe", "")
            procs = _get_process_list()
            still_running = any(needle in p["name"].lower() for p in procs)
            return VerificationResult(
                verified=not still_running,
                reason="Process was verified terminated" if not still_running else "Process is still active",
                details={"process": name, "running": still_running}
            )
        return VerificationResult(verified=result.success, reason="Process termination executed")
