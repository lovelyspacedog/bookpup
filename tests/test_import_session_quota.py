"""Quota race guard for chunked import session creation."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import lib.accounts as accounts
import lib.core as core
import lib.import_session as import_session
import lib.user_paths as user_paths


class ImportSessionQuotaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.ensure_dirs()
        core.CONFIG_FILE.write_text(
            json.dumps({"username": "alice", "password": "pw", "port": 18478})
        )
        accounts.reload_accounts()
        accounts.update_user("alice", {"quota_bytes": 100})
        user_paths.set_user("alice")

    def tearDown(self) -> None:
        user_paths.set_user(None)
        accounts._cache = None
        self.tmp.cleanup()
        core._config = None

    def test_parallel_create_session_one_rejected(self) -> None:
        part = [{"name": "part-0001.calibre-data", "size": 60}]
        results: list[object] = []
        barrier = threading.Barrier(2)

        def start() -> None:
            user_paths.set_user("alice")
            barrier.wait()
            try:
                results.append(import_session.create_session(part))
            except ValueError as exc:
                results.append(exc)

        t1 = threading.Thread(target=start)
        t2 = threading.Thread(target=start)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        ok = [r for r in results if isinstance(r, dict)]
        errs = [r for r in results if isinstance(r, ValueError)]
        self.assertEqual(len(ok), 1)
        self.assertEqual(len(errs), 1)
        self.assertIn("quota", str(errs[0]).lower())


if __name__ == "__main__":
    unittest.main()