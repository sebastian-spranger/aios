import pytest
import subprocess
import tempfile
from pathlib import Path
from app.tools.git_server import (
    get_git_status,
    get_git_diff,
    create_task_branch,
    stage_and_commit,
    merge_task_branch,
    cleanup_task_branch,
)


@pytest.fixture
def temp_git_repo():
    """Initializes a clean temporary git repository with main branch."""
    with tempfile.TemporaryDirectory() as tmp:
        repo_path = Path(tmp)
        subprocess.run(["git", "init", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "AIOS Test"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@aios.local"], cwd=repo_path, check=True, capture_output=True)

        # Initial commit
        (repo_path / "README.md").write_text("# Test Repo\n")
        subprocess.run(["git", "add", "README.md"], cwd=repo_path, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=repo_path, check=True, capture_output=True)

        yield str(repo_path)


def test_get_git_status_clean_and_modified(temp_git_repo):
    status = get_git_status(temp_git_repo)
    assert status["success"] is True
    assert status["current_branch"] == "main"
    assert status["is_clean"] is True

    # Modify file
    (Path(temp_git_repo) / "README.md").write_text("# Modified Repo\n")
    status_mod = get_git_status(temp_git_repo)
    assert status_mod["is_clean"] is False
    assert "README.md" in status_mod["modified_files"]


def test_task_branch_creation_and_diff(temp_git_repo):
    # 1. Create task branch
    branch_res = create_task_branch(temp_git_repo, "AIOS-T07")
    assert branch_res["success"] is True
    assert branch_res["branch_name"] == "task/AIOS-T07"

    # Verify active branch
    status = get_git_status(temp_git_repo)
    assert status["current_branch"] == "task/AIOS-T07"

    # 2. Add new file & commit
    (Path(temp_git_repo) / "feature.py").write_text("def feature(): pass\n")
    commit_res = stage_and_commit(temp_git_repo, "Add feature.py")
    assert commit_res["success"] is True
    assert len(commit_res["commit_hash"]) > 0


def test_human_action_gate_blocks_merge_without_token(temp_git_repo):
    create_task_branch(temp_git_repo, "AIOS-T07")
    (Path(temp_git_repo) / "new.txt").write_text("agent change")
    stage_and_commit(temp_git_repo, "Agent change")

    # Attempt to merge to main without token -> MUST BE BLOCKED
    merge_attempt = merge_task_branch(temp_git_repo, "AIOS-T07", target_branch="main")
    assert merge_attempt["success"] is False
    assert merge_attempt.get("gate_blocked") is True
    assert "Human Action Gate" in merge_attempt["error"]


def test_merge_with_approval_token_and_cleanup(temp_git_repo):
    create_task_branch(temp_git_repo, "AIOS-T07")
    (Path(temp_git_repo) / "approved.txt").write_text("founder approved change")
    stage_and_commit(temp_git_repo, "Approved change")

    # Merge with valid founder approval token
    approval = "APPROVED_BY_FOUNDER_SESSION_12345"
    merge_res = merge_task_branch(temp_git_repo, "AIOS-T07", target_branch="main", approval_token=approval)
    assert merge_res["success"] is True
    assert merge_res["target_branch"] == "main"

    # Verify on main
    status = get_git_status(temp_git_repo)
    assert status["current_branch"] == "main"
    assert (Path(temp_git_repo) / "approved.txt").exists()

    # Cleanup branch
    cleanup = cleanup_task_branch(temp_git_repo, "AIOS-T07")
    assert cleanup["success"] is True
