"""Per-user library size cap enforcement."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from pathlib import Path

from . import accounts
from . import jobs
from . import user_paths
from .download_reserve import DEFAULT_UNKNOWN_DOWNLOAD_RESERVE
from .staging import staging_dir

_lock_guard = threading.Lock()
_user_locks: dict[str, threading.Lock] = {}


def _lock_for(username: str) -> threading.Lock:
    name = str(username or "").strip()
    with _lock_guard:
        lock = _user_locks.get(name)
        if lock is None:
            lock = threading.Lock()
            _user_locks[name] = lock
        return lock


@contextmanager
def storage_transaction(username: str | None = None):
    """Serialize quota check + write for one account."""
    name = username or user_paths.current_user()
    with _lock_for(name):
        yield name


def dir_bytes(root: Path) -> int:
    total = 0
    if not root.is_dir():
        return 0
    for path in root.rglob("*"):
        if path.is_file():
            total += path.stat().st_size
    return total


def _job_pending_fetch_bytes(job: dict) -> int:
    sid = str(job.get("staging_id") or job.get("id") or "").strip()
    on_disk = 0
    if sid:
        try:
            on_disk = dir_bytes(staging_dir(sid))
        except ValueError:
            on_disk = 0
    if on_disk > 0:
        return on_disk
    try:
        reserved = int(job.get("quota_reserve_bytes") or 0)
    except (TypeError, ValueError):
        reserved = 0
    return reserved if reserved > 0 else DEFAULT_UNKNOWN_DOWNLOAD_RESERVE


def pending_fetch_bytes(username: str, *, exclude_job_id: str | None = None) -> int:
    """Staging on disk + declared reserves for queued/running download jobs."""
    owner = str(username or "").strip()
    if not owner:
        return 0
    skip = str(exclude_job_id or "").strip()
    total = 0
    seen_staging: set[str] = set()
    for job in jobs.list_jobs():
        if str(job.get("type") or "") != "download":
            continue
        if job.get("state") not in jobs.QUEUE_ACTIVE:
            continue
        if str(job.get("owner") or "").strip() != owner:
            continue
        jid = str(job.get("id") or "")
        if skip and jid == skip:
            continue
        sid = str(job.get("staging_id") or job.get("id") or "").strip()
        if sid and sid in seen_staging:
            continue
        if sid:
            seen_staging.add(sid)
        total += _job_pending_fetch_bytes(job)
    return total


def library_usage_for(username: str) -> dict:
    from . import import_session

    cap = accounts.quota_bytes(username)
    used = dir_bytes(user_paths.library_dir(username))
    used += dir_bytes(user_paths.covers_dir(username))
    used += dir_bytes(user_paths.derived_dir(username))
    import_pending = import_session.reserved_bytes_for(username)
    fetch_pending = pending_fetch_bytes(username)
    used += import_pending
    used += fetch_pending
    return {
        "used_bytes": used,
        "import_pending_bytes": import_pending,
        "fetch_pending_bytes": fetch_pending,
        "quota_bytes": cap,
        "remaining_bytes": max(0, cap - used),
        "full": used >= cap,
        "username": username,
    }


def library_usage() -> dict:
    return library_usage_for(user_paths.current_user())


def assert_can_store(extra_bytes: int, username: str | None = None) -> None:
    name = username or user_paths.current_user()
    usage = library_usage_for(name)
    if usage["used_bytes"] + extra_bytes > usage["quota_bytes"]:
        cap_gb = usage["quota_bytes"] / (1024**3)
        raise ValueError(f"Library quota exceeded ({cap_gb:.1f} GB cap for {name})")


def assert_download_can_fit(
    nbytes: int,
    username: str,
    *,
    job_id: str | None = None,
) -> None:
    """Check library + in-flight fetch headroom (excludes job_id's own reservation)."""
    name = str(username or "").strip()
    if not name:
        raise ValueError("Invalid user")
    need = max(0, int(nbytes))
    if need <= 0:
        return
    cap = accounts.quota_bytes(name)
    base = (
        dir_bytes(user_paths.library_dir(name))
        + dir_bytes(user_paths.covers_dir(name))
        + dir_bytes(user_paths.derived_dir(name))
    )
    from . import import_session

    base += import_session.reserved_bytes_for(name)
    base += pending_fetch_bytes(name, exclude_job_id=job_id)
    if base + need > cap:
        cap_gb = cap / (1024**3)
        raise ValueError(f"Library quota exceeded ({cap_gb:.1f} GB cap for {name})")


def remaining_for_download_job(username: str, job: dict) -> int:
    """Headroom for DCC cap: current usage counts this job's staging/reserve."""
    name = str(username or "").strip()
    jid = str(job.get("id") or "")
    usage = library_usage_for(name)
    own = _job_pending_fetch_bytes(job) if jid else 0
    return max(0, int(usage.get("remaining_bytes") or 0) + own)