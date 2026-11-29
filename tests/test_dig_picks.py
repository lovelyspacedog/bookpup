import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import dig_picks
from lib.metadata_search import normalize_blurb


class DigPicksCatalogTest(unittest.TestCase):
    def test_catalog_empty_warning(self) -> None:
        items, warnings = dig_picks.catalog_picks([])
        self.assertEqual(items, [])
        self.assertIn("catalog_empty", warnings)

    def test_catalog_author_cover(self) -> None:
        rows = [
            {
                "id": "abc",
                "title": "Eragon",
                "authors": "Christopher Paolini",
                "tags": "",
                "series": "",
                "has_cover": True,
            },
        ]
        url = dig_picks._cover_for_author(rows, "Christopher Paolini")
        self.assertEqual(url, "/api/library/abc/cover")

    def test_catalog_author_pick(self) -> None:
        rows = [
            {"title": "Book A", "authors": "Alice Author", "tags": "", "series": ""},
            {"title": "Book B", "authors": "Alice Author", "tags": "", "series": ""},
        ]
        items, _ = dig_picks.catalog_picks(rows)
        self.assertTrue(any("Alice Author" in i["sniff_query"] for i in items))

    def test_in_kennel(self) -> None:
        self.assertTrue(dig_picks.in_kennel("The Hobbit", ["The Hobbit"]))


class DigBestsellersTest(unittest.TestCase):
    def test_merge_bundled_descriptions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bundled = Path(tmp) / "bundled.json"
            bundled.write_text(
                json.dumps(
                    {"items": [{"title": "Alpha", "description": "Bundled blurb"}]}
                ),
                encoding="utf-8",
            )
            live = {"items": [{"title": "Alpha", "authors": "A"}]}
            dig_picks.BESTSELLERS_PATH = bundled
            dig_picks._merge_bundled_descriptions(live)
            self.assertEqual(live["items"][0]["description"], "Bundled blurb")

    def test_bestseller_load_shape(self) -> None:
        items, meta = dig_picks.bestseller_picks([])
        self.assertGreaterEqual(len(items), 1)
        self.assertIn("updated", meta)
        self.assertEqual(items[0]["source"], "bestseller")

    def test_bestseller_preset_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "dig-bestsellers.json"
            path.write_text(
                json.dumps(
                    {
                        "updated": "2026-01-01",
                        "items": [
                            {
                                "title": "Preset Title",
                                "authors": "Ann Author",
                                "description": "Bundled blurb here.",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            dig_picks.BESTSELLERS_PATH = path
            dig_picks.LIVE_BESTSELLERS_PATH = Path(tmp) / "nope.json"
            dig_picks.invalidate_bestsellers_cache()
            items, _ = dig_picks.bestseller_picks([])
            self.assertEqual(items[0].get("description"), "Bundled blurb here.")

    def test_attach_blurb_cache_and_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dig_picks.CACHE_DIR = Path(tmp)
            dig_picks.OL_BLURB_CACHE_PATH = Path(tmp) / "ol_blurbs.json"
            items = [
                {"title": "One", "authors": "A"},
                {"title": "Two", "authors": "B"},
            ]
            calls = {"n": 0}

            def fake_blurb(title, authors=None, isbn=None):
                calls["n"] += 1
                return f"About {title}"

            with mock.patch.object(dig_picks, "fetch_book_blurb", side_effect=fake_blurb):
                dig_picks._attach_pick_blurbs(items, max_lookups=1)
            self.assertEqual(items[0].get("description"), "About One")
            self.assertNotIn("description", items[1])
            self.assertEqual(calls["n"], 1)
            items[1].pop("description", None)
            with mock.patch.object(dig_picks, "fetch_book_blurb", side_effect=fake_blurb):
                dig_picks._attach_pick_blurbs(items, max_lookups=1)
            self.assertEqual(items[1].get("description"), "About Two")
            self.assertEqual(calls["n"], 2)


class DigOpenLibraryTest(unittest.TestCase):
    def test_ol_mock_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dig_picks.CACHE_DIR = Path(tmp)
            registered = [
                {"title": "Owned", "authors": "Test Writer", "tags": "", "series": ""},
            ]

            def fake_search(_t, author, _i):
                if author == "Test Writer":
                    return [
                        {
                            "title": "Brand New Title",
                            "authors": "Test Writer",
                            "cover_url": "",
                        }
                    ]
                return []

            items1, _ = dig_picks.openlibrary_picks(
                registered, ["Owned"], "pup1", search_fn=fake_search
            )
            self.assertEqual(len(items1), 1)
            self.assertEqual(items1[0]["title"], "Brand New Title")

            calls = {"n": 0}

            def counting_search(_t, _a, _i):
                calls["n"] += 1
                return []

            items2, _ = dig_picks.openlibrary_picks(
                registered, ["Owned"], "pup1", search_fn=counting_search
            )
            self.assertEqual(len(items2), 1)
            self.assertEqual(calls["n"], 0)

    def test_ol_cache_version_bump(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dig_picks.CACHE_DIR = Path(tmp)
            path = dig_picks._cache_path("pup1")
            path.write_text(
                json.dumps({"cached_at": 9_999_999_999, "cache_version": 1, "items": []}),
                encoding="utf-8",
            )
            self.assertIsNone(dig_picks._read_ol_cache("pup1"))


class MetadataBlurbTest(unittest.TestCase):
    def test_normalize_strips_html(self) -> None:
        text = normalize_blurb("<p>Hello <b>world</b>.</p>")
        self.assertEqual(text, "Hello world.")


if __name__ == "__main__":
    unittest.main()