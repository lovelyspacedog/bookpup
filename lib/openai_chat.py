"""OpenAI-compatible chat completions (user API keys)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .core import load_config

DEFAULT_BASE = "https://api.openai.com/v1"


def default_model() -> str:
    return str(load_config().get("study_openai_default_model") or "gpt-4o-mini")


def api_base() -> str:
    raw = str(load_config().get("study_openai_base_url") or DEFAULT_BASE).strip().rstrip("/")
    return raw or DEFAULT_BASE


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
        raise PermissionError("OpenAI API key not set")
    model_name = str(model or "").strip() or default_model()
    body = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": 0.3,
        }
    ).encode()
    url = f"{api_base()}/chat/completions"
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
    try:
        with urllib.request.urlopen(req, timeout=max(timeout, 15.0)) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        if exc.code == 401:
            raise PermissionError("OpenAI API key rejected (check the key and billing).") from exc
        raise RuntimeError(f"OpenAI HTTP {exc.code}: {detail[:240]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenAI unreachable: {exc}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("empty completion from OpenAI")
    msg = choices[0].get("message") or {}
    content = str(msg.get("content") or "").strip()
    if not content:
        raise RuntimeError("empty message content from OpenAI")
    return content