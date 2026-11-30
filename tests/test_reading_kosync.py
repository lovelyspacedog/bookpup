"""Kennel reader ↔ kosync bridge."""

import json
import tempfile
import unittest
from pathlib import Path

import lib.accounts as accounts
import lib.core as core
from lib import kosync, library, reading, user_paths


class ReadingKosyncTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        accounts.ACCOUNTS_FILE = core.CONFIG_DIR / "accounts.json"
        kosync.KOSYNC_STATE = core.CONFIG_DIR / "kosync.json"
        core.ensure_dirs()
        core.CONFIG_FILE.write_text(
            json.dumps({"username": "book", "password": "secret123", "port": 18478})
        )
        accounts.reload_accounts()
        user_paths.set_user("book")

        lib_dir = user_paths.library_dir()
        lib_dir.mkdir(parents=True, exist_ok=True)
        book = lib_dir / "sample.epub"
        book.write_bytes(b"x" * 5000)
        from lib import file_digest

        partial = file_digest.partial_md5(book)
        idx = {
            "items": [
                {
                    "id": "it1",
                    "filename": "sample.epub",
                    "format": "epub",
                    "title": "Sample",
                    "source": "registered",
                    "partial_md5": partial,
                }
            ]
        }
        user_paths.library_index().parent.mkdir(parents=True, exist_ok=True)
        user_paths.library_index().write_text(json.dumps(idx))

    def tearDown(self) -> None:
        user_paths.set_user(None)
        accounts._cache = None
        self.tmp.cleanup()

    def test_location_for_kosync_epub_cfi(self) -> None:
        pct, prog = reading.location_for_kosync(
            {"type": "epub", "cfi": "epubcfi(/6/4)", "percentage": 0.25}
        )
        self.assertAlmostEqual(pct or 0, 0.25)
        self.assertEqual(prog, "epubcfi(/6/4)")

    def test_sync_web_reading_updates_kosync_not_reading_type(self) -> None:
        epub_loc = {"type": "epub", "cfi": "epubcfi(/6/8)", "percentage": 0.42}
        reading.set_location("it1", epub_loc)
        reading.sync_location_to_kosync("it1", epub_loc)
        state = reading.get_state("it1")
        self.assertEqual(state["location"]["type"], "epub")
        self.assertEqual(state["location"]["cfi"], "epubcfi(/6/8)")
        doc = json.loads(kosync.KOSYNC_STATE.read_text())["documents"]
        partial = next(iter(doc))
        self.assertIn(partial, doc)
        self.assertEqual(doc[partial]["progress"], "epubcfi(/6/8)")
        self.assertAlmostEqual(doc[partial]["percentage"], 0.42)


if __name__ == "__main__":
    unittest.main()