#!/usr/bin/env python3
"""Check public root pages for shared tracking, advertising and metadata."""
from __future__ import annotations

import json
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://varunathreya.com"


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.title_active = False
        self.meta_descriptions: list[str] = []
        self.canonicals: list[str] = []
        self.beacon = False
        self.adsense = False
        self.json_parts: list[list[str]] = []
        self.json_active: int | None = None
        self.json_types: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        if tag == "title":
            self.title_active = True
        elif tag == "meta" and values.get("name", "").lower() == "description":
            self.meta_descriptions.append(values.get("content", "").strip())
        elif tag == "link" and values.get("rel", "").lower() == "canonical":
            self.canonicals.append(values.get("href", "").strip())
        elif tag == "script":
            src = values.get("src", "").lower()
            if "static.cloudflareinsights.com/beacon.min.js" in src:
                self.beacon = True
            if ("pagead2.googlesyndication.com/pagead/js/adsbygoogle.js" in src
                    and "client=" in src):
                self.adsense = True
            if values.get("type", "").lower() == "application/ld+json":
                self.json_parts.append([])
                self.json_active = len(self.json_parts) - 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.title_active = False
        elif tag == "script":
            self.json_active = None

    def handle_data(self, data: str) -> None:
        if self.title_active:
            self.title_parts.append(data)
        if self.json_active is not None:
            self.json_parts[self.json_active].append(data)


def expected_url(path: Path) -> str:
    return SITE + ("/" if path.name == "index.html" else "/" + path.name)


def check_page(path: Path) -> list[str]:
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    title = " ".join("".join(parser.title_parts).split())
    issues: list[str] = []
    if not parser.beacon:
        issues.append("Cloudflare beacon")
    if not parser.adsense:
        issues.append("AdSense head snippet")
    if len(parser.meta_descriptions) != 1 or not parser.meta_descriptions[0]:
        issues.append("exactly one non-empty meta description")
    if len(parser.canonicals) != 1 or not parser.canonicals[0]:
        issues.append("exactly one canonical link")
    if len(parser.json_parts) != 1:
        issues.append("exactly one JSON-LD block")
        return issues

    try:
        data = json.loads("".join(parser.json_parts[0]).strip())
    except json.JSONDecodeError as exc:
        issues.append(f"valid JSON-LD ({exc.msg})")
        return issues

    if not isinstance(data, dict) or not data.get("@type"):
        issues.append("JSON-LD object with @type")
        return issues
    heading = data.get("headline") if data.get("@type") == "Article" else data.get("name")
    if heading != title:
        issues.append("JSON-LD headline/name matching the page title")
    if len(parser.meta_descriptions) == 1 and data.get("description") != parser.meta_descriptions[0]:
        issues.append("JSON-LD description matching the meta description")
    expected = expected_url(path)
    if parser.canonicals != [expected]:
        issues.append(f"canonical link for {expected}")
    if data.get("url") != expected:
        issues.append(f"JSON-LD url for {expected}")
    if data.get("@type") == "Article":
        for field in ("datePublished", "dateModified", "image", "mainEntityOfPage", "publisher"):
            if not data.get(field):
                issues.append(f"Article JSON-LD {field}")
        for field in ("datePublished", "dateModified"):
            try:
                date.fromisoformat(str(data.get(field, "")))
            except ValueError:
                issues.append(f"Article JSON-LD {field} as an ISO date")
        image = data.get("image")
        if image and (not isinstance(image, str) or urlparse(image).scheme != "https"):
            issues.append("Article JSON-LD image as an HTTPS URL")
        elif image:
            image_path = ROOT / urlparse(image).path.lstrip("/")
            if not image_path.is_file():
                issues.append("Article JSON-LD image file present in the repo")
        if path.name == "new-years-day-cricket.html":
            author = data.get("author")
            if not isinstance(author, dict) or author.get("name") != "S Varun Athreya":
                issues.append("A Day of Firsts author S Varun Athreya")
    return issues


def main() -> int:
    pages = sorted(ROOT.glob("*.html"))
    if not pages:
        print("No public root HTML pages found.", file=sys.stderr)
        return 2
    failed = False
    for path in pages:
        issues = check_page(path)
        if issues:
            failed = True
            print(f"MISSING/INVALID {path.name}: " + "; ".join(issues))
        else:
            print(f"OK {path.name}")
    if failed:
        print(f"\n{sum(bool(check_page(p)) for p in pages)} of {len(pages)} pages need attention.")
        return 1
    print(f"\nAll {len(pages)} public pages have the beacon, AdSense snippet, description, canonical, and valid matching JSON-LD.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
