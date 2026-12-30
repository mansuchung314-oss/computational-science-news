"""Build the static GitHub Pages artifact from a previously collected board.json."""

import html
import json
import os
import shutil
import xml.etree.ElementTree as ET
import zlib
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit

from collect import FEEDS, canonical


DEFAULT_URL = "https://mansuchung314-oss.github.io/computational-science-news/"
TOPIC_NAMES = {"physics": "복잡계 물리", "weather": "기상", "climate": "기후",
               "chemistry": "화학", "fluids": "유체역학", "aero": "기계·항공", "space": "천문학"}
PAGES = ("index.html", "style.css", "app.js", "mark.svg", "board.json")
ATOM = "http://www.w3.org/2005/Atom"
ET.register_namespace("atom", ATOM)


def validate(board):
    if not isinstance(board, dict) or not isinstance(board.get("items"), list) or not board["items"]:
        raise ValueError("Missing news items")
    if board["checked"] is not None and not datetime.fromisoformat(board["checked"]).tzinfo:
        raise ValueError("Missing timezone")
    if not isinstance(board.get("sources"), list):
        raise ValueError("Missing source report")
    for source in board["sources"]:
        if (not isinstance(source["name"], str) or not isinstance(source["ok"], bool)
                or type(source["count"]) is not int or source["count"] < 0):
            raise ValueError("Invalid source status")
    urls = set()
    for row in board["items"]:
        for key in ("title", "original", "summary", "source", "date", "url", "topic", "method", "kind"):
            if not isinstance(row[key], str) or (key != "summary" and not row[key].strip()):
                raise ValueError(f"Invalid {key} field")
        if not all(isinstance(row[key], bool) for key in ("curated", "featured")):
            raise ValueError("Invalid story flags")
        if row["topic"] not in TOPIC_NAMES or row["kind"] not in ("news", "research", "opinion"):
            raise ValueError("Invalid classification")
        if date.fromisoformat(row["date"]).isoformat() != row["date"]:
            raise ValueError("Invalid publication date")
        if row["url"] != canonical(row["url"]) or row["url"] in urls:
            raise ValueError("Unrecognized or duplicate article link")
        urls.add(row["url"])


def render_feed(board, base, featured=False):
    filename = "major.xml" if featured else "feed.xml"
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    title = "계산과학 뉴스룸" + (" · 주요 소식" if featured else "")
    ET.SubElement(channel, "title").text = title
    ET.SubElement(channel, "link").text = base
    ET.SubElement(channel, "description").text = "계산과학 관련 학술지 논문, 뉴스와 해설"
    ET.SubElement(channel, "language").text = "ko"
    ET.SubElement(channel, f"{{{ATOM}}}link", href=base + filename, rel="self", type="application/rss+xml")
    if board["checked"]:
        checked = datetime.fromisoformat(board["checked"]).astimezone(timezone.utc)
        ET.SubElement(channel, "lastBuildDate").text = format_datetime(checked, usegmt=True)
    rows = sorted(board["items"], key=lambda row: row["date"], reverse=True)
    for row in rows:
        if featured and not row["featured"]:
            continue
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = f"[{row['source']}] {row['title']}"
        ET.SubElement(item, "link").text = row["url"]
        ET.SubElement(item, "guid", isPermaLink="true").text = row["url"]
        day = datetime.combine(date.fromisoformat(row["date"]), time.min, timezone.utc)
        ET.SubElement(item, "pubDate").text = format_datetime(day, usegmt=True)
        ET.SubElement(item, "category").text = TOPIC_NAMES[row["topic"]]
        ET.SubElement(item, "category").text = row["method"]
        # RSS readers may interpret description as HTML. Only send escaped plain text.
        description = row["summary"] or f"{TOPIC_NAMES[row['topic']]} · {row['method']}"
        ET.SubElement(item, "description").text = html.escape(description)
        if row["source"] in FEEDS:
            ET.SubElement(item, "source", url=FEEDS[row["source"]]).text = row["source"]
    ET.indent(rss)
    xml = ET.tostring(rss, encoding="utf-8", xml_declaration=True)
    ET.fromstring(xml)  # Detect invalid XML characters before publishing.
    return xml


def main():
    base = (os.environ.get("SITE_URL") or DEFAULT_URL).rstrip("/") + "/"
    parts = urlsplit(base)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise ValueError("SITE_URL must be an absolute HTTPS site URL")
    board = json.loads(Path("board.json").read_text(encoding="utf-8"))
    validate(board)
    feeds = {"feed.xml": render_feed(board, base), "major.xml": render_feed(board, base, True)}
    static = [Path(name) for name in PAGES if Path(name).is_file()] + list(Path(".").glob("*.jpg"))
    out = Path("dist")
    out.mkdir(exist_ok=True)
    allowed = {p.name for p in static} | set(feeds)
    if out.is_symlink() or any(p.is_symlink() or not p.is_file() or p.name not in allowed for p in out.iterdir()):
        raise ValueError("Unexpected files in dist. Use a clean output directory.")
    for path in static:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Invalid asset: {path}")
        shutil.copyfile(path, out / path.name)
    # GitHub Pages caches static resources independently of the page. Change
    # the reference when a file changes, but keep it stable on feed refreshes.
    index = out / "index.html"
    if index.is_file():
        markup = index.read_text(encoding="utf-8")
        for name in ("app.js", "style.css", "mark.svg"):
            fingerprint = zlib.crc32((out / name).read_bytes())
            markup = markup.replace(f'"{name}"', f'"{name}?v={fingerprint:08x}"')
        index.write_text(markup, encoding="utf-8")
    for name, raw in feeds.items():
        (out / name).write_bytes(raw)
    print(f"Built {len(static)} static files and {len(feeds)} feeds in {out}")


if __name__ == "__main__":
    main()
