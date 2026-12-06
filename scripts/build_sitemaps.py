#!/usr/bin/env python3
"""Build the sitemap for the current Rally Point News product."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://rallypointnews.com"


def iso_mtime(path: Path):
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat().replace('+00:00','Z')


def indent(tree):
    try: tree.indent(space="  ")
    except AttributeError: pass


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (json.JSONDecodeError, OSError):
        return {}


def write_standard():
    # Index only durable pages in the current live-news product. Sources is a
    # first-party transparency page and is linked from the primary navigation.
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    entries = [(BASE + "/", iso_mtime(ROOT / "index.html"))]
    for route in ("stories", "archive", "about", "sources"):
        page = ROOT / route / "index.html"
        if page.exists():
            entries.append((BASE + f"/{route}/", iso_mtime(page)))

    # Canonical ownership is authoritative for search discovery. Historical or
    # superseded story directories can remain on disk for URL continuity, but
    # they must not compete with the current canonical event URL in the sitemap.
    manifest = load_json(ROOT / "data" / "published_timelines.json")
    authoritative_ids = {str(x) for x in manifest.get("ids", []) if x}
    # RPN-01: retain the verified canonical historical timeline in search discovery.
    authoritative_ids.add("55c0ec1e758b")
    authoritative_ids.discard("97a831584464")
    state_index = load_json(ROOT / "data" / "timeline_state_index.json")
    state_dates = {sid: value.get("last_updated") for sid, value in state_index.get("timelines", {}).items()}
    history = load_json(ROOT / "data" / "history.json")
    history_dates = {str(x.get("id")): x.get("last_seen") for x in history.get("storylines", []) if x.get("id") and x.get("last_seen")}
    stories = ROOT / "stories"
    if stories.exists():
        for sid in sorted(authoritative_ids):
            page = stories / sid / "index.html"
            if page.exists():
                entries.append((BASE + f"/stories/{sid}/", state_dates.get(sid) or history_dates.get(sid) or iso_mtime(page)))

    for loc, lastmod in entries:
        u = SubElement(root, "url")
        SubElement(u, "loc").text = loc
        if lastmod:
            SubElement(u, "lastmod").text = lastmod
    tree = ElementTree(root); indent(tree)
    tree.write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)


def write_news():
    # Rally Point currently ranks and links publisher reporting rather than
    # publishing first-party articles. Do not misrepresent aggregator pages as
    # first-party Google News articles.
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    tree = ElementTree(root); indent(tree)
    tree.write(ROOT / "news-sitemap.xml", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    write_standard()
    write_news()
    print("Built focused sitemap for homepage, Story Desk, and authoritative canonical timelines")
