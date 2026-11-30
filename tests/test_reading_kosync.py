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


    def test_mobi_koreader_location_uses_percentage_not_epub_cfi(self) -> None:
        row = {"format": "mobi"}
        loc = library._reading_location_from_koreader(
            row,
            progress="epubcfi(/6/2!/4/8)",
            percentage=0.12,
        )
        self.assertEqual(loc["type"], "koreader")
        self.assertAlmostEqual(loc["percentage"], 0.12)

    def test_kosync_baseline_conflict_when_device_moves(self) -> None:
        from lib import file_digest

        lib_dir = user_paths.library_dir()
        book = lib_dir / "mobi.mobi"
        book.write_bytes(b"z" * 5000)
        real_partial = file_digest.partial_md5(book)
        idx = json.loads(user_paths.library_index().read_text())
        idx["items"][0]["filename"] = "mobi.mobi"
        idx["items"][0]["format"] = "mobi"
        idx["items"][0]["partial_md5"] = real_partial
        user_paths.library_index().write_text(json.dumps(idx))
        with kosync._lock:
            kosync._save(
                {
                    "documents": {
                        real_partial: {
                            "document": real_partial,
                            "progress": "0.20",
                            "percentage": 0.2,
                            "device": "Kindle",
                            "device_id": "k1",
                            "timestamp": 1_000_000,
                        }
                    }
                }
            )
        baseline = {
            "document": real_partial,
            "percentage": 0.2,
            "timestamp": 1_000_000,
            "device": "Kindle",
        }
        conflict = reading.kosync_baseline_conflict(
            "it1",
            baseline,
            {"type": "koreader", "percentage": 0.22, "progress": "0.22"},
        )
        self.assertIsNotNone(conflict)
        self.assertAlmostEqual(conflict["device_percentage"], 0.2)
        with kosync._lock:
            data = kosync._load()
            data["documents"][real_partial]["percentage"] = 0.35
            data["documents"][real_partial]["timestamp"] = 2_000_000
            kosync._save(data)
        conflict = reading.kosync_baseline_conflict(
            "it1",
            baseline,
            {"type": "koreader", "percentage": 0.22, "progress": "0.22"},
        )
        self.assertIsNotNone(conflict)
        self.assertAlmostEqual(conflict["device_percentage"], 0.35)

    def test_web_sync_uses_catalog_partial_when_alias_linked(self) -> None:
        from lib import file_digest

        lib_dir = user_paths.library_dir()
        device = lib_dir / "device.mobi"
        device.write_bytes(b"d" * 8000)
        kennel = lib_dir / "kennel.mobi"
        kennel.write_bytes(b"k" * 8000)
        device_partial = file_digest.partial_md5(device)
        kennel_partial = file_digest.partial_md5(kennel)
        idx = {
            "items": [
                {
                    "id": "it2",
                    "filename": "kennel.mobi",
                    "format": "mobi",
                    "title": "Alias book",
                    "source": "registered",
                    "partial_md5": kennel_partial,
                    "kosync_document_id": device_partial,
                }
            ]
        }
        user_paths.library_index().write_text(json.dumps(idx))
        import time

        recent = int(time.time() * 1000)
        with kosync._lock:
            kosync._save(
                {
                    "documents": {
                        device_partial: {
                            "document": device_partial,
                            "progress": "/p/1",
                            "percentage": 0.07,
                            "device": "Kindle",
                            "device_id": "k1",
                            "timestamp": recent,
                        }
                    }
                }
            )
        reading.sync_location_to_kosync(
            "it2",
            {"type": "koreader", "percentage": 0.77, "progress": "0.77"},
        )
        docs = json.loads(kosync.KOSYNC_STATE.read_text())["documents"]
        self.assertAlmostEqual(docs[device_partial]["percentage"], 0.07)
        self.assertEqual(docs[device_partial]["device"], "Kindle")
        self.assertIn(kennel_partial, docs)
        self.assertAlmostEqual(float(docs[kennel_partial]["percentage"]), 0.77)

    def test_get_state_repairs_stale_web_reading_from_device_kosync(self) -> None:
        from lib import file_digest

        lib_dir = user_paths.library_dir()
        device = lib_dir / "device.mobi"
        device.write_bytes(b"d" * 8000)
        kennel = lib_dir / "kennel.mobi"
        kennel.write_bytes(b"k" * 8000)
        device_partial = file_digest.partial_md5(device)
        kennel_partial = file_digest.partial_md5(kennel)
        idx = {
            "items": [
                {
                    "id": "it2",
                    "filename": "kennel.mobi",
                    "format": "mobi",
                    "title": "Alias book",
                    "source": "registered",
                    "partial_md5": kennel_partial,
                    "kosync_document_id": device_partial,
                    "koreader_percentage": 0.53,
                    "koreader_device": "BookPup web",
                }
            ]
        }
        user_paths.library_index().write_text(json.dumps(idx))
        import time

        with kosync._lock:
            kosync._save(
                {
                    "documents": {
                        device_partial: {
                            "document": device_partial,
                            "progress": "/p/1",
                            "percentage": 0.07,
                            "device": "Kindle",
                            "device_id": "k1",
                            "timestamp": int(time.time() * 1000),
                        }
                    }
                }
            )
        reading.set_location(
            "it2",
            {"type": "koreader", "percentage": 0.53, "progress": "0.53"},
        )
        state = reading.get_state("it2")
        self.assertAlmostEqual(state["location"]["percentage"], 0.07)
        self.assertTrue(state["device_synced"])
        row = json.loads(user_paths.library_index().read_text())["items"][0]
        self.assertAlmostEqual(float(row.get("koreader_percentage") or 0), 0.07)
        self.assertEqual(row.get("koreader_device"), "Kindle")

    def test_web_sync_does_not_zero_device_kosync(self) -> None:
        partial = "a" * 32
        with kosync._lock:
            kosync._save(
                {
                    "documents": {
                        partial: {
                            "document": partial,
                            "progress": "epubcfi(/6/4)",
                            "percentage": 0.25,
                            "device": "Kobo",
                            "device_id": "dev",
                            "timestamp": 1,
                        }
                    }
                }
            )
        from lib import file_digest

        lib_dir = user_paths.library_dir()
        book = lib_dir / "mobi.mobi"
        book.write_bytes(b"y" * 5000)
        real_partial = file_digest.partial_md5(book)
        idx = json.loads(user_paths.library_index().read_text())
        idx["items"][0]["filename"] = "mobi.mobi"
        idx["items"][0]["format"] = "mobi"
        idx["items"][0]["partial_md5"] = real_partial
        user_paths.library_index().write_text(json.dumps(idx))
        with kosync._lock:
            kosync._save(
                {
                    "documents": {
                        real_partial: {
                            "document": real_partial,
                            "progress": "epubcfi(/6/4)",
                            "percentage": 0.25,
                            "device": "Kobo",
                            "device_id": "dev",
                            "timestamp": 1,
                        }
                    }
                }
            )
        reading.sync_location_to_kosync(
            "it1",
            {"type": "epub", "cfi": "epubcfi(/6/2)", "percentage": 0},
        )
        doc = json.loads(kosync.KOSYNC_STATE.read_text())["documents"][real_partial]
        self.assertAlmostEqual(doc["percentage"], 0.25)


if __name__ == "__main__":
    unittest.main()