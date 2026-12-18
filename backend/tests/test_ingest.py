import pymupdf as fitz

from notice_map.ingest import parse_list
from notice_map.render import MAX_LONG_SIDE_PX, render_pdf

BASE = "http://collegecirculars.unipune.ac.in/Important%20Circulars/Forms/Active%20Circulars.aspx"

LIST_HTML = """
<table>
  <tr><td><a href="/Important Circulars/Exam Center_10122026.pdf"
       onclick="return DispEx(this)">Exam Center_10122026</a></td></tr>
  <tr><td><a href="/Important Circulars/Circular - College Bootcamp 2027.pdf">Bootcamp</a></td></tr>
  <tr><td><a href="/Important Circulars/Exam Center_10122026.pdf">duplicate</a></td></tr>
  <tr><td><a href="/Forms/AllItems.aspx">not a pdf</a></td></tr>
</table>
"""


def test_parse_list_finds_pdfs_once_with_absolute_urls_and_dates():
    items = parse_list(LIST_HTML, BASE)
    assert [i.title for i in items] == ["Exam Center_10122026", "Bootcamp"]
    assert items[0].url == (
        "http://collegecirculars.unipune.ac.in/Important%20Circulars/Exam%20Center_10122026.pdf"
    )
    assert items[0].listed_date == "2026-12-10"
    assert items[1].listed_date is None


def test_render_pdf_scales_pages_and_keeps_text_layer():
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)  # A4 in points
    page.insert_text((72, 72), "Circular No. 296/2026")
    data = doc.tobytes()
    pages = render_pdf(data)
    assert len(pages) == 1
    assert pages[0].png.startswith(b"\x89PNG")
    assert "296/2026" in pages[0].text_layer
    pix = fitz.Pixmap(pages[0].png)
    assert max(pix.width, pix.height) <= MAX_LONG_SIDE_PX + 1


def test_filename_without_a_real_year_gets_no_date():
    items = parse_list('<a href="/x/Letter No. 3492_02120202.pdf">Letter</a>', BASE)
    assert items[0].listed_date is None
