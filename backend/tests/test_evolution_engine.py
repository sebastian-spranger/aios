import pytest
import tempfile
from pathlib import Path
from app.database import init_raw_sqlite
from app.services.evolution_engine import EvolutionEngine, EvolutionAuditReport
from app.models.router import TokenLedgerService


@pytest.fixture(autouse=True)
def setup_db():
    init_raw_sqlite()


def test_deterministic_health_score_calculation():
    engine = EvolutionEngine()

    # Perfect scenario: 0 errors, 100% Tier 0/1, low latency
    perfect_score = engine.calculate_deterministic_health_score(
        total_runs=20,
        error_rate=0.0,
        tier_0_1_ratio=1.0,
        avg_latency_ms=800.0,
    )
    assert perfect_score >= 95

    # Degraded scenario: 50% errors, high latency
    degraded_score = engine.calculate_deterministic_health_score(
        total_runs=20,
        error_rate=0.5,
        tier_0_1_ratio=0.3,
        avg_latency_ms=12000.0,
    )
    assert degraded_score < 50


def test_gather_ledger_telemetry_with_records():
    engine = EvolutionEngine()
    ledger = TokenLedgerService()

    ledger.record_run(
        agent_name="DeveloperAgent",
        model="deepseek-chat",
        tier=1,
        prompt_tokens=100,
        completion_tokens=50,
        cost_usd=0.0005,
        latency_ms=350.0,
        task_intent="unit_test_run",
    )

    telemetry = engine.gather_ledger_telemetry(days_back=1)
    assert telemetry["total_runs"] >= 1
    assert telemetry["total_cost_usd"] >= 0.0
    assert "Tier 1 (Fast Flash)" in telemetry["tier_distribution"]


@pytest.mark.asyncio
async def test_generate_audit_report_and_append():
    engine = EvolutionEngine()
    report = await engine.generate_audit_report(days_back=7)

    assert isinstance(report, EvolutionAuditReport)
    assert 0 <= report.health_score <= 100
    assert len(report.anti_slop_findings) > 0

    # Test appending to temporary log file
    with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        tmp_path.write_text("# Test Log\n")

    res = engine.append_audit_to_log(report, log_path=str(tmp_path))
    assert res is True
    content = tmp_path.read_text()
    assert "Automated Evolution Audit" in content
    assert "Global Health Score" in content
