from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel

class MilestoneSchema(BaseModel):
    id: str
    project_id: str
    title: str
    description: Optional[str] = None
    status: str = "TODO"
    is_blocker: bool = False
    blocker_reason: Optional[str] = None
    assigned_to: str = "HUMAN"
    target_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None

class ProjectBase(BaseModel):
    id: str
    name: str
    path: str
    purpose: Optional[str] = None
    status: str = "ACTIVE"
    tech_stack: List[str] = []
    business_value_score: float = 5.0
    effort_estimate_score: float = 5.0
    strategic_fit_score: float = 5.0
    probability_score: float = 5.0
    momentum_score: float = 5.0
    risk_score: float = 3.0
    calculated_roi: float = 0.0
    health_score: int = 100
    active_blocker: Optional[str] = None
    recommended_next_action: Optional[str] = None
    has_systemd_daemon: bool = False
    last_activity_at: Optional[datetime] = None

class ProjectDetail(ProjectBase):
    milestones: List[MilestoneSchema] = []
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class ProjectUpdateStatus(BaseModel):
    status: str  # ACTIVE, STALLED, PAUSED, ARCHIVED, IDEA
