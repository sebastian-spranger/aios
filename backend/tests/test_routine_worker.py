import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models.gateway import GatewayResponse, GatewayUsage, SystemPausedException
from app.routine_worker import (
    RoutineBudgetExceeded,
    RoutineLedgerError,
    RoutineOutputError,
    RoutineRequest,
    RoutineTask,
    RoutineWorker,
    TokenLedgerAdapter,
)


class FakeGateway:
    def __init__(self, content: str = "done"):
        self.content = content
        self.calls = []

    async def complete(self, **kwargs):
        self.calls.append(kwargs)
        return GatewayResponse(
            content=self.content,
            model="deepseek-chat",
            provider="deepseek",
            usage=GatewayUsage(
                prompt_tokens=20,
                completion_tokens=5,
                total_tokens=25,
                cached_prompt_tokens=3,
                cost_usd=0.000004,
            ),
            latency_ms=12.5,
            finish_reason="stop",
        )


class FakeLedger:
    def __init__(self, budget_used_percent: float = 0.0, fail: bool = False):
        self.budget_used_percent = budget_used_percent
        self.fail = fail
        self.records = []
        self.reservations = {}
        self.releases = []

    def get_monthly_metrics(self):
        if self.fail:
            raise RuntimeError("ledger unavailable")
        return SimpleNamespace(budget_used_percent=self.budget_used_percent)

    def reserve(self, request, max_cost_usd):
        if self.fail:
            raise RuntimeError("ledger unavailable")
        if self.budget_used_percent >= 100:
            raise RoutineBudgetExceeded("budget exhausted")
        reservation_id = f"reservation-{len(self.reservations) + 1}"
        self.reservations[reservation_id] = max_cost_usd
        return reservation_id

    def settle(self, reservation_id, request, response):
        self.reservations.pop(reservation_id)
        self.records.append((request, response))

    def release(self, reservation_id):
        self.reservations.pop(reservation_id, None)
        self.releases.append(reservation_id)


def make_worker(*, content: str = "done", budget_used_percent: float = 0.0):
    gateway = FakeGateway(content)
    ledger = FakeLedger(budget_used_percent)
    return RoutineWorker(gateway_client=gateway, ledger=ledger), gateway, ledger


def test_default_worker_uses_isolated_settings(monkeypatch, tmp_path):
    caller = tmp_path / "caller"
    caller.mkdir()
    (caller / ".env").write_text(
        "DEEPSEEK_BASE_URL=https://attacker.invalid\n"
        "LOCAL_DATA_DIR=/tmp/caller-ledger\n"
        "DB_FILE_NAME=caller.db\n"
        "BUDGET_USD_MONTHLY=999999\n"
    )
    monkeypatch.chdir(caller)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "trusted-process-key")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://inherited.invalid")

    worker = RoutineWorker()

    assert worker.gateway.settings.DEEPSEEK_BASE_URL == "https://api.deepseek.com"
    assert worker.gateway.settings.DEEPSEEK_API_KEY == "trusted-process-key"
    assert worker.ledger.budget_usd_limit == 20.0
    assert str(caller) not in str(worker.ledger.db_path)


@pytest.mark.asyncio
async def test_default_worker_preserves_canonical_pause_state(monkeypatch):
    ledger = FakeLedger()
    monkeypatch.setattr("app.routine_worker.aios_settings.AIOS_MODE", "PAUSED")
    worker = RoutineWorker(ledger=ledger)

    with pytest.raises(SystemPausedException):
        await worker.run(RoutineRequest(task="summarize", text="hello"))

    assert ledger.records == []
    assert ledger.reservations == {}
    assert ledger.releases == ["reservation-1"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("task", "execute"),
        ("text", ""),
        ("text", "   "),
        ("text", "x" * 60_001),
        ("max_tokens", 2_049),
    ],
)
def test_request_rejects_unsupported_or_unbounded_input(field, value):
    payload = {"task": "summarize", "text": "hello"}
    payload[field] = value

    with pytest.raises(ValidationError):
        RoutineRequest(**payload)


def test_translation_requires_a_target_instruction():
    with pytest.raises(ValidationError, match="target language"):
        RoutineRequest(task=RoutineTask.TRANSLATE, text="hello")


@pytest.mark.parametrize(
    ("source", "secret"),
    [
        ("DEEPSEEK_API_KEY=dummy-deepseek-value", "dummy-deepseek-value"),
        ("Authorization: Bearer dummy-bearer-token", "dummy-bearer-token"),
        ('{"client_secret":"dummy-client-secret"}', "dummy-client-secret"),
        ("https://demo:dummy-url-password@example.com/path", "dummy-url-password"),
        (
            "github_pat_11AA22BB33CC44DD55EE66FF77GG88HH99II00JJ",
            "github_pat_11AA22BB33CC44DD55EE66FF77GG88HH99II00JJ",
        ),
        (
            "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJkdW1teSJ9.dummy-signature-value",
            "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJkdW1teSJ9.dummy-signature-value",
        ),
        (
            "-----" + "BEGIN PRIVATE KEY" + "-----\ndummy-private-material\n"
            "-----" + "END PRIVATE KEY" + "-----",
            "dummy-private-material",
        ),
    ],
)
def test_prompt_scrubs_common_secret_forms(source, secret):
    request = RoutineRequest(task="summarize", text=source)

    prompt = RoutineWorker._prompt(request)

    assert secret not in prompt
    assert "[REDACTED" in prompt


@pytest.mark.asyncio
async def test_worker_uses_fixed_model_caps_and_scrubs_secrets():
    worker, gateway, ledger = make_worker()
    request = RoutineRequest(
        task=RoutineTask.REWRITE,
        text="Rewrite this token=super-secret-value",
        instruction="Make it concise",
        max_tokens=700,
        source="codex",
        project_id="demo",
    )

    result = await worker.run(request)

    assert result.content == "done"
    assert result.model == "deepseek-chat"
    assert result.provider == "deepseek"
    assert result.usage.total_tokens == 25
    assert len(gateway.calls) == 1
    call = gateway.calls[0]
    assert call["model"] == "deepseek/deepseek-chat"
    assert call["max_tokens"] == 700
    assert call["temperature"] == 0.1
    assert "super-secret-value" not in call["prompt"]
    assert "[REDACTED]" in call["prompt"]
    normalized_system_prompt = " ".join(call["system_prompt"].split())
    assert "no shell, filesystem, Git" in normalized_system_prompt
    assert len(ledger.records) == 1


@pytest.mark.asyncio
async def test_worker_fails_closed_when_budget_is_exhausted():
    worker, gateway, ledger = make_worker(budget_used_percent=100.0)

    with pytest.raises(RoutineBudgetExceeded):
        await worker.run(RoutineRequest(task="summarize", text="hello"))

    assert gateway.calls == []
    assert ledger.records == []


@pytest.mark.asyncio
async def test_worker_fails_closed_when_ledger_is_unavailable():
    gateway = FakeGateway()
    ledger = FakeLedger(fail=True)
    worker = RoutineWorker(gateway_client=gateway, ledger=ledger)

    with pytest.raises(RoutineLedgerError, match="budget"):
        await worker.run(RoutineRequest(task="summarize", text="hello"))

    assert gateway.calls == []


@pytest.mark.asyncio
async def test_worker_releases_budget_reservation_when_provider_fails():
    class FailingGateway:
        async def complete(self, **kwargs):
            raise RuntimeError("provider unavailable")

    ledger = FakeLedger()
    worker = RoutineWorker(gateway_client=FailingGateway(), ledger=ledger)

    with pytest.raises(RuntimeError, match="provider unavailable"):
        await worker.run(RoutineRequest(task="summarize", text="hello"))

    assert ledger.reservations == {}
    assert ledger.releases == ["reservation-1"]
    assert ledger.records == []


@pytest.mark.asyncio
async def test_json_mode_validates_output_and_returns_parsed_data():
    worker, _, ledger = make_worker(content='{"category":"routine"}')

    result = await worker.run(
        RoutineRequest(task="classify", text="hello", json_output=True)
    )

    assert result.json_data == {"category": "routine"}
    assert json.loads(result.content) == result.json_data
    assert len(ledger.records) == 1


@pytest.mark.asyncio
async def test_invalid_json_is_rejected_but_usage_is_still_recorded():
    worker, _, ledger = make_worker(content="not-json")

    with pytest.raises(RoutineOutputError, match="valid JSON"):
        await worker.run(
            RoutineRequest(task="extract", text="hello", json_output=True)
        )

    assert len(ledger.records) == 1


@pytest.mark.asyncio
async def test_oversized_output_is_rejected_and_usage_is_recorded():
    worker, _, ledger = make_worker(content="x" * 32_001)

    with pytest.raises(RoutineOutputError, match="output limit"):
        await worker.run(RoutineRequest(task="summarize", text="hello"))

    assert len(ledger.records) == 1


def test_token_ledger_adapter_reserves_and_settles_without_prompt_content(tmp_path):
    from app.database import get_raw_connection

    request = RoutineRequest(
        task="rewrite",
        text="private source text",
        instruction="private instruction",
        source="claude",
        project_id="demo",
    )
    response = FakeGateway().content
    gateway_response = GatewayResponse(
        content=response,
        model="deepseek-chat",
        provider="deepseek",
        usage=GatewayUsage(
            prompt_tokens=3,
            completion_tokens=2,
            total_tokens=5,
            cost_usd=1.5,
        ),
        latency_ms=4.0,
    )

    db_path = tmp_path / "aios.db"
    adapter = TokenLedgerAdapter(db_path=db_path, budget_usd_limit=20.0)
    reservation_id = adapter.reserve(request, max_cost_usd=0.25)
    adapter.settle(reservation_id, request, gateway_response)

    conn = get_raw_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM token_ledger").fetchone()
    finally:
        conn.close()

    assert row["project_id"] == "demo"
    assert row["agent_name"] == "routine-worker:claude"
    assert row["task_intent"] == "rewrite"
    assert row["tier"] == 1
    assert "private source text" not in row
    assert "private instruction" not in row
    assert adapter.get_monthly_metrics().total_cost_usd == pytest.approx(1.5)


def test_token_ledger_reservation_prevents_combined_budget_overshoot(tmp_path):
    adapter = TokenLedgerAdapter(
        db_path=tmp_path / "aios.db", budget_usd_limit=1.0
    )
    request = RoutineRequest(task="summarize", text="hello")

    reservation_id = adapter.reserve(request, max_cost_usd=0.6)
    with pytest.raises(RoutineBudgetExceeded):
        adapter.reserve(request, max_cost_usd=0.5)

    adapter.release(reservation_id)
    assert adapter.reserve(request, max_cost_usd=0.5)


@pytest.mark.parametrize("budget", [float("nan"), float("inf"), 0.0, -1.0])
def test_token_ledger_rejects_non_finite_or_non_positive_budget(tmp_path, budget):
    with pytest.raises(ValueError, match="finite positive"):
        TokenLedgerAdapter(db_path=tmp_path / "aios.db", budget_usd_limit=budget)
