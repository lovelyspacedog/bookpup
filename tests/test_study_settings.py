import unittest

from lib import study_settings


class StudySettingsTest(unittest.TestCase):
    def test_normalize_openai_key(self) -> None:
        key = "sk-" + "a" * 20
        self.assertEqual(study_settings.normalize_openai_api_key(key), key)
        xai = "xai-" + "b" * 20
        self.assertEqual(study_settings.normalize_openai_api_key(xai), xai)
        with self.assertRaises(ValueError):
            study_settings.normalize_openai_api_key("nope")

    def test_model_vendor_mismatch(self) -> None:
        xai = "xai-" + "b" * 20
        self.assertFalse(study_settings.model_matches_vendor("gpt-4o-mini", xai))
        self.assertTrue(
            study_settings.model_matches_vendor("grok-4.20-0309-non-reasoning", xai)
        )

    def test_provider_default(self) -> None:
        self.assertEqual(study_settings.normalize_provider("openai"), "openai")
        self.assertEqual(study_settings.normalize_provider(None), "openai")
        with self.assertRaises(ValueError):
            study_settings.normalize_provider("azure")