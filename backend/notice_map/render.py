"""Render PDF pages to images for the vision model.

Most SPPU circulars are scans, and some text layers turn Marathi into
gibberish, so every page is sent to the model as an image. Any text layer is
kept too, but only as a hint.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf as fitz

MAX_LONG_SIDE_PX = 1600  # enough for small print, small enough for cheap model calls
MAX_PAGES = 6  # circulars are short; longer files are usually timetables


@dataclass
class RenderedPage:
    number: int  # 1-based
    png: bytes
    text_layer: str


def render_pdf(data: bytes, max_pages: int = MAX_PAGES) -> list[RenderedPage]:
    pages: list[RenderedPage] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for i, page in enumerate(doc):
            if i >= max_pages:
                break
            long_side = max(page.rect.width, page.rect.height)
            zoom = MAX_LONG_SIDE_PX / long_side if long_side else 1.0
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            pages.append(RenderedPage(i + 1, pix.tobytes("png"), page.get_text().strip()))
    return pages


def render_to_dir(pdf_path: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for p in render_pdf(pdf_path.read_bytes()):
        path = out_dir / f"page-{p.number}.png"
        path.write_bytes(p.png)
        paths.append(path)
    return paths
