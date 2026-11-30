"""Pup guide Q&A grounded in static/guide.md."""

from __future__ import annotations

from . import llama_local, ollama_chat, openai_chat, reader_ai, study_settings
from .core import load_config
from .routes import static_files

GUIDE_PATH = static_files.STATIC_DIR / "guide.md"

GUIDE_SYSTEM = (
    "You help household users understand BookPup, a shared ebook library app. "
    "Answer ONLY using the Pup guide text below. "
    "If the guide does not cover the question, say so briefly and point to the closest "
    "guide topic (Sniff, Kennel, Dig, Read, Pack chat, Your tag, etc.). "
    "Use the same friendly vocabulary as the guide (sniff, fetch, catalog, kennel). "
    "Keep answers concise unless the user needs numbered steps."
)

_guide_cache: tuple[float, str] | None = None


def _guide_text() -> str:
    global _guide_cache
    if not GUIDE_PATH.is_file():
        raise FileNotFoundError("Pup guide is not installed")
    mtime = GUIDE_PATH.stat().st_mtime
    if _guide_cache and _guide_cache[0] == mtime:
        return _guide_cache[1]
    text = GUIDE_PATH.read_text(encoding="utf-8")
    cfg = load_config()
    cap = int(cfg.get("ai_max_whole_book_chars") or 100_000)
    if len(text) > cap:
        text = text[:cap] + "\n\n[Guide truncated for model context limit.]"
    _guide_cache = (mtime, text)
    return text


def _local_guide_char_cap() -> int:
    cfg = load_config()
    cap = int(cfg.get("ai_max_input_chars") or 4500)
    return max(2000, cap - 900)


def api_key_configured(username: str) -> bool:
    return bool(study_settings.openai_api_key_for(username))


def guide_ready(username: str) -> bool:
    if api_key_configured(username):
        return True
    if ollama_chat.configured():
        return True
    return bool(llama_local.ai_ready().get("ready"))


def _build_messages(
    guide: str,
    question: str,
    history: list[dict] | None,
    *,
    page_title: str | None = None,
) -> list[dict]:
    context = f"{GUIDE_SYSTEM}\n\nPup guide (markdown):\n\n{guide}"
    if page_title:
        pt = str(page_title).strip()[:200]
        if pt:
            context += f"\n\nThe reader is currently on guide page: {pt}"
    messages: list[dict] = [{"role": "system", "content": context}]
    for turn in (history or [])[-4:]:
        role = str(turn.get("role") or "user")
        if role not in ("user", "assistant"):
            role = "user"
        content = str(turn.get("content") or "").strip()
        if content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": question})
    return messages


def ask(
    username: str,
    question: str,
    history: list[dict] | None,
    *,
    client_key: str,
    page_title: str | None = None,
) -> dict:
    if not guide_ready(username):
        raise PermissionError(
            "Ask the guide needs an OpenAI/xAI key on Your tag, or household Ollama / "
            "server sample model (admin: ollama_enabled or install_reader_ai.sh)."
        )
    q = str(question or "").strip()
    if not q:
        raise ValueError("question required")
    if len(q) > 2000:
        raise ValueError("question too long")
    reader_ai.check_rate_limit(client_key)
    guide = _guide_text()
    cfg = load_config()
    max_out = min(int(cfg.get("ai_max_output_tokens") or 512), 1024)
    key = study_settings.openai_api_key_for(username)
    provider = "openai"
    if key:
        guide_for_model = guide
        messages = _build_messages(guide_for_model, q, history, page_title=page_title)
        answer = openai_chat.chat(
            messages,
            api_key=key,
            model=study_settings.effective_model_for(username),
            max_tokens=max_out,
            timeout=45.0,
        )
    elif ollama_chat.configured():
        provider = "ollama"
        cap = _local_guide_char_cap()
        guide_for_model = guide if len(guide) <= cap else guide[:cap] + "\n\n[Guide truncated…]"
        messages = _build_messages(guide_for_model, q, history, page_title=page_title)
        answer = ollama_chat.chat(messages, max_tokens=max_out, timeout=120.0)
    else:
        provider = "local"
        cap = _local_guide_char_cap()
        guide_for_model = guide if len(guide) <= cap else guide[:cap] + "\n\n[Guide truncated…]"
        messages = _build_messages(guide_for_model, q, history, page_title=page_title)
        answer = llama_local.chat(messages, max_tokens=max_out, timeout=180.0)
    return {"ok": True, "answer": answer, "provider": provider}


def reset_guide_cache_for_tests() -> None:
    global _guide_cache
    _guide_cache = None