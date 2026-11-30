import tempfile
import unittest
from pathlib import Path

import lib.accounts as accounts
import lib.core as core


class AccountsStudyKeyPublicRowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.ensure_dirs()
        accounts.reload_accounts()
        accounts.create_user("alice", "secret", admin=True)
        accounts.create_user("bob", "secret2")

    def tearDown(self) -> None:
        accounts._cache = None
        self.tmp.cleanup()

    def test_public_row_study_hints(self) -> None:
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "a" * 24})
        row = accounts.get_user("bob")
        pub = accounts.public_row(row, 0)
        self.assertTrue(pub["study_openai_configured"])
        self.assertTrue(str(pub["study_openai_key_hint"]).startswith("…"))

    def test_admin_update_study_fields(self) -> None:
        key = "xai-" + "b" * 24
        out = accounts.update_user("bob", {"study_openai_api_key": key, "study_openai_model": "grok-test"})
        self.assertTrue(out["study_openai_configured"])
        self.assertEqual(study_settings_key("bob"), key)

    def test_admin_clear_study_key(self) -> None:
        accounts.update_user("bob", {"study_openai_api_key": "sk-" + "c" * 24})
        out = accounts.update_user("bob", {"study_openai_api_key": ""})
        self.assertFalse(out["study_openai_configured"])


def study_settings_key(username: str) -> str | None:
    from lib import study_settings

    return study_settings.openai_api_key_for(username)


if __name__ == "__main__":
    unittest.main()