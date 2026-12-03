"""Gemini LLM client for ExpertOS's AI pipeline.

Gemini exposes an OpenAI-compatible ``/chat/completions`` endpoint, so we call
``https://generativelanguage.googleapis.com/v1beta/openai`` directly with
``httpx`` (already a runtime dependency) using only ``GEMINI_API_KEY`` (a Google
AI Studio key, normally starting with ``AIzaSy``). The ``openai`` SDK is not
installed and the caller is synchronous, so it is not needed: the request and
response shapes are identical to OpenAI's. Models are tried in order
(gemini-2.5-flash, then 2.5-flash-lite / 2.5-pro) so a retired or rate-limited
model cannot fail the whole job.
"""

from __future__ import annotations

import logging
import os
import time

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("expertos.llm")

_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
_DEFAULT_MODEL = "gemini-2.5-flash"
FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.5-pro",
]
_RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


def _api_key() -> str:
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set in backend/.env. Create a key at "
            "https://aistudio.google.com/apikey and restart the server."
        )
    return key


def _base_url() -> str:
    return (os.getenv("LLM_BASE_URL") or _GEMINI_BASE).rstrip("/")


def _models() -> list[str]:
    primary = (os.getenv("LLM_MODEL") or _DEFAULT_MODEL).strip()
    raw_fallbacks = os.getenv("LLM_FALLBACK_MODELS")
    fallbacks = [
        m.strip() for m in (raw_fallbacks or ",".join(FALLBACK_MODELS)).split(",")
    ]
    chain: list[str] = []
    for model in [primary, *fallbacks]:
        if model and model not in chain:
            chain.append(model)
    return chain


def describe_provider() -> str:
    """Return the model chain and base URL for startup logging (never the key)."""
    return f"{' -> '.join(_models())} @ {_base_url()}"


def _post(api_key: str, base_url: str, payload: dict, timeout: float) -> httpx.Response:
    # trust_env=False: a malformed NO_PROXY (e.g. "[::1]") crashes httpx's proxy
    # mount parsing on Windows; this app calls the provider directly.
    with httpx.Client(timeout=httpx.Timeout(timeout), trust_env=False) as client:
        return client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )


def _call_model(
    api_key: str,
    base_url: str,
    model: str,
    messages: list[dict],
    timeout: float,
    max_tokens: int,
    max_retries: int,
) -> tuple[httpx.Response | None, str | None]:
    """Call one model with retries. Returns (response, error_message)."""
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }
    logger.info(
        "llm_request model=%s base=%s max_tokens=%s", model, base_url, max_tokens
    )

    attempt = 0
    while True:
        try:
            response = _post(api_key, base_url, payload, timeout)
        except httpx.TimeoutException as exc:
            # Do not retry a slow model: move on to the next model in the chain.
            return None, f"timeout: {exc}"
        except httpx.HTTPError as exc:
            if attempt >= max_retries:
                return None, f"network error: {exc}"
            attempt += 1
            logger.warning("llm_network_retry model=%s attempt=%s", model, attempt)
            time.sleep(2 * attempt)
            continue

        if response.status_code in _RETRY_STATUS and attempt < max_retries:
            attempt += 1
            logger.warning(
                "llm_status_retry model=%s status=%s attempt=%s",
                model,
                response.status_code,
                attempt,
            )
            time.sleep(2 * attempt)
            continue

        if response.status_code >= 400:
            return None, f"HTTP {response.status_code}: {response.text[:300]}"
        return response, None


def generate_response(system_prompt: str, user_prompt: str) -> str:
    """Generate a completion via Gemini. Raises RuntimeError if all models fail."""
    api_key = _api_key()
    base_url = _base_url()
    timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "75"))
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", "8192"))
    max_retries = max(0, int(os.getenv("LLM_MAX_RETRIES", "1")))
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    errors: list[str] = []
    for model in _models():
        response, error = _call_model(
            api_key, base_url, model, messages, timeout, max_tokens, max_retries
        )
        if response is None:
            logger.warning("llm_model_failed model=%s error=%s", model, error)
            errors.append(f"{model}: {error}")
            continue

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            errors.append(f"{model}: unexpected response shape {response.text[:200]}")
            logger.warning("llm_bad_shape model=%s", model)
            continue

        if not isinstance(content, str) or not content.strip():
            errors.append(f"{model}: empty response")
            continue

        logger.info("llm_ok model=%s chars=%s", model, len(content))
        return content

    raise RuntimeError("All Gemini models failed: " + " | ".join(errors))
