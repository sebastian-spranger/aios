import json
import sqlite3
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel
from app.config import settings
from app.agents.portfolio_manager import PortfolioManagerAgent

router = APIRouter(prefix="/advisor", tags=["advisor"])

class ChatRequest(BaseModel):
    message: str
    project_id: Optional[str] = None

class ChatResponse(BaseModel):
    reply: str
    action_suggested: Optional[str] = None

def get_db_connection():
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/briefing")
async def get_executive_briefing():
    """Generates a real-time synthesized strategic briefing from the Portfolio Manager Agent."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM projects WHERE status = 'ACTIVE'")
    active = cursor.fetchone()[0]

    cursor.execute("SELECT name, calculated_roi, recommended_next_action, active_blocker FROM projects WHERE status = 'ACTIVE' ORDER BY calculated_roi DESC LIMIT 5")
    top_projects = [dict(r) for r in cursor.fetchall()]
    conn.close()

    agent = PortfolioManagerAgent()
    summary = {"active_projects_count": active}
    briefing_text = agent.generate_executive_briefing(summary, top_projects)

    return {
        "briefing": briefing_text,
        "top_projects": top_projects
    }

@router.post("/chat", response_model=ChatResponse)
async def chat_with_advisor(payload: ChatRequest):
    """Interactive advisory chat grounded in the founder's projects and knowledge base."""
    agent = PortfolioManagerAgent()
    conn = get_db_connection()
    cursor = conn.cursor()

    context = {}
    if payload.project_id:
        cursor.execute("SELECT * FROM projects WHERE id = ?", (payload.project_id,))
        p = cursor.fetchone()
        if p:
            context["focused_project"] = dict(p)

    cursor.execute("SELECT title, summary FROM knowledge_nodes WHERE confidence_level = 'C3_LAW' LIMIT 5")
    c3_rules = [dict(r) for r in cursor.fetchall()]
    context["c3_laws"] = c3_rules
    conn.close()

    reply = agent.execute_reasoning(payload.message, context)
    return ChatResponse(
        reply=reply,
        action_suggested="Review top ranked projects in matrix"
    )
