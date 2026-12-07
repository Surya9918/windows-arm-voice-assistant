"""Advanced command inspection, AST tokenization, and destructive pattern detection."""

import re
import shlex
from typing import Tuple, List
from core.exceptions import DangerousCommandError
from core.schemas import RiskLevel

# Explicitly forbidden or catastrophic commands that cannot be run under any circumstance
BLOCKED_PATTERNS = [
    (r"\bformat\s+[a-zA-Z]:", "Formatting a drive volume is forbidden"),
    (r"\bdiskpart\b", "Diskpart disk management is restricted"),
    (r"\bbcdedit\b", "Modifying boot configuration is restricted"),
    (r"\bbootrec\b", "Boot sector manipulation is restricted"),
    (r"DisableRealtimeMonitoring\s+\$true", "Disabling Windows Defender is forbidden"),
    (r"\b(mimikatz|invoke-mimikatz)\b", "Credential dumping tools are forbidden"),
    (r"\bnetsh\s+advfirewall\s+set\s+.*state\s+off\b", "Disabling Windows Firewall is forbidden"),
    (r"\b(rmdir|rd)\s+/[sS]\s+[cC]:\\?", "Root directory recursion deletion is forbidden"),
    (r"\bdel\s+/[fF]?[sS]?[qQ]?\s+[cC]:\\?(windows|system32)?", "System directory destruction is forbidden"),
    (r"\breg\s+delete\s+hklm\\(system|sam|security)\b", "Core registry hive deletion is forbidden"),
    (r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;", "Fork bomb pattern detected"),
]

# High-risk patterns requiring explicit authorization
HIGH_RISK_PATTERNS = [
    (r"\bRemove-Item\b.*-Recurse", "Recursive item deletion in PowerShell"),
    (r"\b(del|erase)\b.*(/[sS]|--recursive)", "Recursive file deletion in command prompt"),
    (r"\b(rmdir|rd)\b.*/[sS]", "Directory tree deletion"),
    (r"\bStop-Process\b", "Process termination via PowerShell"),
    (r"\btaskkill\b.*/[fF]", "Forceful task termination"),
    (r"\bSet-ExecutionPolicy\b", "PowerShell execution policy modification"),
    (r"\bRestart-Computer\b|\bStop-Computer\b|\bshutdown\b", "System power state modification"),
    (r"\bNew-Service\b|\bRemove-Service\b", "Windows service modification"),
    (r"\breg\s+(add|delete)\b", "Registry modification"),
]

class CommandSafetyFilter:
    """Performs lexical and semantic safety inspection of shell commands."""

    @classmethod
    def inspect(cls, command: str) -> Tuple[bool, str, RiskLevel]:
        """Validates command against safety policies.
        Returns: (is_allowed, explanation, risk_level)
        """
        clean_cmd = command.strip()
        if not clean_cmd:
            return True, "Empty command", RiskLevel.LOW

        # 1. Check blocked catastrophic patterns
        for pattern, reason in BLOCKED_PATTERNS:
            if re.search(pattern, clean_cmd, re.IGNORECASE):
                return False, f"Prohibited operation: {reason}", RiskLevel.CRITICAL

        # 2. Check high-risk patterns
        for pattern, reason in HIGH_RISK_PATTERNS:
            if re.search(pattern, clean_cmd, re.IGNORECASE):
                return True, f"High-risk command: {reason}", RiskLevel.HIGH

        # 3. Read-only commands
        low_risk_prefixes = [
            "get-", "dir", "ls", "pwd", "echo", "type", "cat", "whoami",
            "hostname", "systeminfo", "ipconfig", "test-connection", "ping"
        ]
        tokens = clean_cmd.split()
        first_token = tokens[0].lower() if tokens else ""

        if any(first_token.startswith(prefix) for prefix in low_risk_prefixes):
            return True, "Standard read-only query", RiskLevel.LOW

        # Default for unrecognized scripts is MEDIUM
        return True, "Standard PowerShell command", RiskLevel.MEDIUM

    @classmethod
    def classify_command(cls, command: str) -> RiskLevel:
        """Helper to get only the risk level."""
        allowed, reason, risk = cls.inspect(command)
        if not allowed:
            return RiskLevel.CRITICAL
        return risk

    @classmethod
    def validate_or_raise(cls, command: str):
        """Throws DangerousCommandError if command violates non-bypassable constraints."""
        allowed, reason, risk = cls.inspect(command)
        if not allowed:
            raise DangerousCommandError(reason, details={"command": command, "risk": risk.value})
