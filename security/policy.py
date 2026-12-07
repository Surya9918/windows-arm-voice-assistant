"""Security policy layer classifying operations and inspecting targets."""

from pathlib import Path
from typing import Any, Dict, List, Optional
from core.schemas import RiskLevel

# Protected Windows and Unix System Directories
PROTECTED_PATHS = [Path(p) for p in ["C:/Windows", "C:/Windows/System32", "/etc", "/bin"]]
PROTECTED_PREFIXES = [
    "c:/windows",
    "c:/program files",
    "c:/program files (x86)",
    "c:/users/default",
    "/etc",
    "/bin",
    "/usr/bin",
    "/sbin",
    "/lib",
    "/sys",
    "/proc",
    "/boot"
]

class SecurityPolicy:
    """Enforces fine-grained permission boundaries on operations and targets."""

    @staticmethod
    def classify_tool_risk(tool_name: str, arguments: Dict[str, Any]) -> RiskLevel:
        """Determines the baseline or elevated risk level for an operation."""
        # 1. LOW: Read-only operations
        if tool_name.startswith("system.get_") or tool_name in (
            "filesystem.list_directory",
            "filesystem.search",
            "filesystem.read_file",
            "processes.list",
            "processes.find",
            "applications.find",
            "applications.detect",
            "applications.is_running",
            "applications.focus",
            "gui.read_text",
            "gui.find_window",
            "gui.find_control",
            "gui.focus",
            "gui.keyboard_press",
            "browser.open",
            "browser.read_page",
            "browser.get_text",
            "browser.get_page_title",
            "browser.get_current_url",
            "browser.find_element",
            "browser.back",
            "browser.forward",
            "browser.refresh",
            "browser.wait",
            "browser.screenshot_optional",
        ):
            return RiskLevel.LOW

        # 2. MEDIUM: Standard non-destructive user-space write operations
        if tool_name in (
            "filesystem.create_directory",
            "filesystem.create_file",
            "filesystem.write_file",
            "filesystem.copy",
            "filesystem.move",
            "filesystem.rename",
            "cli.build_or_test",
            "applications.launch",
            "processes.start",
            "gui.click",
            "gui.double_click",
            "gui.type_text",
            "gui.type",
            "browser.open_url",
            "browser.navigate",
            "browser.search",
            "browser.click",
            "browser.type",
            "browser.select",
            "browser.press",
        ):
            path_str = arguments.get("path") or arguments.get("destination") or arguments.get("source") or ""
            if path_str and SecurityPolicy.is_path_protected(path_str):
                return RiskLevel.CRITICAL
            return RiskLevel.MEDIUM

        # 3. HIGH: Deletions, process terminations, app closures, controlled PowerShell
        if tool_name in (
            "filesystem.delete",
            "processes.terminate",
            "applications.close",
            "cli.execute_powershell",
        ):
            if tool_name == "filesystem.delete":
                target_path = arguments.get("path", "")
                if SecurityPolicy.is_path_protected(target_path):
                    return RiskLevel.CRITICAL
                return RiskLevel.HIGH

            if tool_name == "processes.terminate":
                proc_name = str(arguments.get("name") or arguments.get("pid") or "").lower()
                critical_procs = ["explorer.exe", "svchost.exe", "csrss.exe", "services.exe", "lsass.exe", "smss.exe"]
                if any(cp in proc_name for cp in critical_procs):
                    return RiskLevel.CRITICAL
                return RiskLevel.HIGH

            if tool_name == "applications.close":
                return RiskLevel.HIGH

            if tool_name == "cli.execute_powershell":
                from security.command_filter import CommandSafetyFilter
                cmd = arguments.get("command", "")
                return CommandSafetyFilter.classify_command(cmd)

            return RiskLevel.HIGH

        return RiskLevel.HIGH

    @staticmethod
    def is_path_protected(path_input: str) -> bool:
        """Checks if a path intersects with core operating system directories."""
        if not path_input:
            return False

        norm = str(path_input).strip().replace("\\", "/").lower()

        # Check prefix matches
        for prefix in PROTECTED_PREFIXES:
            if norm == prefix or norm.startswith(prefix + "/"):
                return True

        # Check resolved path
        try:
            target = Path(path_input).resolve()
            for prefix in PROTECTED_PREFIXES:
                try:
                    p = Path(prefix).resolve()
                    if target == p or p in target.parents:
                        return True
                except Exception:
                    pass
        except Exception:
            return True

        return False
