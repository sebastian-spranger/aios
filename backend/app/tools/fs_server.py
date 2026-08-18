import os
import shutil
import difflib
import ast
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastmcp import FastMCP

# Initialize standard Open-Source FastMCP server
mcp = FastMCP("aios-filesystem")


class FilesystemSecurityError(Exception):
    """Raised when an operation attempts unauthorized directory traversal or sensitive file access."""
    pass


FORBIDDEN_PATTERNS = [
    ".env",
    "id_rsa",
    "id_ed25519",
    ".git/config",
    "credentials",
]


def _validate_safe_path(path_str: str) -> Path:
    """Validates that the path is not forbidden and is normalized."""
    resolved = Path(path_str).resolve()
    path_str_lower = str(resolved).lower()

    for forbidden in FORBIDDEN_PATTERNS:
        if forbidden in path_str_lower and not path_str_lower.endswith(".env.example"):
            # Allow reading example files, block real secrets
            if not path_str.endswith(".env.example"):
                raise FilesystemSecurityError(f"Access to sensitive file pattern '{forbidden}' is forbidden.")

    return resolved


@mcp.tool()
def read_file(path: str, start_line: int = 1, max_lines: int = 500) -> Dict[str, Any]:
    """
    Safely reads file contents with line slicing to conserve context tokens.
    """
    file_path = _validate_safe_path(path)
    if not file_path.exists() or not file_path.is_file():
        return {"success": False, "error": f"File does not exist: {path}"}

    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        total_lines = len(lines)
        start_idx = max(0, start_line - 1)
        end_idx = min(total_lines, start_idx + max_lines)
        sliced_content = "".join(lines[start_idx:end_idx])

        return {
            "success": True,
            "path": str(file_path),
            "total_lines": total_lines,
            "start_line": start_line,
            "end_line": end_idx,
            "content": sliced_content,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
def write_file(path: str, content: str, create_backup: bool = True) -> Dict[str, Any]:
    """
    Safely writes content to a file. Creates a rollback backup (.aios_bak) by default.
    """
    file_path = _validate_safe_path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    backup_path = file_path.with_suffix(file_path.suffix + ".aios_bak")

    try:
        # Create backup if file exists
        if create_backup and file_path.exists():
            shutil.copy2(file_path, backup_path)

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return {
            "success": True,
            "path": str(file_path),
            "bytes_written": len(content.encode("utf-8")),
            "backup_created": backup_path.exists() if create_backup else False,
        }
    except Exception as e:
        # Rollback on write failure
        if create_backup and backup_path.exists():
            shutil.copy2(backup_path, file_path)
        return {"success": False, "error": str(e)}


@mcp.tool()
def apply_unified_diff(path: str, diff_text: str, validate_python_ast: bool = True) -> Dict[str, Any]:
    """
    Applies a Unified Diff patch to a file.
    If the patch fails or causes Python syntax errors (AST validation), automatically rolls back.
    """
    file_path = _validate_safe_path(path)
    if not file_path.exists() or not file_path.is_file():
        return {"success": False, "error": f"Target file not found: {path}"}

    backup_path = file_path.with_suffix(file_path.suffix + ".aios_bak")

    try:
        # 1. Create safety backup
        shutil.copy2(file_path, backup_path)

        with open(file_path, "r", encoding="utf-8") as f:
            original_lines = f.readlines()

        # 2. Parse diff chunks
        diff_lines = diff_text.strip().splitlines(keepends=True)
        # Add newlines if omitted
        diff_lines = [l if l.endswith("\n") else l + "\n" for l in diff_lines]

        # Simple robust line-replacement / patch applicator
        patched_lines = _patch_lines(original_lines, diff_lines)

        if patched_lines is None:
            shutil.copy2(backup_path, file_path)
            return {"success": False, "error": "Diff failed to apply cleanly to original content."}

        new_content = "".join(patched_lines)

        # 3. If Python file, validate AST syntax before committing
        if validate_python_ast and file_path.suffix == ".py":
            try:
                ast.parse(new_content, filename=str(file_path))
            except SyntaxError as syntax_err:
                # Syntax error detected! Trigger automatic rollback
                shutil.copy2(backup_path, file_path)
                return {
                    "success": False,
                    "error": f"AST SyntaxError after applying diff: {syntax_err}. Rolled back to original.",
                    "rolled_back": True,
                }

        # 4. Commit write
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        return {
            "success": True,
            "path": str(file_path),
            "lines_before": len(original_lines),
            "lines_after": len(patched_lines),
            "backup_path": str(backup_path),
        }

    except Exception as e:
        if backup_path.exists():
            shutil.copy2(backup_path, file_path)
        return {"success": False, "error": str(e), "rolled_back": True}


@mcp.tool()
def rollback_file(path: str) -> Dict[str, Any]:
    """
    Restores a file from its .aios_bak backup file.
    """
    file_path = _validate_safe_path(path)
    backup_path = file_path.with_suffix(file_path.suffix + ".aios_bak")

    if not backup_path.exists():
        return {"success": False, "error": f"No backup file found at: {backup_path}"}

    try:
        shutil.copy2(backup_path, file_path)
        return {"success": True, "path": str(file_path), "restored_from": str(backup_path)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
def list_directory(path: str, max_entries: int = 100) -> Dict[str, Any]:
    """
    Lists directory entries with file sizes and directory indicators.
    """
    dir_path = _validate_safe_path(path)
    if not dir_path.exists() or not dir_path.is_dir():
        return {"success": False, "error": f"Directory does not exist: {path}"}

    try:
        entries = []
        for item in sorted(dir_path.iterdir()):
            if item.name.startswith(".") and item.name not in [".github", ".gitignore"]:
                continue
            entries.append({
                "name": item.name,
                "is_dir": item.is_dir(),
                "size_bytes": item.stat().st_size if item.is_file() else 0,
            })
            if len(entries) >= max_entries:
                break

        return {"success": True, "path": str(dir_path), "count": len(entries), "entries": entries}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _patch_lines(original_lines: List[str], diff_lines: List[str]) -> Optional[List[str]]:
    """Helper to apply standard unidiff hunks to original line list."""
    # Find unified diff markers
    hunks = []
    current_hunk = []
    in_hunk = False

    for line in diff_lines:
        if line.startswith("@@"):
            if current_hunk:
                hunks.append(current_hunk)
            current_hunk = [line]
            in_hunk = True
        elif in_hunk:
            current_hunk.append(line)

    if current_hunk:
        hunks.append(current_hunk)

    if not hunks:
        # Fallback: if full replacement is provided
        return diff_lines

    result = list(original_lines)
    offset = 0

    for hunk in hunks:
        header = hunk[0]
        # Parse @@ -l,s +l,s @@
        try:
            parts = header.split("@@")[1].strip().split(" ")
            old_info = parts[0].lstrip("-").split(",")
            old_start = int(old_info[0])
            old_count = int(old_info[1]) if len(old_info) > 1 else 1
        except Exception:
            continue

        hunk_body = hunk[1:]
        replacement = []
        for hline in hunk_body:
            if hline.startswith("+"):
                replacement.append(hline[1:])
            elif hline.startswith(" "):
                replacement.append(hline[1:])

        # Apply hunk replacement
        start_idx = old_start - 1 + offset
        end_idx = start_idx + old_count
        result[start_idx:end_idx] = replacement
        offset += len(replacement) - old_count

    return result
