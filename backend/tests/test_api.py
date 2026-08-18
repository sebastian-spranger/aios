import sys
import tempfile
import unittest
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_dir))

from app.config import settings
from app.services.scoring_engine import ScoringEngine
from app.services.hybrid_search import HybridSearchService
from app.services.scanner import ProjectScanner

class TestAIOSCore(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.TemporaryDirectory(prefix="aios-test-")
        settings.LOCAL_DATA_DIR = self.data_dir.name
        settings.DB_FILE_NAME = "test.db"
        settings.AUTH_SECRET_KEY = "test-auth-secret"
        settings.ALLOWED_FOUNDER_EMAILS = ["founder@example.com"]

    def tearDown(self):
        self.data_dir.cleanup()

    def test_scoring_engine(self):
        roi = ScoringEngine.calculate_roi(
            business_value=8.0,
            strategic_fit=8.0,
            momentum=9.0,
            probability=7.0,
            effort=3.0,
            risk=2.0
        )
        self.assertGreater(roi, 2.0)
        
        verdict = ScoringEngine.determine_verdict({
            "status": "ACTIVE",
            "calculated_roi": roi,
            "effort_estimate_score": 3.0,
            "has_systemd_daemon": False
        })
        self.assertEqual(verdict, "DELEGATE_TO_AI")

    def test_hybrid_search(self):
        from app.tools.knowledge_server import store_knowledge_node
        store_knowledge_node(
            title="Deterministic Token Economy Rule",
            category="TOKEN_ECONOMY",
            summary="Deterministic execution at zero cost.",
            full_content="Tier 0 handles deterministic tasks.",
            confidence_level="C3_LAW",
        )
        search_svc = HybridSearchService()
        results = search_svc.search_knowledge("deterministic")
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0]["confidence_level"], "C3_LAW")

    def test_scanner_discovery(self):
        scanner = ProjectScanner(settings.WORKSPACE_ROOT)
        projects = scanner.discover_projects()
        self.assertIsInstance(projects, list)
    def test_auth_sync_whitelisting(self):
        from app.auth import verify_token, create_founder_session_token
        token = create_founder_session_token(email="founder@example.com")
        user = verify_token(token)
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], "founder@example.com")
        
        # Test unauthorized email rejection
        bad_token = create_founder_session_token(email="unauthorized@example.com", role="guest")
        bad_user = verify_token(bad_token)
        self.assertIsNone(bad_user)

if __name__ == "__main__":
    unittest.main()
