from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.agents.base import BaseAgent, AgentDependencies
from app.models.router import TierLevel


class ArchitectPlanOutput(BaseModel):
    objective: str = Field(description="Summary of the architectural objective")
    architectural_decisions: List[str] = Field(
        default_factory=list,
        description="Key design decisions and trade-offs"
    )
    files_to_modify: List[str] = Field(description="Target file paths to create or modify")
    atomic_tasks: List[str] = Field(description="Ordered atomic step-by-step tasks for the developer agent")
    verification_command: str = Field(
        default="pytest",
        description="Deterministic command to verify changes (e.g. pytest tests/test_feature.py)"
    )


class ArchitectAgent(BaseAgent):
    """
    AIOS Lead Architect Agent.
    Plans workflows, breaks tasks into atomic DAG steps, and specifies verification contracts.
    Powered by Tier 3 (Google Gemini 3.1 Pro).
    """

    def __init__(self):
        super().__init__(
            role_name="Lead Systems Architect & Workflow Planner",
            preferred_tier=TierLevel.TIER_3_STRATEGIC_ARCH,
        )

    async def design_solution(
        self,
        task_title: str,
        task_description: str,
        context_files: Optional[List[str]] = None,
        deps: Optional[AgentDependencies] = None,
    ) -> ArchitectPlanOutput:
        """Asynchronously designs an architectural solution and atomic execution plan."""
        prompt = (
            f"Du bist der leitende System-Architekt für AIOS.\n"
            f"Ziel: {task_title}\n"
            f"Anforderung / Spezifikation:\n{task_description}\n"
            f"Kontext-Dateien: {context_files or []}\n\n"
            "DEINE AUFGABE:\n"
            "1. Analysiere die Anforderung präzise.\n"
            "2. Definiere konkrete, sinnvolle Zieldateinamen in 'files_to_modify' (z.B. ['calculator.py', 'test_calculator.py']).\n"
            "3. Zerlege die Aufgabe in sequenzielle, atomare Einzelschritte in 'atomic_tasks' (z.B. ['Implementiere die Kernfunktion mit Typ-Hints', 'Schreibe umfassende Unit-Tests']).\n"
            "4. Gib einen deterministischen Test- oder Syntax-Prüfbefehl in 'verification_command' an (z.B. 'pytest' oder 'python3 -m py_compile').\n"
        )
        return await self.run_structured(prompt, ArchitectPlanOutput, deps)
