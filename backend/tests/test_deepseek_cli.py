import json

from typer.testing import CliRunner

from app import cli
from app.models.gateway import GatewayUsage
from app.routine_worker import RoutineResult, RoutineTask

runner = CliRunner()


def install_fake_worker(monkeypatch, content="short summary", json_data=None):
    captured = {}

    async def fake_run(request):
        captured["request"] = request
        return RoutineResult(
            task=request.task,
            content=content,
            json_data=json_data,
            model="deepseek-chat",
            provider="deepseek",
            usage=GatewayUsage(prompt_tokens=9, completion_tokens=3, total_tokens=12),
            latency_ms=5.0,
            finish_reason="stop",
        )

    monkeypatch.setattr(cli, "run_routine_task", fake_run)
    return captured


def test_cheap_accepts_text_without_initializing_the_database(monkeypatch):
    captured = install_fake_worker(monkeypatch)

    def fail_if_called():
        raise AssertionError("cheap must not initialize SQLite")

    monkeypatch.setattr(cli, "init_raw_sqlite", fail_if_called)
    result = runner.invoke(
        cli.app,
        ["cheap", "summarize", "--text", "A long source", "--project", "demo"],
    )

    assert result.exit_code == 0
    assert result.output.strip() == "short summary"
    assert captured["request"].task == RoutineTask.SUMMARIZE
    assert captured["request"].text == "A long source"
    assert captured["request"].source == "shell"
    assert captured["request"].project_id == "demo"


def test_cheap_reads_source_text_from_stdin(monkeypatch):
    captured = install_fake_worker(monkeypatch)

    result = runner.invoke(cli.app, ["cheap", "rewrite"], input="stdin source")

    assert result.exit_code == 0
    assert captured["request"].text == "stdin source"


def test_cheap_json_mode_prints_machine_readable_result(monkeypatch):
    install_fake_worker(
        monkeypatch,
        content='{"category":"routine"}',
        json_data={"category": "routine"},
    )

    result = runner.invoke(
        cli.app,
        ["cheap", "classify", "--text", "source", "--json"],
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["json_data"] == {"category": "routine"}
    assert payload["model"] == "deepseek-chat"
    assert payload["usage"]["total_tokens"] == 12
