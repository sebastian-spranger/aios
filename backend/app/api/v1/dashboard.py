"""
AIOS Dashboard Aggregation API (AIOS-T15)
Single endpoint returning everything the Executive Dashboard needs in one shot.
"""
from fastapi import APIRouter
from app.config import settings
from app.database import get_raw_connection
from app.services.evolution_engine import EvolutionEngine

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
async def dashboard_overview():
    """
    Aggregates: system status, token ledger, knowledge stats,
    pending action gates, and top knowledge rules.
    """
    conn = get_raw_connection()
    cursor = conn.cursor()

    # ── System Status ─────────────────────────────────────────────────────────
    engine = EvolutionEngine()
    report = await engine.generate_audit_report(days_back=7)
    health_score = report.health_score

    # ── Token Ledger (last 30 days) ───────────────────────────────────────────
    cursor.execute("""
        SELECT
            COALESCE(SUM(cost_usd), 0)         AS total_cost_usd,
            COALESCE(SUM(prompt_tokens), 0)    AS total_prompt_tokens,
            COALESCE(SUM(completion_tokens), 0) AS total_completion_tokens,
            COUNT(*)                            AS total_runs
        FROM token_ledger
        WHERE created_at >= datetime('now', '-30 days');
    """)
    ledger = dict(cursor.fetchone())

    # Per-tier breakdown
    cursor.execute("""
        SELECT tier,
               COUNT(*) as runs,
               COALESCE(SUM(cost_usd), 0) as cost_usd
        FROM token_ledger
        WHERE created_at >= datetime('now', '-30 days')
        GROUP BY tier ORDER BY tier;
    """)
    tier_breakdown = [dict(r) for r in cursor.fetchall()]

    # Daily cost (last 7 days)
    cursor.execute("""
        SELECT date(created_at) as day,
               COALESCE(SUM(cost_usd), 0) as cost_usd,
               COUNT(*) as runs
        FROM token_ledger
        WHERE created_at >= datetime('now', '-7 days')
        GROUP BY day ORDER BY day;
    """)
    daily_cost = [dict(r) for r in cursor.fetchall()]

    # ── Knowledge Base Stats ──────────────────────────────────────────────────
    cursor.execute("""
        SELECT confidence_level, COUNT(*) as count
        FROM knowledge_nodes
        GROUP BY confidence_level;
    """)
    knowledge_stats = {r["confidence_level"]: r["count"] for r in cursor.fetchall()}

    cursor.execute("""
        SELECT id, title, confidence_level, category, occurrences_count, created_at
        FROM knowledge_nodes
        ORDER BY occurrences_count DESC
        LIMIT 8;
    """)
    top_rules = [dict(r) for r in cursor.fetchall()]

    # ── Pending Action Gates ──────────────────────────────────────────────────
    cursor.execute("""
        SELECT * FROM action_requests
        ORDER BY created_at DESC LIMIT 20;
    """)
    all_gates = [dict(r) for r in cursor.fetchall()]
    pending_gates = [g for g in all_gates if g["status"] == "PENDING"]

    # ── Recent Audit Log ──────────────────────────────────────────────────────
    cursor.execute("""
        SELECT * FROM decision_records
        ORDER BY created_at DESC LIMIT 10;
    """)
    recent_decisions = [dict(r) for r in cursor.fetchall()]

    # ── Projects ──────────────────────────────────────────────────────────────
    cursor.execute("""
        SELECT id, name, status, health_score, calculated_roi, updated_at
        FROM projects ORDER BY calculated_roi DESC LIMIT 10;
    """)
    projects = [dict(r) for r in cursor.fetchall()]

    conn.close()

    return {
        "system": {
            "aios_mode": settings.AIOS_MODE,
            "version": settings.APP_VERSION,
            "health_score": health_score,
            "audit_summary": report,
        },
        "token_ledger": {
            "summary": ledger,
            "tier_breakdown": tier_breakdown,
            "daily_cost": daily_cost,
        },
        "knowledge": {
            "stats": knowledge_stats,
            "top_rules": top_rules,
        },
        "action_gates": {
            "pending": pending_gates,
            "recent": all_gates[:10],
        },
        "decisions": recent_decisions,
        "projects": projects,
    }


@router.post("/action-gates/{action_id}/resolve")
async def resolve_action_gate(action_id: str, approved: bool, notes: str = ""):
    """Resolves a pending action gate from the dashboard."""
    from app.services.action_gate import ActionGateService
    gate = ActionGateService()
    result = gate.resolve_request(
        action_id=action_id,
        approved=approved,
        resolved_by="FOUNDER_DASHBOARD",
        notes=notes
    )
    return result
