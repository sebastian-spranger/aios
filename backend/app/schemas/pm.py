from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    assigned_to: Literal["AI_AGENT", "FOUNDER"] = "AI_AGENT"
    estimated_minutes: int = 30

class TaskCreate(TaskBase):
    milestone_id: str
    project_id: str

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    acceptance_criteria: Optional[str] = None
    status: Optional[Literal["TODO", "IN_PROGRESS", "DONE", "BLOCKED"]] = None
    assigned_to: Optional[Literal["AI_AGENT", "FOUNDER"]] = None
    estimated_minutes: Optional[int] = None

class TaskResponse(TaskBase):
    id: str
    milestone_id: str
    project_id: str
    status: str
    completed_at: Optional[str] = None
    created_at: Optional[str] = None

class MilestoneBase(BaseModel):
    title: str
    description: Optional[str] = None
    order_index: int = 0
    target_date: Optional[str] = None
    is_blocker: bool = False
    blocker_reason: Optional[str] = None
    assigned_to: str = "AI_AGENT"

class MilestoneCreate(MilestoneBase):
    project_id: str

class MilestoneResponse(MilestoneBase):
    id: str
    project_id: str
    status: str
    progress_percent: int = 0
    completed_at: Optional[str] = None
    tasks: List[TaskResponse] = []

class AgentRunResponse(BaseModel):
    id: str
    project_id: str
    task_id: Optional[str] = None
    agent_role: str
    model_used: str
    prompt: str
    response_plan: str
    status: str
    created_at: Optional[str] = None

class ProjectSprintBoardResponse(BaseModel):
    project_id: str
    project_name: str
    project_purpose: Optional[str] = None
    health_score: int
    calculated_roi: float
    overall_progress: int
    milestones: List[MilestoneResponse]
    recent_agent_runs: List[AgentRunResponse]
    active_blockers: List[str]

class TaskSolveRequest(BaseModel):
    additional_context: Optional[str] = None
    mode: Literal["auto_plan", "code_diff", "step_by_step"] = "auto_plan"

class TaskSolveResponse(BaseModel):
    task_id: str
    run_id: str
    solution_plan: str
    suggested_status: str
    model_used: str
