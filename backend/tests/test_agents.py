import sys
import unittest
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_dir))

from app.agents.portfolio_manager import PortfolioManagerAgent
from app.agents.knowledge_manager import KnowledgeManagerAgent
from app.utils.llm_client import scrub_pii_and_secrets

class TestAgentsAndSecurity(unittest.TestCase):
    def test_pii_scrubber(self):
        deepseek_key = "sk-" + "1234567890abcdef1234567890"
        gemini_key = "AIzaSy" + "123456789012345678901234567890123"
        dirty = f"My key is {deepseek_key} and gemini {gemini_key}"
        cleaned = scrub_pii_and_secrets(dirty)
        self.assertNotIn(deepseek_key, cleaned)
        self.assertIn("[REDACTED_API_KEY]", cleaned)
        self.assertIn("[REDACTED_GEMINI_KEY]", cleaned)

    def test_portfolio_agent_briefing(self):
        agent = PortfolioManagerAgent()
        briefing = agent.generate_executive_briefing({"active_count": 10}, [{"name": "Demo project"}])
        self.assertTrue(len(briefing) > 50)
        self.assertTrue("portfolio" in briefing.lower() or "project" in briefing.lower())


    def test_knowledge_manager_promotion(self):
        agent = KnowledgeManagerAgent()
        res = agent.evaluate_rule_promotion(
            {"title": "Residential Proxy Pattern", "confidence_level": "C1_CANDIDATE"},
            related_projects=["Project Alpha", "Project Beta", "Project Gamma"]
        )
        self.assertTrue(res["should_promote"])
        self.assertEqual(res["target_confidence"], "C3_LAW")

if __name__ == "__main__":
    unittest.main()
