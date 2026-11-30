"""AI copilot helpers."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lib import accounts, copilot_ai, core, jobs


class CopilotAiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.JOBS_DIR = core.CONFIG_DIR / "jobs"
        core.ensure_dirs()
        accounts.reload_accounts()
        accounts.create_user("alice", "secret", admin=True)
        accounts.create_user("bob", "secret2")

    def tearDown(self) -> None:
        accounts._cache = None
        self.tmp.cleanup()

    def test_copilot_requires_backend(self) -> None:
        with self.assertRaises(PermissionError):
            copilot_ai.suggest_sniff_queries("bob", "Sanderson novel")

    def test_sniff_intent_required(self) -> None:
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "a" * 24})
        with self.assertRaises(ValueError):
            copilot_ai.suggest_sniff_queries("bob", "   ")

    def test_explain_requires_error_job(self) -> None:
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "b" * 24})
        job = jobs.create_job("download", owner="bob", error="timeout", state="done")
        with self.assertRaises(ValueError):
            copilot_ai.explain_fetch_failure("bob", job)

    def test_tag_staged_only_enforced_in_route(self) -> None:
        self.assertFalse(copilot_ai.copilot_ready("bob"))
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "c" * 24})
        self.assertTrue(copilot_ai.copilot_ready("bob"))


if __name__ == "__main__":
    unittest.main()