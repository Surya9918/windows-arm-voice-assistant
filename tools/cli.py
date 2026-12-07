"""Controlled PowerShell command execution tool with safety gate, duration measurement, and build/test runner."""

import asyncio
import os
import subprocess
import time
from typing import Any, Dict, Optional

from config import DRY_RUN, IS_WINDOWS
from core.exceptions import DangerousCommandError, ToolExecutionError
from core.schemas import RiskLevel, ToolResult, VerificationResult
from security.command_filter import CommandSafetyFilter
from tools.registry import BaseTool

class ExecutePowerShellTool(BaseTool):
    name = "cli.execute_powershell"
    description = "Execute a controlled PowerShell command for system administration or development."
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "PowerShell command or script block to execute"},
            "timeout_seconds": {"type": "integer", "default": 30}
        },
        "required": ["command"]
    }
    risk_level = RiskLevel.HIGH  # Evaluated dynamically by CommandSafetyFilter

    async def execute(self, command: str, timeout_seconds: int = 30) -> Dict[str, Any]:
        is_allowed, reason, risk = CommandSafetyFilter.inspect(command)
        if not is_allowed:
            raise DangerousCommandError(
                f"Execution denied by security filter: {reason}",
                details={"command": command, "risk": risk.value}
            )

        if DRY_RUN:
            return {
                "dry_run": True,
                "command": command,
                "risk": risk.value,
                "simulated_output": "Dry run execution completed without side effects.",
                "duration_seconds": 0.0
            }

        start_time = time.time()

        def _run_shell():
            try:
                if IS_WINDOWS:
                    cmd_args = [
                        "powershell.exe",
                        "-NoProfile",
                        "-NonInteractive",
                        "-ExecutionPolicy", "Restricted",
                        "-Command", command
                    ]
                else:
                    cmd_args = ["bash", "-c", command]

                res = subprocess.run(
                    cmd_args,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds
                )
                duration = time.time() - start_time
                return {
                    "returncode": res.returncode,
                    "exit_code": res.returncode,
                    "stdout": res.stdout.strip(),
                    "stderr": res.stderr.strip(),
                    "duration_seconds": round(duration, 3),
                    "success": res.returncode == 0
                }
            except subprocess.TimeoutExpired:
                raise ToolExecutionError(f"PowerShell command timed out after {timeout_seconds}s")
            except Exception as e:
                raise ToolExecutionError(f"Error executing command: {e}")

        return await asyncio.to_thread(_run_shell)

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run PowerShell execution")
        data = result.data or {}
        success = data.get("success", False)
        return VerificationResult(
            verified=success,
            reason="Command executed with returncode 0" if success else f"Command failed: {data.get('stderr')}",
            details=data
        )

class RunBuildOrTestTool(BaseTool):
    name = "cli.build_or_test"
    description = "Compile software project files or run unit test suites (e.g. javac, python -m unittest, pytest, mvn test)."
    parameters = {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Build or test command to execute"},
            "working_directory": {"type": "string", "description": "Optional directory path to execute within"},
            "timeout_seconds": {"type": "integer", "default": 60}
        },
        "required": ["command"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, command: str, working_directory: str = None, timeout_seconds: int = 60) -> Dict[str, Any]:
        is_allowed, reason, risk = CommandSafetyFilter.inspect(command)
        if not is_allowed:
            raise DangerousCommandError(f"Build command prohibited: {reason}")

        if DRY_RUN:
            return {"dry_run": True, "command": command, "success": True, "returncode": 0}

        start_time = time.time()

        def _run_build():
            try:
                cwd = working_directory if working_directory and os.path.isdir(working_directory) else None
                if IS_WINDOWS:
                    cmd_args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command]
                else:
                    cmd_args = ["bash", "-c", command]

                res = subprocess.run(
                    cmd_args,
                    cwd=cwd,
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds
                )
                duration = time.time() - start_time
                return {
                    "command": command,
                    "returncode": res.returncode,
                    "stdout": res.stdout.strip(),
                    "stderr": res.stderr.strip(),
                    "duration_seconds": round(duration, 3),
                    "success": res.returncode == 0
                }
            except subprocess.TimeoutExpired:
                return {
                    "command": command,
                    "returncode": -1,
                    "stdout": "",
                    "stderr": f"Build/test execution timed out after {timeout_seconds}s",
                    "success": False
                }
            except Exception as e:
                return {
                    "command": command,
                    "returncode": -1,
                    "stdout": "",
                    "stderr": str(e),
                    "success": False
                }

        return await asyncio.to_thread(_run_build)

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run build")
        data = result.data or {}
        success = data.get("success", False)
        return VerificationResult(
            verified=success,
            reason="Build/test execution exited with code 0" if success else f"Build/test failed with exit code {data.get('returncode')}: {data.get('stderr')}",
            details=data
        )
