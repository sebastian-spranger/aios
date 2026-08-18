import json
import sqlite3
from typing import List
from fastapi import APIRouter, HTTPException
from app.config import settings
from app.schemas.project import ProjectBase, ProjectDetail, ProjectUpdateStatus
from app.services.scanner import ProjectScanner

router = APIRouter(prefix="/projects", tags=["projects"])

def get_db_connection():
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("", response_model=List[ProjectBase])
async def list_projects():
    """Lists all discovered projects in the ecosystem."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, path, purpose, status, tech_stack,
               business_value_score, effort_estimate_score, strategic_fit_score,
               probability_score, momentum_score, risk_score, calculated_roi,
               health_score, active_blocker, recommended_next_action,
               has_systemd_daemon, last_activity_at
        FROM projects
        ORDER BY calculated_roi DESC, name ASC
    """)
    rows = cursor.fetchall()
    conn.close()

    result = []
    for r in rows:
        d = dict(r)
        d["tech_stack"] = json.loads(d["tech_stack"]) if isinstance(d["tech_stack"], str) else (d["tech_stack"] or [])
        result.append(d)
    return result

@router.get("/{project_id}", response_model=ProjectDetail)
async def get_project(project_id: str):
    """Fetches full details and milestones for a specific project."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")

    p = dict(row)
    p["tech_stack"] = json.loads(p["tech_stack"]) if isinstance(p["tech_stack"], str) else (p["tech_stack"] or [])

    cursor.execute("SELECT * FROM project_milestones WHERE project_id = ?", (project_id,))
    milestones = [dict(m) for m in cursor.fetchall()]
    conn.close()

    p["milestones"] = milestones
    return p

@router.patch("/{project_id}/status")
async def update_project_status(project_id: str, payload: ProjectUpdateStatus):
    """Updates the execution status of a project (e.g. ACTIVE, PAUSED, ARCHIVED)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE projects SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (payload.status, project_id))
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")
    conn.commit()
    conn.close()
    return {"status": "success", "updated_id": project_id, "new_status": payload.status}

@router.post("/scan")
async def trigger_workspace_scan():
    """Triggers a real-time scan of the workspace to discover new or updated projects."""
    scanner = ProjectScanner(settings.WORKSPACE_ROOT)
    discovered = scanner.discover_projects()
    conn = get_db_connection()
    cursor = conn.cursor()

    updated_count = 0
    for p in discovered:
        cursor.execute("""
            INSERT OR REPLACE INTO projects (
                id, name, path, purpose, status, tech_stack,
                business_value_score, effort_estimate_score, strategic_fit_score,
                probability_score, momentum_score, risk_score, calculated_roi,
                health_score, active_blocker, recommended_next_action,
                has_systemd_daemon, last_activity_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            p["id"], p["name"], p["path"], p["purpose"], p["status"], json.dumps(p["tech_stack"]),
            p["business_value_score"], p["effort_estimate_score"], p["strategic_fit_score"],
            p["probability_score"], p["momentum_score"], p["risk_score"], 2.0,
            p["health_score"], p["active_blocker"], p["recommended_next_action"],
            p["has_systemd_daemon"], p["last_activity_at"]
        ))
        updated_count += 1

    conn.commit()
    conn.close()
    return {"status": "success", "projects_scanned": len(discovered), "projects_updated": updated_count}
