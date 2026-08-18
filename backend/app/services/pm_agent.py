import uuid
import json
import sqlite3
from typing import Dict, Any, List, Optional
from datetime import datetime
from app.database import get_raw_connection
from app.config import settings
from app.utils.llm_client import llm_client

class PMAgentService:
    """Multi-Agent Project Management & Delivery Service powered by DeepSeek."""

    def get_sprint_board(self, project_id: str) -> Dict[str, Any]:
        """Loads the full sprint delivery board for a project."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        
        # 1. Project details
        cursor.execute("SELECT * FROM projects WHERE id = ?;", (project_id,))
        project_row = cursor.fetchone()
        if not project_row:
            conn.close()
            raise ValueError(f"Project '{project_id}' not found.")
        
        project = dict(project_row)
        
        # 2. Milestones
        cursor.execute("""
            SELECT * FROM project_milestones 
            WHERE project_id = ? 
            ORDER BY order_index ASC, id ASC;
        """, (project_id,))
        milestone_rows = cursor.fetchall()
        milestones = []
        
        total_tasks_count = 0
        completed_tasks_count = 0
        
        for m_row in milestone_rows:
            m_dict = dict(m_row)
            # Fetch tasks for this milestone
            cursor.execute("""
                SELECT * FROM milestone_tasks 
                WHERE milestone_id = ? 
                ORDER BY created_at ASC;
            """, (m_dict["id"],))
            task_rows = cursor.fetchall()
            tasks = [dict(t) for t in task_rows]
            
            # Compute milestone progress percent
            if tasks:
                m_done = sum(1 for t in tasks if t["status"] == "DONE")
                m_dict["progress_percent"] = int((m_done / len(tasks)) * 100)
                total_tasks_count += len(tasks)
                completed_tasks_count += m_done
            else:
                m_dict["progress_percent"] = 100 if m_dict["status"] == "DONE" else 0
                
            m_dict["tasks"] = tasks
            milestones.append(m_dict)
            
        # 3. Agent Runs
        cursor.execute("""
            SELECT * FROM agent_execution_runs 
            WHERE project_id = ? 
            ORDER BY created_at DESC 
            LIMIT 10;
        """, (project_id,))
        agent_runs = [dict(r) for r in cursor.fetchall()]
        
        # 4. Overall Progress
        overall_progress = int((completed_tasks_count / total_tasks_count * 100)) if total_tasks_count > 0 else (
            100 if project["status"] == "COMPLETED" else 25
        )
        
        # 5. Active Blockers
        active_blockers = []
        if project.get("active_blocker"):
            active_blockers.append(project["active_blocker"])
        for m in milestones:
            if m.get("is_blocker") and m.get("blocker_reason"):
                active_blockers.append(f"{m['title']}: {m['blocker_reason']}")
                
        conn.close()
        
        return {
            "project_id": project["id"],
            "project_name": project["name"],
            "project_purpose": project.get("purpose", ""),
            "health_score": project.get("health_score", 100),
            "calculated_roi": project.get("calculated_roi", 0.0),
            "overall_progress": overall_progress,
            "milestones": milestones,
            "recent_agent_runs": agent_runs,
            "active_blockers": active_blockers
        }

    def generate_project_roadmap(self, project_id: str) -> List[Dict[str, Any]]:
        """Uses DeepSeek V4 Pro (Architect & Reasoner) to generate 3-5 structured delivery milestones & initial tasks."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects WHERE id = ?;", (project_id,))
        project = cursor.fetchone()
        if not project:
            conn.close()
            raise ValueError(f"Project '{project_id}' not found.")
            
        p_dict = dict(project)
        
        prompt = f"""
Analyze this software project and design a high-velocity, milestone-driven execution roadmap ($0 \\rightarrow 100\\%$ to full launch/revenue):
Project Name: {p_dict['name']}
Purpose: {p_dict.get('purpose', 'Production application')}
Tech Stack: {p_dict.get('tech_stack', '[]')}
Current ROI Score: {p_dict.get('calculated_roi', 'N/A')}
Active Blocker: {p_dict.get('active_blocker', 'None')}

Return ONLY valid JSON formatted as a list of 3 to 5 milestone objects:
[
  {{
    "title": "Short descriptive milestone title (e.g. M1: Foundation & Auth Pipeline)",
    "description": "Clear outcome definition",
    "is_blocker": false,
    "assigned_to": "AI_AGENT",
    "tasks": [
      {{
        "title": "Atomic task title",
        "description": "Specific implementation step",
        "acceptance_criteria": "Deterministic verification check",
        "assigned_to": "AI_AGENT",
        "estimated_minutes": 30
      }}
    ]
  }}
]
"""
        system_prompt = (
            "You are the Lead Project Management & Technical Architect AI Agent in AIOS. "
            "You decompose complex engineering projects into strictly defined, actionable milestones and tasks. "
            "Follow AIOS_PRINCIPLES: Pragmatism over theoretical complexity, deterministic criteria, crisp execution. "
            "Return JSON only without markdown formatting."
        )
        
        raw_response = llm_client.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            model=settings.DEFAULT_REASONING_MODEL
        )
        
        # Parse JSON
        clean_json = raw_response.strip()
        if clean_json.startswith("```json"):
            clean_json = clean_json[7:]
        if clean_json.startswith("```"):
            clean_json = clean_json[3:]
        if clean_json.endswith("```"):
            clean_json = clean_json[:-3]
        clean_json = clean_json.strip()
        
        try:
            roadmap_data = json.loads(clean_json)
        except Exception:
            # Fallback robust parsing or default milestone set
            roadmap_data = [
                {
                    "title": f"M1: {p_dict['name']} Core Setup & Dependencies",
                    "description": "Verify environment, secrets, and baseline operational readiness.",
                    "is_blocker": False,
                    "assigned_to": "AI_AGENT",
                    "tasks": [
                        {
                            "title": "Verify environment variables & API tokens",
                            "description": "Check .env configuration and operational keys.",
                            "acceptance_criteria": "All required keys respond with 200 OK.",
                            "assigned_to": "AI_AGENT",
                            "estimated_minutes": 15
                        },
                        {
                            "title": "Run baseline sanity test suite",
                            "description": "Execute pytest or npm test to verify stability.",
                            "acceptance_criteria": "Test suite runs with 0 errors.",
                            "assigned_to": "AI_AGENT",
                            "estimated_minutes": 20
                        }
                    ]
                },
                {
                    "title": f"M2: Feature Polish & Automated Pipeline",
                    "description": "Complete main user flow and unblock primary business value bottleneck.",
                    "is_blocker": False,
                    "assigned_to": "AI_AGENT",
                    "tasks": [
                        {
                            "title": "Implement core automated execution handler",
                            "description": "Build end-to-end task execution workflow.",
                            "acceptance_criteria": "Feature is testable via UI or API endpoint.",
                            "assigned_to": "AI_AGENT",
                            "estimated_minutes": 45
                        }
                    ]
                },
                {
                    "title": f"M3: Production Delivery & Verification Gate",
                    "description": "Final validation, monitoring daemon check, and founder sign-off.",
                    "is_blocker": False,
                    "assigned_to": "FOUNDER",
                    "tasks": [
                        {
                            "title": "Founder final approval & live deployment",
                            "description": "Review execution outputs and authorize live release.",
                            "acceptance_criteria": "Approved and signed off in AIOS UI.",
                            "assigned_to": "FOUNDER",
                            "estimated_minutes": 10
                        }
                    ]
                }
            ]

        # Save to DB
        created_milestones = []
        for idx, m in enumerate(roadmap_data):
            m_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO project_milestones (
                    id, project_id, title, description, status, order_index, 
                    progress_percent, is_blocker, assigned_to
                ) VALUES (?, ?, ?, ?, 'TODO', ?, 0, ?, ?);
            """, (
                m_id, project_id, m.get("title", f"Milestone {idx+1}"), 
                m.get("description", ""), idx, 1 if m.get("is_blocker") else 0,
                m.get("assigned_to", "AI_AGENT")
            ))
            
            # Save tasks
            created_tasks = []
            for t in m.get("tasks", []):
                t_id = str(uuid.uuid4())
                cursor.execute("""
                    INSERT INTO milestone_tasks (
                        id, milestone_id, project_id, title, description,
                        acceptance_criteria, status, assigned_to, estimated_minutes
                    ) VALUES (?, ?, ?, ?, ?, ?, 'TODO', ?, ?);
                """, (
                    t_id, m_id, project_id, t.get("title", "Task"),
                    t.get("description", ""), t.get("acceptance_criteria", ""),
                    t.get("assigned_to", "AI_AGENT"), t.get("estimated_minutes", 30)
                ))

                created_tasks.append({
                    "id": t_id, "milestone_id": m_id, "project_id": project_id,
                    "title": t.get("title"), "status": "TODO",
                    "assigned_to": t.get("assigned_to", "AI_AGENT")
                })
            
            created_milestones.append({
                "id": m_id, "title": m.get("title"), "tasks": created_tasks
            })

        # Record Agent Execution Run
        run_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO agent_execution_runs (
                id, project_id, task_id, agent_role, model_used, prompt, response_plan, status
            ) VALUES (?, ?, NULL, 'Lead PM Architect', ?, ?, ?, 'COMPLETED');
        """, (run_id, project_id, settings.DEFAULT_REASONING_MODEL, prompt, raw_response))
        
        conn.commit()
        conn.close()
        
        return created_milestones

    def breakdown_milestone_tasks(self, milestone_id: str) -> List[Dict[str, Any]]:
        """Uses DeepSeek Flash to break down a milestone into atomic actionable tasks."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM project_milestones WHERE id = ?;", (milestone_id,))
        m_row = cursor.fetchone()
        if not m_row:
            conn.close()
            raise ValueError(f"Milestone '{milestone_id}' not found.")
            
        m_dict = dict(m_row)
        project_id = m_dict["project_id"]
        
        prompt = f"""
Break down this milestone into 3 to 5 atomic, highly actionable engineering tickets:
Milestone: {m_dict['title']}
Description: {m_dict.get('description', '')}

Return ONLY valid JSON formatted as a list of task objects:
[
  {{
    "title": "Atomic task title",
    "description": "Clear step description",
    "acceptance_criteria": "Exact condition to verify completion",
    "assigned_to": "AI_AGENT",
    "estimated_minutes": 30
  }}
]
"""
        raw_response = llm_client.complete(
            prompt=prompt,
            system_prompt="You are a Technical Lead & Task Specifier AI Agent in AIOS. Return JSON only.",
            model=settings.DEFAULT_FAST_MODEL
        )
        
        clean_json = raw_response.strip()
        if clean_json.startswith("```json"):
            clean_json = clean_json[7:]
        if clean_json.startswith("```"):
            clean_json = clean_json[3:]
        if clean_json.endswith("```"):
            clean_json = clean_json[:-3]
        clean_json = clean_json.strip()
        
        try:
            tasks_data = json.loads(clean_json)
        except Exception:
            tasks_data = [
                {
                    "title": f"Implement {m_dict['title']} core functionality",
                    "description": "Execute main implementation step for this milestone.",
                    "acceptance_criteria": "Code runs and passes verification tests.",
                    "assigned_to": "AI_AGENT",
                    "estimated_minutes": 30
                },
                {
                    "title": f"Verify & Test {m_dict['title']}",
                    "description": "Validate edge cases and confirm Definition of Done.",
                    "acceptance_criteria": "Verified with test coverage.",
                    "assigned_to": "AI_AGENT",
                    "estimated_minutes": 20
                }
            ]

        created_tasks = []
        for t in tasks_data:
            t_id = str(uuid.uuid4())
            cursor.execute("""
                INSERT INTO milestone_tasks (
                    id, milestone_id, project_id, title, description,
                    acceptance_criteria, status, assigned_to, estimated_minutes
                ) VALUES (?, ?, ?, ?, ?, ?, 'TODO', ?, ?);
            """, (
                t_id, milestone_id, project_id, t.get("title", "Task"),
                t.get("description", ""), t.get("acceptance_criteria", ""),
                t.get("assigned_to", "AI_AGENT"), t.get("estimated_minutes", 30)
            ))

            created_tasks.append({
                "id": t_id, "milestone_id": milestone_id, "project_id": project_id,
                "title": t.get("title"), "status": "TODO"
            })
            
        conn.commit()
        conn.close()
        return created_tasks

    def solve_task(self, task_id: str, additional_context: Optional[str] = None) -> Dict[str, Any]:
        """Uses DeepSeek to generate a step-by-step implementation plan and code diff for a task."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM milestone_tasks WHERE id = ?;", (task_id,))
        task_row = cursor.fetchone()
        if not task_row:
            conn.close()
            raise ValueError(f"Task '{task_id}' not found.")
            
        task = dict(task_row)
        project_id = task["project_id"]
        
        cursor.execute("SELECT * FROM projects WHERE id = ?;", (project_id,))
        p_row = cursor.fetchone()
        project = dict(p_row) if p_row else {}
        
        prompt = f"""
Provide an actionable, production-ready solution plan and code implementation for this task:
Task: {task['title']}
Description: {task.get('description', '')}
Acceptance Criteria: {task.get('acceptance_criteria', '')}
Project: {project.get('name', '')} ({project.get('purpose', '')})
Additional Context: {additional_context or 'None provided'}

Structure your response with:
1. 🎯 Strategic Approach & Target Files
2. 💻 Concrete Code Diffs / Implementation Scripts
3. 🧪 Step-by-Step Verification Command (e.g. pytest / curl / npm test)
4. 🚀 Recommended Next Action
"""
        system_prompt = (
            "You are an autonomous Senior Software Engineer & PM Execution Agent in AIOS. "
            "Provide crisp, copy-pasteable code, exact file paths, and verifiable commands. "
            "Adhere to AIOS_PRINCIPLES.md (pragmatism, deterministic math, zero fluff)."
        )
        
        plan_response = llm_client.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            model=settings.DEFAULT_FAST_MODEL
        )
        
        run_id = str(uuid.uuid4())
        cursor.execute("""
            INSERT INTO agent_execution_runs (
                id, project_id, task_id, agent_role, model_used, prompt, response_plan, status
            ) VALUES (?, ?, ?, 'Autonomous Task Solver', ?, ?, ?, 'COMPLETED');
        """, (run_id, project_id, task_id, settings.DEFAULT_FAST_MODEL, prompt, plan_response))
        
        conn.commit()
        conn.close()
        
        return {
            "task_id": task_id,
            "run_id": run_id,
            "solution_plan": plan_response,
            "suggested_status": "IN_PROGRESS",
            "model_used": settings.DEFAULT_FAST_MODEL
        }

    def update_task_status(self, task_id: str, new_status: str) -> Dict[str, Any]:
        """Updates task status and automatically updates parent milestone and project metrics."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM milestone_tasks WHERE id = ?;", (task_id,))
        task_row = cursor.fetchone()
        if not task_row:
            conn.close()
            raise ValueError(f"Task '{task_id}' not found.")
            
        task = dict(task_row)
        milestone_id = task["milestone_id"]
        project_id = task["project_id"]
        
        completed_at = datetime.now().isoformat() if new_status == "DONE" else None
        
        cursor.execute("""
            UPDATE milestone_tasks 
            SET status = ?, completed_at = ? 
            WHERE id = ?;
        """, (new_status, completed_at, task_id))
        
        # Check all sibling tasks to update milestone progress
        cursor.execute("SELECT status FROM milestone_tasks WHERE milestone_id = ?;", (milestone_id,))
        sibling_statuses = [r["status"] for r in cursor.fetchall()]
        
        if sibling_statuses:
            done_count = sum(1 for s in sibling_statuses if s == "DONE")
            progress = int((done_count / len(sibling_statuses)) * 100)
            m_status = "DONE" if done_count == len(sibling_statuses) else ("IN_PROGRESS" if done_count > 0 else "TODO")
            
            cursor.execute("""
                UPDATE project_milestones 
                SET progress_percent = ?, status = ?, completed_at = ? 
                WHERE id = ?;
            """, (progress, m_status, datetime.now().isoformat() if m_status == "DONE" else None, milestone_id))
            
        conn.commit()
        conn.close()
        
        return self.get_sprint_board(project_id)

pm_service = PMAgentService()
