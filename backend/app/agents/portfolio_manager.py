from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.agents.base import BaseAgent, AgentDependencies
from app.models.router import TierLevel


class ExecutiveBriefingOutput(BaseModel):
    headline: str = Field(description="One-sentence executive summary for the day")
    top_3_priorities: List[str] = Field(description="Top 3 leveraged action items for the founder")
    background_automations: List[str] = Field(description="Projects running autonomously in the background")
    strategic_advice: str = Field(description="Core recommendation adhering to AIOS principles")
    recommended_delegations: List[str] = Field(description="Tasks to assign to autonomous agents")


class PortfolioManagerAgent(BaseAgent):
    """
    Portfolio Manager & Strategic CTO Agent.
    Synthesizes portfolio state, evaluates ROI leverage, and generates executive briefings.
    """

    def __init__(self):
        super().__init__(
            role_name="Portfolio Manager & Strategic CTO",
            preferred_tier=TierLevel.TIER_2_DEEP_REASONING,
        )

    def generate_executive_briefing(
        self, portfolio_summary: Dict[str, Any], top_projects: List[Dict[str, Any]]
    ) -> str:
        """Synchronous briefing generation for backward compatibility."""
        prompt = (
            "Review the current portfolio health and top projects. "
            "Synthesize a top-3 priority action plan for the founder today, identifying what to accelerate, "
            "what to delegate to AI, and what to keep on 24/7 background maintenance."
        )
        context = {
            "summary": portfolio_summary,
            "top_ranked_projects": top_projects[:5] if top_projects else [],
        }
        return self.execute_reasoning_sync(prompt, context)

    async def generate_structured_briefing(
        self,
        portfolio_summary: Dict[str, Any],
        top_projects: List[Dict[str, Any]],
        deps: Optional[AgentDependencies] = None,
    ) -> ExecutiveBriefingOutput:
        """Asynchronous structured briefing generation returning typed ExecutiveBriefingOutput."""
        prompt = (
            f"Portfolio Summary: {portfolio_summary}\n"
            f"Top Ranked Projects: {top_projects[:5]}\n\n"
            "Synthesize a crisp daily strategic briefing for the founder."
        )
        return await self.run_structured(prompt, ExecutiveBriefingOutput, deps)
