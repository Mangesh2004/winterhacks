import json

import pymupdf

from notice_map import pipeline
from notice_map.blobs import DirBlobs
from notice_map.graph import CircularGraph
from notice_map.llm import FakeModels
from notice_map.neptune import statements

LIST_HTML = """
<a href="/Important%20Circulars/a.pdf">परिपत्रक क्र. ७८३-२०२६_19102026</a>
<a href="/Important%20Circulars/b.pdf">जाहीर प्रकटन_21112026</a>
"""
BASE = "http://collegecirculars.unipune.ac.in/Important%20Circulars/Forms/Active.aspx"


def tiny_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


def reply(number, fake=False):
    return json.dumps(
        {
            "circular_number": number,
            "number_confidence": 0.95,
            "issued_on": "2026-11-21" if fake else "2026-10-19",
            "subject": "Public notice" if fake else "Exams of 23.10.2026 cancelled",
            "is_fake_warning": fake,
            "events": []
            if fake
            else [
                {
                    "type": "cancelled",
                    "topic": "exam_schedule",
                    "old_date": "2026-10-23",
                    "applies_to": [{}],
                    "description": "All exams on 23.10.2026 cancelled.",
                    "confidence": 0.9,
                }
            ],
        }
    )


def test_full_run_then_rerun_does_nothing(tmp_path):
    blobs = DirBlobs(tmp_path)
    pdfs = {
        "http://collegecirculars.unipune.ac.in/Important%20Circulars/a.pdf": tiny_pdf("783"),
        "http://collegecirculars.unipune.ac.in/Important%20Circulars/b.pdf": tiny_pdf("notice"),
    }
    first = pipeline.list_new(blobs, LIST_HTML, BASE)
    assert first["listed"] == 2 and first["new"] == 2

    models = FakeModels(replies=[reply("783/2026"), reply(None, fake=True)])
    results = [
        pipeline.process_one(blobs, models, item, pdfs.__getitem__) for item in first["items"]
    ]
    assert results[0]["number"] == "783/2026" and results[0]["events"] == 1
    assert len(blobs.keys("raw/")) == 2 and len(blobs.keys("extracted/")) == 2

    snap = pipeline.snapshot(blobs)
    assert snap["circulars"] == 2
    assert len(snap["new_fake_warnings"]) == 1
    stored = json.loads(blobs.get("graph/circulars.json"))
    assert {c["number"] for c in stored["circulars"]} == {"783/2026", None}

    pipeline.mark_alerted(blobs, [w["fact_id"] for w in snap["new_fake_warnings"]])
    assert pipeline.snapshot(blobs)["new_fake_warnings"] == []  # each alert goes once
    assert pipeline.list_new(blobs, LIST_HTML, BASE)["new"] == 0


def test_same_pdf_under_new_url_is_not_extracted_twice(tmp_path):
    blobs = DirBlobs(tmp_path)
    pdf = tiny_pdf("783")
    models = FakeModels(replies=[reply("783/2026")])
    item = {"title": "a", "url": "http://x/a.pdf", "listed_date": None}
    pipeline.process_one(blobs, models, item, lambda _: pdf)
    again = pipeline.process_one(blobs, models, {**item, "url": "http://x/a2.pdf"}, lambda _: pdf)
    assert again["reused"] is True and models.usage.calls == 1


def test_run_is_capped_to_limit_model_spend(tmp_path):
    links = "".join(f'<a href="/c/{i}.pdf">c{i}</a>' for i in range(25))
    out = pipeline.list_new(DirBlobs(tmp_path), links, "http://x/list.aspx")
    assert out["new"] == 25 and len(out["items"]) == pipeline.MAX_PER_RUN


def test_neptune_statements_are_parameterised(graph: CircularGraph):
    stmts = statements(graph)
    assert stmts and all("$" in q for q, _ in stmts)
    assert any("MERGE (a)-[:SUPERSEDES]->(b)" in q for q, _ in stmts)
    # Values never go into the query text itself.
    assert all("296/2026" not in q for q, _ in stmts)
