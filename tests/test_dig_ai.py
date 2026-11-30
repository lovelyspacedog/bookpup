import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lib import dig_ai


class DigAiParseTest(unittest.TestCase):
    def test_parse_json_fence(self) -> None:
        text = '```json\n{"intro": "Hello", "books": [{"title": "Dune", "authors": "Herbert"}]}\n```'
        data = dig_ai._parse_ai_payload(text)
        self.assertEqual(data["intro"], "Hello")

    def test_books_from_payload_skips_owned(self) -> None:
        data = {
            "intro": "- **Sci-fi** lean",
            "books": [
                {"title": "Dune", "authors": "Frank Herbert", "reason": "Classic"},
                {"title": "Dune", "authors": "Frank Herbert", "reason": "Dup"},
            ],
        }
        intro, items = dig_ai._books_from_payload(data, ["Dune"])
        self.assertIn("Sci-fi", intro)
        self.assertEqual(items, [])

    def test_ai_picks_no_key(self) -> None:
        with mock.patch.object(dig_ai.study_settings, "openai_api_key_for", return_value=None):
            items, intro, warnings = dig_ai.ai_picks("pup", [], [])
        self.assertEqual(items, [])
        self.assertEqual(intro, "")
        self.assertEqual(warnings, [])


class DigAiMergeTest(unittest.TestCase):
    def test_merge_dedupes(self) -> None:
        existing = [{"title": "Alpha", "authors": "A"}]
        new_items = [
            {"title": "Alpha", "authors": "A"},
            {"title": "Beta", "authors": "B"},
        ]
        merged = dig_ai._merge_ai_items(existing, new_items, [])
        self.assertEqual(len(merged), 2)
        self.assertEqual(merged[1]["title"], "Beta")

    def test_more_cap_warning(self) -> None:
        with mock.patch.object(dig_ai, "api_key_configured", return_value=True):
            with mock.patch.object(
                dig_ai,
                "_cached_items_for_user",
                return_value=([{"title": f"T{i}"} for i in range(dig_ai.AI_MAX_TOTAL)], "Hi"),
            ):
                items, _intro, added, warnings = dig_ai.ai_picks_more("pup", [], [])
        self.assertEqual(added, 0)
        self.assertIn("ai_more_cap", warnings)


class DigAiCacheTest(unittest.TestCase):
    def test_cache_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dig_ai.CACHE_DIR = Path(tmp)
            fp = "abc123"
            items = [{"title": "T", "authors": "A", "source": "ai"}]
            dig_ai._write_ai_cache("pup", fp, items, "Intro line")
            hit = dig_ai._read_ai_cache("pup", fp)
            self.assertIsNotNone(hit)
            self.assertEqual(hit[1], "Intro line")
            self.assertEqual(hit[0][0]["title"], "T")


if __name__ == "__main__":
    unittest.main()