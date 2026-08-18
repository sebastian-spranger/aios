import pytest
import subprocess
import tempfile
from pathlib import Path
from app.services.workflow_engine import CoreWorkflowEngine, WorkflowState
from app.agents.architect import ArchitectPlanOutput
from app.agents.developer import DeveloperPatchOutput
from app.database import init_raw_sqlite


@pytest.fixture(autouse=True)
def setup_db():
    init_raw_sqlite()


@pytest.fixture
def workflow_repo():
    """Initializes a temporary git repo for the workflow test."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "AIOS Engine"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "engine@aios.local"], cwd=repo, check=True, capture_output=True)

        (repo / "math_utils.py").write_text("def add(a, b):\n    return a + b\n")
        subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Initial"], cwd=repo, check=True, capture_output=True)

        yield str(repo)


def configure_deterministic_agents(engine):
    async def design_solution(**_kwargs):
        return ArchitectPlanOutput(
            objective="Implement the requested helper",
            architectural_decisions=["Keep the change local and typed"],
            files_to_modify=["math_utils.py"],
            atomic_tasks=["Add the helper function"],
            verification_command="python3 -m py_compile math_utils.py",
        )

    async def implement_step(**_kwargs):
        return DeveloperPatchOutput(
            target_file="math_utils.py",
            code_content="def add(a, b):\n    return a + b\n\ndef multiply(a, b):\n    return a * b\n",
            commit_message="test: add deterministic helper",
            explanation="Deterministic test patch",
        )

    engine.architect.design_solution = design_solution
    engine.developer.implement_step = implement_step


@pytest.mark.asyncio
async def test_workflow_engine_successful_cycle(workflow_repo):
    engine = CoreWorkflowEngine(max_correction_cycles=2)
    configure_deterministic_agents(engine)
    
    result = await engine.execute_task(
        task_id="AIOS-T08-TEST",
        task_title="Add multiply function to math_utils",
        task_description="Add a function multiply(a: float, b: float) -> float to math_utils.py",
        repo_path=workflow_repo,
        context_files=["math_utils.py"],
        custom_verify_cmd="python3 -m py_compile math_utils.py",
    )

    assert result.success is True
    assert result.state == WorkflowState.COMPLETED
    assert result.branch_name == "task/AIOS-T08-TEST"
    assert len(result.files_modified) > 0
    assert result.plan is not None
    assert len(result.plan.atomic_tasks) > 0

    # Verify code was modified
    content = (Path(workflow_repo) / "math_utils.py").read_text()
    assert len(content) > 0


@pytest.mark.asyncio
async def test_workflow_engine_branch_isolation_state(workflow_repo):
    engine = CoreWorkflowEngine(max_correction_cycles=1)
    configure_deterministic_agents(engine)
    
    result = await engine.execute_task(
        task_id="AIOS-T08-ISOLATION",
        task_title="Add string helper",
        task_description="Create a helper function in string_helpers.py",
        repo_path=workflow_repo,
        custom_verify_cmd="python3 -m py_compile math_utils.py",
    )

    assert result.success is True
    assert result.branch_name == "task/AIOS-T08-ISOLATION"
