"""Structured and secure logging system with credential redaction and rotating logs."""

import logging
import re
import json
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Dict

from config import APP_LOG_PATH, AUDIT_LOG_PATH, LOG_LEVEL

# Sensitive key patterns to redact
SENSITIVE_PATTERNS = [
    re.compile(r'(api[_-]?key|token|secret|password|bearer|auth|credential)[\'"\s:=]+([^\s,;\'"}]+)', re.IGNORECASE),
    re.compile(r'(Bearer\s+)[A-Za-z0-9\-._~+/]+=*', re.IGNORECASE),
]

class SensitiveDataFilter(logging.Filter):
    """Filters out passwords, tokens, API keys, and sensitive credentials from log records."""
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self.redact(record.msg)
        elif isinstance(record.args, dict):
            record.args = {k: self.redact(str(v)) for k, v in record.args.items()}
        return True

    @staticmethod
    def redact(text: str) -> str:
        for pattern in SENSITIVE_PATTERNS:
            text = pattern.sub(r'\1: [REDACTED]', text)
        return text

def setup_logger(name: str = "assistant") -> logging.Logger:
    """Configures application and audit loggers with rotation and redaction."""
    logger = logging.getLogger(name)
    if logger.hasHandlers():
        return logger

    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
    redactor = SensitiveDataFilter()

    # Console Handler
    console_handler = logging.StreamHandler()
    console_formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(redactor)
    logger.addHandler(console_handler)

    # Main Application Rotating File Handler (Max 10MB, 5 backups)
    app_handler = RotatingFileHandler(
        APP_LOG_PATH, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    app_formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s"
    )
    app_handler.setFormatter(app_formatter)
    app_handler.addFilter(redactor)
    logger.addHandler(app_handler)

    return logger

# Dedicated Audit Logger for security-sensitive actions
audit_logger = logging.getLogger("assistant.audit")
if not audit_logger.hasHandlers():
    audit_logger.setLevel(logging.INFO)
    audit_handler = RotatingFileHandler(
        AUDIT_LOG_PATH, maxBytes=20 * 1024 * 1024, backupCount=10, encoding="utf-8"
    )
    audit_formatter = logging.Formatter("%(message)s")
    audit_handler.setFormatter(audit_formatter)
    audit_handler.addFilter(SensitiveDataFilter())
    audit_logger.addHandler(audit_handler)
    audit_logger.propagate = False

def log_audit_event(
    user_request: str,
    action: str,
    tool: str,
    arguments: Dict[str, Any],
    risk_level: str,
    confirmed: bool,
    result: Any,
    verified: bool,
    duration_ms: float,
    error: str = None
):
    """Write an immutable, structured JSON entry into the security audit log."""
    entry = {
        "user_request": SensitiveDataFilter.redact(user_request or ""),
        "action": action,
        "tool": tool,
        "arguments": arguments,
        "risk_level": risk_level,
        "confirmed": confirmed,
        "success": error is None,
        "verified": verified,
        "duration_ms": round(duration_ms, 2),
        "error": SensitiveDataFilter.redact(error) if error else None
    }
    audit_logger.info(json.dumps(entry))

logger = setup_logger()
