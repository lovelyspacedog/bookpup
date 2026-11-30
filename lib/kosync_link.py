"""Link Kennel catalog items to KOReader device file fingerprints (kosync)."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

from . import file_digest, kosync, kosync_labels, library

_DOCUMENT_RE = re.compile(r"^[0-9a-f]{32}$")


def normalize_document_id(raw: str | None) -> str | None:
    doc = (raw or "").strip().lower()
    if not doc or not _DOCUMENT_RE.fullmatch(doc):
        return None
    return doc


def partial_md5_from_path(path: Path) -> str:
    return file_digest.partial_md5(path).lower()


def _document_catalog_map() -> dict[str, dict[str, str]]:
    """Map kosync document id → catalog item id/title (if known)."""
    out: dict[str, dict[str, str]] = {}
    for row in library.list_registered_items():
        item_id = str(row.get("id") or "").strip()
        if not item_id:
            continue
        title = str(row.get("title") or row.get("filename") or "Book").strip()
        for key in ("partial_md5", "kosync_document_id"):
            doc = str(row.get(key) or "").lower()
            if doc and _DOCUMENT_RE.fullmatch(doc):
                out[doc] = {"item_id": item_id, "title": title}
    return out


def _fingerprint_title_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for item in library.list_items(prune=False):
        item_id = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        if not title:
            title = Path(str(item.get("filename") or "")).stem or "Book"
        partial = str(item.get("partial_md5") or "").lower()
        if partial and _DOCUMENT_RE.fullmatch(partial):
            index[partial] = title
        alias = str(item.get("kosync_document_id") or "").lower()
        if alias and _DOCUMENT_RE.fullmatch(alias):
            index[alias] = title
        if item_id and not partial:
            try:
                enriched = library.ensure_file_digests(item_id)
            except (KeyError, OSError):
                enriched = item
            partial = str(enriched.get("partial_md5") or "").lower()
            if partial:
                index[partial] = title
    return index


def _fallback_sync_title(sync_row: dict[str, Any], pct: float) -> str:
    fn = str(sync_row.get("filename") or "").strip()
    if fn:
        return Path(fn).stem[:200]
    authors = str(sync_row.get("authors") or "").strip()
    if authors:
        return authors[:120]
    dev = str(sync_row.get("device") or "e-reader").strip()
    pct_s = f"{round(pct * 1000) / 10}%"
    return f"{pct_s} on {dev}"


def list_link_candidates(item_id: str, *, limit: int = 24) -> dict[str, Any]:
    """E-reader progress already on the server — pick the row that matches this book."""
    row = library.get_item_row(item_id)
    if not library.is_registered(row):
        raise ValueError("Only catalogued bones can link KOReader sync")
    kosync.backfill_titles_from_catalog_links()
    catalog_partial = str(row.get("partial_md5") or "").lower()
    linked = str(row.get("kosync_document_id") or "").lower() or None
    doc_map = _document_catalog_map()
    title_hints = _fingerprint_title_index()
    user_labels = kosync_labels.all_labels()
    candidates: list[dict[str, Any]] = []
    missing_titles = 0
    for sync_row in kosync.device_progress_rows():
        doc = str(sync_row.get("document") or "").lower()
        if doc == catalog_partial:
            continue
        pct = float(sync_row.get("percentage") or 0)
        if pct <= 0.0001:
            continue
        mapped = doc_map.get(doc)
        stored_title = str(sync_row.get("title") or "").strip() or None
        label_title = user_labels.get(doc)
        hint_title = title_hints.get(doc)
        mapped_title = mapped["title"] if mapped else None
        has_real_title = bool(stored_title or label_title or hint_title or mapped_title)
        if not has_real_title:
            missing_titles += 1
        fallback = _fallback_sync_title(sync_row, pct)
        entry: dict[str, Any] = {
            "document": doc,
            "percentage": pct,
            "device": sync_row.get("device"),
            "timestamp": sync_row.get("timestamp"),
            "title": stored_title,
            "authors": sync_row.get("authors"),
            "filename": sync_row.get("filename"),
            "hint_title": hint_title if hint_title and hint_title != stored_title else None,
            "user_label": label_title,
            "display_title": stored_title
            or label_title
            or hint_title
            or mapped_title
            or fallback,
            "title_from_device": has_real_title,
            "linked_item_id": None,
            "linked_title": None,
            "suggested": doc == linked,
        }
        if mapped:
            entry["linked_item_id"] = mapped["item_id"]
            entry["linked_title"] = mapped["title"]
        candidates.append(entry)
        if len(candidates) >= max(1, min(limit, 50)):
            break
    return {
        "item_id": item_id,
        "catalog_partial_md5": catalog_partial or None,
        "kosync_document_id": linked,
        "candidates": candidates,
        "missing_device_titles": missing_titles,
        "hint": (
            "Kennel and e-reader fingerprints often differ — that is normal. "
            "Pick the sync row that matches your place on the device, or upload the "
            "exact file the e-reader opens and run Progress sync there."
        ),
    }


def link_device_document(item_id: str, device_document: str) -> dict[str, Any]:
    """Associate item with device's kosync document id; apply stored progress if any."""
    doc = normalize_document_id(device_document)
    if not doc:
        raise ValueError("partial_md5 must be 32 lowercase hex characters (KOReader document id)")
    if not library.is_registered(library.get_item_row(item_id)):
        raise ValueError("Only catalogued bones can link KOReader sync")
    library.ensure_file_digests(item_id)
    row = library.set_kosync_document_id(item_id, doc)
    catalog_partial = str(row.get("partial_md5") or "").lower()
    catalog_title = str(row.get("title") or "").strip() or None
    kosync.set_document_metadata(
        doc,
        title=catalog_title,
        filename=str(row.get("filename") or "").strip() or None,
        authors=str(row.get("authors") or "").strip() or None,
    )
    if catalog_title:
        try:
            kosync_labels.set_label(doc, catalog_title)
        except ValueError:
            pass

    _, kosync_row = kosync.get_progress(doc)
    applied = False
    if kosync_row:
        pct = kosync_row.get("percentage")
        prog = kosync_row.get("progress")
        device = str(kosync_row.get("device") or "KOReader")
        device_id = str(kosync_row.get("device_id") or "")
        ts = int(kosync_row.get("timestamp") or 0)
        if ts > 10_000_000_000:
            ts = int(ts / 1000)
        library.apply_koreader_progress(
            item_id,
            progress=str(prog) if prog is not None else None,
            percentage=float(pct) if pct is not None else None,
            device=device,
            device_id=device_id,
            synced_at=ts or int(__import__("time").time()),
            document_id=doc,
        )
        applied = True
    elif doc != catalog_partial:
        from . import reading

        reading.set_location(
            item_id,
            {"type": "koreader", "percentage": 0.0, "progress": ""},
        )

    from . import reading

    state = reading.get_state(item_id)
    return {
        "ok": True,
        "item_id": item_id,
        "kosync_document_id": row.get("kosync_document_id") or doc,
        "catalog_partial_md5": catalog_partial or None,
        "kosync": kosync_row or {},
        "progress_applied": applied,
        "kosync_progress_found": bool(kosync_row),
        "device_synced": state.get("device_synced"),
        "reading": state,
    }


def link_device_upload(item_id: str, upload_path: Path) -> dict[str, Any]:
    if not upload_path.is_file():
        raise ValueError("Upload missing")
    doc = partial_md5_from_path(upload_path)
    out = link_device_document(item_id, doc)
    out["computed_partial_md5"] = doc
    return out