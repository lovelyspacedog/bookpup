"""Pup guide AI ask."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lib import accounts, core, guide_ai


class GuideAiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.ensure_dirs()
        accounts.reload_accounts()
        accounts.create_user("alice", "secret", admin=True)
        accounts.create_user("bob", "secret2")
        guide_ai.reset_guide_cache_for_tests()

    def tearDown(self) -> None:
        accounts._cache = None
        guide_ai.reset_guide_cache_for_tests()
        self.tmp.cleanup()

    def test_requires_backend(self) -> None:
        with self.assertRaises(PermissionError):
            guide_ai.ask("bob", "What is Sniff?", None, client_key="test:bob")

    def test_guide_ready_with_key(self) -> None:
        self.assertFalse(guide_ai.guide_ready("bob"))
        accounts.update_user(
            "bob",
            {"study_openai_api_key": "sk-" + "a" * 24},
        )
        self.assertTrue(guide_ai.guide_ready("bob"))

    def test_guide_ready_with_ollama_flag(self) -> None:
        cfg = json.loads(core.CONFIG_FILE.read_text())
        cfg["ollama_enabled"] = True
        core.CONFIG_FILE.write_text(json.dumps(cfg))
        self.assertTrue(guide_ai.guide_ready("bob"))

    def test_question_required(self) -> None:
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "b" * 24})
        with self.assertRaises(ValueError):
            guide_ai.ask("bob", "   ", None, client_key="test:bob")


if __name__ == "__main__":
    unittest.main()