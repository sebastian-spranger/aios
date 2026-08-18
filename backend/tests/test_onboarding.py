import pytest
import tempfile
from pathlib import Path
from app.database import init_raw_sqlite, get_raw_connection
from app.services.onboarding_service import OnboardingService


@pytest.fixture(autouse=True)
def clean_db():
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM knowledge_nodes;")
    cursor.execute("DELETE FROM knowledge_fts;")
    cursor.execute("DELETE FROM projects;")
    try:
        cursor.execute("DELETE FROM vec_knowledge_nodes;")
    except Exception:
        pass
    conn.commit()
    conn.close()


def test_onboard_project_with_readme(tmp_path):
    """Onboarding creates a project record from a README."""
    readme = tmp_path / "README.md"
    readme.write_text(
        "# MyTestProject\n\nThis is a FastAPI project for processing payments.\n"
        "\nNon-Negotiable: Always validate input before processing.\n"
        "\nRule: Never expose API keys in logs.",
        encoding="utf-8"
    )

    svc = OnboardingService()
    result = svc.onboard_project(str(tmp_path), extract_rules=True)

    assert result["project_id"].startswith("proj_")
    assert result["name"] == tmp_path.name
    assert isinstance(result["tech_stack"], list)
    assert result["roi"] > 0

    # Verify project was stored in DB
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?;", (result["project_id"],))
    project = cursor.fetchone()
    conn.close()
    assert project is not None
    assert project["name"] == tmp_path.name


def test_onboard_extracts_candidate_rules(tmp_path):
    """Onboarding extracts rule candidates from docs."""
    claude = tmp_path / "CLAUDE.md"
    claude.write_text(
        "# AIOS Context\n\nMust always use async functions for I/O.\n"
        "Never call synchronous blocking operations in async context.\n"
        "Rule: enforce strict type checking in all agents.",
        encoding="utf-8"
    )

    svc = OnboardingService()
    result = svc.onboard_project(str(tmp_path), extract_rules=True)

    assert len(result["rules_extracted"]) > 0

    # Verify knowledge nodes created in DB
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT COUNT(*) as cnt FROM knowledge_nodes WHERE source_project_id = ?;",
        (result["project_id"],)
    )
    count = cursor.fetchone()["cnt"]
    conn.close()
    assert count > 0


def test_onboard_idempotent_same_path(tmp_path):
    """Re-onboarding the same path updates rather than duplicates the project."""
    (tmp_path / "README.md").write_text("# ProjectX\nSomething.", encoding="utf-8")

    svc = OnboardingService()
    r1 = svc.onboard_project(str(tmp_path))
    r2 = svc.onboard_project(str(tmp_path))

    assert r1["project_id"] == r2["project_id"]

    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) as cnt FROM projects WHERE path = ?;", (str(tmp_path),))
    cnt = cursor.fetchone()["cnt"]
    conn.close()
    assert cnt == 1


def test_cross_repo_sync_with_no_laws():
    """Cross-repo sync runs cleanly with zero C3 laws."""
    svc = OnboardingService()
    result = svc.cross_repo_sync()

    assert result["c3_laws_found"] == 0
    assert result["broadcast_actions"] == 0
    assert "synced_at" in result


def test_cross_repo_sync_broadcasts_laws(tmp_path):
    """Cross-repo sync finds C3 laws and broadcasts across active projects."""
    from app.tools.knowledge_server import store_knowledge_node, promote_knowledge_rule

    # Seed a C3 law
    node = store_knowledge_node(
        "Global Architecture Law", "ARCH", "Always use async.", "Enforce async patterns.", "C2_VALIDATED"
    )
    promote_knowledge_rule(
        node["node_id"], "C3_LAW",
        rationale="Verified across 10+ projects.", override_by_founder=True
    )

    # Seed an active project
    (tmp_path / "README.md").write_text("# TestProject\nAsync-first framework.", encoding="utf-8")
    svc = OnboardingService()
    svc.onboard_project(str(tmp_path), extract_rules=False)

    result = svc.cross_repo_sync()
    assert result["c3_laws_found"] >= 1
    assert result["active_projects"] >= 1
    assert result["broadcast_actions"] >= 1


def test_health_diff_report(tmp_path):
    """Health diff report lists active projects with status labels."""
    (tmp_path / "README.md").write_text("# HealthTestProject\n...", encoding="utf-8")
    svc = OnboardingService()
    svc.onboard_project(str(tmp_path), extract_rules=False)

    # Set a known health score
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE projects SET health_score = 45 WHERE path = ?;", (str(tmp_path),))
    conn.commit()
    conn.close()

    diff = svc.health_diff_report()
    assert len(diff) >= 1
    target = next((p for p in diff if p["path"] == str(tmp_path)), None)
    assert target is not None
    assert target["status_label"] == "CRITICAL"
