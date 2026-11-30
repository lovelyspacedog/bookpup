"""Per-user names for kosync document ids (when KOReader did not send metadata)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import user_paths
from .json_atomic import atomic_write_json

_DOC_RE = re.compile(r"^[0-9a-f]{32}$")


def _path() -> Path:
    return user_paths.user_root() / "kosync_labels.json"


def _load() -> dict[str, str]:
    path = _path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for key, val in raw.items():
        doc = str(key or "").strip().lower()
        title = str(val or "").strip()
        if _DOC_RE.fullmatch(doc) and title:
            out[doc] = title[:240]
    return out


def all_labels() -> dict[str, str]:
    return _load()


def get_label(document: str) -> str | None:
    doc = (document or "").strip().lower()
    if not _DOC_RE.fullmatch(doc):
        return None
    return _load().get(doc)


def set_label(document: str, title: str) -> None:
    doc = (document or "").strip().lower()
    title = str(title or "").strip()[:240]
    if not _DOC_RE.fullmatch(doc) or not title:
        raise ValueError("document and title required")
    data = _load()
    data[doc] = title
    atomic_write_json(_path(), data)