#!/usr/bin/env python3
"""Add description fields to static/data/dig-bestsellers.json (operator maint)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import dig_picks  # noqa: E402

BESTSELLERS = dig_picks.BESTSELLERS_PATH


def main() -> int:
    if not BESTSELLERS.is_file():
        print(f"missing {BESTSELLERS}", file=sys.stderr)
        return 1
    data = json.loads(BESTSELLERS.read_text(encoding="utf-8"))
    rows = data.get("items") or []
    if not rows:
        print("no items", file=sys.stderr)
        return 1
    dig_picks.enrich_bestseller_descriptions(rows, max_lookups=len(rows))
    got = sum(1 for r in rows if r.get("description"))
    BESTSELLERS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {got}/{len(rows)} descriptions → {BESTSELLERS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())