import os
import math
import hashlib
import httpx
from typing import List
from app.config import settings

EMBEDDING_DIM = 768


def deterministic_mock_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """
    Generates a deterministic, normalized unit vector for offline/unit-test use.
    Uses SHA-256 rolling seeds to produce rich, reproducible vector values.
    """
    cleaned = text.strip().lower()
    vec = [0.0] * dim

    words = cleaned.split()
    if not words:
        words = ["empty"]

    for i, word in enumerate(words):
        h = hashlib.sha256(word.encode("utf-8")).digest()
        for j in range(dim):
            byte_val = h[j % len(h)]
            pos_weight = 1.0 / (i + 1)
            vec[j] += ((byte_val / 255.0) - 0.5) * pos_weight

    # L2 Normalization
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    else:
        vec = [1.0 / math.sqrt(dim)] * dim

    return vec


async def get_embedding_async(text: str) -> List[float]:
    """
    Generates 768-dimensional embedding vector.
    Uses Google Gemini REST API if key is present, otherwise falls back to deterministic mock embedding.
    """
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return deterministic_mock_embedding(text)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={api_key}"
    payload = {
        "model": "models/text-embedding-004",
        "content": {
            "parts": [{"text": text[:2048]}]
        }
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                values = data.get("embedding", {}).get("values", [])
                if len(values) == EMBEDDING_DIM:
                    return values
    except Exception:
        pass

    return deterministic_mock_embedding(text)


def get_embedding_sync(text: str) -> List[float]:
    """Synchronous embedding generator with deterministic fallback."""
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        return deterministic_mock_embedding(text)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={api_key}"
    payload = {
        "model": "models/text-embedding-004",
        "content": {
            "parts": [{"text": text[:2048]}]
        }
    }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, json=payload)
            if resp.status_code == 200:
                data = resp.json()
                values = data.get("embedding", {}).get("values", [])
                if len(values) == EMBEDDING_DIM:
                    return values
    except Exception:
        pass

    return deterministic_mock_embedding(text)
