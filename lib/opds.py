"""Minimal OPDS 1.2 catalog for registered library books."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET

from .core import public_base_url, load_config
from .library import list_registered_items

ATOM = "http://www.w3.org/2005/Atom"
OPDS = "http://opds-spec.org/2010/catalog"
ACQUISITION_REL = "http://opds-spec.org/acquisition"
FEED_ATTRIB = {"xmlns": ATOM, "xmlns:opds": OPDS}


def _merge_attrs(attrib: dict[str, str] | None = None, **extra: str) -> dict[str, str]:
    merged: dict[str, str] = {}
    if attrib:
        merged.update(attrib)
    merged.update(extra)
    return merged


def _el(
    tag: str,
    text: str | None = None,
    attrib: dict[str, str] | None = None,
    **attrs: str,
) -> ET.Element:
    node = ET.Element(tag, _merge_attrs(attrib, **attrs))
    if text is not None:
        node.text = text
    return node


def _sub(
    parent: ET.Element,
    tag: str,
    text: str | None = None,
    attrib: dict[str, str] | None = None,
    **attrs: str,
) -> ET.Element:
    node = _el(tag, text, attrib, **attrs)
    parent.append(node)
    return node


def _iso_updated(saved_at: float | int | None = None) -> str:
    when = float(saved_at or time.time())
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))


def feed_root(base: str) -> bytes:
    root = _el("feed", attrib=FEED_ATTRIB)
    _sub(root, "title", "BookPup catalog")
    _sub(root, "id", f"{base}/opds")
    _sub(root, "updated", _iso_updated())
    _sub(
        root,
        "link",
        rel="self",
        type="application/atom+xml;profile=opds-catalog",
        href=f"{base}/opds",
    )
    entry = _sub(root, "entry")
    _sub(entry, "title", "All registered books")
    _sub(entry, "id", f"{base}/opds/catalog")
    _sub(
        entry,
        "link",
        rel="subsection",
        type="application/atom+xml;profile=opds-catalog",
        href=f"{base}/opds/catalog",
    )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def feed_catalog(base: str, username: str) -> bytes:
    cfg = load_config()
    base = public_base_url(cfg) if not base else base
    root = _el("feed", attrib=FEED_ATTRIB)
    _sub(root, "title", f"BookPup — {username}")
    _sub(root, "id", f"{base}/opds/catalog")
    rows = list_registered_items()
    newest = max((float(row.get("saved_at") or 0) for row in rows), default=time.time())
    _sub(root, "updated", _iso_updated(newest))
    _sub(
        root,
        "link",
        rel="self",
        type="application/atom+xml;profile=opds-catalog;kind=acquisition",
        href=f"{base}/opds/catalog",
    )
    for row in rows:
        item_id = str(row.get("id") or "")
        if not item_id:
            continue
        title = str(row.get("title") or "Book")
        authors = str(row.get("authors") or "").strip()
        fmt = str(row.get("format") or "epub").lower()
        entry = _sub(root, "entry")
        _sub(entry, "title", title)
        _sub(entry, "id", f"{base}/opds/item/{item_id}")
        _sub(entry, "updated", _iso_updated(row.get("saved_at")))
        if authors:
            author_el = _sub(entry, "author")
            _sub(author_el, "name", authors)
        _sub(
            entry,
            "link",
            rel=ACQUISITION_REL,
            type=_mime(fmt),
            href=f"{base}/opds/content/{item_id}",
        )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def feed_item(base: str, username: str, row: dict) -> bytes:
    cfg = load_config()
    base = public_base_url(cfg) if not base else base
    item_id = str(row.get("id") or "")
    title = str(row.get("title") or "Book")
    authors = str(row.get("authors") or "").strip()
    fmt = str(row.get("format") or "epub").lower()
    root = _el("feed", attrib=FEED_ATTRIB)
    _sub(root, "title", f"BookPup — {username}")
    _sub(root, "id", f"{base}/opds/item/{item_id}")
    _sub(root, "updated", _iso_updated(row.get("saved_at")))
    _sub(
        root,
        "link",
        rel="self",
        type="application/atom+xml;profile=opds-catalog;kind=acquisition",
        href=f"{base}/opds/item/{item_id}",
    )
    entry = _sub(root, "entry")
    _sub(entry, "title", title)
    _sub(entry, "id", f"{base}/opds/item/{item_id}")
    _sub(entry, "updated", _iso_updated(row.get("saved_at")))
    if authors:
        author_el = _sub(entry, "author")
        _sub(author_el, "name", authors)
    _sub(
        entry,
        "link",
        rel=ACQUISITION_REL,
        type=_mime(fmt),
        href=f"{base}/opds/content/{item_id}",
    )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _mime(fmt: str) -> str:
    return {
        "epub": "application/epub+zip",
        "pdf": "application/pdf",
        "mobi": "application/x-mobipocket-ebook",
        "azw3": "application/vnd.amazon.mobi8-ebook",
        "txt": "text/plain",
        "md": "text/markdown",
        "html": "text/html",
        "fb2": "application/x-fictionbook+xml",
        "djvu": "image/vnd.djvu",
        "chm": "application/vnd.ms-htmlhelp",
        "rtf": "application/rtf",
        "lit": "application/x-ms-reader",
        "cbz": "application/vnd.comicbook+zip",
        "cbr": "application/vnd.comicbook-rar",
        "cb7": "application/x-7z-compressed",
    }.get(fmt, "application/octet-stream")