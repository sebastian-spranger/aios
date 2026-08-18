import pytest

from app.models.gateway import GatewayUsage
from app.routine_worker import RoutineResult, RoutineTask
from app import deepseek_server


@pytest.mark.asyncio
async def test_mcp_exposes_only_the_read_only_routine_tool():
    tools = await deepseek_server.mcp.list_tools()

    assert [tool.name for tool in tools] == ["delegate_routine_task"]
    annotations = tools[0].annotations
    assert annotations.readOnlyHint is True
    assert annotations.destructiveHint is False


@pytest.mark.asyncio
async def test_mcp_tool_returns_the_shared_result_schema(monkeypatch):
    captured = {}

    async def fake_run(request):
        captured["request"] = request
        return RoutineResult(
            task=RoutineTask.SUMMARIZE,
            content="short summary",
            model="deepseek-chat",
            provider="deepseek",
            usage=GatewayUsage(prompt_tokens=10, completion_tokens=3, total_tokens=13),
            latency_ms=8.0,
            finish_reason="stop",
        )

    monkeypatch.setattr(deepseek_server, "run_routine_task", fake_run)

    result = await deepseek_server.mcp.call_tool(
        "delegate_routine_task",
        {
            "task": "summarize",
            "text": "A long source",
            "source": "codex",
            "project_id": "demo",
        },
    )

    assert result.is_error is False
    assert result.structured_content["content"] == "short summary"
    assert result.structured_content["model"] == "deepseek-chat"
    assert result.structured_content["usage"]["total_tokens"] == 13
    assert captured["request"].source == "codex"
    assert captured["request"].project_id == "demo"
