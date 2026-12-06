import os
import re
import json
import time
import asyncio
import logging
import httpx
from typing import Dict, Any, List, Optional, Type, TypeVar
from pydantic import BaseModel, Field
from app.config import settings

logger = logging.getLogger("aios.gateway")

T = TypeVar("T", bound=BaseModel)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------
class AIOSGatewayException(Exception):
    """Base exception for Model Gateway errors."""
    pass


class SystemPausedException(AIOSGatewayException):
    """Raised when an LLM call is attempted while AIOS is paused."""
    pass


class APIKeyMissingException(AIOSGatewayException):
    """Raised when attempting to call a provider without a configured API key."""
    pass


class ModelProviderException(AIOSGatewayException):
    """Raised when an upstream model API returns an error response."""
    def __init__(self, provider: str, status_code: int, message: str):
        super().__init__(f"[{provider}] API error (HTTP {status_code}): {message}")
        self.provider = provider
        self.status_code = status_code
        self.message = message


# ---------------------------------------------------------------------------
# Data Transfer Models
# ---------------------------------------------------------------------------
class GatewayUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    cached_prompt_tokens: int = 0
    cost_usd: float = 0.0


class GatewayResponse(BaseModel):
    content: str
    model: str
    provider: str
    usage: GatewayUsage = Field(default_factory=GatewayUsage)
    latency_ms: float = 0.0
    finish_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Deterministic Pricing Table (USD per 1,000,000 tokens)
# ---------------------------------------------------------------------------
PRICING_TABLE = {
    # DeepSeek
    "deepseek-chat": {"input": 0.14, "cached_input": 0.014, "output": 0.28},
    "deepseek-reasoner": {"input": 0.55, "cached_input": 0.14, "output": 2.19},
    "deepseek-flash": {"input": 0.14, "cached_input": 0.014, "output": 0.28},
    # Gemini
    "gemini-2.5-pro": {"input": 1.25, "cached_input": 0.31, "output": 5.00},
    "gemini-3.1-pro-preview": {"input": 1.25, "cached_input": 0.31, "output": 5.00},
    "gemini-1.5-flash": {"input": 0.075, "cached_input": 0.01875, "output": 0.30},
    "gemini-1.5-pro": {"input": 1.25, "cached_input": 0.31, "output": 5.00},
    # Grok (xAI) standard-context rates. Prompts at or above 200k tokens are doubled below.
    "grok-4.7": {"input": 2.00, "cached_input": 0.50, "output": 6.00},
    "grok-4.6": {"input": 2.00, "cached_input": 0.50, "output": 6.00},
    "grok-4.5": {"input": 2.00, "cached_input": 0.30, "output": 6.00},
    "grok-4.3": {"input": 1.25, "cached_input": 0.20, "output": 2.50},
    "grok-4.20-0309-reasoning": {"input": 1.25, "cached_input": 0.20, "output": 2.50},
    "grok-4.20-0309-non-reasoning": {"input": 1.25, "cached_input": 0.20, "output": 2.50},
    "grok-4.20-multi-agent-0309": {"input": 1.25, "cached_input": 0.20, "output": 2.50},
}

_GROK_ALIASES = {"", "grok", "grok-latest"}
_DEFAULT_GROK_MODEL = "grok-4.7"


def is_grok_model(model: Optional[str]) -> bool:
    """True when the caller explicitly selected a Grok model id or alias."""
    if not model or not str(model).strip():
        return False
    model_lower = str(model).lower().strip()
    return (
        model_lower in _GROK_ALIASES
        or model_lower.startswith("grok-")
        or model_lower.startswith("grok/")
        or model_lower.startswith("xai/")
    )


def resolve_grok_model_id(model: str, configured: Optional[str] = None) -> str:
    """Map a Grok alias to the configured model id, leaving explicit ids unchanged."""
    model_lower = str(model).lower().strip()
    for prefix in ("xai/", "grok/"):
        if model_lower.startswith(prefix):
            model_lower = model_lower[len(prefix):]
    if model_lower not in _GROK_ALIASES:
        return model_lower

    configured_value = (configured or _DEFAULT_GROK_MODEL).strip()
    configured_lower = configured_value.lower()
    for prefix in ("xai/", "grok/"):
        if configured_lower.startswith(prefix):
            configured_value = configured_value[len(prefix):]
            configured_lower = configured_value.lower()
    if configured_lower in _GROK_ALIASES:
        return _DEFAULT_GROK_MODEL
    return configured_lower


def _cached_prompt_tokens(usage_raw: Dict[str, Any]) -> int:
    """Reads cached prompt tokens from DeepSeek or OpenAI-compatible usage payloads."""
    cached = usage_raw.get("prompt_cache_hit_tokens") or 0
    details = usage_raw.get("prompt_tokens_details") or {}
    if not cached and isinstance(details, dict):
        cached = details.get("cached_tokens") or 0
    try:
        return int(cached)
    except (TypeError, ValueError):
        return 0


def scrub_pii_and_secrets(text: str) -> str:
    """Removes API keys, bearer tokens, passwords, and sensitive credentials from text."""
    if not text:
        return ""
    text = re.sub(
        r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----.*?"
        r"-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
        "[REDACTED_PRIVATE_KEY]",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    text = re.sub(
        r"(https?://)([^/\s:@]+):([^@\s/]+)@",
        r"\1[REDACTED_CREDENTIALS]@",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/=-]+",
        r"\1[REDACTED_BEARER_TOKEN]",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\bBearer\s+[A-Za-z0-9._~+/=-]+",
        "Bearer [REDACTED_BEARER_TOKEN]",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b",
        "[REDACTED_JWT]",
        text,
    )
    text = re.sub(r"\bsk-[A-Za-z0-9_-]{16,}\b", "[REDACTED_API_KEY]", text)
    text = re.sub(r"\bAIzaSy[A-Za-z0-9_-]{20,}\b", "[REDACTED_GEMINI_KEY]", text)
    text = re.sub(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b",
        "[REDACTED_GITHUB_TOKEN]",
        text,
    )
    text = re.sub(
        r"\b[0-9]{8,10}:[A-Za-z0-9_-]{30,}\b",
        "[REDACTED_TELEGRAM_TOKEN]",
        text,
    )

    assignment = re.compile(
        r"(?i)([\"']?(?:[A-Z0-9_.-]*(?:api[_-]?key|secret|token|password)"
        r"[A-Z0-9_.-]*|authorization)[\"']?\s*[:=]\s*)"
        r"([\"']?)([^\"'\s,}]+)(\2)"
    )

    def redact_assignment(match: re.Match[str]) -> str:
        quote = match.group(2)
        return f"{match.group(1)}{quote}[REDACTED]{quote}"

    text = assignment.sub(redact_assignment, text)
    return text


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> float:
    """Calculates deterministic cost in USD for a given token usage."""
    # Normalize model key
    clean_model = model.replace("gemini/", "").replace("deepseek/", "").replace("xai/", "").lower().strip()
    if clean_model.startswith("grok/"):
        clean_model = clean_model[len("grok/"):]
    rates = PRICING_TABLE.get(clean_model)
    if rates is None and clean_model.startswith("grok"):
        rates = PRICING_TABLE[_DEFAULT_GROK_MODEL]
    if rates is None:
        rates = {"input": 0.14, "cached_input": 0.014, "output": 0.28}
    if clean_model.startswith("grok") and prompt_tokens >= 200_000:
        rates = {key: value * 2 for key, value in rates.items()}

    uncached_prompt = max(0, prompt_tokens - cached_tokens)
    cost = (
        (uncached_prompt * rates["input"] / 1_000_000.0)
        + (cached_tokens * rates.get("cached_input", rates["input"] * 0.25) / 1_000_000.0)
        + (completion_tokens * rates["output"] / 1_000_000.0)
    )
    return round(cost, 6)


class AsyncModelGateway:
    """
    Asynchronous, non-blocking Multi-Provider Model Gateway for AIOS.
    Native support for Google Gemini, DeepSeek, and optional Grok with automatic PII scrubbing,
    exponential retry backoff, and strict deterministic cost accounting.
    """

    def __init__(
        self,
        timeout: float = 45.0,
        max_retries: int = 2,
        settings_obj: Any = None,
    ):
        self.timeout = timeout
        self.max_retries = max_retries
        self.settings = settings_obj or settings

    def _resolve_provider(self, model: str) -> tuple[str, str]:
        """Resolves provider name and normalized model ID with automatic fallback."""
        model_lower = model.lower().strip()
        if is_grok_model(model_lower):
            configured = getattr(self.settings, "MODEL_GROK", _DEFAULT_GROK_MODEL)
            return "grok", resolve_grok_model_id(model_lower, configured)
        if "gemini" in model_lower:
            if self.settings.GEMINI_API_KEY and self.settings.GEMINI_API_KEY.strip():
                norm = model_lower.replace("gemini/", "")
                return "gemini", norm
            # Graceful fallback to DeepSeek if Gemini key is not configured
            return "deepseek", "deepseek-chat"
        if "groq" in model_lower:
            norm = model_lower.replace("groq/", "")
            return "groq", norm
        norm = model_lower.replace("deepseek/", "")
        return "deepseek", norm

    async def complete(
        self,
        prompt: str,
        system_prompt: str = "",
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> GatewayResponse:
        """
        Executes an async LLM request through the appropriate provider gateway.
        """
        # 1. Check AIOS Emergency Kill-Switch
        if self.settings.is_paused(scope="agent"):
            raise SystemPausedException(
                f"AIOS execution is currently {self.settings.AIOS_MODE}. LLM call blocked."
            )

        # 2. Scrub secrets & PII
        sanitized_prompt = scrub_pii_and_secrets(prompt)
        sanitized_system = scrub_pii_and_secrets(system_prompt)

        # 3. Resolve target model & provider
        target_model = model or self.settings.MODEL_DEEPSEEK_FLASH
        provider, resolved_model = self._resolve_provider(target_model)

        start_time = time.perf_counter()

        # 4. Dispatch to provider with retry backoff
        for attempt in range(self.max_retries + 1):
            try:
                if provider == "gemini":
                    resp = await self._call_gemini(
                        sanitized_prompt, sanitized_system, resolved_model, temperature, max_tokens, response_format
                    )
                elif provider == "groq":
                    resp = await self._call_openai_compatible(
                        sanitized_prompt, sanitized_system, resolved_model, "https://api.groq.com/openai/v1",
                        self.settings.GROQ_API_KEY, temperature, max_tokens, response_format
                    )
                elif provider == "grok":
                    resp = await self._call_openai_compatible(
                        sanitized_prompt, sanitized_system, resolved_model, self.settings.XAI_BASE_URL,
                        self.settings.XAI_API_KEY, temperature, max_tokens, response_format,
                        provider="grok",
                    )
                else:  # deepseek default
                    resp = await self._call_openai_compatible(
                        sanitized_prompt, sanitized_system, resolved_model, self.settings.DEEPSEEK_BASE_URL,
                        self.settings.DEEPSEEK_API_KEY, temperature, max_tokens, response_format
                    )

                latency_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
                resp.latency_ms = latency_ms
                return resp

            except ModelProviderException as mpe:
                if mpe.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    backoff = 1.5 * (2 ** attempt)
                    logger.warning(f"Gateway retry: {mpe.status_code} from {mpe.provider}")
                    await asyncio.sleep(backoff)
                    continue
                logger.error(f"Gateway error {mpe.status_code}: {mpe.message}")
                raise mpe
            except httpx.RequestError as req_err:
                if attempt < self.max_retries:
                    backoff = 1.5 * (2 ** attempt)
                    logger.warning(f"Gateway retry: network error from {provider}: {str(req_err)}")
                    await asyncio.sleep(backoff)
                    continue
                logger.error(f"Gateway error: network error from {provider}: {str(req_err)}")
                raise ModelProviderException(provider, 0, f"Network connection error: {str(req_err)}")

        raise ModelProviderException(provider, 500, "Maximum retries exceeded without successful response.")

    async def _call_openai_compatible(
        self,
        prompt: str,
        system_prompt: str,
        model: str,
        base_url: str,
        api_key: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]] = None,
        provider: str = "deepseek",
    ) -> GatewayResponse:
        """Executes completion against standard OpenAI-compatible endpoints (DeepSeek, Groq, Grok)."""
        if not api_key:
            if provider == "grok":
                raise APIKeyMissingException("XAI_API_KEY is not configured.")
            raise APIKeyMissingException(f"API key missing for endpoint: {base_url}")

        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        # Map fast model aliases
        actual_model = "deepseek-chat" if model in ("deepseek-flash", "fast") else model

        payload: Dict[str, Any] = {
            "model": actual_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = response_format

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code != 200:
                raise ModelProviderException(provider, resp.status_code, resp.text)

            data = resp.json()
            choice = data["choices"][0]
            content = choice["message"]["content"] or ""
            finish_reason = choice.get("finish_reason", "stop")

            usage_raw = data.get("usage", {})
            prompt_tokens = usage_raw.get("prompt_tokens", 0)
            completion_tokens = usage_raw.get("completion_tokens", 0)
            total_tokens = usage_raw.get("total_tokens", prompt_tokens + completion_tokens)
            cached_tokens = _cached_prompt_tokens(usage_raw)

            cost_usd = calculate_cost(actual_model, prompt_tokens, completion_tokens, cached_tokens)

            return GatewayResponse(
                content=content,
                model=actual_model,
                provider=provider,
                finish_reason=finish_reason,
                usage=GatewayUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cached_prompt_tokens=cached_tokens,
                    cost_usd=cost_usd,
                ),
            )

    async def _call_gemini(
        self,
        prompt: str,
        system_prompt: str,
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> GatewayResponse:
        """Executes completion against Google Gemini REST v1beta endpoint."""
        api_key = self.settings.GEMINI_API_KEY
        if not api_key:
            raise APIKeyMissingException("Google GEMINI_API_KEY is not configured.")

        # Default to gemini-2.5-pro if generic requested
        actual_model = "gemini-2.5-pro" if model in ("gemini", "architect", "pro") else model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{actual_model}:generateContent?key={api_key}"

        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }

        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        if response_format and response_format.get("type") == "json_object":
            payload["generationConfig"]["responseMimeType"] = "application/json"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, json=payload, headers={"Content-Type": "application/json"})
            if resp.status_code != 200:
                raise ModelProviderException("gemini", resp.status_code, resp.text)

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise ModelProviderException("gemini", 204, "No candidates returned by Gemini API.")

            first_candidate = candidates[0]
            parts = first_candidate.get("content", {}).get("parts", [])
            content = "".join([p.get("text", "") for p in parts])
            finish_reason = first_candidate.get("finishReason", "STOP")

            metadata = data.get("usageMetadata", {})
            prompt_tokens = metadata.get("promptTokenCount", 0)
            completion_tokens = metadata.get("candidatesTokenCount", 0)
            total_tokens = metadata.get("totalTokenCount", prompt_tokens + completion_tokens)
            cached_tokens = metadata.get("cachedContentTokenCount", 0)

            cost_usd = calculate_cost(actual_model, prompt_tokens, completion_tokens, cached_tokens)

            return GatewayResponse(
                content=content,
                model=actual_model,
                provider="gemini",
                finish_reason=finish_reason,
                usage=GatewayUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cached_prompt_tokens=cached_tokens,
                    cost_usd=cost_usd,
                ),
            )

    async def structured_complete(
        self,
        prompt: str,
        schema: Type[T],
        system_prompt: str = "",
        model: Optional[str] = None,
    ) -> T:
        """
        Executes a completion and strictly validates the returned JSON against a Pydantic model.
        """
        field_desc = {}
        for name, field in schema.model_fields.items():
            desc = field.description or name
            ann = getattr(field.annotation, "__name__", str(field.annotation))
            field_desc[name] = f"<{ann}: {desc}>"

        json_sys_prompt = (
            f"{system_prompt}\n\n"
            "CRITICAL INSTRUCTIONS:\n"
            "1. You MUST respond ONLY with a raw, valid JSON object populated with concrete values.\n"
            "2. Do NOT output a JSON Schema definition (do not include '$schema' or 'type').\n"
            f"Expected JSON Structure:\n{json.dumps(field_desc, indent=2)}"
        ).strip()

        resp = await self.complete(
            prompt=prompt,
            system_prompt=json_sys_prompt,
            model=model,
            temperature=0.1,
            response_format={"type": "json_object"},
        )

        cleaned_text = resp.content.strip()
        
        # Remove markdown wrappers
        if "```json" in cleaned_text:
            cleaned_text = cleaned_text.split("```json", 1)[1].split("```", 1)[0]
        elif "```" in cleaned_text:
            cleaned_text = cleaned_text.split("```", 1)[1].split("```", 1)[0]

        # Extract JSON object substring
        if "{" in cleaned_text and "}" in cleaned_text:
            start_idx = cleaned_text.find("{")
            end_idx = cleaned_text.rfind("}")
            cleaned_text = cleaned_text[start_idx:end_idx+1]

        cleaned_text = cleaned_text.strip()
        return schema.model_validate_json(cleaned_text)


# Global singleton instance
gateway = AsyncModelGateway()
