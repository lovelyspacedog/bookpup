"""KOReader document alias linking."""

import json
import tempfile
import unittest
from pathlib import Path

import lib.accounts as accounts
import lib.core as core
from lib import file_digest, import_session, kosync, kosync_link, library, reading, user_paths


class KosyncLinkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        kosync.KOSYNC_STATE = core.CONFIG_DIR / "kosync.json"
        core.ensure_dirs()
        accounts.ACCOUNTS_FILE = core.CONFIG_DIR / "accounts.json"
        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.CONFIG_FILE.write_text(json.dumps({"username": "book", "password": "x", "port": 1}))
        accounts.reload_accounts()
        user_paths.set_user("book")
        lib_dir = user_paths.library_dir()
        lib_dir.mkdir(parents=True, exist_ok=True)
        kennel = lib_dir / "kennel.mobi"
        kennel.write_bytes(b"k" * 8000)
        device = lib_dir / "device.mobi"
        device.write_bytes(b"d" * 8000)
        self.kennel_partial = file_digest.partial_md5(kennel)
        self.device_partial = file_digest.partial_md5(device)
        user_paths.library_index().parent.mkdir(parents=True, exist_ok=True)
        user_paths.library_index().write_text(
            json.dumps(
                {
                    "items": [
                        {
                            "id": "it1",
                            "filename": "kennel.mobi",
                            "format": "mobi",
                            "title": "Test",
                            "source": "registered",
                            "partial_md5": self.kennel_partial,
                        }
                    ]
                }
            )
        )
        kosync._save(
            {
                "documents": {
                    self.device_partial: {
                        "document": self.device_partial,
                        "progress": "0.05",
                        "percentage": 0.05,
                        "device": "Kindle",
                        "device_id": "k1",
                        "timestamp": 99,
                    }
                }
            }
        )

    def tearDown(self) -> None:
        user_paths.set_user(None)
        self.tmp.cleanup()

    def test_link_applies_device_progress(self) -> None:
        out = kosync_link.link_device_document("it1", self.device_partial)
        self.assertTrue(out["progress_applied"])
        row = library.get_item_row("it1")
        self.assertEqual(row.get("kosync_document_id"), self.device_partial)
        self.assertEqual(row.get("partial_md5"), self.kennel_partial)
        self.assertAlmostEqual(float(row.get("koreader_percentage") or 0), 0.05)
        state = reading.get_state("it1")
        self.assertTrue(state.get("device_synced"))

    def test_alias_lookup_ignores_catalog_web_zero(self) -> None:
        kosync._save(
            {
                "documents": {
                    self.kennel_partial: {
                        "document": self.kennel_partial,
                        "progress": "epubcfi(/6/2)",
                        "percentage": 0.0,
                        "device": "BookPup web",
                        "device_id": "bookpup-web",
                        "timestamp": 9,
                    },
                    self.device_partial: {
                        "document": self.device_partial,
                        "progress": "0.12",
                        "percentage": 0.12,
                        "device": "Kindle",
                        "device_id": "k1",
                        "timestamp": 10,
                    },
                }
            }
        )
        library.set_kosync_document_id("it1", self.device_partial)
        reading.set_location(
            "it1",
            {"type": "epub", "flow": "paginated", "cfi": "epubcfi(/6/2)", "percentage": 0},
        )
        state = reading.get_state("it1")
        self.assertEqual((state.get("location") or {}).get("type"), "koreader")
        self.assertAlmostEqual((state.get("location") or {}).get("percentage"), 0.12)

    def test_list_link_candidates_fallback_title(self) -> None:
        kosync._save(
            {
                "documents": {
                    self.device_partial: {
                        "document": self.device_partial,
                        "progress": "0.05",
                        "percentage": 0.071,
                        "device": "KindlePaperWhite3",
                        "device_id": "k1",
                        "timestamp": 99,
                    }
                }
            }
        )
        out = kosync_link.list_link_candidates("it1")
        row = next(r for r in out["candidates"] if r["document"] == self.device_partial)
        self.assertIn("7.1%", row["display_title"])
        self.assertIn("KindlePaperWhite3", row["display_title"])

    def test_list_link_candidates_excludes_catalog(self) -> None:
        out = kosync_link.list_link_candidates("it1")
        docs = {row["document"] for row in out.get("candidates") or []}
        self.assertIn(self.device_partial, docs)
        self.assertNotIn(self.kennel_partial, docs)
        row = next(r for r in out["candidates"] if r["document"] == self.device_partial)
        self.assertAlmostEqual(row["percentage"], 0.05)

    def test_chunked_session_link(self) -> None:
        device = user_paths.library_dir() / "device.mobi"
        sess = import_session.create_session(
            [{"name": "device.mobi", "size": device.stat().st_size}],
            kind="kosync_link",
            item_id="it1",
        )
        sid = sess["session_id"]
        data = device.read_bytes()
        import_session.write_chunk(sid, "device.mobi", 0, data)
        out = import_session.finish_session(sid)
        self.assertEqual(out["computed_partial_md5"], self.device_partial)
        self.assertTrue(out["progress_applied"])


if __name__ == "__main__":
    unittest.main()