"""Optional AI assistants: tag copilot, sniff query helper, fetch failure explainer."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import epub_text, fetch_fail_inbox, guide_ai, irc_targets, jobs, llama_local, ollama_chat, openai_chat, reader_ai, study_settings
from .core import load_config

_JSON_FENCE = re.compile(r"^```(?:json)?\s*([\s\S]*?)```\s*$", re.IGNORECASE | re.MULTILINE)

_COPILOT_KEY_MSG = (
    "Copilot helpers need an OpenAI/xAI key on Your tag, or household Ollama / "
    "server sample model (admin: ollama_enabled or install_reader_ai.sh)."
)


def copilot_ready(username: str) -> bool:
    return guide_ai.guide_ready(username)


def _parse_json_object(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    m = _JSON_FENCE.match(text)
    if m:
        text = m.group(1).strip()
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("response was not a JSON object")
    return data


def _chat(
    username: str,
    messages: list[dict],
    *,
    max_tokens: int,
    timeout: float,
) -> tuple[str, str]:
    cfg = load_config()
    max_out = min(int(max_tokens), 1024)
    key = study_settings.openai_api_key_for(username)
    if key:
        answer = openai_chat.chat(
            messages,
            api_key=key,
            model=study_settings.effective_model_for(username),
            max_tokens=max_out,
            timeout=timeout,
        )
        return answer, "openai"
    if ollama_chat.configured():
        answer = ollama_chat.chat(messages, max_tokens=max_out, timeout=min(timeout, 120.0))
        return answer, "ollama"
    answer = llama_local.chat(messages, max_tokens=max_out, timeout=min(timeout, 180.0))
    return answer, "local"


def _require_copilot(username: str) -> None:
    if not copilot_ready(username):
        raise PermissionError(_COPILOT_KEY_MSG)


def _tag_excerpt(path: Path, fmt: str, max_chars: int) -> str:
    fmt = str(fmt or "").lower()
    try:
        if fmt == "epub":
            _key, text, _n = epub_text.extract_epub_chapter(path, max_chars=max_chars)
            return text
        if fmt == "txt":
            _key, text, _n = epub_text.extract_txt_window(path, max_chars=max_chars)
            return text
    except (OSError, ValueError, KeyError):
        pass
    return ""


def _normalize_tag_suggestion(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in (
        "title",
        "authors",
        "tags",
        "series",
        "publisher",
        "pubdate",
        "isbn",
        "comments",
    ):
        val = data.get(key)
        if val is None:
            continue
        s = str(val).strip()
        if s:
            out[key] = s[:500] if key == "comments" else s[:240]
    si = data.get("series_index")
    if si not in (None, ""):
        try:
            out["series_index"] = float(si)
        except (TypeError, ValueError):
            pass
    notes = str(data.get("notes") or data.get("note") or "").strip()
    if notes:
        out["notes"] = notes[:400]
    conf = str(data.get("confidence") or "").strip().lower()
    if conf in ("low", "medium", "high"):
        out["confidence"] = conf
    if not out.get("title"):
        raise ValueError("Copilot did not suggest a title")
    return out


def suggest_tag_metadata(username: str, item: dict[str, Any], file_path: Path) -> dict[str, Any]:
    _require_copilot(username)
    reader_ai.check_rate_limit(f"tag-copilot:{username}")
    cfg = load_config()
    excerpt_cap = min(3500, int(cfg.get("ai_max_input_chars") or 4500) // 2)
    fmt = str(item.get("format") or Path(file_path.name).suffix.lstrip(".")).lower()
    excerpt = _tag_excerpt(file_path, fmt, excerpt_cap)
    filename = str(item.get("filename") or file_path.name)
    hints = {
        "filename": filename,
        "current_title": str(item.get("title") or ""),
        "current_authors": str(item.get("authors") or ""),
        "format": fmt,
        "bytes": item.get("bytes"),
    }
    system = (
        "You help catalog ebooks for a household library. "
        "Infer title, authors, tags, series, and a short description from filename and excerpt. "
        "Respond with a single JSON object only — no markdown outside JSON. "
        'Schema: {"title":"...","authors":"...","tags":"comma,separated",'
        '"series":"","series_index":null,"isbn":"","publisher":"","pubdate":"",'
        '"comments":"2-4 sentences","confidence":"low|medium|high","notes":"optional"}. '
        "Use real-world metadata when confident; leave optional fields empty if unknown. "
        "Tags: 3–8 short labels (genre, audience, tone)."
    )
    user_parts = [f"Hints: {json.dumps(hints, ensure_ascii=False)}"]
    if excerpt:
        user_parts.append(f"Excerpt (may be incomplete):\n\n{excerpt}")
    else:
        user_parts.append("No text excerpt available — rely on filename and hints.")
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n\n".join(user_parts)},
    ]
    raw, provider = _chat(username, messages, max_tokens=700, timeout=50.0)
    data = _parse_json_object(raw)
    suggestion = _normalize_tag_suggestion(data)
    return {"ok": True, "suggestion": suggestion, "provider": provider}


def _target_hint(target_id: str | None) -> str:
    tid = irc_targets.normalize_channel_id(target_id or irc_targets.DEFAULT_SEARCH_TARGET)
    pack = irc_targets.SNIFF_SOURCE_COPY.get(tid)
    if pack:
        return f"{pack[0]}. {pack[1]}"
    if tid == irc_targets.XDCC_INDEX_ID:
        return "XDCC index — short keywords work best."
    if tid == irc_targets.SOULSEEK_INDEX_ID:
        return "Soulseek — artist and title keywords."
    return "IRC @search — use author and title tokens, not full sentences."


def suggest_sniff_queries(
    username: str, intent: str, *, irc_target: str | None = None
) -> dict[str, Any]:
    _require_copilot(username)
    intent = str(intent or "").strip()
    if not intent:
        raise ValueError("intent required")
    if len(intent) > 800:
        raise ValueError("intent too long")
    reader_ai.check_rate_limit(f"sniff-query:{username}")
    target = irc_targets.normalize_channel_id(irc_target or irc_targets.DEFAULT_SEARCH_TARGET)
    hint = _target_hint(target)
    system = (
        "You help users search for ebooks on IRC, XDCC, or Soulseek via BookPup. "
        "Turn plain-language requests into 1–3 short search queries (keywords only). "
        "Do NOT invent file names or !commands. "
        "Respond with JSON only: "
        '{"queries":[{"query":"author title keywords","why":"one short line"}],'
        '"tip":"one line about this sniff source"}'
    )
    user = f"Sniff source: {target}\nSource notes: {hint}\n\nUser wants: {intent}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    raw, provider = _chat(username, messages, max_tokens=450, timeout=40.0)
    data = _parse_json_object(raw)
    queries_in = data.get("queries") or []
    if not isinstance(queries_in, list):
        queries_in = []
    queries: list[dict[str, str]] = []
    for row in queries_in[:3]:
        if not isinstance(row, dict):
            continue
        q = str(row.get("query") or "").strip()
        if not q or len(q) > 120:
            continue
        why = str(row.get("why") or row.get("note") or "").strip()[:200]
        queries.append({"query": q, "why": why})
    if not queries:
        raise ValueError("Copilot did not suggest any queries")
    tip = str(data.get("tip") or hint).strip()[:300]
    return {"ok": True, "queries": queries, "tip": tip, "irc_target": target, "provider": provider}


def _failure_context(job: dict[str, Any]) -> str:
    md = fetch_fail_inbox.build_markdown(job)
    cap = 12_000
    if len(md) > cap:
        md = md[:cap] + "\n\n…[truncated for model context]"
    return md


def explain_fetch_failure(username: str, job: dict[str, Any]) -> dict[str, Any]:
    _require_copilot(username)
    state = str(job.get("state") or "")
    if state != "error":
        raise ValueError("Only failed jobs can be explained")
    if str(job.get("type") or "") not in ("download", "search"):
        raise ValueError("Only sniff or fetch jobs are supported")
    err = str(job.get("error") or "").strip()
    if not err:
        raise ValueError("Job has no error message")
    reader_ai.check_rate_limit(f"fetch-explain:{username}")
    context = _failure_context(job)
    kind = "fetch download" if job.get("type") == "download" else "sniff search"
    system = (
        "You explain BookPup IRC/XDCC/Soulseek job failures to household users. "
        "Use ONLY the log below. Be calm and practical — no blame. "
        "Respond with JSON only: "
        '{"summary":"2-3 sentences","what_happened":"short paragraph",'
        '"next_steps":["step 1","step 2","step 3"]}. '
        "Mention trying another sniff source or row when bots are flaky."
    )
    user = f"Job type: {kind}\n\n{context}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    raw, provider = _chat(username, messages, max_tokens=650, timeout=55.0)
    data = _parse_json_object(raw)
    summary = str(data.get("summary") or "").strip()
    if not summary:
        raise ValueError("Copilot returned an empty explanation")
    what = str(data.get("what_happened") or data.get("detail") or "").strip()[:1200]
    steps_in = data.get("next_steps") or data.get("steps") or []
    steps: list[str] = []
    if isinstance(steps_in, list):
        for s in steps_in[:5]:
            t = str(s or "").strip()
            if t:
                steps.append(t[:240])
    return {
        "ok": True,
        "summary": summary[:800],
        "what_happened": what,
        "next_steps": steps,
        "provider": provider,
        "job_id": str(job.get("id") or ""),
    }


def explain_job_for_user(username: str, job_id: str, *, admin: bool) -> dict[str, Any]:
    job = jobs.assert_job_access(job_id, username, admin)
    return explain_fetch_failure(username, job)