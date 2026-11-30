"""Estimate in-flight fetch bytes for per-pup quota."""

from __future__ import annotations

from typing import Any

from .core import MAX_DCC_RECEIVE_BYTES
from .size_hint import parse_size_hint

# When size is unknown at queue time, reserve a slice of DCC max (not full 512MB each).
DEFAULT_UNKNOWN_DOWNLOAD_RESERVE = 64 * 1024 * 1024


def estimate_download_reserve_bytes(
    *,
    row: dict[str, Any] | None = None,
    soulseek: dict[str, Any] | None = None,
) -> int:
    if soulseek:
        try:
            size = int(soulseek.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if size > 0:
            return min(size, MAX_DCC_RECEIVE_BYTES)
    if row:
        sk = row.get("soulseek")
        if isinstance(sk, dict):
            try:
                size = int(sk.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            if size > 0:
                return min(size, MAX_DCC_RECEIVE_BYTES)
        xd = row.get("xdcc")
        if isinstance(xd, dict):
            for key in ("size_bytes", "size"):
                try:
                    size = int(xd.get(key) or 0)
                except (TypeError, ValueError):
                    size = 0
                if size > 0:
                    return min(size, MAX_DCC_RECEIVE_BYTES)
        hint = parse_size_hint(row.get("size_hint"))
        if hint > 0:
            return min(hint, MAX_DCC_RECEIVE_BYTES)
    return min(DEFAULT_UNKNOWN_DOWNLOAD_RESERVE, MAX_DCC_RECEIVE_BYTES)