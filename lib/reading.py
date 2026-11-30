"""Per-book reading position and bookmarks (server-side)."""

from __future__ import annotations

import json
import secrets
import time
from pathlib import Path
from typing import Any

from .core import ensure_dirs
from . import user_paths
from .json_atomic import atomic_write_json
from .shared_library import shared_storage_key


def _load() -> dict:
    return _load_for_user(None)


def _load_for_user(username: str | None) -> dict:
    ensure_dirs()
    path = user_paths.reading_state(username)
    if not path.is_file():
        return {"items": {}}
    return json.loads(path.read_text())


_DONE_FRACTION = 0.97

_KOSYNC_PUSH_FORMATS = frozenset(
    {"epub", "mobi", "azw3", "azw", "prc", "pdf", "fb2", "lit", "chm", "rtf", "djvu"}
)


def _normalize_koreader_fraction(value: float | None) -> float | None:
    if value is None:
        return None
    try:
        frac = float(value)
    except (TypeError, ValueError):
        return None
    if frac > 1.0001:
        frac = frac / 100.0
    return max(0.0, min(1.0, frac))


def location_for_kosync(loc: dict[str, Any] | None) -> tuple[float | None, str | None]:
    """Map in-browser reading location to KOReader kosync (percentage, progress)."""
    if not loc or not isinstance(loc, dict):
        return None, None
    typ = str(loc.get("type") or "")
    if typ == "koreader":
        prog = str(loc.get("progress") or "").strip() or None
        return _normalize_koreader_fraction(loc.get("percentage")), prog
    if typ == "epub":
        pct: float | None = None
        raw_pct = loc.get("percentage")
        if isinstance(raw_pct, dict) and raw_pct.get("start") is not None:
            pct = _normalize_koreader_fraction(raw_pct["start"])
        elif isinstance(raw_pct, (int, float)):
            pct = _normalize_koreader_fraction(float(raw_pct))
        if pct is None and loc.get("scroll") is not None:
            pct = _normalize_koreader_fraction(float(loc["scroll"]))
        cfi = str(loc.get("cfi") or "").strip()
        if cfi:
            return pct, cfi
        if pct is not None:
            return pct, f"{pct:.6f}"
        return None, None
    if typ == "pdf" and loc.get("page") is not None:
        try:
            page = int(loc["page"])
        except (TypeError, ValueError):
            return None, None
        total = loc.get("page_count") or loc.get("pages")
        pct = None
        if total:
            try:
                pct = max(0.0, min(1.0, (float(page) - 1) / float(total)))
            except (TypeError, ValueError):
                pct = None
        return pct, str(page)
    return None, None


def _effective_kosync_document(item_id: str) -> str | None:
    from . import library

    row = library.get_item_row(item_id)
    alias = str(row.get("kosync_document_id") or "").lower()
    partial = str(row.get("partial_md5") or "").lower()
    if alias:
        return alias
    return partial or None


def kosync_baseline_conflict(
    item_id: str,
    baseline: dict[str, Any] | None,
    loc: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """KOReader moved on the device since Kennel reader opened — block kosync overwrite."""
    if not baseline or not isinstance(baseline, dict):
        return None
    document = str(baseline.get("document") or "").lower()
    if not document or len(document) != 32:
        doc = _effective_kosync_document(item_id)
        if not doc:
            return None
        document = doc
    base_dev = str(baseline.get("device") or "").lower()
    if base_dev.startswith("bookpup"):
        return None
    from . import kosync

    _, current = kosync.get_progress(document)
    if not current:
        return None
    cur_dev = str(current.get("device") or "").lower()
    if cur_dev.startswith("bookpup"):
        return None
    base_ts = int(baseline.get("timestamp") or 0)
    cur_ts = int(current.get("timestamp") or 0)
    if cur_ts < 10_000_000_000:
        cur_ts *= 1000
    if base_ts and base_ts < 10_000_000_000:
        base_ts *= 1000
    base_pct = _normalize_koreader_fraction(baseline.get("percentage"))
    cur_pct = _normalize_koreader_fraction(current.get("percentage"))
    changed = False
    if base_ts and cur_ts > base_ts + 500:
        changed = True
    if (
        base_pct is not None
        and cur_pct is not None
        and abs(cur_pct - base_pct) > 0.005
    ):
        changed = True
    if not changed:
        return None
    incoming_pct, _ = location_for_kosync(loc)
    return {
        "document": document,
        "device": current.get("device"),
        "device_percentage": cur_pct,
        "baseline_percentage": base_pct,
        "kennel_percentage": incoming_pct,
        "timestamp": cur_ts,
    }


def sync_location_to_kosync(
    item_id: str, loc: dict[str, Any] | None, *, force: bool = False
) -> None:
    """Push Kennel reader progress to kosync without replacing stored CFI/scroll."""
    if not loc:
        return
    from . import kosync, library

    row = library.get_item_row(item_id)
    if not row or not library.is_registered(row):
        return
    fmt = library._norm_format(str(row.get("format") or ""))
    if fmt not in _KOSYNC_PUSH_FORMATS:
        return
    percentage, progress = location_for_kosync(loc)
    if percentage is None and not progress:
        return
    if percentage is not None and percentage <= 0.001 and fmt in {
        "mobi",
        "azw3",
        "azw",
        "prc",
        "fb2",
        "lit",
        "chm",
        "rtf",
        "djvu",
    }:
        return
    kosync.sync_reading_to_document(
        item_id,
        percentage=percentage,
        progress=progress,
        device="BookPup web",
        force=force,
    )


def _fraction_from_location(loc: dict[str, Any] | None) -> float | None:
    if not loc or not isinstance(loc, dict):
        return None
    typ = str(loc.get("type") or "")
    if typ == "epub":
        if loc.get("flow") == "scrolled":
            scroll = loc.get("scroll")
            if scroll is not None:
                return float(scroll)
        pct = loc.get("percentage")
        if pct is not None:
            if isinstance(pct, dict) and pct.get("start") is not None:
                return float(pct["start"])
            return float(pct)
        return None
    if typ in ("txt", "md", "html") and loc.get("scroll") is not None:
        return float(loc["scroll"])
    if typ == "pdf":
        page = loc.get("page")
        total = loc.get("page_count") or loc.get("pages")
        if page is not None and total:
            try:
                return max(0.0, min(1.0, (float(page) - 1) / float(total)))
            except (TypeError, ValueError):
                pass
        return None
    if typ in ("cbz", "cbr", "cb7", "comic"):
        page = loc.get("page")
        total = loc.get("pages")
        if page is not None and total:
            try:
                return max(0.0, min(1.0, float(page) / max(1.0, float(total) - 1)))
            except (TypeError, ValueError):
                pass
        return None
    if typ == "koreader" and loc.get("percentage") is not None:
        return float(loc["percentage"])
    return None


def _progress_label(loc: dict[str, Any] | None) -> str | None:
    if not loc or not isinstance(loc, dict):
        return None
    frac = _fraction_from_location(loc)
    if frac is not None:
        return f"{round(frac * 100)}%"
    typ = str(loc.get("type") or "")
    if typ == "pdf" and loc.get("page"):
        return f"p.{loc['page']}"
    if typ in ("cbz", "cbr", "cb7", "comic") and loc.get("page") is not None:
        return f"p.{int(loc['page']) + 1}"
    return "Started"


def _in_progress_from_location(loc: dict[str, Any] | None) -> bool:
    if not loc:
        return False
    frac = _fraction_from_location(loc)
    if frac is not None:
        return frac < _DONE_FRACTION
    return True


def _row_catalog_summary(row: dict[str, Any]) -> dict[str, Any]:
    loc = row.get("location")
    if not loc:
        return {}
    updated = row.get("updated_at")
    frac = _fraction_from_location(loc) if isinstance(loc, dict) else None
    pct = round(frac * 100) if frac is not None else None
    return {
        "updated_at": updated,
        "progress_pct": pct,
        "progress_label": _progress_label(loc if isinstance(loc, dict) else None),
        "in_progress": _in_progress_from_location(loc if isinstance(loc, dict) else None),
    }


def catalog_summaries(
    viewer: str,
    item_ids: list[str],
    *,
    shared_catalog_owner: str | None = None,
) -> dict[str, dict[str, Any]]:
    if not viewer or not item_ids:
        return {}
    data = _load_for_user(viewer)
    items = data.get("items") or {}
    out: dict[str, dict[str, Any]] = {}
    for iid in item_ids:
        if not iid:
            continue
        key = shared_storage_key(iid, shared_catalog_owner)
        row = items.get(key) or {}
        summary = _row_catalog_summary(row)
        if summary:
            out[iid] = summary
    return out


def _save(data: dict) -> None:
    path = user_paths.reading_state()
    atomic_write_json(path, data)


def _catalog_needs_converted_view(item_id: str) -> bool:
    from .convert import VIEW_CALIBRE_CONVERT, VIEW_MOBILE_CONVERT, item_format

    try:
        fmt = item_format(item_id)
    except KeyError:
        return False
    return fmt in VIEW_MOBILE_CONVERT or fmt in VIEW_CALIBRE_CONVERT


def _effective_resume_location(
    item_id: str,
    stored: dict[str, Any] | None,
    kosync_row: dict[str, Any] | None,
    *,
    converted: bool,
) -> dict[str, Any] | None:
    if not converted:
        return stored if isinstance(stored, dict) else None
    device = str((kosync_row or {}).get("device") or "").lower()
    ko_pct = _normalize_koreader_fraction((kosync_row or {}).get("percentage"))
    if (
        ko_pct is not None
        and ko_pct > 0.001
        and device
        and not device.startswith("bookpup")
    ):
        return {
            "type": "koreader",
            "percentage": ko_pct,
            "progress": str((kosync_row or {}).get("progress") or ""),
        }
    if isinstance(stored, dict) and stored.get("type") == "epub":
        pct = stored.get("percentage")
        try:
            bad = float(pct or 0) <= 0.001
        except (TypeError, ValueError):
            bad = True
        if bad and stored.get("cfi"):
            return {
                "type": "koreader",
                "percentage": _normalize_koreader_fraction(
                    (kosync_row or {}).get("percentage")
                )
                or 0.0,
                "progress": str((kosync_row or {}).get("progress") or stored.get("cfi") or ""),
            }
    return stored if isinstance(stored, dict) else None


def _resume_with_linked_alias(
    location: dict[str, Any] | None,
    kosync_row: dict[str, Any] | None,
    lib_row: dict[str, Any],
) -> dict[str, Any] | None:
    """Device fingerprint differs from Kennel bytes — never resume from catalog kosync or web CFI."""
    dev = str((kosync_row or {}).get("device") or lib_row.get("koreader_device") or "").lower()
    ko_pct = _normalize_koreader_fraction((kosync_row or {}).get("percentage"))
    lib_pct = _normalize_koreader_fraction(lib_row.get("koreader_percentage"))
    use_pct: float | None = None
    use_prog: str | None = None
    if ko_pct is not None and ko_pct > 0.001 and dev and not dev.startswith("bookpup"):
        use_pct = ko_pct
        use_prog = str((kosync_row or {}).get("progress") or "")
    elif lib_pct is not None and lib_pct > 0.001 and dev and not dev.startswith("bookpup"):
        use_pct = lib_pct
        use_prog = str(lib_row.get("koreader_progress") or "")
    if use_pct is not None:
        return {"type": "koreader", "percentage": use_pct, "progress": use_prog or ""}
    # Stale Kennel-web % must not beat a linked device fingerprint (even if kosync was clobbered earlier).
    if isinstance(location, dict) and location.get("type") == "koreader":
        lib_dev = str(lib_row.get("koreader_device") or "").lower()
        if lib_dev.startswith("bookpup"):
            ko_dev = str((kosync_row or {}).get("device") or "").lower()
            if ko_dev.startswith("bookpup"):
                return {"type": "koreader", "percentage": 0.0, "progress": ""}
            if ko_pct is not None and ko_pct > 0.001 and not ko_dev.startswith("bookpup"):
                return {
                    "type": "koreader",
                    "percentage": ko_pct,
                    "progress": str((kosync_row or {}).get("progress") or ""),
                }
    if isinstance(location, dict) and location.get("type") == "epub":
        try:
            bad = float(location.get("percentage") or 0) <= 0.001
        except (TypeError, ValueError):
            bad = True
        if bad:
            return {"type": "koreader", "percentage": 0.0, "progress": ""}
    return location if isinstance(location, dict) else None


def get_state(item_id: str, *, shared_owner: str | None = None) -> dict:
    from . import kosync, library

    key = shared_storage_key(item_id, shared_owner)
    data = _load()
    row = (data.get("items") or {}).get(key) or {}
    stored = row.get("location")
    converted = _catalog_needs_converted_view(item_id)
    lib_row = library.get_item_row(item_id)
    partial = str(lib_row.get("partial_md5") or "").lower()
    alias = str(lib_row.get("kosync_document_id") or "").lower()
    kosync_row: dict[str, Any] | None = None
    if alias:
        _, kosync_row = kosync.get_progress(alias)
    elif partial:
        _, kosync_row = kosync.get_progress(partial)
    location = _effective_resume_location(
        item_id, stored, kosync_row, converted=converted
    )
    if converted and alias:
        location = _resume_with_linked_alias(location, kosync_row, lib_row)
    sync_ok = bool(
        kosync_row
        and not str(kosync_row.get("device") or "").lower().startswith("bookpup")
        and _normalize_koreader_fraction(kosync_row.get("percentage")) is not None
        and (_normalize_koreader_fraction(kosync_row.get("percentage")) or 0) > 0.001
    )
    if (
        sync_ok
        and converted
        and alias
        and isinstance(location, dict)
        and location.get("type") == "koreader"
        and isinstance(stored, dict)
    ):
        lib_dev = str(lib_row.get("koreader_device") or "").lower()
        stored_pct = _normalize_koreader_fraction(stored.get("percentage"))
        eff_pct = _normalize_koreader_fraction(location.get("percentage"))
        if lib_dev.startswith("bookpup") and stored_pct is not None and eff_pct is not None:
            if abs(stored_pct - eff_pct) > 0.03:
                set_location(item_id, location, shared_owner=shared_owner)
                if kosync_row:
                    ts = int(kosync_row.get("timestamp") or 0)
                    if ts > 10_000_000_000:
                        ts = int(ts / 1000)
                    library.apply_koreader_progress(
                        item_id,
                        progress=str(location.get("progress") or ""),
                        percentage=eff_pct,
                        device=str(kosync_row.get("device") or "KOReader"),
                        device_id=str(kosync_row.get("device_id") or ""),
                        synced_at=ts or int(time.time()),
                        document_id=alias,
                        update_reading_state=False,
                    )
    return {
        "item_id": item_id,
        "location": location,
        "updated_at": row.get("updated_at"),
        "bookmarks": list(row.get("bookmarks") or []),
        "kosync": kosync_row,
        "sync_fingerprint": partial or None,
        "kosync_document_id": alias or None,
        "device_synced": sync_ok,
    }


def set_location(
    item_id: str, location: dict[str, Any] | None, *, shared_owner: str | None = None
) -> dict:
    if not item_id:
        raise ValueError("item_id required")
    key = shared_storage_key(item_id, shared_owner)
    data = _load()
    items = data.setdefault("items", {})
    row = items.setdefault(key, {"bookmarks": []})
    row["location"] = location
    row["updated_at"] = time.time()
    _save(data)
    return get_state(item_id, shared_owner=shared_owner)


def add_bookmark(
    item_id: str,
    label: str,
    location: dict[str, Any],
    *,
    shared_owner: str | None = None,
) -> dict:
    if not location:
        raise ValueError("location required")
    label = (label or "Bookmark").strip()[:120] or "Bookmark"
    key = shared_storage_key(item_id, shared_owner)
    data = _load()
    items = data.setdefault("items", {})
    row = items.setdefault(key, {"bookmarks": []})
    marks = row.setdefault("bookmarks", [])
    mark = {
        "id": secrets.token_urlsafe(8),
        "label": label,
        "location": location,
        "created_at": time.time(),
    }
    marks.append(mark)
    _save(data)
    return mark


def delete_bookmark(
    item_id: str, bookmark_id: str, *, shared_owner: str | None = None
) -> None:
    key = shared_storage_key(item_id, shared_owner)
    data = _load()
    items = data.get("items") or {}
    row = items.get(key)
    if not row:
        raise KeyError(bookmark_id)
    marks = row.get("bookmarks") or []
    kept = [m for m in marks if m.get("id") != bookmark_id]
    if len(kept) == len(marks):
        raise KeyError(bookmark_id)
    row["bookmarks"] = kept
    _save(data)


def delete_item_state(item_id: str) -> None:
    data = _load()
    items = data.get("items") or {}
    if item_id in items:
        del items[item_id]
        _save(data)