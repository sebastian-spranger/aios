import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from pydantic import BaseModel
from app.config import settings
from app.models.gateway import (
    AsyncModelGateway,
    GatewayResponse,
    SystemPausedException,
    APIKeyMissingException,
    ModelProviderException,
    scrub_pii_and_secrets,
    calculate_cost,
)


class SampleOutputSchema(BaseModel):
    summary: str
    confidence: float
    tags: list[str]


def test_pii_scrubber():
    """Verify secrets, keys, and credentials are obfuscated."""
    deepseek_key = "sk-" + "99887766554433221100aabbcc"
    gemini_key = "AIzaSy" + "AbCdEfGhIjKlMnOpQrStUvWxYz1234567"
    password = "super" + "secretpass123"
    sample = (
        f"Here is my key {deepseek_key} and gemini {gemini_key} "
        "and telegram 123456789:ABCdefGHIjklMNOpqrSTUvwxyz123456789 "
        f"and password='{password}' in code."
    )
    cleaned = scrub_pii_and_secrets(sample)
    assert deepseek_key not in cleaned
    assert "[REDACTED_API_KEY]" in cleaned
    assert "AIzaSy" not in cleaned
    assert "[REDACTED_GEMINI_KEY]" in cleaned
    assert "[REDACTED_TELEGRAM_TOKEN]" in cleaned
    assert password not in cleaned


def test_cost_calculation():
    """Verify deterministic pricing calculations."""
    # DeepSeek Flash: 1M prompt @ $0.14, 1M completion @ $0.28
    cost_flash = calculate_cost("deepseek-chat", prompt_tokens=10_000, completion_tokens=2_000, cached_tokens=5_000)
    assert 0.001 < cost_flash < 0.002

    # Gemini 2.5 Pro: 1M prompt @ $1.25, 1M completion @ $5.00
    cost_gemini = calculate_cost("gemini-2.5-pro", prompt_tokens=10_000, completion_tokens=1_000, cached_tokens=0)
    assert round(cost_gemini, 4) == 0.0175


@pytest.mark.asyncio
async def test_gateway_pause_gate():
    """Verify gateway raises SystemPausedException when AIOS_MODE is PAUSED."""
    gw = AsyncModelGateway()
    settings.AIOS_MODE = "PAUSED"
    try:
        with pytest.raises(SystemPausedException):
            await gw.complete("Test prompt")
    finally:
        settings.AIOS_MODE = "RUNNING"


@pytest.mark.asyncio
async def test_deepseek_completion_mock():
    """Verify DeepSeek async endpoint handling and response parsing."""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {"role": "assistant", "content": "Refactored code cleanly."},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 150,
            "completion_tokens": 30,
            "total_tokens": 180,
            "prompt_cache_hit_tokens": 50,
        },
    }

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        gw = AsyncModelGateway()
        settings.DEEPSEEK_API_KEY = "mock-deepseek-key"
        resp = await gw.complete(
            prompt="Refactor this function",
            system_prompt="You are an expert dev",
            model="deepseek-flash",
        )

        assert resp.content == "Refactored code cleanly."
        assert resp.provider == "deepseek"
        assert resp.usage.prompt_tokens == 150
        assert resp.usage.cached_prompt_tokens == 50
        assert resp.usage.cost_usd > 0.0
        assert resp.latency_ms >= 0.0


@pytest.mark.asyncio
async def test_gemini_completion_mock():
    """Verify Google Gemini v1beta REST endpoint handling and response parsing."""
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": "System architecture blueprint approved."}],
                    "role": "model",
                },
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {
            "promptTokenCount": 200,
            "candidatesTokenCount": 50,
            "totalTokenCount": 250,
        },
    }

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        gw = AsyncModelGateway()
        settings.GEMINI_API_KEY = "mock-gemini-key"
        resp = await gw.complete(
            prompt="Design system DAG",
            system_prompt="You are principal architect",
            model="gemini/gemini-2.5-pro",
        )

        assert resp.content == "System architecture blueprint approved."
        assert resp.provider == "gemini"
        assert resp.usage.prompt_tokens == 200
        assert resp.usage.completion_tokens == 50
        assert resp.usage.cost_usd > 0.0


@pytest.mark.asyncio
async def test_structured_completion_mock():
    """Verify structured Pydantic validation of model outputs."""
    mock_json = '{"summary": "Sprint on track", "confidence": 0.95, "tags": ["backend", "mcp"]}'
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "choices": [
            {
                "message": {"role": "assistant", "content": f"```json\n{mock_json}\n```"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
    }

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("httpx.AsyncClient", return_value=mock_client):
        gw = AsyncModelGateway()
        settings.DEEPSEEK_API_KEY = "mock-key"
        res = await gw.structured_complete(
            prompt="Evaluate status",
            schema=SampleOutputSchema,
            model="deepseek-flash",
        )

        assert isinstance(res, SampleOutputSchema)
        assert res.summary == "Sprint on track"
        assert res.confidence == 0.95
        assert "backend" in res.tags
