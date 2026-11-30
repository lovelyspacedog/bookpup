"""Maintenance mode when many deploys land in a short window (rolling 30 minutes)."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from . import core
from .json_atomic import atomic_write_json

_lock = threading.Lock()
_events: list[dict] = []
_loaded = False

WINDOW_SECONDS = 30 * 60
THRESHOLD = 3
_EVENTS_FILE = core.CONFIG_DIR / "deploy_rollout.json"
MESSAGE = (
    "BookPup is getting updates right now. The server may restart often, "
    "so you might be signed out or disconnected until shipping slows down. "
    "Thanks for waiting — normal reading and sniffing will be back soon."
)


def _prune(now: float) -> list[dict]:
    cutoff = now - WINDOW_SECONDS
    return [e for e in _events if float(e.get("ts") or 0) >= cutoff]


def _persist_unlocked() -> None:
    core.ensure_dirs()
    atomic_write_json(_EVENTS_FILE, {"version": 1, "events": list(_events)})
    try:
        os.chmod(_EVENTS_FILE, 0o600)
    except OSError:
        pass


def _load_unlocked(now: float) -> None:
    global _loaded
    _events.clear()
    path = _EVENTS_FILE
    if path.is_file():
        try:
            raw = json.loads(path.read_text())
            rows = raw.get("events") if isinstance(raw, dict) else []
            if isinstance(rows, list):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    try:
                        ts = float(row.get("ts"))
                    except (TypeError, ValueError):
                        continue
                    commit = str(row.get("commit") or "").strip()
                    _events.append({"ts": ts, "commit": commit})
        except (json.JSONDecodeError, OSError, TypeError, ValueError):
            _events.clear()
    _events[:] = _prune(now)
    _loaded = True


def _ensure_loaded(now: float | None = None) -> float:
    ts = time.time() if now is None else float(now)
    with _lock:
        if not _loaded:
            _load_unlocked(ts)
        else:
            _events[:] = _prune(ts)
    return ts


def record_deploy_commits(shas: list[str], *, now: float | None = None) -> int:
    """Record commit(s) shipped on one deploy; returns events in the rolling window."""
    ts = _ensure_loaded(now)
    cleaned = [str(s).strip() for s in shas if str(s).strip()]
    if not cleaned:
        cleaned = [""]
    with _lock:
        for commit in cleaned:
            _events.append({"ts": ts, "commit": commit})
        _events[:] = _prune(ts)
        _persist_unlocked()
        return len(_events)


def is_maintenance_active(*, now: float | None = None) -> bool:
    ts = _ensure_loaded(now)
    with _lock:
        return len(_events) >= THRESHOLD


def window_event_count(*, now: float | None = None) -> int:
    ts = _ensure_loaded(now)
    with _lock:
        return len(_events)


def public_fields(*, now: float | None = None) -> dict:
    active = is_maintenance_active(now=now)
    count = window_event_count(now=now)
    payload = {
        "maintenance_mode": active,
        "maintenance_deploys_in_window": count,
        "maintenance_window_minutes": WINDOW_SECONDS // 60,
    }
    if active:
        payload["maintenance_message"] = MESSAGE
    return payload


def reset_for_tests() -> None:
    """Test helper: clear in-memory rollout state."""
    global _loaded
    with _lock:
        _events.clear()
        _loaded = False