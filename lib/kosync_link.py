"""Link Kennel catalog items to KOReader device file fingerprints (kosync)."""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

from . import file_digest, kosync, library

_DOCUMENT_RE = re.compile(r"^[0-9a-f]{32}$")


def normalize_document_id(raw: str | None) -> str | None:
    doc = (raw or "").strip().lower()
    if not doc or not _DOCUMENT_RE.fullmatch(doc):
        return None
    return doc


def partial_md5_from_path(path: Path) -> str:
    return file_digest.partial_md5(path).lower()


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