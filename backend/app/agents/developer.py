from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from app.agents.base import BaseAgent, AgentDependencies
from app.models.router import TierLevel


class DeveloperPlanOutput(BaseModel):
    plan_summary: str = Field(description="High-level engineering approach")
    target_files: List[str] = Field(description="Files to create or modify")
    atomic_steps: List[str] = Field(description="Sequence of atomic execution steps")
    open_source_packages_to_use: List[str] = Field(
        default_factory=list,
        description="Open-source libraries to leverage per Rule #1"
    )
    test_verification_strategy: str = Field(description="Automated tests to verify correctness")


class DeveloperPatchOutput(BaseModel):
    target_file: str = Field(description="Relative or absolute path of file being updated")
    patch_type: str = Field(
        default="full_content",
        description="'full_content' for direct overwrite or 'diff' for unified diff"
    )
    code_content: str = Field(description="Full file content or unified diff text")
    commit_message: str = Field(description="Descriptive git commit message")
    explanation: str = Field(description="Brief rationale for the implementation")


class DeveloperAgent(BaseAgent):
    """
    AIOS Developer Agent.
    Plans, implements atomic code features, tests, and diffs on the codebase.
    Defaults to Tier 1 (DeepSeek V4 Flash) for fast, low-cost execution.
    """

    def __init__(self):
        super().__init__(
            role_name="Software Developer & Code Implementer",
            preferred_tier=TierLevel.TIER_1_FAST_EXECUTION,
        )

    async def plan_implementation(
        self,
        task_title: str,
        task_description: str,
        context_files: Optional[List[str]] = None,
        deps: Optional[AgentDependencies] = None,
    ) -> DeveloperPlanOutput:
        """Asynchronously creates an atomic implementation plan."""
        prompt = (
            f"Task: {task_title}\n"
            f"Description: {task_description}\n"
            f"Relevant Files: {context_files or []}\n\n"
            "Generate a lean, test-driven implementation plan using established Open-Source libraries."
        )
        return await self.run_structured(prompt, DeveloperPlanOutput, deps)

    async def implement_step(
        self,
        step_description: str,
        target_file: str,
        existing_content: Optional[str] = None,
        deps: Optional[AgentDependencies] = None,
    ) -> DeveloperPatchOutput:
        """Generates concrete code content or patch for a specific atomic step."""
        is_python = target_file.endswith(".py") or target_file.endswith(".pyi")
        
        if is_python:
            prompt = (
                f"Du bist der AIOS Entwickler-Agent.\n"
                f"Schritt: {step_description}\n"
                f"Zieldatei: {target_file}\n"
                f"Bestehender Dateiinhalt:\n```\n{existing_content or '(Neu / Keine Vorlage)'}\n```\n\n"
                "DEINE AUFGABE:\n"
                "Schreibe den vollständigen, syntaktisch einwandfreien und direkt lauffähigen Python-Code für diese Datei.\n"
                "WICHTIG: Antworte AUSSCHLIESSLICH mit dem Python-Code-Block in ```python ... ```.\n"
                "Keine Einleitung, kein Markdown außerhalb des Code-Blocks, kein JSON."
            )
        else:
            prompt = (
                f"Du bist der AIOS Entwickler-Agent.\n"
                f"Schritt: {step_description}\n"
                f"Zieldatei: {target_file}\n"
                f"Bestehender Dateiinhalt:\n```\n{existing_content or '(Neu / Keine Vorlage)'}\n```\n\n"
                "DEINE AUFGABE:\n"
                "Erstelle den vollständigen Dateiinhalt für diese Datei (z.B. Markdown, Konfiguration, Prompt).\n"
                "WICHTIG: Antworte AUSSCHLIESSLICH mit dem vollständigen Dateiinhalt in einem Codeblock (z.B. ```markdown ... ``` oder ``` ... ```)."
            )

        raw_response = await self.run_text(prompt, deps=deps)
        
        # Extract content from markdown block if wrapped
        content = raw_response.strip()
        if "```" in content:
            parts = content.split("```")
            if len(parts) >= 3:
                inner = parts[1]
                # Drop first line if language tag
                if "\n" in inner:
                    inner = inner.split("\n", 1)[1]
                content = inner.strip()
            elif len(parts) == 2:
                content = parts[1].strip()

        return DeveloperPatchOutput(
            target_file=target_file,
            patch_type="full_content",
            code_content=content,
            commit_message=f"feat: implement {target_file}",
            explanation=step_description[:80],
        )

    async def fix_error(
        self,
        task_step: str,
        target_file: str,
        failed_code: str,
        error_trace: str,
        deps: Optional[AgentDependencies] = None,
    ) -> DeveloperPatchOutput:
        """Generates a corrected patch to resolve verification or syntax failures."""
        prompt = (
            f"Du bist der AIOS Entwickler-Agent.\n"
            f"Korrekturaufgabe für Schritt: '{task_step}'\n"
            f"Zieldatei: {target_file}\n"
            f"Fehlerhafter Code:\n```python\n{failed_code}\n```\n\n"
            f"AST-/Test-Fehler:\n{error_trace}\n\n"
            "Analysiere den Syntax- oder Testfehler und liefere den VOLLSTÄNDIGEN, KORRIGIERTEN Python-Code zurück.\n"
            "WICHTIG: Antworte AUSSCHLIESSLICH mit dem korrigierten Python-Code-Block in ```python ... ```.\n"
        )
        raw_response = await self.run_text(prompt, deps=deps)
        code = raw_response.strip()
        if "```python" in code:
            code = code.split("```python", 1)[1].split("```", 1)[0]
        elif "```" in code:
            code = code.split("```", 1)[1].split("```", 1)[0]
        code = code.strip()

        return DeveloperPatchOutput(
            target_file=target_file,
            patch_type="full_content",
            code_content=code,
            commit_message=f"fix: resolve syntax/test error in {target_file}",
            explanation="AST / verification self-healing",
        )
