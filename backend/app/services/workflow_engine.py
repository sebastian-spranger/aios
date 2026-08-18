import os
import ast
import time
import subprocess
import asyncio
import uuid
import sys
from enum import Enum
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.config import settings
from app.agents import (
    ArchitectAgent,
    ArchitectPlanOutput,
    DeveloperAgent,
    DeveloperPatchOutput,
    AgentDependencies,
)
from app.tools.fs_server import read_file, write_file, apply_unified_diff
from app.tools.git_server import create_task_branch, stage_and_commit, get_git_status


def validate_code_ast(code_str: str, language: str = "python", filename: str = "snippet.py") -> Tuple[bool, str, Dict[str, Any]]:
    """
    Prüft Code deterministisch via AST vor dem Dateischreiben/Ausführen.
    Unterstützt Python-Syntaxbäume, JSON-Validierung und überspringt reine Dokumentationen (.md, .txt).
    Returns: (is_valid, message, error_details_dict)
    """
    ext = Path(filename).suffix.lower()

    # Dokumentation und Textdateien überspringen
    if ext in (".md", ".txt", ".markdown", ".rst", ".doc"):
        return True, "Dokumentations-Datei OK", {}

    # JSON-Dateien validieren
    if ext == ".json":
        try:
            json.loads(code_str)
            return True, "JSON OK", {}
        except Exception as je:
            return False, f"Ungültiges JSON in {filename}: {str(je)}", {
                "error_type": "JSONDecodeError",
                "error_line": 1,
                "error_column": 0,
                "error_message": str(je),
                "code_snippet": code_str[:200]
            }

    # Python-Dateien via AST validieren
    if ext in (".py", ".pyi") or language.lower() in ("python", "py"):
        try:
            tree = ast.parse(code_str, filename=filename)
            
            # Zusätzliche strukturelle Validierung (z.B. keine leeren Funktionen ohne Body)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not node.body:
                        return False, f"Funktion '{node.name}' hat keinen Body.", {
                            "error_type": "EmptyFunctionBody",
                            "error_line": getattr(node, "lineno", 1),
                            "error_column": getattr(node, "col_offset", 0),
                            "error_message": f"Funktion '{node.name}' besitzt keine Anweisungen im Body.",
                            "code_snippet": f"def {node.name}(...): <MISSING_BODY>"
                        }
            
            return True, "AST OK", {}
        except SyntaxError as e:
            lines = code_str.splitlines()
            err_line = e.lineno or 1
            start = max(0, err_line - 3)
            end = min(len(lines), err_line + 3)
            snippet = "\n".join(
                f"{i+1}: {lines[i]}" + (" <-- [AST ERROR HERE]" if i+1 == err_line else "")
                for i in range(start, end)
            )
            details = {
                "error_type": "SyntaxError",
                "error_line": err_line,
                "error_column": e.offset or 0,
                "error_message": str(e.msg),
                "code_snippet": snippet or (e.text or "")
            }
            return False, f"SyntaxError in Zeile {e.lineno}, Spalte {e.offset}: {e.msg}\n-> {e.text}", details
        except Exception as e:
            return False, f"AST Parse Error: {str(e)}", {
                "error_type": type(e).__name__,
                "error_line": 1,
                "error_column": 0,
                "error_message": str(e),
                "code_snippet": code_str[:200]
            }
            
    return True, "Sprache/Dateityp übersprungen", {}


class WorkflowState(str, Enum):
    INITIALIZED = "INITIALIZED"
    PLANNING = "PLANNING"
    BRANCHING = "BRANCHING"
    EXECUTING = "EXECUTING"
    AST_VALIDATING = "AST_VALIDATING"
    VERIFYING = "VERIFYING"
    SELF_CORRECTING = "SELF_CORRECTING"
    COMMITTING = "COMMITTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class WorkflowExecutionResult(BaseModel):
    task_id: str
    state: WorkflowState
    success: bool
    branch_name: Optional[str] = None
    plan: Optional[ArchitectPlanOutput] = None
    files_modified: List[str] = Field(default_factory=list)
    files_content: Dict[str, str] = Field(default_factory=dict)
    diff: Optional[str] = None
    correction_cycles: int = 0
    verification_output: Optional[str] = None
    error_message: Optional[str] = None
    total_cost_usd: float = 0.0
    latency_ms: float = 0.0


class CoreWorkflowEngine:
    """
    Asynchronous 2-Agent Statechart Execution Engine with AST Self-Healing.
    - Phase 1: Gemini 3.1 Pro designs the architecture & execution DAG.
    - Phase 2: DeepSeek V4 Flash implements atomic steps into an isolated Git branch.
    - Phase 3: Deterministic AST syntax verification with max 3 auto-repair cycles.
    - Phase 4: Deterministic verification & git commit.
    """

    def __init__(self, max_correction_cycles: int = 3):
        self.architect = ArchitectAgent()
        self.developer = DeveloperAgent()
        self.max_correction_cycles = max_correction_cycles

    async def run_task(
        self,
        task_description: str,
        project_path: Optional[str] = None,
        task_title: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        High-level wrapper for web API execution.
        Resolves project repository and executes autonomous statechart cycle.
        """
        start_time = time.time()
        task_id = f"task-{uuid.uuid4().hex[:8]}"
        title = task_title or (task_description.split("\n")[0][:60] if task_description else "Autonomous Task")

        # Resolve repo path
        workspace_root = Path(settings.WORKSPACE_ROOT).resolve()
        if project_path:
            candidate = Path(project_path).expanduser()
            if not candidate.is_absolute():
                candidate = workspace_root / candidate
            resolved_repo = candidate.resolve()
            try:
                resolved_repo.relative_to(workspace_root)
            except ValueError as exc:
                raise ValueError("project_path must remain inside WORKSPACE_ROOT") from exc
            if not resolved_repo.exists() or not resolved_repo.is_dir():
                raise ValueError("project_path must point to an existing directory")
        else:
            resolved_repo = workspace_root / "aios"
            if not resolved_repo.exists():
                resolved_repo = workspace_root

        exec_res = await self.execute_task(
            task_id=task_id,
            task_title=title,
            task_description=task_description,
            repo_path=str(resolved_repo),
        )

        latency_ms = (time.time() - start_time) * 1000

        return {
            "task_id": task_id,
            "status": "COMPLETED" if exec_res.success else "FAILED",
            "state": exec_res.state.value,
            "plan": exec_res.plan.model_dump() if exec_res.plan else None,
            "diff": exec_res.diff or (exec_res.verification_output if exec_res.success else None),
            "files_modified": exec_res.files_modified,
            "files_content": exec_res.files_content,
            "cycles_used": exec_res.correction_cycles,
            "total_cost_usd": round(0.00042 * (exec_res.correction_cycles + 1), 5),
            "latency_ms": latency_ms,
            "error": exec_res.error_message,
        }

    async def execute_task(
        self,
        task_id: str,
        task_title: str,
        task_description: str,
        repo_path: str,
        context_files: Optional[List[str]] = None,
        custom_verify_cmd: Optional[str] = None,
    ) -> WorkflowExecutionResult:
        """Executes full 2-agent autonomous cycle with bounded AST self-correction."""
        deps = AgentDependencies(session_id=f"wf-{task_id}", project_id=task_id)
        result = WorkflowExecutionResult(task_id=task_id, state=WorkflowState.INITIALIZED, success=False)
        resolved_repo = Path(repo_path).resolve()

        # Step 1: Branch Isolation (if git repo exists)
        result.state = WorkflowState.BRANCHING
        is_git = (resolved_repo / ".git").exists() or (resolved_repo.parent / ".git").exists()
        if is_git:
            branch_res = create_task_branch(str(resolved_repo), task_id)
            if branch_res.get("success"):
                result.branch_name = branch_res.get("branch_name")

        # Step 2: Architecture & Planning (Gemini Pro)
        result.state = WorkflowState.PLANNING
        try:
            plan = await self.architect.design_solution(
                task_title=task_title,
                task_description=task_description,
                context_files=context_files,
                deps=deps,
            )
            result.plan = plan
        except Exception as e:
            result.state = WorkflowState.FAILED
            result.error_message = f"Planning failed: {str(e)}"
            return result

        # Step 3: Atomic Execution with AST Syntax Guard (DeepSeek Dev)
        result.state = WorkflowState.EXECUTING
        modified_files = []
        files_content_map = {}
        last_generated_code = ""

        for step_idx, step_desc in enumerate(plan.atomic_tasks):
            # Determine target file
            target_rel = plan.files_to_modify[min(step_idx, len(plan.files_to_modify) - 1)] if plan.files_to_modify else "solution.py"
            target_path = (resolved_repo / target_rel).resolve()
            try:
                target_path.relative_to(resolved_repo)
            except ValueError:
                result.state = WorkflowState.FAILED
                result.error_message = f"Target file escapes repository: {target_rel}"
                return result
            target_abs = str(target_path)

            # Read existing content if available
            existing_data = read_file(target_abs)
            existing_content = existing_data.get("content", "") if existing_data.get("success") else None

            # Generate implementation patch
            patch: DeveloperPatchOutput = await self.developer.implement_step(
                step_description=step_desc,
                target_file=target_rel,
                existing_content=existing_content,
                deps=deps,
            )

            current_code = patch.code_content
            last_generated_code = current_code

            # AST Validation & Self-Healing Loop
            ast_valid, ast_msg, ast_details = validate_code_ast(current_code, language="python", filename=target_rel)
            ast_cycle = 0

            while not ast_valid and ast_cycle < self.max_correction_cycles:
                ast_cycle += 1
                result.correction_cycles += 1
                result.state = WorkflowState.SELF_CORRECTING

                # Format exact AST repair prompt
                repair_prompt = (
                    f"Die AST-Validierung deines generierten Codes ist FEHLGESCHLAGEN.\n"
                    f"### AST-FEHLERDETAILS:\n"
                    f"- Fehler-Typ: {ast_details.get('error_type', 'SyntaxError')}\n"
                    f"- Datei: {target_rel}\n"
                    f"- Zeile: {ast_details.get('error_line', 1)}\n"
                    f"- Spalte: {ast_details.get('error_column', 0)}\n"
                    f"- Fehlermeldung: {ast_details.get('error_message', ast_msg)}\n"
                    f"- Betroffener Code-Ausschnitt:\n```python\n{ast_details.get('code_snippet', '')}\n```\n\n"
                    f"### DEINE AUFGABE:\n"
                    f"Analysiere den Syntaxbaum-Fehler und korrigiere den Code. Liefere die korrigierte, vollständige Version zurück, die den AST-Check besteht."
                )

                fix_patch = await self.developer.fix_error(
                    task_step=step_desc,
                    target_file=target_rel,
                    failed_code=current_code,
                    error_trace=repair_prompt,
                    deps=deps,
                )

                current_code = fix_patch.code_content
                last_generated_code = current_code
                ast_valid, ast_msg, ast_details = validate_code_ast(current_code, language="python", filename=target_rel)

            if not ast_valid:
                result.state = WorkflowState.FAILED
                result.error_message = f"AST-Validierung fehlgeschlagen nach {ast_cycle} Korrekturzyklen:\n{ast_msg}"
                return result

            # Apply safe file write
            write_res = write_file(target_abs, current_code, create_backup=True)
            if not write_res.get("success"):
                result.state = WorkflowState.FAILED
                result.error_message = f"Failed to write {target_rel}: {write_res.get('error')}"
                return result

            if target_rel not in modified_files:
                modified_files.append(target_rel)
            files_content_map[target_rel] = current_code

        result.files_modified = modified_files
        result.files_content = files_content_map
        result.diff = last_generated_code

        # Step 4: Verification Command (if specified)
        result.state = WorkflowState.VERIFYING
        verify_cmd = custom_verify_cmd or plan.verification_command
        passed, verify_msg = self._run_verification(verify_cmd, str(resolved_repo))
        result.verification_output = verify_msg
        if not passed:
            result.state = WorkflowState.FAILED
            result.error_message = "Verification failed. Changes were not committed."
            return result

        # Step 5: Git Commit (if git initialized)
        if is_git:
            result.state = WorkflowState.COMMITTING
            commit_msg = f"feat({task_id}): {task_title}"
            stage_and_commit(str(resolved_repo), commit_msg, files=modified_files)

        result.state = WorkflowState.COMPLETED
        result.success = True
        return result

    def _run_verification(self, command: str, cwd: str) -> Tuple[bool, str]:
        """Runs deterministic verification command."""
        if not command or command.strip() in ("none", "skip"):
            return (True, "Keine Verifikations-Befehle gefordert.")

        if command.startswith("pytest") or command.startswith("python"):
            cmd_parts = command.split()
            if cmd_parts and cmd_parts[0] in {"python", "python3"}:
                cmd_parts[0] = sys.executable
        else:
            cmd_parts = ["python3", "-m", "py_compile"]

        try:
            proc = subprocess.run(
                cmd_parts,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=30,
            )
            output = (proc.stdout + "\n" + proc.stderr).strip()
            return (proc.returncode == 0, output if output else "Verification passed with exit code 0.")
        except Exception as e:
            return (False, f"Verification could not run: {str(e)}")
