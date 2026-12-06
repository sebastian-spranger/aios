import pytest
import tempfile
from pathlib import Path
from typer.testing import CliRunner
from app.cli import app
from app.database import init_raw_sqlite, get_raw_connection

runner = CliRunner()


@pytest.fixture(autouse=True)
def setup_db():
    init_raw_sqlite()


def test_cli_status():
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0
    assert "AIOS" in result.output
    assert "grok-4.7" in result.output
    assert "Current Month Telemetry" in result.output


def test_cli_init_project():
    with tempfile.TemporaryDirectory() as tmp:
        proj_dir = Path(tmp) / "sample_client_app"
        result = runner.invoke(app, ["init", "SampleClientApp", "--path", str(proj_dir), "--purpose", "Demo purpose"])

        assert result.exit_code == 0
        assert "Successfully scaffolded project" in result.output
        assert (proj_dir / ".aios").exists()
        assert (proj_dir / "src" / "__init__.py").exists()
        assert (proj_dir / "tests" / "test_starter.py").exists()
        assert (proj_dir / "AIOS_RULES.md").exists()
        assert (proj_dir / "README.md").exists()

        # Check DB registration
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name, path FROM projects WHERE id = 'sampleclientapp';")
        row = cursor.fetchone()
        conn.close()
        assert row is not None
        assert row["name"] == "SampleClientApp"


def test_cli_audit():
    result = runner.invoke(app, ["audit", "--days", "7", "--no-log"])
    assert result.exit_code == 0
    assert "Global Health Score" in result.output
    assert "Anti-Slop & Knowledge Promotion" in result.output


def test_cli_query():
    from app.tools.knowledge_server import store_knowledge_node
    store_knowledge_node(
        title="UniqueCliHybridRule",
        category="TOKEN_ECONOMY",
        summary="Test rule for CLI query test.",
        full_content="Content for CLI query testing.",
        confidence_level="C2_VALIDATED",
    )
    result = runner.invoke(app, ["query", "UniqueCliHybridRule"])
    assert result.exit_code == 0
    assert "Hybrid Knowledge Search Results" in result.output
    assert "UniqueCliHybridRule" in result.output or "C2_VALIDATED" in result.output


def test_cli_graph(tmp_path):
    out_html = str(tmp_path / "cli_graph.html")
    result = runner.invoke(app, ["graph", "--html", "--out", out_html])
    assert result.exit_code == 0
    assert "AIOS Knowledge Dependency Graph" in result.output
    assert Path(out_html).exists()


def test_cli_promote():
    result = runner.invoke(app, ["promote"])
    assert result.exit_code == 0


def test_cli_notify():
    result = runner.invoke(app, ["notify", "Health check OK"])
    assert result.exit_code == 0
    assert "Notification sent" in result.output


def test_cli_gate():
    # 1. List
    result_list = runner.invoke(app, ["gate", "list"])
    assert result_list.exit_code == 0

    # 2. Create an action directly
    from app.services.action_gate import ActionGateService
    import asyncio
    gate = ActionGateService()
    act_id = asyncio.run(gate.create_request("TEST_ACTION", "Test CLI Title", "Test Desc"))

    # 3. Approve via CLI
    result_app = runner.invoke(app, ["gate", "approve", act_id])
    assert result_app.exit_code == 0
    assert "APPROVED" in result_app.output



