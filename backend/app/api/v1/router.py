from fastapi import APIRouter, Depends
from app.api.v1.auth import router as auth_router
from app.api.v1.projects import router as projects_router
from app.api.v1.portfolio import router as portfolio_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.advisor import router as advisor_router
from app.api.v1.pm import router as pm_router
from app.api.v1.project_context import router as project_context_router
from app.api.v1.dashboard import router as dashboard_router
from app.auth import get_current_founder

from app.api.v1.agents_api import router as agents_router
from app.api.v1.governance import router as governance_router

api_v1_router = APIRouter(prefix="/api/v1")

# Public auth router
api_v1_router.include_router(auth_router)

# Dashboard, Agents, and Governance are protected because they expose
# telemetry, project context, and write-capable workflow operations.
protected = [Depends(get_current_founder)]
api_v1_router.include_router(dashboard_router, dependencies=protected)
api_v1_router.include_router(agents_router, dependencies=protected)
api_v1_router.include_router(governance_router, dependencies=protected)

# Protected business routers (require founder authorization)
api_v1_router.include_router(projects_router, dependencies=[Depends(get_current_founder)])
api_v1_router.include_router(portfolio_router, dependencies=[Depends(get_current_founder)])
api_v1_router.include_router(knowledge_router, dependencies=[Depends(get_current_founder)])
api_v1_router.include_router(advisor_router, dependencies=[Depends(get_current_founder)])
api_v1_router.include_router(pm_router, dependencies=[Depends(get_current_founder)])
api_v1_router.include_router(project_context_router, dependencies=[Depends(get_current_founder)])


