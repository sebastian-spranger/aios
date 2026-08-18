import pytest
import sqlite3
from app.database import init_raw_sqlite, get_raw_connection
from app.models.router import (
    ModelComplexityRouter,
    TierLevel,
    TokenLedgerService,
    MonthlyLedgerMetrics,
)


@pytest.fixture(autouse=True)
def setup_db():
    init_raw_sqlite()


def test_tier_0_deterministic_routing():
    """Verify regex/git/lint/calculation tasks are routed to Tier 0 ($0.00 cost)."""
    cases = [
        "git status and show changed files",
        "git diff against main branch",
        "format code using ruff and black",
        "lint code for syntax errors",
        "read file backend/app/config.py",
        "calculate roi score for demo project",
    ]
    for prompt in cases:
        decision = ModelComplexityRouter.route_task(prompt)
        assert decision.tier == TierLevel.TIER_0_DETERMINISTIC
        assert decision.is_deterministic is True
        assert decision.model is None
        assert decision.cost_per_1m_input_usd == 0.0


def test_tier_1_fast_execution_routing():
    """Verify single-file and standard development tasks route to DeepSeek V4 Flash."""
    cases = [
        "Write a unit test for user login endpoint",
        "Fix typo in error response string",
        "Add a docstring to calculate_cost function",
        "Summarize the recent commit history",
    ]
    for prompt in cases:
        decision = ModelComplexityRouter.route_task(prompt)
        assert decision.tier == TierLevel.TIER_1_FAST_EXECUTION
        assert decision.is_deterministic is False
        assert "deepseek" in decision.model.lower()


def test_tier_2_deep_reasoning_routing():
    """Verify algorithmic optimizations and stacktrace debugging route to DeepSeek Reasoner Pro."""
    cases = [
        "Debug Python segmentation fault with traceback in async worker",
        "Perform complex multi-file refactor across agent modules",
        "Optimize algorithm asymptotic complexity for graph search",
        "Perform security audit for JWT secret leakage",
    ]
    for prompt in cases:
        decision = ModelComplexityRouter.route_task(prompt)
        assert decision.tier == TierLevel.TIER_2_DEEP_REASONING
        assert decision.is_deterministic is False
        assert "reasoner" in decision.model.lower()


def test_tier_3_strategic_architecture_routing():
    """Verify system architecture, ADRs, Critic reviews, and massive contexts route to Gemini Pro."""
    cases = [
        "Design system architecture blueprint for multi-repo agent OS",
        "Create an architectural decision record ADR for database locality",
        "Run Critic review to detect overengineering and AI slop",
        "Plan cross-project sprint roadmap for 2026",
    ]
    for prompt in cases:
        decision = ModelComplexityRouter.route_task(prompt)
        assert decision.tier == TierLevel.TIER_3_STRATEGIC_ARCH
        assert "gemini" in decision.model.lower()

    # Context window > 64k tokens check
    long_ctx_decision = ModelComplexityRouter.route_task("General summary", context_token_count=70_000)
    assert long_ctx_decision.tier == TierLevel.TIER_3_STRATEGIC_ARCH
    assert "gemini" in long_ctx_decision.model.lower()


def test_manual_override_routing():
    """Verify operator override forces specific tier."""
    decision = ModelComplexityRouter.route_task("git status", override_tier=3)
    assert decision.tier == 3
    assert "gemini" in decision.model.lower()


def test_token_ledger_persistence_and_aggregation():
    """Verify recording executions into SQLite and calculating monthly budgets."""
    # Clean previous test runs in current month
    conn = get_raw_connection()
    conn.execute("DELETE FROM token_ledger;")
    conn.commit()
    conn.close()

    # Record 3 mock runs
    run1 = TokenLedgerService.record_run(
        agent_name="DeveloperAgent",
        model="deepseek-chat",
        tier=1,
        prompt_tokens=10_000,
        completion_tokens=2_000,
        cached_prompt_tokens=5_000,
        cost_usd=0.00133,
        latency_ms=450.0,
        project_id="aios",
        task_intent="Write test suite",
    )
    assert run1 is not None

    run2 = TokenLedgerService.record_run(
        agent_name="ArchitectAgent",
        model="gemini-2.5-pro",
        tier=3,
        prompt_tokens=20_000,
        completion_tokens=4_000,
        cached_prompt_tokens=0,
        cost_usd=0.045,
        latency_ms=1200.0,
        project_id="aios",
        task_intent="System Blueprint",
    )
    assert run2 is not None

    metrics = TokenLedgerService.get_monthly_metrics()
    assert isinstance(metrics, MonthlyLedgerMetrics)
    assert metrics.total_prompt_tokens == 30_000
    assert metrics.total_completion_tokens == 6_000
    assert metrics.total_cached_prompt_tokens == 5_000
    assert metrics.cache_hit_rate_percent > 15.0
    assert metrics.total_cost_usd > 0.04
    assert metrics.total_cost_eur > 0.03
    assert metrics.is_over_budget is False
    assert "Tier_1" in metrics.runs_count_by_tier
    assert "Tier_3" in metrics.runs_count_by_tier
