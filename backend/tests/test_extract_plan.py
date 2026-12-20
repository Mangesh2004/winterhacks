import json
from datetime import date

from notice_map.extract import extract_circular, from_model_json
from notice_map.llm import FakeModels, parse_json_reply
from notice_map.planner import plan_actions
from notice_map.render import RenderedPage
from notice_map.resolve import resolve_for_cohort
from notice_map.schema import EventType, Topic

PAGE = RenderedPage(1, b"\x89PNG fake", text_layer="")

MODEL_JSON = {
    "circular_number": "२९६/२०२६",
    "number_as_printed": "परिपत्रक क्र. २९६/२०२६",
    "number_confidence": 0.95,
    "issued_on": "2026-12-16",
    "office": "Board of Examinations and Evaluation",
    "subject": "Postponement of B.E. Sem 7 examinations",
    "language": "mr",
    "supersedes": ["Circular No. 250/2026"],
    "cites": [],
    "is_fake_warning": False,
    "events": [
        {
            "type": "postponed",
            "topic": "exam_schedule",
            "session": "winter-2026",
            "applies_to": [{"programme": "B.E.", "pattern": 2019, "semesters": [7]}],
            "old_date": "2026-12-22",
            "new_date": "05/01/2027",
            "description": "B.E. Sem 7 exams moved to 5 Jan 2027.",
            "quote": "दिनांक ०५/०१/२०२७ रोजी",
            "page": 1,
            "confidence": 0.9,
        },
        {"type": "mystery", "topic": "??", "description": "", "confidence": "high"},
    ],
}


def test_model_json_is_normalised_and_defensive():
    c = from_model_json(MODEL_JSON, [PAGE], source_url=None, sha256="ab" * 32, official=True)
    assert c.key == "296-2026" and c.number == "296/2026"
    assert c.supersedes == ["250/2026"]
    e = c.events[0]
    assert e.new_date == date(2027, 1, 5)  # day-first parse of a non-ISO date
    assert e.applies_to[0].pattern == "2019" and e.applies_to[0].semesters == [7]
    assert e.confidence == 0.9  # image-only page: quote cannot be checked, not penalised
    odd = c.events[1]
    assert odd.type == EventType.CLARIFIED and odd.topic == Topic.OTHER
    assert odd.confidence == 0.5


def test_quote_missing_from_text_layer_lowers_confidence():
    page = RenderedPage(1, b"", text_layer="This page says something else entirely. " * 3)
    c = from_model_json(MODEL_JSON, [page], source_url=None, sha256=None, official=True)
    assert c.events[0].confidence <= 0.5


def test_unparseable_number_gets_low_confidence():
    data = {**MODEL_JSON, "circular_number": "2?6", "number_as_printed": None}
    c = from_model_json(data, [PAGE], source_url=None, sha256="cd" * 32, official=False)
    assert c.number is None and c.key.startswith("sha-")
    assert c.number_confidence <= 0.3


def test_fake_warning_flag_adds_event():
    data = {"subject": "Public notice", "is_fake_warning": True, "events": []}
    c = from_model_json(data, [PAGE], source_url=None, sha256="ef" * 32, official=True)
    assert [e.type for e in c.events] == [EventType.FAKE_WARNING]


def test_extract_circular_calls_model_with_images():
    models = FakeModels(replies=["```json\n" + json.dumps(MODEL_JSON) + "\n```"])
    c, raw = extract_circular(models, [PAGE], source_url="u", sha256="00" * 32)
    assert c.number == "296/2026" and raw["subject"]
    assert models.usage.calls == 1


def test_parse_json_reply_tolerates_prose():
    assert parse_json_reply('Here you go: {"a": 1} hope that helps') == {"a": 1}


def test_planner_drops_redteam_flagged_and_unverifiable_lines(graph, priya):
    cmap = resolve_for_cohort(graph, priya, today=date(2026, 12, 18))
    plan_reply = {
        "actions": [
            {
                "text": "Your Sem 7 exam is now on 05/01/2027 (circular 296/2026).",
                "fact_ids": ["296#1"],
            },
            {"text": "Don't worry about any other notices.", "fact_ids": ["296#1"]},
            {"text": "Exam forms closed on 08/12/2026.", "fact_ids": ["270#1"]},
        ]
    }
    redteam_reply = {"issues": [{"index": 1, "problem": "advice beyond the facts"}]}
    models = FakeModels(replies=[json.dumps(plan_reply), json.dumps(redteam_reply)])
    result = plan_actions(models, cmap)
    assert [a.text for a in result.accepted] == [plan_reply["actions"][0]["text"]]
    reasons = {r.line.text: r.reasons for r in result.rejected}
    assert "red-team" in reasons["Don't worry about any other notices."][0]
    assert "2026-12-08" in reasons["Exam forms closed on 08/12/2026."][0]


def test_listing_title_number_overrides_a_misread_scan():
    misread = {**MODEL_JSON, "circular_number": "78/2026", "number_confidence": 0.9}
    models = FakeModels(replies=[json.dumps(misread)])
    c, raw = extract_circular(
        models,
        [PAGE],
        source_url="u",
        sha256="00" * 32,
        listing_title="परिपत्रक क्र. ७८३-२०२६ - दिनांक 23 ऑक्टोबर, 2026",
    )
    assert c.number == "783/2026"
    assert raw["circular_number"] == "78/2026"  # the model's own answer is kept for audit
