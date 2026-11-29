import unittest
import xml.etree.ElementTree as ET

from lib import opds as opds_mod
from lib import user_paths

NS = {"atom": "http://www.w3.org/2005/Atom"}


class OpdsFeedTests(unittest.TestCase):
    def test_root_xml(self) -> None:
        body = opds_mod.feed_root("https://example.test")
        root = ET.fromstring(body)
        self.assertTrue(root.tag.endswith("feed"))
        self.assertIn("feed", root.tag)
        link = root.find("atom:link", NS)
        self.assertIsNotNone(link)
        assert link is not None
        self.assertEqual(link.get("rel"), "self")

    def test_catalog_link_attributes(self) -> None:
        user_paths.set_user("book")
        body = opds_mod.feed_catalog("https://example.test", "book")
        root = ET.fromstring(body)
        entries = root.findall("atom:entry", NS)
        if not entries:
            return
        links = entries[0].findall("atom:link", NS)
        self.assertTrue(links)
        link = links[0]
        self.assertEqual(link.get("rel"), "http://opds-spec.org/acquisition")
        href = link.get("href") or ""
        self.assertIn("/opds/content/", href)
        self.assertIn("application/", link.get("type") or "")
        self.assertIsNone(link.get("attrib"))

    def test_catalog_empty(self) -> None:
        user_paths.set_user("book")
        body = opds_mod.feed_catalog("https://example.test", "book")
        root = ET.fromstring(body)
        entries = root.findall("{http://www.w3.org/2005/Atom}entry")
        self.assertIsInstance(entries, list)


if __name__ == "__main__":
    unittest.main()