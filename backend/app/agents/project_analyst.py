from typing import Dict, Any
from app.agents.base import BaseAgent

class ProjectAnalystAgent(BaseAgent):
    def __init__(self):
        super().__init__(role_name="Project Analyst & Code Auditor", preferred_model="deepseek-flash")

    def analyze_project_health(self, project_data: Dict[str, Any]) -> str:
        prompt = (
            f"Analyze the technical state and blockers for project '{project_data.get('name')}'. "
            "Identify the single highest leverage next step and any technical debt risks."
        )
        return self.execute_reasoning(prompt, project_data)
