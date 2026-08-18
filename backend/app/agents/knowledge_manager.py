from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.agents.base import BaseAgent, AgentDependencies
from app.models.router import TierLevel


class RulePromotionOutput(BaseModel):
    should_promote: bool = Field(description="Whether the rule qualifies for promotion")
    target_confidence: str = Field(description="Target confidence tier: C1_CANDIDATE, C2_VALIDATED, C3_LAW")
    reasoning: str = Field(description="Detailed rationale citing recurrence across projects")
    suggested_refinement: Optional[str] = Field(default=None, description="Clearer formulation of the rule")


class KnowledgeManagerAgent(BaseAgent):
    """
    Knowledge Manager & C1->C2->C3 Promotion Engine.
    Evaluates observed lessons, extracts patterns, and enforces the Compound Knowledge Law (§1.3).
    """

    def __init__(self):
        super().__init__(
            role_name="Knowledge Manager & Learning Engine",
            preferred_tier=TierLevel.TIER_2_DEEP_REASONING,
        )

    def evaluate_rule_promotion(
        self, candidate_rule: Dict[str, Any], related_projects: List[str]
    ) -> Dict[str, Any]:
        """Synchronous rule promotion evaluation with deterministic threshold logic."""
        prompt = (
            f"Evaluate candidate rule '{candidate_rule.get('title')}'. "
            f"Observed in projects: {related_projects}. "
            "Determine if this rule should be promoted to C2_VALIDATED or C3_LAW."
        )
        reasoning = self.execute_reasoning_sync(prompt, candidate_rule)
        promote = len(related_projects) >= 2 or candidate_rule.get("confidence_level") == "C2_VALIDATED"
        target_conf = "C3_LAW" if (promote and len(related_projects) >= 3) else ("C2_VALIDATED" if promote else "C1_CANDIDATE")
        return {
            "should_promote": promote,
            "target_confidence": target_conf,
            "reasoning": reasoning,
        }

    async def evaluate_structured_promotion(
        self,
        candidate_rule: Dict[str, Any],
        related_projects: List[str],
        deps: Optional[AgentDependencies] = None,
    ) -> RulePromotionOutput:
        """Asynchronous structured rule promotion returning typed RulePromotionOutput."""
        prompt = (
            f"Candidate Rule: {candidate_rule}\n"
            f"Related Projects with recurrence: {related_projects}\n\n"
            "Evaluate confidence promotion adhering to AIOS Constitution §3."
        )
        return await self.run_structured(prompt, RulePromotionOutput, deps)
