"""Ollama OpenAI-compatible chat API (no per-user key)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from .core import load_config

DEFAULT_BASE = "http://127.0.0.1:11434/v1"


def configured() -> bool:
    cfg = load_config()
    if not bool(cfg.get("ollama_enabled")):
        return False
    url = str(cfg.get("ollama_base_url") or DEFAULT_BASE).strip()
    return bool(url)


def default_model() -> str:
    return str(load_config().get("ollama_model") or "llama3.2")


def chat(
    messages: list[dict],
    *,
    model: str | None = None,
    max_tokens: int = 512,
    timeout: float = 120.0,
) -> str:
    cfg = load_config()
    base = str(cfg.get("ollama_base_url") or DEFAULT_BASE).strip().rstrip("/")
    model_name = str(model or cfg.get("ollama_model") or "llama3.2").strip()
    body = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "max_tokens": int(max_tokens),
            "temperature": 0.3,
            "stream": False,
        }
    ).encode()
    url = f"{base}/chat/completions"
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "BookPup/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=max(timeout, 15.0)) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        raise RuntimeError(f"Ollama HTTP {exc.code}: {detail[:240]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ollama unreachable: {exc}") from exc
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("empty completion from Ollama")
    msg = choices[0].get("message") or {}
    content = str(msg.get("content") or "").strip()
    if not content:
        raise RuntimeError("empty message content from Ollama")
    return content