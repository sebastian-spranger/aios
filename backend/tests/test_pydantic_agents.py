import pytest
from app.database import init_raw_sqlite
from app.agents import (
    PortfolioManagerAgent,
    ExecutiveBriefingOutput,
    KnowledgeManagerAgent,
    RulePromotionOutput,
    CriticAgent,
    CriticReviewOutput,
    DeveloperAgent,
    DeveloperPlanOutput,
    AgentDependencies,
)


@pytest.fixture(autouse=True)
def setup_db():
    init_raw_sqlite()


@pytest.mark.asyncio
async def test_portfolio_manager_structured_briefing():
    agent = PortfolioManagerAgent()
    deps = AgentDependencies(session_id="test-session-pm", project_id="aios")
    briefing = await agent.generate_structured_briefing(
        portfolio_summary={"active_count": 5, "mrr_target": 1000},
        top_projects=[{"name": "No Dropshipping", "roi": 12.5}],
        deps=deps,
    )
    assert isinstance(briefing, ExecutiveBriefingOutput)
    assert len(briefing.headline) > 0
    assert len(briefing.top_3_priorities) > 0


@pytest.mark.asyncio
async def test_knowledge_manager_structured_promotion():
    agent = KnowledgeManagerAgent()
    deps = AgentDependencies(session_id="test-session-km")
    res = await agent.evaluate_structured_promotion(
        candidate_rule={"title": "Atomic File Patching", "confidence_level": "C1_CANDIDATE"},
        related_projects=["Project Alpha", "Project Beta", "Project Gamma"],
        deps=deps,
    )
    assert isinstance(res, RulePromotionOutput)
    assert res.should_promote in (True, False)
    assert isinstance(res.target_confidence, str) and len(res.target_confidence) > 0


@pytest.mark.asyncio
async def test_critic_agent_proposal_review():
    agent = CriticAgent()
    deps = AgentDependencies(session_id="test-session-critic")
    review = await agent.review_proposal(
        proposal_title="Add Multi-Agent Debate Layer",
        proposal_description="Spawns 5 agents to talk to each other before writing a line of code",
        proposed_components=["AgentCoordinator", "DebateReferee", "ConsensusSynthesizer"],
        deps=deps,
    )
    assert isinstance(review, CriticReviewOutput)
    assert review.is_approved in (True, False)
    assert 0.0 <= review.overengineering_score <= 1.0


@pytest.mark.asyncio
async def test_developer_agent_plan():
    agent = DeveloperAgent()
    deps = AgentDependencies(session_id="test-session-dev", project_id="aios")
    plan = await agent.plan_implementation(
        task_title="Add FastMCP Diff Tool",
        task_description="Create unified diff patch tool using standard fastmcp library",
        context_files=["backend/app/tools/mcp_server.py"],
        deps=deps,
    )
    assert isinstance(plan, DeveloperPlanOutput)
    assert len(plan.plan_summary) > 0
    assert len(plan.atomic_steps) > 0
