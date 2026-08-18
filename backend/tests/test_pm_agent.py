import pytest
import uuid
import sqlite3
from app.database import get_raw_connection, init_raw_sqlite
from app.services.pm_agent import pm_service
from app.auth import create_founder_session_token

@pytest.fixture(autouse=True)
def setup_test_db():
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    
    # Create test project
    test_proj_id = "test-demo-project-1"
    cursor.execute("DELETE FROM milestone_tasks WHERE project_id = ?;", (test_proj_id,))
    cursor.execute("DELETE FROM project_milestones WHERE project_id = ?;", (test_proj_id,))
    cursor.execute("DELETE FROM projects WHERE id = ?;", (test_proj_id,))
    
    cursor.execute("""
        INSERT INTO projects (
            id, name, path, purpose, status, tech_stack, calculated_roi, health_score
        ) VALUES (?, 'Demo Project', '/tmp/demo-project', 'Example project for integration tests', 'ACTIVE', '["Python", "FastAPI", "DeepSeek"]', 8.5, 95);
    """, (test_proj_id,))
    conn.commit()
    conn.close()
    
    yield test_proj_id
    
    # Teardown
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM milestone_tasks WHERE project_id = ?;", (test_proj_id,))
    cursor.execute("DELETE FROM project_milestones WHERE project_id = ?;", (test_proj_id,))
    cursor.execute("DELETE FROM projects WHERE id = ?;", (test_proj_id,))
    conn.commit()
    conn.close()

def test_pm_service_board_empty_milestones(setup_test_db):
    project_id = setup_test_db
    board = pm_service.get_sprint_board(project_id)
    
    assert board["project_id"] == project_id
    assert board["project_name"] == "Demo Project"
    assert "milestones" in board
    assert isinstance(board["milestones"], list)

def test_pm_roadmap_generation_and_task_lifecycle(setup_test_db):
    project_id = setup_test_db
    
    # 1. Generate Roadmap via DeepSeek PM Agent
    milestones = pm_service.generate_project_roadmap(project_id)
    assert len(milestones) >= 2
    first_milestone = milestones[0]
    assert "id" in first_milestone
    assert "title" in first_milestone
    
    # 2. Check Board State
    board = pm_service.get_sprint_board(project_id)
    assert len(board["milestones"]) >= 2
    
    # 3. If milestone has tasks, test solve_task and status toggle
    first_m_data = board["milestones"][0]
    if not first_m_data["tasks"]:
        # Decompose tasks
        tasks = pm_service.breakdown_milestone_tasks(first_m_data["id"])
        assert len(tasks) > 0
        board = pm_service.get_sprint_board(project_id)
        first_m_data = board["milestones"][0]
        
    first_task = first_m_data["tasks"][0]
    task_id = first_task["id"]
    
    # 4. Solve task with DeepSeek
    solve_res = pm_service.solve_task(task_id)
    assert "solution_plan" in solve_res
    assert len(solve_res["solution_plan"]) > 20
    
    # 5. Toggle task to DONE
    updated_board = pm_service.update_task_status(task_id, "DONE")
    updated_m = next(m for m in updated_board["milestones"] if m["id"] == first_m_data["id"])
    assert updated_m["progress_percent"] > 0
