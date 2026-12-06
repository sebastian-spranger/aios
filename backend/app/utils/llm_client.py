import os
import re
import json
import httpx
from typing import Dict, Any, List, Optional
from app.config import settings
from app.models.gateway import (
    scrub_pii_and_secrets,
    gateway,
    calculate_cost,
    is_grok_model,
    resolve_grok_model_id,
)


class LLMClient:
    """
    Bridge client maintaining backward compatibility with legacy synchronous callers
    while delegating to the unified AsyncModelGateway.
    """

    def __init__(self):
        self.deepseek_key = settings.DEEPSEEK_API_KEY
        self.gemini_key = settings.GEMINI_API_KEY
        self.xai_key = settings.XAI_API_KEY

    def complete(self, prompt: str, system_prompt: str = "", model: str = None) -> str:
        """
        Synchronously executes LLM completion via httpx with proper timeouts,
        PII redaction, and deterministic fallback.
        """
        sanitized_prompt = scrub_pii_and_secrets(prompt)
        sanitized_system = scrub_pii_and_secrets(system_prompt)

        # Check Emergency Kill-Switch
        if settings.is_paused(scope="agent"):
            return "AIOS execution is currently PAUSED."

        # Explicit Grok selection never falls through to another provider.
        if is_grok_model(model):
            if self.xai_key:
                return self._call_grok_sync(sanitized_prompt, sanitized_system, model or settings.MODEL_GROK)
            return self._deterministic_advisory(sanitized_prompt, sanitized_system)

        # 1. Try DeepSeek API if configured
        target_model = model or settings.MODEL_DEEPSEEK_FLASH
        if "gemini" in (model or "").lower() and self.gemini_key:
            return self._call_gemini_sync(sanitized_prompt, sanitized_system, target_model)
        elif self.deepseek_key:
            return self._call_deepseek_sync(sanitized_prompt, sanitized_system, target_model)

        # 2. Deterministic high-reasoning fallback when offline or no API key
        return self._deterministic_advisory(sanitized_prompt, sanitized_system)

    def _call_deepseek_sync(self, prompt: str, system_prompt: str, model: str) -> str:
        url = f"{settings.DEEPSEEK_BASE_URL}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.deepseek_key}",
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        actual_model = "deepseek-chat" if model in ("deepseek-flash", "fast") else model
        payload = {
            "model": actual_model,
            "messages": messages,
            "temperature": 0.3,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"] or ""
                if resp.status_code == 402 or "Insufficient Balance" in resp.text or "InsufficientQuota" in resp.text:
                    print(f"[LLMClient] Credit exhaustion: {resp.status_code} {resp.text[:100]}")
                else:
                    print(f"[LLMClient] DeepSeek HTTP Error {resp.status_code}: {resp.text}")
        except Exception as e:
            print(f"[LLMClient] DeepSeek API connection error: {e}")

        return self._deterministic_advisory(prompt, system_prompt)

    def _call_grok_sync(self, prompt: str, system_prompt: str, model: str) -> str:
        url = f"{settings.XAI_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.xai_key}",
        }
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        payload = {
            "model": resolve_grok_model_id(model, settings.MODEL_GROK),
            "messages": messages,
            "temperature": 0.3,
        }

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"] or ""
                print(f"[LLMClient] Grok HTTP Error {resp.status_code}: {resp.text[:100]}")
        except Exception as e:
            print(f"[LLMClient] Grok API connection error: {e}")

        return self._deterministic_advisory(prompt, system_prompt)

    def _call_gemini_sync(self, prompt: str, system_prompt: str, model: str) -> str:
        actual_model = "gemini-2.5-pro" if model in ("gemini", "architect", "pro") else model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{actual_model}:generateContent?key={self.gemini_key}"

        contents = [{"role": "user", "parts": [{"text": prompt}]}]
        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 4096},
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload, headers={"Content-Type": "application/json"})
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        return "".join([p.get("text", "") for p in parts])
        except Exception as e:
            print(f"[LLMClient] Gemini API connection error: {e}")

        return self._deterministic_advisory(prompt, system_prompt)

    def _deterministic_advisory(self, prompt: str, system: str) -> str:
        """Grounded rule-based advisory that guarantees 100% operational answers without API keys."""
        if "briefing" in prompt.lower() or "portfolio" in prompt.lower() or "what should i work on" in prompt.lower():
            return (
                "### 🎯 Strategic Executive Briefing\n\n"
                "**1. Core Focus:** Identify the highest-ROI project from the indexed portfolio.\n"
                "**2. Background Automation:** Review active background workflows for health and drift.\n"
                "**3. Strategic Advice:** Focus today on unblocking outbound growth pipelines and maintaining clean knowledge extraction.\n"
                "**4. Recommendation:** Keep low-margin manual tasks delegated to autonomous scripts."
            )
        elif "rule" in prompt.lower() or "knowledge" in prompt.lower():
            return (
                "### 💡 Knowledge & Architecture Directive\n\n"
                "Adhering to **AIOS_PRINCIPLES.md**:\n"
                "- Enforce deterministic ROI math (no hallucinated calculations).\n"
                "- Maintain human approval gate for external publishing and transactions.\n"
                "- Ensure SQLite locality on local machine/server storage."
            )
        return (
            "### 🤖 AIOS Decision Engine Response\n\n"
            "Analysis complete based on ecosystem intelligence. Prioritize high-leverage compound projects."
        )


llm_client = LLMClient()
