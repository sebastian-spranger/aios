from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from app.auth import get_current_founder
from app.schemas.pm import (
    ProjectSprintBoardResponse,
    MilestoneResponse,
    TaskResponse,
    TaskCreate,
    TaskUpdate,
    TaskSolveRequest,
    TaskSolveResponse
)
from app.services.pm_agent import pm_service

router = APIRouter(prefix="/pm", tags=["Project Management & Delivery Engine"])

@router.get("/projects/{project_id}/board", response_model=ProjectSprintBoardResponse)
async def get_project_sprint_board(project_id: str, founder: dict = Depends(get_current_founder)):
    """Fetches the full delivery roadmap and sprint board for a project."""
    try:
        return pm_service.get_sprint_board(project_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to load board: {str(e)}")

@router.post("/projects/{project_id}/roadmap/generate")
async def generate_project_roadmap(project_id: str, founder: dict = Depends(get_current_founder)):
    """Triggers DeepSeek V4 Pro to autonomously generate 3-5 delivery milestones and tasks."""
    try:
        milestones = pm_service.generate_project_roadmap(project_id)
        return {
            "status": "success",
            "message": f"Generated {len(milestones)} milestones via DeepSeek V4 Pro Architect.",
            "milestones": milestones
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Roadmap generation failed: {str(e)}")

@router.post("/milestones/{milestone_id}/breakdown")
async def breakdown_milestone(milestone_id: str, founder: dict = Depends(get_current_founder)):
    """Triggers DeepSeek Flash to decompose a milestone into atomic actionable tasks."""
    try:
        tasks = pm_service.breakdown_milestone_tasks(milestone_id)
        return {
            "status": "success",
            "message": f"Decomposed milestone into {len(tasks)} tasks via DeepSeek Flash.",
            "tasks": tasks
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Task breakdown failed: {str(e)}")

@router.post("/tasks/{task_id}/solve", response_model=TaskSolveResponse)
async def solve_task_with_deepseek(task_id: str, payload: TaskSolveRequest, founder: dict = Depends(get_current_founder)):
    """Dispatches DeepSeek autonomous solver to generate code diffs, scripts, and step-by-step unblocking plans."""
    try:
        return pm_service.solve_task(task_id, additional_context=payload.additional_context)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Task solver failed: {str(e)}")

@router.patch("/tasks/{task_id}/status", response_model=ProjectSprintBoardResponse)
async def update_task_status(task_id: str, payload: TaskUpdate, founder: dict = Depends(get_current_founder)):
    """Toggles task status (TODO <-> DONE) and automatically recalculates milestone progress & project health."""
    if not payload.status:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Status field is required.")
    try:
        return pm_service.update_task_status(task_id, payload.status)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Status update failed: {str(e)}")
