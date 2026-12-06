"""Grok (xAI) is an opt-in provider on the existing model gateway."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import Settings, settings
from app.models.gateway import (
    APIKeyMissingException,
    AsyncModelGateway,
    ModelProviderException,
    calculate_cost,
)
from app.utils.llm_client import LLMClient


def test_grok_settings_default_to_current_model_and_blank_key(monkeypatch):
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.delenv("XAI_BASE_URL", raising=False)
    monkeypatch.delenv("MODEL_GROK", raising=False)
    configured = Settings(_env_file=None)
    assert configured.XAI_API_KEY == ""
    assert configured.XAI_BASE_URL == "https://api.x.ai/v1"
    assert configured.MODEL_GROK == "grok-4.7"
    assert "grok" not in configured.MODEL_DEEPSEEK_FLASH


def test_grok_standard_context_cost():
    """Published grok-4.7 rates below the 200k long-context threshold."""
    cost = calculate_cost(
        "grok-4.7",
        prompt_tokens=1_000,
        completion_tokens=100,
        cached_tokens=200,
    )
    # 800 * $2 + 200 * $0.50 + 100 * $6 per 1M tokens
    assert cost == 0.0023


def test_grok_long_context_cost_uses_higher_rate():
    cost = calculate_cost(
        "grok-4.7",
        prompt_tokens=200_000,
        completion_tokens=0,
        cached_tokens=0,
    )
    assert cost == 0.8


def _mock_chat_response(content: str, *, cached_tokens: int = 0) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 1_000,
            "completion_tokens": 100,
            "total_tokens": 1_100,
            "prompt_tokens_details": {"cached_tokens": cached_tokens},
        },
    }
    return mock_resp


def _async_client(response: MagicMock) -> AsyncMock:
    mock_client = AsyncMock()
    mock_client.post.return_value = response
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None
    return mock_client


@pytest.mark.asyncio
async def test_gateway_grok_completion_posts_to_xai():
    mock_client = _async_client(_mock_chat_response("Grok says hello.", cached_tokens=200))
    previous = {
        "XAI_API_KEY": getattr(settings, "XAI_API_KEY", ""),
        "XAI_BASE_URL": getattr(settings, "XAI_BASE_URL", ""),
        "MODEL_GROK": getattr(settings, "MODEL_GROK", ""),
        "DEEPSEEK_API_KEY": settings.DEEPSEEK_API_KEY,
    }
    settings.XAI_API_KEY = "mock-xai-key"
    settings.XAI_BASE_URL = "https://api.x.ai/v1"
    settings.MODEL_GROK = "grok-4.7"
    settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
    try:
        with patch("httpx.AsyncClient", return_value=mock_client):
            resp = await AsyncModelGateway().complete(
                prompt="Say hello",
                system_prompt="You are concise.",
                model="grok-4.7",
            )
    finally:
        for name, value in previous.items():
            setattr(settings, name, value)

    assert resp.content == "Grok says hello."
    assert resp.provider == "grok"
    assert resp.model == "grok-4.7"
    assert resp.usage.cached_prompt_tokens == 200
    assert resp.usage.cost_usd == 0.0023

    called_url = mock_client.post.call_args.args[0]
    payload = mock_client.post.call_args.kwargs["json"]
    headers = mock_client.post.call_args.kwargs["headers"]
    assert called_url == "https://api.x.ai/v1/chat/completions"
    assert headers["Authorization"] == "Bearer mock-xai-key"
    assert payload["model"] == "grok-4.7"
    assert payload["messages"][0] == {"role": "system", "content": "You are concise."}
    assert payload["messages"][1] == {"role": "user", "content": "Say hello"}
    assert "mock-xai-key" not in str(payload)


@pytest.mark.asyncio
async def test_gateway_grok_alias_uses_configured_model():
    mock_client = _async_client(_mock_chat_response("ok"))
    previous_model = getattr(settings, "MODEL_GROK", "")
    previous_key = getattr(settings, "XAI_API_KEY", "")
    settings.MODEL_GROK = "grok-4.6"
    settings.XAI_API_KEY = "mock-xai-key"
    try:
        with patch("httpx.AsyncClient", return_value=mock_client):
            resp = await AsyncModelGateway().complete(prompt="Ping", model="xai/grok")
    finally:
        settings.MODEL_GROK = previous_model
        settings.XAI_API_KEY = previous_key

    assert resp.provider == "grok"
    assert resp.model == "grok-4.6"
    assert mock_client.post.call_args.kwargs["json"]["model"] == "grok-4.6"


@pytest.mark.asyncio
async def test_gateway_grok_without_key_does_not_call_another_provider():
    previous = {
        "XAI_API_KEY": getattr(settings, "XAI_API_KEY", ""),
        "DEEPSEEK_API_KEY": settings.DEEPSEEK_API_KEY,
    }
    settings.XAI_API_KEY = ""
    settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
    try:
        with patch("httpx.AsyncClient") as client_cls:
            with pytest.raises(APIKeyMissingException):
                await AsyncModelGateway().complete(prompt="Ping", model="grok-4.7")
    finally:
        settings.XAI_API_KEY = previous["XAI_API_KEY"]
        settings.DEEPSEEK_API_KEY = previous["DEEPSEEK_API_KEY"]

    client_cls.assert_not_called()


@pytest.mark.asyncio
async def test_gateway_default_model_stays_off_grok():
    mock_client = _async_client(_mock_chat_response("local path"))
    previous = {
        "XAI_API_KEY": getattr(settings, "XAI_API_KEY", ""),
        "DEEPSEEK_API_KEY": settings.DEEPSEEK_API_KEY,
    }
    settings.XAI_API_KEY = "mock-xai-key"
    settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
    try:
        with patch("httpx.AsyncClient", return_value=mock_client):
            resp = await AsyncModelGateway().complete(prompt="Stay on the default provider")
    finally:
        settings.XAI_API_KEY = previous["XAI_API_KEY"]
        settings.DEEPSEEK_API_KEY = previous["DEEPSEEK_API_KEY"]

    assert resp.provider == "deepseek"
    assert "api.x.ai" not in mock_client.post.call_args.args[0]


@pytest.mark.asyncio
async def test_gateway_grok_http_error_names_grok():
    mock_resp = MagicMock()
    mock_resp.status_code = 401
    mock_resp.text = "unauthorized"
    mock_client = _async_client(mock_resp)
    previous_key = getattr(settings, "XAI_API_KEY", "")
    settings.XAI_API_KEY = "mock-xai-key"
    try:
        with patch("httpx.AsyncClient", return_value=mock_client):
            with pytest.raises(ModelProviderException) as exc_info:
                await AsyncModelGateway(max_retries=0).complete(prompt="Ping", model="grok-4.7")
    finally:
        settings.XAI_API_KEY = previous_key

    assert exc_info.value.provider == "grok"
    assert exc_info.value.status_code == 401


def test_llm_client_grok_is_opt_in():
    def post(url, json=None, headers=None):
        content = "From Grok" if "api.x.ai" in url else "From DeepSeek"
        response = MagicMock()
        response.status_code = 200
        response.text = ""
        response.json.return_value = {
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}]
        }
        return response

    mock_client = MagicMock()
    mock_client.post.side_effect = post
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = None

    previous = {
        "XAI_API_KEY": getattr(settings, "XAI_API_KEY", ""),
        "XAI_BASE_URL": getattr(settings, "XAI_BASE_URL", ""),
        "MODEL_GROK": getattr(settings, "MODEL_GROK", ""),
        "DEEPSEEK_API_KEY": settings.DEEPSEEK_API_KEY,
    }
    settings.XAI_API_KEY = "mock-xai-key"
    settings.XAI_BASE_URL = "https://api.x.ai/v1"
    settings.MODEL_GROK = "grok-4.7"
    settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
    try:
        with patch("httpx.Client", return_value=mock_client):
            opted_in = LLMClient().complete("Hello", system_prompt="Be brief.", model="grok")
            stayed = LLMClient().complete("Hello")
    finally:
        for name, value in previous.items():
            setattr(settings, name, value)

    assert opted_in == "From Grok"
    assert stayed == "From DeepSeek"
    grok_call = mock_client.post.call_args_list[0]
    assert grok_call.args[0] == "https://api.x.ai/v1/chat/completions"
    assert grok_call.kwargs["json"]["model"] == "grok-4.7"
    assert grok_call.kwargs["headers"]["Authorization"] == "Bearer mock-xai-key"
    if len(mock_client.post.call_args_list) > 1:
        assert "api.x.ai" not in mock_client.post.call_args_list[1].args[0]


def test_llm_client_grok_without_key_stays_local():
    previous = {
        "XAI_API_KEY": getattr(settings, "XAI_API_KEY", ""),
        "DEEPSEEK_API_KEY": settings.DEEPSEEK_API_KEY,
        "GEMINI_API_KEY": settings.GEMINI_API_KEY,
    }
    settings.XAI_API_KEY = ""
    settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
    settings.GEMINI_API_KEY = "mock-gemini-key"
    try:
        with patch("httpx.Client") as client_cls:
            result = LLMClient().complete("What should I work on?", model="grok-4.7")
    finally:
        for name, value in previous.items():
            setattr(settings, name, value)

    client_cls.assert_not_called()
    assert "Strategic Executive Briefing" in result


def test_isolated_worker_does_not_inherit_xai_key(monkeypatch):
    from app.routine_worker import isolated_worker_settings

    monkeypatch.setenv("XAI_API_KEY", "should-not-leak")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "trusted-process-key")
    worker_settings = isolated_worker_settings()
    assert worker_settings.XAI_API_KEY == ""
    assert worker_settings.DEEPSEEK_API_KEY == "trusted-process-key"
