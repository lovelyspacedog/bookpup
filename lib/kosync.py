"""KOReader Progress Sync (kosync) compatible storage."""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from typing import Any

from .core import CONFIG_DIR, ensure_dirs
from . import accounts
from . import file_digest
from . import library
from .json_atomic import atomic_write_json

KOSYNC_STATE = CONFIG_DIR / "kosync.json"
KO_JSON = "application/vnd.koreader.v1+json"
_lock = threading.Lock()
MAX_DOCUMENTS = 5000
DOCUMENT_TTL_SECONDS = 90 * 24 * 3600
_DOCUMENT_RE = re.compile(r"^[0-9a-f]{32}$")
_META_KEYS = ("filename", "title", "authors")


def _clip_meta(value: Any, *, limit: int = 240) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    return text[:limit]


def _metadata_from_body(body: dict[str, Any]) -> dict[str, str | None]:
    meta = body.get("metadata")
    if not isinstance(meta, dict):
        return {k: None for k in _META_KEYS}
    return {
        "filename": _clip_meta(meta.get("filename")),
        "title": _clip_meta(meta.get("title")),
        "authors": _clip_meta(meta.get("authors")),
    }


def _merge_document_meta(existing: dict[str, Any] | None, fresh: dict[str, str | None]) -> dict[str, str]:
    prev = existing if isinstance(existing, dict) else {}
    out: dict[str, str] = {}
    for key in _META_KEYS:
        val = fresh.get(key) or prev.get(key)
        clipped = _clip_meta(val)
        if clipped:
            out[key] = clipped
    return out


def set_document_metadata(
    document: str,
    *,
    title: str | None = None,
    filename: str | None = None,
    authors: str | None = None,
) -> None:
    document = (document or "").strip().lower()
    if not _valid_document_id(document):
        return
    fresh = {
        "filename": _clip_meta(filename),
        "title": _clip_meta(title),
        "authors": _clip_meta(authors),
    }
    if not any(fresh.values()):
        return
    with _lock:
        data = _load()
        docs = data.setdefault("documents", {})
        row = docs.get(document)
        if not isinstance(row, dict):
            return
        merged = _merge_document_meta(row, fresh)
        row.update(merged)
        _save(data)


def backfill_titles_from_catalog_links() -> None:
    """Tag kosync rows with catalog titles when a book already has kosync_document_id."""
    with _lock:
        data = _load()
        docs = data.setdefault("documents", {})
        changed = False
        for row in library.list_registered_items():
            doc = str(row.get("kosync_document_id") or "").lower()
            if not doc or not _valid_document_id(doc):
                continue
            entry = docs.get(doc)
            if not isinstance(entry, dict) or entry.get("title"):
                continue
            title = _clip_meta(row.get("title") or row.get("filename"))
            if not title:
                continue
            entry["title"] = title
            authors = _clip_meta(row.get("authors"))
            if authors:
                entry["authors"] = authors
            filename = _clip_meta(row.get("filename"))
            if filename:
                entry["filename"] = filename
            changed = True
        if changed:
            _save(data)


def _load() -> dict:
    ensure_dirs()
    if not KOSYNC_STATE.is_file():
        return {"documents": {}}
    try:
        return json.loads(KOSYNC_STATE.read_text())
    except (json.JSONDecodeError, OSError):
        return {"documents": {}}


def _save(data: dict) -> None:
    ensure_dirs()
    atomic_write_json(KOSYNC_STATE, data)


def _valid_document_id(document: str) -> bool:
    return bool(_DOCUMENT_RE.fullmatch(document))


def _prune_stale_documents(docs: dict) -> None:
    cutoff_ms = int(time.time() * 1000) - DOCUMENT_TTL_SECONDS * 1000
    stale = [
        key
        for key, row in docs.items()
        if not isinstance(row, dict) or int(row.get("timestamp") or 0) < cutoff_ms
    ]
    for key in stale:
        docs.pop(key, None)


def _upsert_document(docs: dict, document: str, row: dict) -> tuple[int, dict] | None:
    is_new = document not in docs
    if is_new:
        _prune_stale_documents(docs)
        if len(docs) >= MAX_DOCUMENTS:
            return 507, {"code": 2005, "message": "Progress store full; try again later"}
    docs[document] = row
    return None


def auth_user(headers: dict[str, str], config: dict) -> str | None:
    user = (headers.get("x-auth-user") or headers.get("X-Auth-User") or "").strip()
    key = (headers.get("x-auth-key") or headers.get("X-Auth-Key") or "").strip().lower()
    if not user or not key:
        return None
    accounts.migrate_legacy()
    row = accounts.get_user(user)
    if not row or not row.get("enabled", True):
        return None
    expected = hashlib.md5(str(row.get("password") or "").encode("utf-8")).hexdigest().lower()
    if key == expected:
        return user
    return None


def unauthorized() -> tuple[int, dict]:
    return 401, {"code": 2001, "message": "Unauthorized"}


def device_progress_rows(*, include_bookpup_web: bool = False) -> list[dict[str, Any]]:
    """Recent kosync rows from e-readers (not Kennel web), newest first."""
    with _lock:
        docs = (_load().get("documents") or {}).copy()
    rows: list[dict[str, Any]] = []
    for document, row in docs.items():
        if not isinstance(row, dict) or not _valid_document_id(document):
            continue
        device = str(row.get("device") or "")
        if not include_bookpup_web and device.lower().startswith("bookpup"):
            continue
        try:
            pct = float(row.get("percentage") or 0)
        except (TypeError, ValueError):
            pct = 0.0
        if pct > 1.0001:
            pct = pct / 100.0
        ts = int(row.get("timestamp") or 0)
        rows.append(
            {
                "document": document,
                "percentage": pct,
                "progress": row.get("progress"),
                "device": device,
                "device_id": row.get("device_id"),
                "timestamp": ts,
                "title": row.get("title"),
                "filename": row.get("filename"),
                "authors": row.get("authors"),
            }
        )
    rows.sort(key=lambda r: int(r.get("timestamp") or 0), reverse=True)
    return rows


def get_progress(document: str) -> tuple[int, dict]:
    document = (document or "").strip().lower()
    if not _valid_document_id(document):
        return 400, {"code": 2002, "message": "Invalid document"}
    with _lock:
        row = (_load().get("documents") or {}).get(document)
    if not row:
        return 200, {}
    out = {
        k: row[k]
        for k in (
            "document",
            "progress",
            "percentage",
            "device",
            "device_id",
            "timestamp",
            "filename",
            "title",
            "authors",
        )
        if k in row
    }
    if "timestamp" in out and out["timestamp"] < 10_000_000_000:
        out["timestamp"] = int(out["timestamp"]) * 1000
    return 200, out


def put_progress(body: dict[str, Any]) -> tuple[int, dict]:
    document = str(body.get("document") or "").strip().lower()
    progress = body.get("progress")
    percentage = body.get("percentage")
    device = body.get("device")
    if not _valid_document_id(document):
        return 400, {"code": 2002, "message": "Invalid document"}
    if progress is None or percentage is None or not device:
        return 400, {"code": 2003, "message": "Invalid fields"}
    try:
        percentage = float(percentage)
    except (TypeError, ValueError):
        return 400, {"code": 2003, "message": "Invalid fields"}
    progress = str(progress)
    device = str(device)[:120]
    device_id = str(body.get("device_id") or "").strip()[:64]
    timestamp = int(time.time() * 1000)
    meta = _metadata_from_body(body)
    with _lock:
        data = _load()
        docs = data.setdefault("documents", {})
        existing = docs.get(document)
        row = {
            "document": document,
            "progress": progress,
            "percentage": percentage,
            "device": device,
            "device_id": device_id,
            "timestamp": timestamp,
            **_merge_document_meta(existing if isinstance(existing, dict) else None, meta),
        }
        denied = _upsert_document(docs, document, row)
        if denied:
            return denied
        _save(data)
    item_id = library.item_id_for_document(document)
    if item_id:
        library.apply_koreader_progress(
            item_id,
            progress=progress,
            percentage=percentage,
            device=device,
            device_id=device_id,
            synced_at=int(timestamp / 1000),
            document_id=document,
        )
    return 200, {"document": document, "timestamp": timestamp}


def sync_reading_to_document(
    item_id: str,
    *,
    percentage: float | None,
    progress: str | None,
    device: str,
    force: bool = False,
) -> None:
    row = library.get_item_row(item_id)
    if not row or not library.is_registered(row):
        return
    path = library.item_path(item_id)
    partial = row.get("partial_md5")
    if not partial:
        partial, fname_md5 = file_digest.partial_md5(path), file_digest.filename_md5(path.name)
        library.set_file_digests(item_id, partial, fname_md5)
    else:
        partial = str(partial)
    alias = str(row.get("kosync_document_id") or "").lower()
    catalog_partial = str(partial).lower()
    # Device fingerprint (alias) is KOReader's key — Kennel web progress uses catalog partial only.
    if device.lower().startswith("bookpup") and alias and alias != catalog_partial:
        document = catalog_partial
    elif alias and alias != catalog_partial:
        document = alias
    else:
        document = catalog_partial
    if percentage is None and progress is None:
        return
    if percentage is None:
        percentage = float(row.get("koreader_percentage") or 0.0)
    if progress is None:
        progress = "0"
    timestamp = int(time.time() * 1000)
    document = document.lower()
    if not _valid_document_id(document):
        return
    row = {
        "document": document,
        "progress": str(progress),
        "percentage": float(percentage),
        "device": device[:120],
        "device_id": "bookpup-web",
        "timestamp": timestamp,
    }
    with _lock:
        data = _load()
        docs = data.setdefault("documents", {})
        existing = docs.get(document)
        if existing and device.lower().startswith("bookpup"):
            try:
                old_pct = float(existing.get("percentage") or 0)
                new_pct = float(percentage)
            except (TypeError, ValueError):
                old_pct = new_pct = 0.0
            old_dev = str(existing.get("device") or "").lower()
            if not old_dev.startswith("bookpup") and new_pct <= 0.001 and old_pct > 0.01:
                return
            if (
                not force
                and not old_dev.startswith("bookpup")
                and old_pct > new_pct + 0.01
            ):
                return
        denied = _upsert_document(docs, document, row)
        if denied:
            return
        _save(data)
    library.apply_koreader_progress(
        item_id,
        progress=str(progress),
        percentage=float(percentage),
        device=device,
        device_id="bookpup-web",
        synced_at=int(timestamp / 1000),
        document_id=document,
        update_reading_state=False,
    )


def create_user(body: dict[str, Any], config: dict) -> tuple[int, dict]:
    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "").strip().lower()
    accounts.migrate_legacy()
    row = accounts.get_user(username)
    if row:
        expected = hashlib.md5(str(row.get("password") or "").encode("utf-8")).hexdigest().lower()
        if password == expected and row.get("enabled", True):
            return 201, {"username": username}
        if password == expected:
            return 401, {"code": 2001, "message": "Unauthorized"}
        return 402, {"code": 2004, "message": "User exists"}
    cfg_user = str(config.get("username") or "book").strip()
    cfg_pass = hashlib.md5(str(config.get("password") or "").encode("utf-8")).hexdigest().lower()
    if username == cfg_user and password == cfg_pass:
        return 201, {"username": username}
    if username == cfg_user:
        return 402, {"code": 2004, "message": "User exists"}
    return 401, {"code": 2001, "message": "Unauthorized"}