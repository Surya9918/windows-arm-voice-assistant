"""Filesystem manipulation tools with path sanitization, bounds checking, and verification."""

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import DRY_RUN, IS_WINDOWS
from core.exceptions import SecurityError, ToolExecutionError
from core.schemas import RiskLevel, ToolResult, VerificationResult
from security.policy import SecurityPolicy
from tools.registry import BaseTool

def _resolve_safe_path(path_str: str, base: Optional[str] = None) -> Path:
    """Safely resolves and validates a filesystem path to prevent path traversal escapes."""
    user_home = Path.home()
    desktop_dir = user_home / "Desktop"
    documents_dir = user_home / "Documents"

    clean_str = path_str.strip('"').strip('\x27')
    if SecurityPolicy.is_path_protected(clean_str):
        raise SecurityError(f"Access to protected operating system path is prohibited: {clean_str}")

    is_win_absolute = len(clean_str) >= 2 and clean_str[1] == ":" and clean_str[0].isalpha()
    if is_win_absolute:
        target = Path(clean_str)
    elif base == "desktop":
        target = desktop_dir / clean_str
    elif base == "documents":
        target = documents_dir / clean_str
    else:
        p = Path(clean_str)
        if not p.is_absolute():
            target = desktop_dir / clean_str
        else:
            target = p

    try:
        resolved = target.resolve()
    except Exception as e:
        raise ToolExecutionError(f"Invalid path representation: {e}")

    if SecurityPolicy.is_path_protected(str(resolved)):
        raise SecurityError(f"Access to protected operating system path is prohibited: {resolved}")

    return resolved

class CreateDirectoryTool(BaseTool):
    name = "filesystem.create_directory"
    description = "Create a new directory at the specified path (defaults to Desktop)."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Folder name or relative/absolute path"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        },
        "required": ["path"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, path: str, base: str = "desktop") -> Dict[str, Any]:
        target = _resolve_safe_path(path, base)
        if DRY_RUN:
            return {"dry_run": True, "created": False, "path": str(target)}

        target.mkdir(parents=True, exist_ok=True)
        return {"created": True, "path": str(target)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run creation plan")
        target = _resolve_safe_path(arguments["path"], arguments.get("base", "desktop"))
        is_dir = target.exists() and target.is_dir()
        return VerificationResult(
            verified=is_dir,
            reason="Directory exists on disk" if is_dir else "Target directory was not found on disk",
            details={"path": str(target), "exists": is_dir}
        )

class CreateFileTool(BaseTool):
    name = "filesystem.create_file"
    description = "Create a new empty file at the specified path."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Filename or path"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"},
            "content": {"type": "string", "description": "Initial text content", "default": ""}
        },
        "required": ["path"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, path: str, base: str = "desktop", content: str = "") -> Dict[str, Any]:
        target = _resolve_safe_path(path, base)
        if DRY_RUN:
            return {"dry_run": True, "path": str(target)}

        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        return {"created": True, "path": str(target), "bytes": len(content)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run file creation")
        target = _resolve_safe_path(arguments["path"], arguments.get("base", "desktop"))
        exists = target.exists() and target.is_file()
        return VerificationResult(
            verified=exists,
            reason="File confirmed present on filesystem" if exists else "File was not found after creation",
            details={"path": str(target), "exists": exists}
        )

class WriteFileTool(BaseTool):
    name = "filesystem.write_file"
    description = "Write or append text content to a file."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Target file path"},
            "content": {"type": "string", "description": "Text content to write"},
            "mode": {"type": "string", "enum": ["write", "append"], "default": "write"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        },
        "required": ["path", "content"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, path: str, content: str, mode: str = "write", base: str = "desktop") -> Dict[str, Any]:
        target = _resolve_safe_path(path, base)
        if DRY_RUN:
            return {"dry_run": True, "path": str(target)}

        file_mode = "a" if mode == "append" else "w"
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, file_mode, encoding="utf-8") as f:
            f.write(content)
        return {"written": True, "path": str(target), "bytes": len(content)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run write")
        target = _resolve_safe_path(arguments["path"], arguments.get("base", "desktop"))
        if not target.exists():
            return VerificationResult(verified=False, reason="File does not exist")
        with open(target, "r", encoding="utf-8", errors="ignore") as f:
            saved_content = f.read()
        expected = arguments.get("content", "")
        verified = expected in saved_content
        return VerificationResult(
            verified=verified,
            reason="File content verified against expected text" if verified else "File content mismatch",
            details={"path": str(target), "match": verified}
        )

class ReadFileTool(BaseTool):
    name = "filesystem.read_file"
    description = "Read text content from a file."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to file"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"},
            "max_lines": {"type": "integer", "default": 200}
        },
        "required": ["path"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, path: str, base: str = "desktop", max_lines: int = 200) -> Dict[str, Any]:
        target = _resolve_safe_path(path, base)
        if not target.exists():
            raise ToolExecutionError(f"File not found: {target}")
        with open(target, "r", encoding="utf-8", errors="replace") as f:
            lines = [f.readline() for _ in range(max_lines)]
        return {"path": str(target), "lines": lines, "line_count": len(lines)}

class ListDirectoryTool(BaseTool):
    name = "filesystem.list_directory"
    description = "List contents of a directory."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Folder path", "default": ""},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        }
    }
    risk_level = RiskLevel.LOW

    async def execute(self, path: str = "", base: str = "desktop") -> Dict[str, Any]:
        target = _resolve_safe_path(path or ".", base)
        if not target.exists() or not target.is_dir():
            raise ToolExecutionError(f"Directory not found: {target}")
        entries = []
        for entry in target.iterdir():
            entries.append({
                "name": entry.name,
                "is_dir": entry.is_dir(),
                "size_bytes": entry.stat().st_size if entry.is_file() else 0
            })
        return {"directory": str(target), "entries": entries, "count": len(entries)}

class SearchFilesTool(BaseTool):
    name = "filesystem.search"
    description = "Search for files matching a pattern within a directory tree."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Filename or glob pattern (e.g. report.pdf)"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "documents"},
            "max_results": {"type": "integer", "default": 10}
        },
        "required": ["query"]
    }
    risk_level = RiskLevel.LOW

    async def execute(self, query: str, base: str = "documents", max_results: int = 10) -> Dict[str, Any]:
        root_dir = _resolve_safe_path(".", base)
        matches = []
        for root, dirs, files in os.walk(root_dir):
            for file in files:
                if query.lower() in file.lower():
                    matches.append(str(Path(root) / file))
                    if len(matches) >= max_results:
                        break
            if len(matches) >= max_results:
                break
        return {"query": query, "base": str(root_dir), "matches": matches, "count": len(matches)}

class DeletePathTool(BaseTool):
    name = "filesystem.delete"
    description = "Delete a file or folder. Requires confirmation for non-empty directories or recursive deletion."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File or folder path to remove"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"},
            "recursive": {"type": "boolean", "default": False}
        },
        "required": ["path"]
    }
    risk_level = RiskLevel.HIGH

    async def execute(self, path: str, base: str = "desktop", recursive: bool = False) -> Dict[str, Any]:
        target = _resolve_safe_path(path, base)
        if not target.exists():
            return {"deleted": False, "reason": "Target does not exist", "path": str(target)}

        if DRY_RUN:
            return {"dry_run": True, "deleted": False, "target": str(target)}

        if target.is_dir():
            if recursive:
                shutil.rmtree(target)
            else:
                target.rmdir()
        else:
            target.unlink()

        return {"deleted": True, "path": str(target)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run deletion")
        target = _resolve_safe_path(arguments["path"], arguments.get("base", "desktop"))
        still_exists = target.exists()
        return VerificationResult(
            verified=not still_exists,
            reason="Confirmed item no longer exists on filesystem" if not still_exists else "Target is still present on disk",
            details={"path": str(target), "removed": not still_exists}
        )

class CopyFileTool(BaseTool):
    name = "filesystem.copy"
    description = "Copy a file or directory from source to destination."
    parameters = {
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source path"},
            "destination": {"type": "string", "description": "Destination path"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        },
        "required": ["source", "destination"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, source: str, destination: str, base: str = "desktop") -> Dict[str, Any]:
        src = _resolve_safe_path(source, base)
        dst = _resolve_safe_path(destination, base)

        if not src.exists():
            raise ToolExecutionError(f"Source does not exist: {src}")

        if DRY_RUN:
            return {"dry_run": True, "source": str(src), "destination": str(dst)}

        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        return {"copied": True, "source": str(src), "destination": str(dst)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run copy")
        dst = _resolve_safe_path(arguments["destination"], arguments.get("base", "desktop"))
        exists = dst.exists()
        return VerificationResult(
            verified=exists,
            reason="Destination exists on disk" if exists else "Destination was not found after copy",
            details={"destination": str(dst), "exists": exists}
        )

class MoveFileTool(BaseTool):
    name = "filesystem.move"
    description = "Move a file or directory to a new location."
    parameters = {
        "type": "object",
        "properties": {
            "source": {"type": "string", "description": "Source path to move"},
            "destination": {"type": "string", "description": "Destination path"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        },
        "required": ["source", "destination"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, source: str, destination: str, base: str = "desktop") -> Dict[str, Any]:
        src = _resolve_safe_path(source, base)
        dst = _resolve_safe_path(destination, base)

        if not src.exists():
            raise ToolExecutionError(f"Source does not exist: {src}")

        if DRY_RUN:
            return {"dry_run": True, "source": str(src), "destination": str(dst)}

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))

        return {"moved": True, "source": str(src), "destination": str(dst)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run move")
        src = _resolve_safe_path(arguments["source"], arguments.get("base", "desktop"))
        dst = _resolve_safe_path(arguments["destination"], arguments.get("base", "desktop"))
        moved = dst.exists() and not src.exists()
        return VerificationResult(
            verified=moved,
            reason="File successfully relocated to destination" if moved else "Move verification failed",
            details={"destination_exists": dst.exists(), "source_exists": src.exists()}
        )

class RenameFileTool(BaseTool):
    name = "filesystem.rename"
    description = "Rename an existing file or directory."
    parameters = {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Current file path"},
            "new_name": {"type": "string", "description": "New name for the file or folder"},
            "base": {"type": "string", "enum": ["desktop", "documents", "root"], "default": "desktop"}
        },
        "required": ["path", "new_name"]
    }
    risk_level = RiskLevel.MEDIUM

    async def execute(self, path: str, new_name: str, base: str = "desktop") -> Dict[str, Any]:
        src = _resolve_safe_path(path, base)
        if not src.exists():
            raise ToolExecutionError(f"Target file does not exist: {src}")

        dst = src.parent / new_name.strip("'\"")
        if SecurityPolicy.is_path_protected(str(dst)):
            raise SecurityError(f"Renaming into protected location is prohibited: {dst}")

        if DRY_RUN:
            return {"dry_run": True, "old": str(src), "new": str(dst)}

        src.rename(dst)
        return {"renamed": True, "old": str(src), "new": str(dst)}

    async def verify(self, arguments: Dict[str, Any], result: ToolResult) -> VerificationResult:
        if DRY_RUN:
            return VerificationResult(verified=True, reason="Verified dry run rename")
        src = _resolve_safe_path(arguments["path"], arguments.get("base", "desktop"))
        dst = src.parent / arguments["new_name"].strip("'\"")
        renamed = dst.exists() and not src.exists()
        return VerificationResult(
            verified=renamed,
            reason="Target renamed successfully" if renamed else "Rename verification failed",
            details={"new_exists": dst.exists(), "old_exists": src.exists()}
        )
