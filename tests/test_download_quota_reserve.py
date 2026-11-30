"""In-flight download reservation against per-pup quota."""

from __future__ import annotations

import json
import tempfile
import unittest
import unittest.mock
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import lib.accounts as accounts
import lib.core as core
import lib.jobs as jobs
import lib.quota as quota
import lib.staging as staging_mod
from lib.download_reserve import estimate_download_reserve_bytes
from lib.job_select import _queue_download
from lib.size_hint import parse_size_hint


class DownloadQuotaReserveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.JOBS_DIR = core.CONFIG_DIR / "jobs"
        core.STAGING_DIR = core.CONFIG_DIR / "staging"
        core.ensure_dirs()
        core.CONFIG_FILE.write_text(
            json.dumps({"username": "alice", "password": "pw", "port": 18478})
        )
        accounts.reload_accounts()
        accounts.update_user("alice", {"quota_bytes": 90 * 1024 * 1024})

    def tearDown(self) -> None:
        accounts._cache = None
        self.tmp.cleanup()
        core._config = None

    def test_parse_size_hint(self) -> None:
        self.assertEqual(parse_size_hint("1.5 MB"), int(1.5 * 1024 * 1024))
        self.assertEqual(parse_size_hint("512 KB"), 512 * 1024)

    def test_estimate_from_row(self) -> None:
        row = {"size_hint": "40 MB"}
        self.assertEqual(estimate_download_reserve_bytes(row=row), 40 * 1024 * 1024)

    def test_second_queued_download_rejected(self) -> None:
        row = {"size_hint": "60 MB"}
        reserve = estimate_download_reserve_bytes(row=row)
        with unittest.mock.patch("lib.job_select.worker") as mock_worker:
            mock_worker.enqueue = lambda _jid: None
            _queue_download(
                "alice",
                command="!x test",
                channel="irchighway:ebooks",
                title="a",
                parent_id="p",
                quota_reserve_bytes=reserve,
            )
            with self.assertRaises(ValueError):
                _queue_download(
                    "alice",
                    command="!x test2",
                    channel="irchighway:ebooks",
                    title="b",
                    parent_id="p",
                    quota_reserve_bytes=reserve,
                )

    def test_staging_on_disk_counts_once(self) -> None:
        job = jobs.create_job("download", owner="alice", quota_reserve_bytes=80)
        sid = job["id"]
        base = staging_mod.create_staging(sid)
        (base / "raw.epub").write_bytes(b"x" * 30)
        jobs.save_job({**job, "state": "running", "staging_id": sid})
        on_disk = quota.dir_bytes(staging_mod.staging_dir(sid))
        self.assertGreaterEqual(on_disk, 30)
        self.assertEqual(quota.pending_fetch_bytes("alice"), on_disk)


if __name__ == "__main__":
    unittest.main()