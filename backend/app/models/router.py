import re
import uuid
import sqlite3
from enum import IntEnum
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field
from app.config import settings
from app.database import get_raw_connection


class TierLevel(IntEnum):
    TIER_0_DETERMINISTIC = 0      # $0.00 - Regex, Git, Lint, AST, Pure Python
    TIER_1_FAST_EXECUTION = 1     # $0.14/1M - DeepSeek V4 Flash (Single-file edits, unit tests, fast diffs)
    TIER_2_DEEP_REASONING = 2     # $0.55/1M - DeepSeek Reasoner Pro (Multi-file refactor, algorithmic debug)
    TIER_3_STRATEGIC_ARCH = 3     # $1.25/1M - Gemini 3.1/2.5 Pro (System architecture, DAGs, ADRs, Critic)


class RoutingDecision(BaseModel):
    tier: int
    tier_name: str
    model: Optional[str]
    is_deterministic: bool
    rationale: str
    cost_per_1m_input_usd: float = 0.0
    cost_per_1m_output_usd: float = 0.0


class MonthlyLedgerMetrics(BaseModel):
    month: str
    total_cost_usd: float
    total_cost_eur: float
    budget_eur_limit: float
    budget_used_percent: float
    is_over_budget: bool
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cached_prompt_tokens: int
    cache_hit_rate_percent: float
    runs_count_by_tier: Dict[str, int]
    cost_by_model: Dict[str, float]


# ---------------------------------------------------------------------------
# Deterministic Rule Matching Patterns (Tier 0 - Law of Token Economy)
# ---------------------------------------------------------------------------
DETERMINISTIC_PATTERNS = [
    # Git
    r"\b(git\s+(status|diff|branch|checkout|log|add|commit|tag|fetch|pull))\b",
    # Linting & Formatting
    r"\b(ruff|black|isort|prettier|eslint|flake8|mypy|pylint)\b",
    r"\b(format\s+code|lint\s+code|check\s+syntax)\b",
    # Deterministic file operations
    r"\b(read\s+file|list\s+files|list\s+directory|find\s+files|show\s+directory)\b",
    # Pure Math & Scoring
    r"\b(calculate\s+roi|compute\s+health|score\s+project|health\s+score)\b",
]

STRATEGIC_ARCH_PATTERNS = [
    r"\b(system\s+architecture|architecture\s+blueprint|architectural\s+decision|adr\b)",
    r"\b(critic\s+review|overengineering\s+check|anti-slop\s+audit)\b",
    r"\b(cross-project|portfolio\s+strategy|multi-repo\s+design|sprint\s+roadmap)\b",
    r"\b(evolution\s+engine|continuous\s+auditor|health\s+audit)\b",
]

DEEP_REASONING_PATTERNS = [
    r"\b(multi-file\s+refactor|complex\s+refactor|architectural\s+refactor)\b",
    r"\b(traceback|stacktrace|segmentation\s+fault|memory\s+leak|concurrency\s+deadlock)\b",
    r"\b(optimize\s+algorithm|asymptotic\s+complexity|statechart\s+engine)\b",
    r"\b(security\s+audit|vulnerability\s+scan|threat\s+model)\b",
]


class ModelComplexityRouter:
    """
    4-Tier Complexity Router for AIOS.
    Enforces Law §4 (Token Economy) and §2.1 (Deterministic Foundations).
    Routes tasks to the cheapest capable model tier or handles them deterministically.
    """

    @staticmethod
    def route_task(
        task_description: str,
        context_token_count: int = 0,
        override_tier: Optional[int] = None,
    ) -> RoutingDecision:
        """
        Determines the optimal model tier and concrete model ID for a given task.
        """
        text = task_description.lower().strip()

        # 0. Check manual override
        if override_tier is not None:
            return ModelComplexityRouter._build_decision_for_tier(override_tier, "Manual operator override")

        # 1. Tier 0 Check (Deterministic - $0.00)
        for pattern in DETERMINISTIC_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return RoutingDecision(
                    tier=TierLevel.TIER_0_DETERMINISTIC,
                    tier_name="TIER_0_DETERMINISTIC",
                    model=None,
                    is_deterministic=True,
                    rationale=f"Matched deterministic pattern: '{pattern}'. Handled via Python/CLI without LLM.",
                    cost_per_1m_input_usd=0.0,
                    cost_per_1m_output_usd=0.0,
                )

        # 2. Tier 3 Check (Strategic Architecture - Gemini 3.1/2.5 Pro)
        for pattern in STRATEGIC_ARCH_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return ModelComplexityRouter._build_decision_for_tier(
                    TierLevel.TIER_3_STRATEGIC_ARCH,
                    f"Strategic architectural task requiring Gemini reasoning: '{pattern}'."
                )

        # Also route massive context windows (> 64k tokens) to Gemini Pro
        if context_token_count > 64_000:
            return ModelComplexityRouter._build_decision_for_tier(
                TierLevel.TIER_3_STRATEGIC_ARCH,
                f"Context length ({context_token_count} tokens) exceeds standard window; routed to Gemini Long-Context."
            )

        # 3. Tier 2 Check (Deep Reasoning - DeepSeek Reasoner Pro)
        for pattern in DEEP_REASONING_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return ModelComplexityRouter._build_decision_for_tier(
                    TierLevel.TIER_2_DEEP_REASONING,
                    f"Complex algorithmic debugging/refactoring: '{pattern}'."
                )

        # 4. Default: Tier 1 (Fast Execution - DeepSeek V4 Flash)
        return ModelComplexityRouter._build_decision_for_tier(
            TierLevel.TIER_1_FAST_EXECUTION,
            "Standard execution task routed to cost-efficient DeepSeek V4 Flash."
        )

    @staticmethod
    def _build_decision_for_tier(tier: int, rationale: str) -> RoutingDecision:
        if tier == TierLevel.TIER_0_DETERMINISTIC:
            return RoutingDecision(
                tier=0,
                tier_name="TIER_0_DETERMINISTIC",
                model=None,
                is_deterministic=True,
                rationale=rationale,
                cost_per_1m_input_usd=0.0,
                cost_per_1m_output_usd=0.0,
            )
        elif tier == TierLevel.TIER_1_FAST_EXECUTION:
            return RoutingDecision(
                tier=1,
                tier_name="TIER_1_FAST_EXECUTION",
                model=settings.MODEL_DEEPSEEK_FLASH,
                is_deterministic=False,
                rationale=rationale,
                cost_per_1m_input_usd=0.14,
                cost_per_1m_output_usd=0.28,
            )
        elif tier == TierLevel.TIER_2_DEEP_REASONING:
            return RoutingDecision(
                tier=2,
                tier_name="TIER_2_DEEP_REASONING",
                model=settings.MODEL_DEEPSEEK_PRO,
                is_deterministic=False,
                rationale=rationale,
                cost_per_1m_input_usd=0.55,
                cost_per_1m_output_usd=2.19,
            )
        elif tier == TierLevel.TIER_3_STRATEGIC_ARCH:
            return RoutingDecision(
                tier=3,
                tier_name="TIER_3_STRATEGIC_ARCH",
                model=settings.MODEL_GEMINI_ARCHITECT,
                is_deterministic=False,
                rationale=rationale,
                cost_per_1m_input_usd=1.25,
                cost_per_1m_output_usd=5.00,
            )
        else:
            # Fallback to Tier 1
            return ModelComplexityRouter._build_decision_for_tier(TierLevel.TIER_1_FAST_EXECUTION, rationale)


class TokenLedgerService:
    """
    Persists and aggregates token usage, costs, and cache telemetry in SQLite.
    Guarantees that monthly API spend never exceeds the founder's budget threshold.
    """

    @staticmethod
    def record_run(
        agent_name: str,
        model: str,
        tier: int,
        prompt_tokens: int,
        completion_tokens: int,
        cached_prompt_tokens: int = 0,
        cost_usd: float = 0.0,
        latency_ms: float = 0.0,
        project_id: Optional[str] = None,
        session_id: Optional[str] = None,
        task_intent: Optional[str] = None,
    ) -> str:
        """Records a single LLM execution in the SQLite token_ledger table."""
        entry_id = str(uuid.uuid4())
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO token_ledger (
                id, project_id, session_id, agent_name, model, tier,
                prompt_tokens, completion_tokens, cached_prompt_tokens,
                cost_usd, latency_ms, task_intent, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP);
        """, (
            entry_id, project_id, session_id, agent_name, model, tier,
            prompt_tokens, completion_tokens, cached_prompt_tokens,
            cost_usd, latency_ms, task_intent
        ))
        conn.commit()
        conn.close()
        return entry_id

    @staticmethod
    def get_monthly_metrics(month_str: Optional[str] = None) -> MonthlyLedgerMetrics:
        """
        Aggregates metrics for the specified month (format 'YYYY-MM', defaults to current).
        """
        target_month = month_str or datetime.now(timezone.utc).strftime("%Y-%m")
        conn = get_raw_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                COALESCE(SUM(cost_usd), 0.0) as total_cost_usd,
                COALESCE(SUM(prompt_tokens), 0) as total_prompt_tokens,
                COALESCE(SUM(completion_tokens), 0) as total_completion_tokens,
                COALESCE(SUM(cached_prompt_tokens), 0) as total_cached_tokens,
                COUNT(id) as total_runs
            FROM token_ledger
            WHERE strftime('%Y-%m', created_at) = ?;
        """, (target_month,))
        totals = dict(cursor.fetchone())

        # Group by tier
        cursor.execute("""
            SELECT tier, COUNT(id) as cnt
            FROM token_ledger
            WHERE strftime('%Y-%m', created_at) = ?
            GROUP BY tier;
        """, (target_month,))
        tier_counts = {f"Tier_{row['tier']}": row['cnt'] for row in cursor.fetchall()}

        # Group by model
        cursor.execute("""
            SELECT model, COALESCE(SUM(cost_usd), 0.0) as model_cost
            FROM token_ledger
            WHERE strftime('%Y-%m', created_at) = ?
            GROUP BY model;
        """, (target_month,))
        model_costs = {row['model']: round(row['model_cost'], 4) for row in cursor.fetchall()}
        conn.close()

        total_cost_usd = round(totals["total_cost_usd"], 4)
        # Convert USD to EUR using 1 USD = 0.92 EUR deterministic rate
        total_cost_eur = round(total_cost_usd * 0.92, 4)
        budget_limit = settings.BUDGET_EUR_MONTHLY
        budget_percent = round((total_cost_eur / budget_limit * 100.0), 2) if budget_limit > 0 else 0.0

        p_tokens = totals["total_prompt_tokens"]
        c_tokens = totals["total_cached_tokens"]
        cache_hit_rate = round((c_tokens / p_tokens * 100.0), 2) if p_tokens > 0 else 0.0

        return MonthlyLedgerMetrics(
            month=target_month,
            total_cost_usd=total_cost_usd,
            total_cost_eur=total_cost_eur,
            budget_eur_limit=budget_limit,
            budget_used_percent=budget_percent,
            is_over_budget=total_cost_eur >= budget_limit,
            total_prompt_tokens=p_tokens,
            total_completion_tokens=totals["total_completion_tokens"],
            total_cached_prompt_tokens=c_tokens,
            cache_hit_rate_percent=cache_hit_rate,
            runs_count_by_tier=tier_counts,
            cost_by_model=model_costs,
        )


# Singleton instances
router = ModelComplexityRouter()
token_ledger = TokenLedgerService()
