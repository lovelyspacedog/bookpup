"""Summaries and Q&A grounded in reader excerpts."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

from .core import CONFIG_DIR, load_config
from . import epub_text
from . import llama_local, openai_chat, study_settings

CACHE_DIR = CONFIG_DIR / "ai-cache"
_rate_lock = threading.Lock()
_rate_buckets: dict[str, list[float]] = {}
RATE_LIMIT_PER_HOUR = 30


def _config_ai(username: str | None = None) -> dict:
    cfg = load_config()
    if username:
        provider = study_settings.provider_for(username)
        if provider == "openai":
            model_id = study_settings.effective_model_for(username)
        else:
            model_id = Path(str(cfg.get("ai_model_path") or "unknown")).name
    else:
        model_id = Path(str(cfg.get("ai_model_path") or "unknown")).name
    return {
        "n_ctx": int(cfg.get("ai_n_ctx") or 4096),
        "max_input_chars": int(cfg.get("ai_max_input_chars") or 4500),
        "max_whole_book_chars": int(cfg.get("ai_max_whole_book_chars") or 100_000),
        "max_output_tokens": int(cfg.get("ai_max_output_tokens") or 512),
        "prompt_version": int(cfg.get("ai_prompt_version") or 1),
        "model_id": model_id,
        "provider": study_settings.provider_for(username) if username else "local",
    }


def _study_scope(body: dict) -> str:
    scope = str(body.get("scope") or "section").strip().lower()
    if scope in ("whole", "book", "ebook", "entire"):
        return "whole"
    return "section"


def _whole_book_char_limit(cfg: dict, username: str) -> int:
    cap = int(cfg.get("max_whole_book_chars") or 100_000)
    if username and study_settings.provider_for(username) == "openai":
        return max(epub_text.MIN_EXCERPT_CHARS * 2, cap)
    return _excerpt_char_limit(cfg)


def _excerpt_char_limit(cfg: dict) -> int:
    """Keep excerpt + system instructions inside llama-server context."""
    n_ctx = int(cfg.get("n_ctx") or 4096)
    max_out = int(cfg.get("max_output_tokens") or 512)
    cap = int(cfg.get("max_input_chars") or 4500)
    # tokens reserved for prompts beyond raw excerpt (~chars/3)
    prompt_budget = max(256, n_ctx - max_out - 350)
    derived = prompt_budget * 3
    return max(epub_text.MIN_EXCERPT_CHARS * 2, min(cap, derived))


def check_rate_limit(client_key: str) -> None:
    now = time.time()
    with _rate_lock:
        bucket = _rate_buckets.setdefault(client_key, [])
        cutoff = now - 3600
        bucket[:] = [t for t in bucket if t >= cutoff]
        if len(bucket) >= RATE_LIMIT_PER_HOUR:
            raise PermissionError("AI rate limit exceeded (try again later)")
        bucket.append(now)


def cache_key(
    item_id: str, chapter_key: str, mode: str, *, username: str | None = None
) -> str:
    cfg = _config_ai(username)
    raw = (
        f"{item_id}|{chapter_key}|{mode}|v{cfg['prompt_version']}|"
        f"{cfg.get('provider')}|{cfg['model_id']}"
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def _cache_read(key_hash: str) -> str | None:
    path = CACHE_DIR / f"{key_hash}.json"
    if not path.is_file():
        return None
    try:
        row = json.loads(path.read_text())
        return str(row.get("text") or "") or None
    except (json.JSONDecodeError, OSError):
        return None


def _cache_write(key_hash: str, text: str) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{key_hash}.json"
    path.write_text(json.dumps({"text": text, "created_at": time.time()}, indent=2) + "\n")


def require_study_ready(username: str) -> None:
    if study_settings.study_ready(username):
        return
    provider = study_settings.provider_for(username)
    if provider == "openai":
        raise PermissionError(
            "Study is optional — add an OpenAI/xAI API key under Study, or switch to the server sample model."
        )
    ready = llama_local.ai_ready()
    if not ready["enabled"]:
        raise PermissionError(
            "Server sample Study is off (admin: install_reader_ai.sh). Use OpenAI instead."
        )
    raise FileNotFoundError(
        "Server sample model is not installed (admin: install_reader_ai.sh). Use OpenAI instead."
    )


def _chat(
    username: str,
    messages: list[dict],
    *,
    max_tokens: int,
    timeout: float,
) -> str:
    provider = study_settings.provider_for(username)
    if provider == "openai":
        key = study_settings.openai_api_key_for(username)
        if not key:
            raise PermissionError("OpenAI API key not set")
        model = study_settings.effective_model_for(username)
        return openai_chat.chat(
            messages,
            api_key=key,
            model=model,
            max_tokens=max_tokens,
            timeout=timeout,
        )
    return llama_local.chat(messages, max_tokens=max_tokens, timeout=timeout)


def excerpt_from_request(
    file_path: Path,
    body: dict,
    *,
    username: str | None = None,
) -> tuple[str, str, int, str, bool]:
    fmt = str(body.get("format") or file_path.suffix.lstrip(".")).lower()
    cfg = _config_ai(username)
    scope = _study_scope(body)
    spine_index = body.get("spine_index")
    if spine_index is not None:
        spine_index = int(spine_index)
    href = str(body.get("href") or "").strip() or None
    offset = body.get("offset")
    if offset is not None:
        offset = int(offset)
    max_chars = (
        _whole_book_char_limit(cfg, str(username or ""))
        if scope == "whole"
        else _excerpt_char_limit(cfg)
    )
    key, text, n, truncated = epub_text.extract_excerpt(
        file_path,
        fmt,
        spine_index=spine_index,
        href=href,
        offset=offset,
        max_chars=max_chars,
        scope=scope,
    )
    if n < epub_text.MIN_EXCERPT_CHARS:
        if scope == "whole":
            raise ValueError("Not enough text in this book to summarize")
        raise ValueError("Not enough text in this section to summarize")
    return key, text, n, scope, truncated


SUMMARIZE_SYSTEM = (
    "You summarize book excerpts for a reader. Use ONLY the excerpt below. "
    "Output: (1) bullet outline of key points, (2) 2-3 sentence takeaway. "
    "Do not invent plot beyond the excerpt."
)

SUMMARIZE_WHOLE_SYSTEM = (
    "You summarize ebooks for a reader. Use ONLY the book text below "
    "(it may be truncated at the end). Output: (1) concise plot/themes outline, "
    "(2) major characters or ideas, (3) 2-4 sentence takeaway. "
    "Say if something may lie beyond the truncated portion."
)

ASK_SYSTEM = (
    "You answer reading-comprehension questions. Use ONLY the excerpt below. "
    "If the answer is not supported by the excerpt, say you cannot tell from this section. "
    "Keep answers concise."
)

ASK_WHOLE_SYSTEM = (
    "You answer questions about an ebook. Use ONLY the book text below "
    "(it may be truncated). If the answer is not in the text provided, say so. "
    "Keep answers concise."
)


def _study_meta(
    excerpt_key: str, excerpt: str, scope: str, truncated: bool
) -> dict:
    return {
        "excerpt_chars": len(excerpt),
        "chapter_key": excerpt_key,
        "scope": scope,
        "truncated": bool(truncated),
    }


def summarize(
    item_id: str,
    excerpt_key: str,
    excerpt: str,
    *,
    client_key: str,
    username: str,
    scope: str = "section",
    truncated: bool = False,
) -> dict:
    require_study_ready(username)
    check_rate_limit(client_key)
    cfg = _config_ai(username)
    kh = cache_key(item_id, excerpt_key, "summarize", username=username)
    meta = _study_meta(excerpt_key, excerpt, scope, truncated)
    cached = _cache_read(kh)
    if cached:
        return {"ok": True, "summary": cached, "cached": True, **meta}
    whole = scope == "whole"
    sys_msg = SUMMARIZE_WHOLE_SYSTEM if whole else SUMMARIZE_SYSTEM
    label = "Book text" if whole else "Excerpt"
    ask = "Summarize this book." if whole else "Summarize this section."
    messages = [
        {"role": "system", "content": sys_msg},
        {"role": "user", "content": f"{label}:\n\n{excerpt}\n\n{ask}"},
    ]
    max_out = int(cfg["max_output_tokens"])
    if whole:
        max_out = min(max(max_out, 768), 4096)
    summary = _chat(username, messages, max_tokens=max_out, timeout=240.0 if whole else 180.0)
    _cache_write(kh, summary)
    return {"ok": True, "summary": summary, "cached": False, **meta}


def ask(
    item_id: str,
    excerpt_key: str,
    excerpt: str,
    question: str,
    history: list[dict] | None,
    *,
    client_key: str,
    username: str,
    scope: str = "section",
    truncated: bool = False,
) -> dict:
    require_study_ready(username)
    check_rate_limit(client_key)
    q = str(question or "").strip()
    if not q:
        raise ValueError("question required")
    if len(q) > 2000:
        raise ValueError("question too long")
    cfg = _config_ai(username)
    kh = cache_key(
        item_id,
        excerpt_key,
        f"ask:{hashlib.sha256(q.encode()).hexdigest()[:16]}",
        username=username,
    )
    meta = _study_meta(excerpt_key, excerpt, scope, truncated)
    cached = _cache_read(kh)
    if cached:
        return {"ok": True, "answer": cached, "cached": True, **meta}
    whole = scope == "whole"
    sys_msg = ASK_WHOLE_SYSTEM if whole else ASK_SYSTEM
    label = "Book text" if whole else "Excerpt"
    messages: list[dict] = [
        {"role": "system", "content": sys_msg + f"\n\n{label}:\n\n{excerpt}"},
    ]
    for turn in (history or [])[-2:]:
        role = str(turn.get("role") or "user")
        if role not in ("user", "assistant"):
            role = "user"
        content = str(turn.get("content") or "").strip()
        if content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": q})
    max_out = int(cfg["max_output_tokens"])
    if whole:
        max_out = min(max(max_out, 512), 4096)
    answer = _chat(
        username,
        messages,
        max_tokens=max_out if whole else min(384, max_out),
        timeout=240.0 if whole else 180.0,
    )
    _cache_write(kh, answer)
    return {"ok": True, "answer": answer, "cached": False, **meta}


def status(username: str | None = None) -> dict:
    local = llama_local.ai_ready()
    name = str(username or "").strip()
    if not name:
        row = dict(local)
        row["ok"] = True
        return row
    cfg = _config_ai(name)
    out = study_settings.public_settings(name)
    out["ready"] = study_settings.study_ready(name)
    out["study_section_max_chars"] = _excerpt_char_limit(cfg)
    out["study_whole_max_chars"] = _whole_book_char_limit(cfg, name)
    out["queue_busy"] = local.get("queue_busy", False)
    out["local"] = {
        "enabled": local.get("enabled"),
        "ready": local.get("ready"),
        "model_loaded": local.get("model_loaded"),
    }
    return out