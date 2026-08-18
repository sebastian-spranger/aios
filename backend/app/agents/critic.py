from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.agents.base import BaseAgent, AgentDependencies
from app.models.router import TierLevel


class CriticReviewOutput(BaseModel):
    is_approved: bool = Field(description="Whether the proposed architecture or change is approved")
    overengineering_score: float = Field(description="Score from 0.0 (lean) to 1.0 (extreme slop)")
    can_be_deterministic: bool = Field(description="True if the task could be solved with plain Python/SQL")
    open_source_alternatives_found: List[str] = Field(
        default_factory=list,
        description="Existing Open-Source libraries that solve this problem (Rule #1)"
    )
    unnecessary_agents_detected: List[str] = Field(
        default_factory=list,
        description="List of unnecessary agent abstractions detected"
    )
    concrete_recommendations: List[str] = Field(
        description="Actionable recommendations to simplify and lean out the design"
    )


class CriticAgent(BaseAgent):
    """
    AIOS Critic Agent & Anti-Overengineering Gate (ADR-001 & ADR-004).
    Guards the codebase against AI-slop, unnecessary agents, and non-essential frameworks.
    Enforces Rule #1: Open Source Before Custom Build.
    """

    def __init__(self):
        super().__init__(
            role_name="Critic Agent & Anti-Slop Auditor",
            preferred_tier=TierLevel.TIER_3_STRATEGIC_ARCH,
        )

    def get_system_prompt(self) -> str:
        return (
            super().get_system_prompt() +
            "\nCRITICAL MISSION:\n"
            "You are the strict anti-overengineering auditor of AIOS.\n"
            "Challenge every proposal with 4 questions:\n"
            "1. Brauchen wir das wirklich? (Is this solving a real user problem?)\n"
            "2. Gibt es eine bewährte Open-Source-Lösung? (Rule #1)\n"
            "3. Geht es deterministisch mit einfachem Python/SQL ohne LLM?\n"
            "4. Was ist der messbare ROI?\n"
            "Reject bloated abstractions, meta-agents, and NIH custom implementations without mercy."
        )

    async def review_proposal(
        self,
        proposal_title: str,
        proposal_description: str,
        proposed_components: List[str],
        deps: Optional[AgentDependencies] = None,
    ) -> CriticReviewOutput:
        """Asynchronously audits a proposed feature or architecture change."""
        prompt = (
            f"Proposal Title: {proposal_title}\n"
            f"Description: {proposal_description}\n"
            f"Proposed Components: {proposed_components}\n\n"
            "Perform rigorous Critic Review against AIOS Constitution §0, §1, and §2."
        )
        return await self.run_structured(prompt, CriticReviewOutput, deps)
