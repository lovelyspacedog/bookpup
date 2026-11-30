"""Dig tab: AI book recommendations (per-user API key from accounts.json)."""

from __future__ import annotations

import hashlib
import json
import re
import time
from typing import Any

from . import openai_chat, reader_ai, study_settings
from .core import CONFIG_DIR

CACHE_DIR = CONFIG_DIR / "dig_picks_cache"
CACHE_TTL_SECONDS = 6 * 3600

AI_MAX_BATCH = 8
AI_MAX_TOTAL = 24
AI_CACHE_VERSION = 2
DIG_AI_TIMEOUT = 28.0
DIG_AI_MAX_TOKENS = 1400

_JSON_FENCE = re.compile(r"^```(?:json)?\s*([\s\S]*?)```\s*$", re.IGNORECASE | re.MULTILINE)


def api_key_configured(username: str) -> bool:
    return bool(study_settings.openai_api_key_for(username))


def _safe_username(username: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in username)


def _ai_cache_path(username: str) -> Any:
    from pathlib import Path

    return CACHE_DIR / f"ai_{_safe_username(username)}.json"


def _taste_fingerprint(registered: list[dict]) -> str:
    parts: list[str] = []
    for row in registered[:40]:
        parts.append(str(row.get("title") or "").strip().lower())
        parts.append(str(row.get("authors") or "").strip().lower())
        parts.append(str(row.get("tags") or "").strip().lower())
    raw = "\n".join(p for p in parts if p)
    if not raw:
        return "empty"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _taste_narrative(registered: list[dict], owned: list[str]) -> str:
    from collections import Counter

    from . import dig_picks

    _split_authors = dig_picks._split_authors
    _split_tags = dig_picks._split_tags

    author_counts: Counter[str] = Counter()
    tag_counts: Counter[str] = Counter()
    series: set[str] = set()
    for row in registered:
        for auth in _split_authors(str(row.get("authors") or "")):
            author_counts[auth] += 1
        for tag in _split_tags(str(row.get("tags") or "")):
            tag_counts[tag.lower()] += 1
        s = str(row.get("series") or "").strip()
        if s:
            series.add(s)
    lines: list[str] = []
    if author_counts:
        tops = ", ".join(f"{a} ({n})" for a, n in author_counts.most_common(8))
        lines.append(f"Frequent authors: {tops}")
    if tag_counts:
        tops = ", ".join(f"{t} ({n})" for t, n in tag_counts.most_common(10))
        lines.append(f"Tags: {tops}")
    if series:
        lines.append("Series: " + "; ".join(sorted(series)[:8]))
    if owned:
        sample = owned[:25]
        lines.append("Already in kennel (do not recommend again): " + "; ".join(sample))
    if not lines:
        return "The kennel is empty — suggest a varied starter list of well-loved fiction and nonfiction."
    return "\n".join(lines)


def _parse_ai_payload(text: str) -> dict[str, Any]:
    raw = str(text or "").strip()
    if not raw:
        raise ValueError("empty model response")
    m = _JSON_FENCE.match(raw)
    if m:
        raw = m.group(1).strip()
    else:
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            raw = raw[start : end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("response was not a JSON object")
    return data


def _title_excluded(title: str, exclude: list[str]) -> bool:
    from .title_match import titles_likely_same

    t = str(title or "").strip()
    if not t:
        return True
    return any(titles_likely_same(t, str(x or "")) for x in exclude)


def _read_ai_cache_file(username: str) -> dict[str, Any] | None:
    path = _ai_cache_path(username)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _read_ai_cache(username: str, fingerprint: str) -> tuple[list[dict], str] | None:
    data = _read_ai_cache_file(username)
    if data is None:
        return None
    ts = float(data.get("cached_at") or 0)
    if time.time() - ts > CACHE_TTL_SECONDS:
        return None
    if int(data.get("cache_version") or 0) < AI_CACHE_VERSION:
        return None
    if str(data.get("taste_fingerprint") or "") != fingerprint:
        return None
    intro = str(data.get("intro_md") or "").strip()
    items = data.get("items")
    if not isinstance(items, list):
        return None
    return list(items), intro


def _write_ai_cache(
    username: str, fingerprint: str, items: list[dict], intro_md: str
) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "cached_at": time.time(),
        "cache_version": AI_CACHE_VERSION,
        "taste_fingerprint": fingerprint,
        "intro_md": intro_md,
        "items": items,
    }
    _ai_cache_path(username).write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )


def _books_from_payload(
    data: dict[str, Any],
    owned: list[str],
    *,
    exclude: list[str] | None = None,
    max_items: int = AI_MAX_BATCH,
) -> tuple[str, list[dict]]:
    from . import dig_picks

    intro = str(data.get("intro") or data.get("intro_md") or "").strip()
    books = data.get("books") or data.get("items") or []
    if not isinstance(books, list):
        books = []
    skip = list(owned)
    if exclude:
        skip.extend(str(t or "").strip() for t in exclude if str(t or "").strip())
    items: list[dict] = []
    for row in books:
        if not isinstance(row, dict):
            continue
        title = str(row.get("title") or "").strip()
        if not title or dig_picks.in_kennel(title, owned) or _title_excluded(title, skip):
            continue
        skip.append(title)
        authors = str(row.get("authors") or "").strip()
        reason = str(row.get("reason") or "AI scout pick").strip()
        desc = str(row.get("description") or "").strip() or None
        sniff = f"{authors} {title}".strip() if authors else title
        items.append(
            dig_picks._pick_item(
                title=title,
                authors=authors,
                sniff_query=sniff,
                reason=reason,
                source="ai",
                owned=owned,
                description=desc,
            )
        )
        if len(items) >= max(1, int(max_items)):
            break
    return intro, items


def _merge_ai_items(
    existing: list[dict], new_items: list[dict], owned: list[str]
) -> list[dict]:
    seen: list[str] = list(owned)
    for row in existing:
        t = str(row.get("title") or "").strip()
        if t:
            seen.append(t)
    merged = list(existing)
    for row in new_items:
        if len(merged) >= AI_MAX_TOTAL:
            break
        title = str(row.get("title") or "").strip()
        if not title or _title_excluded(title, seen):
            continue
        seen.append(title)
        merged.append(row)
    return merged


def _cached_items_for_user(username: str, fingerprint: str) -> tuple[list[dict], str]:
    cached = _read_ai_cache(username, fingerprint)
    if cached is not None:
        return cached[0], cached[1]
    data = _read_ai_cache_file(username)
    if not data:
        return [], ""
    if str(data.get("taste_fingerprint") or "") != fingerprint:
        return [], ""
    intro = str(data.get("intro_md") or "").strip()
    items = data.get("items")
    if not isinstance(items, list):
        return [], intro
    return list(items), intro


def _fetch_ai_batch(
    username: str,
    registered: list[dict],
    owned: list[str],
    *,
    exclude: list[str],
    include_intro: bool,
    max_items: int,
) -> tuple[str, list[dict]]:
    key = study_settings.openai_api_key_for(username)
    if not key:
        raise PermissionError("API key not set")

    taste = _taste_narrative(registered, owned)
    intro_rule = (
        '"intro": "markdown string (short paragraphs, optional **bold**, optional - bullet lines)", '
        if include_intro
        else '"intro": "" (leave empty on follow-up batches), '
    )
    exclude_block = ""
    if exclude:
        sample = exclude[:40]
        exclude_block = (
            "Do not recommend any of these titles (already owned or already suggested): "
            + "; ".join(sample)
            + ".\n"
        )
    system = (
        "You are a librarian assistant for a household e-book app. "
        "Respond with a single JSON object only — no markdown outside JSON. "
        f'Schema: {{{intro_rule}'
        '"books": [{"title": "...", "authors": "...", "reason": "one short line", '
        '"description": "2-4 sentences"}]}. '
        f"Recommend up to {max_items} books they do not already own. "
        "Use real, published titles. Prefer variety beyond prior suggestions."
    )
    user = exclude_block + f"Reader taste:\n{taste}"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    reader_ai.check_rate_limit(f"dig-ai:{username}")
    model = study_settings.effective_model_for(username)
    raw = openai_chat.chat(
        messages,
        api_key=key,
        model=model,
        max_tokens=DIG_AI_MAX_TOKENS,
        timeout=DIG_AI_TIMEOUT,
    )
    data = _parse_ai_payload(raw)
    intro_md, items = _books_from_payload(
        data, owned, exclude=exclude, max_items=max_items
    )
    if items:
        from . import dig_picks

        dig_picks._attach_pick_blurbs(items, max_lookups=4, allow_network=False)
    if not include_intro:
        intro_md = ""
    return intro_md, items


def ai_picks(
    username: str, registered: list[dict], owned: list[str]
) -> tuple[list[dict], str, list[str]]:
    warnings: list[str] = []
    key = study_settings.openai_api_key_for(username)
    if not key:
        return [], "", warnings

    fingerprint = _taste_fingerprint(registered)
    cached = _read_ai_cache(username, fingerprint)
    if cached is not None:
        return cached[0], cached[1], warnings

    try:
        intro_md, items = _fetch_ai_batch(
            username,
            registered,
            owned,
            exclude=list(owned),
            include_intro=True,
            max_items=AI_MAX_BATCH,
        )
        _write_ai_cache(username, fingerprint, items, intro_md)
        return items, intro_md, warnings
    except (PermissionError, RuntimeError, ValueError, json.JSONDecodeError, OSError) as exc:
        warnings.append("ai_unavailable")
        msg = str(exc).strip()
        if msg and len(msg) < 200:
            warnings.append(f"ai_error:{msg}")
        return [], "", warnings


def ai_more_available(username: str, item_count: int) -> bool:
    return api_key_configured(username) and item_count < AI_MAX_TOTAL


def ai_picks_more(
    username: str, registered: list[dict], owned: list[str]
) -> tuple[list[dict], str, int, list[str]]:
    """Fetch another batch and merge into cache. Returns (all_items, intro_md, added_count, warnings)."""
    warnings: list[str] = []
    if not api_key_configured(username):
        warnings.append("ai_needs_key")
        return [], "", 0, warnings

    fingerprint = _taste_fingerprint(registered)
    existing, intro = _cached_items_for_user(username, fingerprint)
    if len(existing) >= AI_MAX_TOTAL:
        warnings.append("ai_more_cap")
        return existing, intro, 0, warnings

    exclude: list[str] = list(owned)
    for row in existing:
        t = str(row.get("title") or "").strip()
        if t:
            exclude.append(t)

    room = AI_MAX_TOTAL - len(existing)
    batch = min(AI_MAX_BATCH, room)

    try:
        new_intro, new_items = _fetch_ai_batch(
            username,
            registered,
            owned,
            exclude=exclude,
            include_intro=not intro and not existing,
            max_items=batch,
        )
        if not intro and new_intro:
            intro = new_intro
        merged = _merge_ai_items(existing, new_items, owned)
        added = len(merged) - len(existing)
        if not added:
            warnings.append("ai_more_empty")
        _write_ai_cache(username, fingerprint, merged, intro)
        return merged, intro, added, warnings
    except (PermissionError, RuntimeError, ValueError, json.JSONDecodeError, OSError) as exc:
        warnings.append("ai_unavailable")
        msg = str(exc).strip()
        if msg and len(msg) < 200:
            warnings.append(f"ai_error:{msg}")
        return existing, intro, 0, warnings