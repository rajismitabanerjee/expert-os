"""LLM client for ExpertOS's AI pipeline.

Talks to any OpenAI-compatible Chat Completions endpoint. The provider and
model are resolved from the environment so the demo can switch between
OpenAI, Groq and OpenRouter without code changes. Only ``httpx`` (already a
runtime dependency) is required.
"""

from __future__ import annotations

import os

import httpx
from dotenv import load_dotenv

load_dotenv()

# (API-key env var, default base URL, default model) in priority order.
_PROVIDERS: tuple[tuple[str, str, str], ...] = (
    ("OPENAI_API_KEY", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    (
        "OPENROUTER_API_KEY",
        "https://openrouter.ai/api/v1",
        "nvidia/nemotron-3.5-super-vl:free",
    ),
)


def _resolve() -> tuple[str, str, str]:
    """Return (api_key, base_url, model) for the first configured provider."""
    explicit = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    for key_env, default_base, default_model in _PROVIDERS:
        provider = key_env.removesuffix("_API_KEY").lower()
        if explicit and explicit != provider:
            continue
        api_key = (os.getenv(key_env) or "").strip()
        if not api_key:
            continue
        base_url = (os.getenv("LLM_BASE_URL") or default_base).rstrip("/")
        model = (os.getenv("LLM_MODEL") or default_model).strip()
        return api_key, base_url, model

    if explicit:
        raise RuntimeError(
            f"LLM_PROVIDER={explicit} is set but its API key is missing."
        )
    raise RuntimeError(
        "No LLM API key configured. Set OPENAI_API_KEY, GROQ_API_KEY or "
        "OPENROUTER_API_KEY in backend/.env."
    )


def generate_response(system_prompt: str, user_prompt: str) -> str:
    """Generate a completion. Raises RuntimeError with the provider's message on failure."""
    api_key, base_url, model = _resolve()
    timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 3000,
    }

    # trust_env=False: a malformed NO_PROXY (e.g. "[::1]") crashes httpx's proxy
    # mount parsing on Windows; this app calls the provider directly.
    with httpx.Client(timeout=httpx.Timeout(timeout), trust_env=False) as client:
        response = client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    if response.status_code >= 400:
        raise RuntimeError(
            f"LLM request failed ({response.status_code}): {response.text[:300]}"
        )

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("LLM returned an unexpected response shape.") from exc

    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("LLM returned an empty response.")
    return content
