"""
cloud_model.py — Cloud inference path

If CLOUD_API_KEY is set in the environment, this calls a real cloud LLM
(Anthropic Claude by default; OpenAI supported too via CLOUD_PROVIDER).
If no key is set, it runs in MOCK MODE so the full routing pipeline is
demo-able out of the box with zero API keys — useful for judges who just
want to `docker-compose up` and see routing behavior immediately.
"""

import os
import time
import random

import requests

CLOUD_PROVIDER = os.getenv("CLOUD_PROVIDER", "anthropic")  # "anthropic" | "openai"
CLOUD_API_KEY = os.getenv("CLOUD_API_KEY", "")
CLOUD_MODEL = os.getenv("CLOUD_MODEL", "claude-sonnet-4-6" if CLOUD_PROVIDER == "anthropic" else "gpt-4o-mini")

# Rough $ / 1K tokens for cost estimation on the dashboard (adjust to your actual pricing)
CLOUD_COST_PER_1K_TOKENS = float(os.getenv("CLOUD_COST_PER_1K_TOKENS", "0.003"))
LOCAL_COST_PER_1K_TOKENS = 0.0  # on-device inference — no per-token API cost


def _mock_response(query: str) -> str:
    return (f"(Cloud model — MOCK MODE, no CLOUD_API_KEY set) This query looks complex enough to "
            f"warrant a full cloud model. In production this would call {CLOUD_PROVIDER} "
            f"({CLOUD_MODEL}) with your query: \"{query.strip()[:120]}\"")


def _call_anthropic(query: str) -> str:
    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": CLOUD_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": CLOUD_MODEL,
            "max_tokens": 500,
            "messages": [{"role": "user", "content": query}],
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return "".join(block.get("text", "") for block in data.get("content", []))


def _call_openai(query: str) -> str:
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {CLOUD_API_KEY}", "content-type": "application/json"},
        json={
            "model": CLOUD_MODEL,
            "messages": [{"role": "user", "content": query}],
            "max_tokens": 500,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def generate(query: str) -> dict:
    """
    Returns dict: { text, tokens_used, latency_ms, estimated_cost_usd, engine }
    """
    start = time.perf_counter()

    if not CLOUD_API_KEY:
        text = _mock_response(query)
    else:
        try:
            if CLOUD_PROVIDER == "openai":
                text = _call_openai(query)
            else:
                text = _call_anthropic(query)
        except Exception as e:
            text = f"(Cloud call failed, showing fallback) Error: {e}"

    latency_ms = int((time.perf_counter() - start) * 1000)
    if not CLOUD_API_KEY:
        # simulate realistic cloud round-trip latency in mock mode
        latency_ms += random.randint(300, 900)

    tokens_used = max(20, len(query.split()) * 4 + len(text.split()))
    estimated_cost_usd = round((tokens_used / 1000) * CLOUD_COST_PER_1K_TOKENS, 6)

    return {
        "text": text,
        "tokens_used": tokens_used,
        "latency_ms": latency_ms,
        "estimated_cost_usd": estimated_cost_usd,
        "engine": f"cloud-{CLOUD_PROVIDER} ({CLOUD_MODEL})" + ("" if CLOUD_API_KEY else " [mock]"),
    }
