"""Parse human-readable size strings from sniff results."""

from __future__ import annotations

import re

_SIZE_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*([KMGT]?B|bytes?)\s*$",
    re.I,
)


def parse_size_hint(raw: object) -> int:
    if raw is None:
        return 0
    if isinstance(raw, (int, float)):
        try:
            n = int(raw)
        except (TypeError, ValueError):
            return 0
        return max(0, n)
    text = str(raw).strip().upper().replace("BYTES", "B")
    if not text:
        return 0
    m = _SIZE_RE.match(text)
    if not m:
        return 0
    try:
        num = float(m.group(1))
    except ValueError:
        return 0
    unit = m.group(2).upper()
    if unit == "BYTE":
        unit = "B"
    scale = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3, "TB": 1024**4}
    mult = scale.get(unit, 0)
    if mult <= 0:
        return 0
    return max(0, int(num * mult))