"""
AIOS Agents & Workflow API
Enables live inspection and execution of PydanticAI multi-agent statecharts from the Web UI.
"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException, status
from app.services.workflow_engine import CoreWorkflowEngine
from app.database import get_raw_connection

router = APIRouter(prefix="/agents", tags=["Agents & Workflow Engine"])


class AgentRunRequest(BaseModel):
    task_description: str = Field(..., description="High-level engineering or architecture task")
    project_path: Optional[str] = Field(None, description="Optional target project directory")


@router.get("/roles")
async def list_agent_roles():
    """Returns the registered AIOS agent archetypes and their configuration."""
    return {
        "agents": [
            {
                "id": "architect",
                "name": "Strategic Architect Agent",
                "model": "gemini/gemini-2.5-pro",
                "tier": "Tier 3 (Strategic Reasoning)",
                "role": "Analyzes requirements, reads codebase context, and generates verified DAG execution plans.",
                "status": "ONLINE",
                "rules_injected": "C3_LAW Constitution"
            },
            {
                "id": "developer",
                "name": "Fast Implementer Agent",
                "model": "deepseek/deepseek-chat",
                "tier": "Tier 1 (Fast Execution)",
                "role": "Implements atomic code diffs, writes test cases, and executes automated fixes.",
                "status": "ONLINE",
                "rules_injected": "Safe Slicing & AST Syntax Guard"
            },
            {
                "id": "critic",
                "name": "Anti-Slop Critic Agent",
                "model": "deepseek/deepseek-chat",
                "tier": "Tier 1 (Fast Execution)",
                "role": "Audits proposals for non-essential abstractions, meta-management overhead, and budget drift.",
                "status": "ONLINE",
                "rules_injected": "ADR-001 4-Pillar Quality Gate"
            },
            {
                "id": "knowledge_mgr",
                "name": "Knowledge Promotion Agent",
                "model": "deepseek/deepseek-chat",
                "tier": "Tier 1 (Fast Execution)",
                "role": "Distills cross-project heuristics and promotes rules through the C1 -> C2 -> C3 ladder.",
                "status": "ONLINE",
                "rules_injected": "Heuristic Confidence Ladder"
            },
            {
                "id": "portfolio_mgr",
                "name": "Executive Portfolio Manager",
                "model": "deepseek/deepseek-chat",
                "tier": "Tier 1 (Fast Execution)",
                "role": "Monitors 24/7 background monitors, calculates multi-factor ROI, and drafts executive briefings.",
                "status": "ONLINE",
                "rules_injected": "Deterministic ROI Scoring"
            }
        ]
    }


@router.post("/run")
async def run_autonomous_workflow(payload: AgentRunRequest):
    """
    Executes an autonomous 2-Agent development cycle (Gemini Architect + DeepSeek Dev).
    Enforces AST syntax verification, rollback guards, and max 2 self-correction cycles.
    """
    if not payload.task_description.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Task description cannot be empty.")

    try:
        engine = CoreWorkflowEngine()
        result = await engine.run_task(
            task_description=payload.task_description,
            project_path=payload.project_path
        )
        return result
    except Exception as e:
        return {
            "task_id": "error",
            "status": "FAILED",
            "state": "FAILED",
            "plan": None,
            "diff": None,
            "files_modified": [],
            "cycles_used": 0,
            "total_cost_usd": 0.0,
            "latency_ms": 0.0,
            "error": f"Workflow Engine Fehler: {str(e)}"
        }


@router.get("/history")
async def get_workflow_history():
    """Fetches recent autonomous workflow execution logs from token ledger."""
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, tier, model, prompt_tokens, completion_tokens, cost_usd, latency_ms, caller, created_at
        FROM token_ledger
        ORDER BY created_at DESC
        LIMIT 30;
    """)
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return {"history": rows}
