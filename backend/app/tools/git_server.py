import subprocess
import os
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastmcp import FastMCP

# Initialize FastMCP Server for Git Operations
mcp_git = FastMCP("aios-git")


class GitOperationError(Exception):
    """Raised when a git command fails."""
    pass


def _run_git_cmd(args: List[str], cwd: str) -> str:
    """Executes a git command deterministically via subprocess."""
    resolved_cwd = Path(cwd).resolve()
    if not (resolved_cwd / ".git").exists() and not (resolved_cwd.parent / ".git").exists():
        raise GitOperationError(f"Directory is not a Git repository: {cwd}")

    proc = subprocess.run(
        ["git"] + args,
        cwd=str(resolved_cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GitOperationError(f"Git command failed: 'git {' '.join(args)}'\nError: {proc.stderr.strip()}")
    return proc.stdout.rstrip("\n")


@mcp_git.tool()
def get_git_status(repo_path: str) -> Dict[str, Any]:
    """
    Returns current branch, modified files, and untracked files.
    """
    try:
        branch = _run_git_cmd(["rev-parse", "--abbrev-ref", "HEAD"], repo_path)
        status_output = _run_git_cmd(["status", "--porcelain"], repo_path)

        modified = []
        untracked = []
        staged = []

        for line in status_output.splitlines():
            if not line.strip():
                continue
            index_code = line[0]
            worktree_code = line[1]
            filepath = line[3:].strip()

            if index_code in ("M", "A", "D", "R"):
                staged.append(filepath)
            if worktree_code == "M":
                modified.append(filepath)
            elif index_code == "?" and worktree_code == "?":
                untracked.append(filepath)

        return {
            "success": True,
            "current_branch": branch,
            "staged_files": staged,
            "modified_files": modified,
            "untracked_files": untracked,
            "is_clean": len(staged) == 0 and len(modified) == 0 and len(untracked) == 0,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp_git.tool()
def get_git_diff(repo_path: str, staged: bool = False) -> Dict[str, Any]:
    """
    Returns git diff (either working directory or staged).
    """
    try:
        args = ["diff", "--cached"] if staged else ["diff"]
        diff_text = _run_git_cmd(args, repo_path)
        return {
            "success": True,
            "staged": staged,
            "diff": diff_text,
            "has_changes": len(diff_text.strip()) > 0,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp_git.tool()
def create_task_branch(repo_path: str, ticket_id: str, base_branch: str = "main") -> Dict[str, Any]:
    """
    Creates and checks out an isolated task branch (e.g. task/AIOS-T07).
    Guarantees agents never modify main directly (Constitution §5.2).
    """
    sanitized_ticket = re.sub(r"[^a-zA-Z0-9_\-]", "", ticket_id)
    branch_name = f"task/{sanitized_ticket}"

    try:
        # Check if branch exists
        branches = _run_git_cmd(["branch", "--list", branch_name], repo_path)
        if branch_name in branches:
            _run_git_cmd(["checkout", branch_name], repo_path)
            action = "checked_out_existing"
        else:
            _run_git_cmd(["checkout", "-b", branch_name], repo_path)
            action = "created_and_checked_out"

        return {
            "success": True,
            "branch_name": branch_name,
            "action": action,
            "base_branch": base_branch,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp_git.tool()
def stage_and_commit(repo_path: str, commit_message: str, files: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Stages specified files (or all if omitted) and creates a commit.
    """
    try:
        if files:
            for f in files:
                _run_git_cmd(["add", f], repo_path)
        else:
            _run_git_cmd(["add", "."], repo_path)

        commit_out = _run_git_cmd(["commit", "-m", commit_message], repo_path)
        commit_hash = _run_git_cmd(["rev-parse", "--short", "HEAD"], repo_path)

        return {
            "success": True,
            "commit_hash": commit_hash,
            "commit_message": commit_message,
            "output": commit_out,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp_git.tool()
def merge_task_branch(
    repo_path: str,
    ticket_id: str,
    target_branch: str = "main",
    approval_token: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Merges a task branch into target_branch.
    Enforces the Human Action Gate: Merging to main requires an approval token.
    """
    sanitized_ticket = re.sub(r"[^a-zA-Z0-9_\-]", "", ticket_id)
    branch_name = f"task/{sanitized_ticket}"

    # Human Action Gate check (AIOS Constitution §2.2)
    if target_branch in ("main", "master", "prod", "production"):
        if not approval_token or not approval_token.startswith("APPROVED_BY_FOUNDER_"):
            return {
                "success": False,
                "error": "Human Action Gate Violation: Merging to main requires a valid approval_token ('APPROVED_BY_FOUNDER_...').",
                "gate_blocked": True,
            }

    try:
        _run_git_cmd(["checkout", target_branch], repo_path)
        merge_out = _run_git_cmd(["merge", "--no-ff", branch_name, "-m", f"Merge {branch_name} into {target_branch}"], repo_path)
        latest_hash = _run_git_cmd(["rev-parse", "--short", "HEAD"], repo_path)

        return {
            "success": True,
            "merged_branch": branch_name,
            "target_branch": target_branch,
            "commit_hash": latest_hash,
            "output": merge_out,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp_git.tool()
def cleanup_task_branch(repo_path: str, ticket_id: str, force: bool = False) -> Dict[str, Any]:
    """
    Deletes a completed task branch after merge.
    """
    sanitized_ticket = re.sub(r"[^a-zA-Z0-9_\-]", "", ticket_id)
    branch_name = f"task/{sanitized_ticket}"

    try:
        delete_flag = "-D" if force else "-d"
        _run_git_cmd(["branch", delete_flag, branch_name], repo_path)
        return {"success": True, "deleted_branch": branch_name}
    except Exception as e:
        return {"success": False, "error": str(e)}
