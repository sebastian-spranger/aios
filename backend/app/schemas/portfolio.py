from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from app.schemas.project import ProjectBase

class PortfolioSummary(BaseModel):
    total_projects: int
    active_count: int
    stalled_count: int
    paused_count: int
    archived_count: int
    live_daemons_count: int
    top_priority_project: Optional[str] = None
    top_priority_id: Optional[str] = None
    top_priority_roi: Optional[float] = None
    top_priority_verdict: Optional[str] = None
    top_priority_blocker: Optional[str] = None
    top_recommended_action: Optional[str] = None
    monthly_budget_eur: float = 20.0
    estimated_monthly_spend_eur: float = 2.45


class RankedProjectItem(BaseModel):
    id: str
    name: str
    status: str
    calculated_roi: float
    health_score: int
    strategic_verdict: str  # ACCELERATE, MAINTAIN, DELEGATE_TO_AI, PAUSE, KILL
    recommended_action: Optional[str]
    active_blocker: Optional[str]
    tech_stack: List[str]

class PortfolioRankingsResponse(BaseModel):
    rankings: List[RankedProjectItem]
