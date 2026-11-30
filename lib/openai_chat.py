"""OpenAI-compatible chat completions (OpenAI, xAI, etc.)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .core import load_config

OPENAI_DEFAULT_BASE = "https://api.openai.com/v1"
XAI_DEFAULT_BASE = "https://api.x.ai/v1"


def default_model() -> str:
    return str(load_config().get("study_openai_default_model") or "gpt-4o-mini")


def default_xai_model() -> str:
    return str(load_config().get("study_xai_default_model") or "grok-4.20-0309-non-reasoning")


def api_vendor(api_key: str) -> str:
    key = str(api_key or "").strip().lower()
    if key.startswith("xai-"):
        return "xai"
    return "openai"


def api_base_for_key(api_key: str) -> str:
    cfg = load_config()
    if api_vendor(api_key) == "xai":
        raw = str(cfg.get("study_xai_base_url") or XAI_DEFAULT_BASE).strip().rstrip("/")
        return raw or XAI_DEFAULT_BASE
    raw = str(cfg.get("study_openai_base_url") or OPENAI_DEFAULT_BASE).strip().rstrip("/")
    return raw or OPENAI_DEFAULT_BASE


def default_model_for_key(api_key: str) -> str:
    if api_vendor(api_key) == "xai":
        return default_xai_model()
    return default_model()


def chat(
    messages: list[dict],
    *,
    api_key: str,
    model: str | None = None,
    max_tokens: int = 512,
    timeout: float = 120.0,
) -> str:
    key = str(api_key or "").strip()
    if not key:
        raise PermissionError("API key not set")
    vendor = api_vendor(key)
    model_name = str(model or "").strip() or default_model_for_key(key)
    base = api_base_for_key(key)
    body = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": 0.3,
        }
    ).encode()
    url = f"{base}/chat/completions"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
            "User-Agent": "BookPup/1.0",
        },
        method="POST",
    )
    label = "xAI" if vendor == "xai" else "OpenAI"
    try:
        with urllib.request.urlopen(req, timeout=max(timeout, 15.0)) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 401:
            raise PermissionError(f"{label} API key rejected (check the key and billing).") from exc
        raise RuntimeError(f"{label} HTTP {exc.code}: {detail[:240]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{label} unreachable: {exc}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"empty completion from {label}")
    msg = choices[0].get("message") or {}
    content = str(msg.get("content") or "").strip()
    if not content:
        raise RuntimeError(f"empty message content from {label}")
    return content