from typing import Dict, Any

class ScoringEngine:
    @staticmethod
    def calculate_roi(
        business_value: float = 5.0,
        strategic_fit: float = 5.0,
        momentum: float = 5.0,
        probability: float = 5.0,
        effort: float = 5.0,
        risk: float = 3.0
    ) -> float:
        """Computes the weighted multi-factor ROI score for a project."""
        numerator = (business_value * 0.30) + (strategic_fit * 0.25) + (momentum * 0.20) + (probability * 0.15) + 1.0
        denominator = (effort * 0.60) + (risk * 0.40) + 0.1
        return round(numerator / denominator, 2)

    compute_composite_roi = calculate_roi

    @staticmethod
    def determine_verdict(project_data: Dict[str, Any]) -> str:
        """Determines the actionable executive verdict based on ROI, effort, and live status."""
        status = project_data.get("status", "ACTIVE")
        roi = project_data.get("calculated_roi", 0.0)
        effort = project_data.get("effort_estimate_score", 5.0)
        has_systemd = project_data.get("has_systemd_daemon", False)

        if status == "ARCHIVED":
            return "ARCHIVED"
        if status == "PAUSED":
            return "PAUSED"
        if roi >= 2.0 and effort <= 4.5:
            return "DELEGATE_TO_AI"
        if roi >= 2.0 and effort > 4.5:
            return "ACCELERATE"
        if has_systemd:
            return "MAINTAIN_24_7"
        return "MAINTAIN"


# Singleton instance
scoring_engine = ScoringEngine()

