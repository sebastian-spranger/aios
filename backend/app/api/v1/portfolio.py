import json
import sqlite3
from fastapi import APIRouter
from app.config import settings
from app.schemas.portfolio import PortfolioSummary, PortfolioRankingsResponse, RankedProjectItem
from app.services.scoring_engine import ScoringEngine

router = APIRouter(prefix="/portfolio", tags=["portfolio"])

def get_db_connection():
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/summary", response_model=PortfolioSummary)
async def get_portfolio_summary():
    """Returns high-level portfolio KPIs and top actions."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM projects")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects WHERE status = 'ACTIVE'")
    active = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects WHERE status = 'STALLED'")
    stalled = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects WHERE status = 'PAUSED'")
    paused = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects WHERE status = 'ARCHIVED'")
    archived = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM projects WHERE has_systemd_daemon = 1")
    daemons = cursor.fetchone()[0]

    cursor.execute("""
        SELECT id, name, calculated_roi, effort_estimate_score, status, has_systemd_daemon,
               recommended_next_action, active_blocker 
        FROM projects 
        WHERE status != 'ARCHIVED'
        ORDER BY calculated_roi DESC, health_score DESC, id ASC
        LIMIT 1
    """)
    top_proj = cursor.fetchone()
    if not top_proj:
        cursor.execute("""
            SELECT id, name, calculated_roi, effort_estimate_score, status, has_systemd_daemon,
                   recommended_next_action, active_blocker 
            FROM projects 
            ORDER BY calculated_roi DESC, health_score DESC, id ASC 
            LIMIT 1
        """)
        top_proj = cursor.fetchone()

    conn.close()

    top_name = top_proj["name"] if top_proj else None
    top_id = top_proj["id"] if top_proj else None
    top_roi = top_proj["calculated_roi"] if top_proj else 0.0
    top_action = top_proj["recommended_next_action"] if top_proj and top_proj["recommended_next_action"] else "Maintain and scale high-leverage assets"
    top_blocker = top_proj["active_blocker"] if top_proj else None
    top_verdict = ScoringEngine.determine_verdict(dict(top_proj)) if top_proj else "MAINTAIN"

    return PortfolioSummary(
        total_projects=total,
        active_count=active,
        stalled_count=stalled,
        paused_count=paused,
        archived_count=archived,
        live_daemons_count=daemons,
        top_priority_project=top_name,
        top_priority_id=top_id,
        top_priority_roi=top_roi,
        top_priority_verdict=top_verdict,
        top_priority_blocker=top_blocker,
        top_recommended_action=top_action,
        monthly_budget_eur=settings.BUDGET_EUR_MONTHLY,
        estimated_monthly_spend_eur=2.40
    )


@router.get("/rankings", response_model=PortfolioRankingsResponse)
async def get_portfolio_rankings():
    """Returns all projects ranked by calculated composite ROI score."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, status, calculated_roi, health_score, 
               effort_estimate_score, has_systemd_daemon,
               recommended_next_action, active_blocker, tech_stack
        FROM projects
        ORDER BY calculated_roi DESC, health_score DESC
    """)
    rows = cursor.fetchall()
    conn.close()

    rankings = []
    for r in rows:
        d = dict(r)
        verdict = ScoringEngine.determine_verdict(d)
        stack = json.loads(d["tech_stack"]) if isinstance(d["tech_stack"], str) else (d["tech_stack"] or [])
        rankings.append(RankedProjectItem(
            id=d["id"],
            name=d["name"],
            status=d["status"],
            calculated_roi=d["calculated_roi"],
            health_score=d["health_score"],
            strategic_verdict=verdict,
            recommended_action=d["recommended_next_action"],
            active_blocker=d["active_blocker"],
            tech_stack=stack
        ))

    return PortfolioRankingsResponse(rankings=rankings)
