"""Download SPPU's public circulars and render their pages.

Usage (from backend/):
    python scripts/backfill_download.py            # fetch the live list
    python scripts/backfill_download.py page.html  # parse a saved copy of the list

Files land in ../data/raw (PDFs + manifest.json) and ../data/pages/<sha256>/.
"""

import sys
from pathlib import Path

from notice_map.ingest import SOURCES, download_all, fetch, parse_list
from notice_map.render import render_to_dir

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PAGES = ROOT / "data" / "pages"


def main() -> None:
    base = SOURCES["college_circulars_active"]
    html = Path(sys.argv[1]).read_text("utf-8") if len(sys.argv) > 1 else fetch(base).decode()
    listed = parse_list(html, base)
    print(f"{len(listed)} circulars listed")
    manifest = download_all(listed, RAW)
    for entry in manifest:
        out = PAGES / entry["sha256"]
        if not out.exists():
            pages = render_to_dir(RAW / f"{entry['sha256']}.pdf", out)
            print(f"rendered {len(pages)} page(s): {entry['title']}")


if __name__ == "__main__":
    main()
