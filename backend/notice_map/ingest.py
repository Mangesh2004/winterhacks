"""Find and fetch SPPU's public circulars.

Only public pages are read. Requests are spaced out, and nothing behind a
college login ("confidential circulars") is ever requested. The same functions
run locally for the backfill and inside the ingest Lambda on a schedule.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

# The HTTPS host timed out during research; the HTTP host served the list.
SOURCES = {
    "college_circulars_active": (
        "http://collegecirculars.unipune.ac.in/Important%20Circulars/Forms/Active%20Circulars.aspx"
    ),
}
USER_AGENT = "NoticeMap/0.1 (student hackathon project; public circulars only)"
POLITE_DELAY_SECONDS = 2.0

_FILENAME_DATE = re.compile(r"(\d{2})(\d{2})(20\d{2})")


@dataclass
class ListedCircular:
    title: str
    url: str
    listed_date: str | None  # ISO date parsed from the file name, if present


class _PdfLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if href.lower().endswith(".pdf"):
                self._href, self._text = href, []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.links.append((self._href, "".join(self._text).strip()))
            self._href = None


def _date_from_filename(name: str) -> str | None:
    """SPPU file names often end with DDMMYYYY, e.g. 'Exam Center_10122026.pdf'."""
    for m in _FILENAME_DATE.finditer(name):
        try:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            continue
    return None


def parse_list(html: str, base_url: str) -> list[ListedCircular]:
    parser = _PdfLinks()
    parser.feed(html)
    seen: set[str] = set()
    out: list[ListedCircular] = []
    for href, text in parser.links:
        url = urllib.parse.urljoin(base_url, urllib.parse.quote(href, safe="/:%"))
        if url in seen:
            continue
        seen.add(url)
        name = urllib.parse.unquote(href.rsplit("/", 1)[-1])
        out.append(
            ListedCircular(title=text or name, url=url, listed_date=_date_from_filename(name))
        )
    return out


def fetch(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (fixed hosts)
        return resp.read()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download_all(listed: list[ListedCircular], out_dir: Path) -> list[dict]:
    """Download each listed PDF once; files are named by content hash."""
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else []
    known_urls = {m["url"] for m in manifest}
    for item in listed:
        if item.url in known_urls:
            continue
        try:
            data = fetch(item.url)
        except OSError as err:
            print(f"skip {item.title}: {err}")
            continue
        digest = sha256(data)
        (out_dir / f"{digest}.pdf").write_bytes(data)
        manifest.append({**asdict(item), "sha256": digest, "bytes": len(data)})
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")
        print(f"saved {item.title} ({len(data) // 1024} KB)")
        time.sleep(POLITE_DELAY_SECONDS)
    return manifest
