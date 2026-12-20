from datetime import date, datetime

from notice_map.check import Verdict, check_forward
from notice_map.schema import EventType, Topic
from notice_map.verify import ActionLine, verify_plan

from .conftest import BE_2019, ev, make

NOW = datetime(2026, 12, 18, 21, 40)


def forward(number, issued, subject, events, confidence=1.0):
    c = make(f"fwd-{number}", number, issued, subject, events, is_official=False)
    c.number_confidence = confidence
    return c


def test_exact_forward_matches(graph):
    f = forward(
        "296/2026",
        date(2026, 12, 16),
        "Postponement of B.E. Sem 7 examinations",
        [
            ev(
                "f1",
                EventType.POSTPONED,
                Topic.EXAM_SCHEDULE,
                new=date(2027, 1, 5),
                applies=[BE_2019],
            )
        ],
    )
    r = check_forward(graph, f, NOW)
    assert r.verdict == Verdict.MATCH
    assert r.official.number == "296/2026"


def test_edited_date_is_caught_side_by_side(graph):
    f = forward(
        "296/2026",
        date(2026, 12, 16),
        "Postponement of B.E. Sem 7 examinations",
        [
            ev(
                "f1",
                EventType.POSTPONED,
                Topic.EXAM_SCHEDULE,
                new=date(2027, 2, 1),
                applies=[BE_2019],
            )
        ],
    )
    r = check_forward(graph, f, NOW)
    assert r.verdict == Verdict.EDITED
    diff = next(d for d in r.diffs if "date" in d.field)
    assert diff.forward == "01 Feb 2027" and diff.official == "05 Jan 2027"


def test_old_but_genuine_forward_is_outdated(graph):
    f = forward(
        "260/2026",
        date(2026, 11, 20),
        "Extension of exam form submission",
        [ev("f1", EventType.EXTENDED, Topic.EXAM_FORM, new=date(2026, 11, 30))],
    )
    r = check_forward(graph, f, NOW)
    assert r.verdict == Verdict.OUTDATED
    assert r.latest.number == "270/2026"


def test_unknown_number_is_not_called_fake(graph):
    f = forward("999/2026", date(2026, 12, 17), "All exams cancelled", [])
    r = check_forward(graph, f, NOW)
    assert r.verdict == Verdict.NOT_FOUND
    assert "does not prove it is fake" in r.message
    assert "fake" not in r.verdict


def test_unclear_number_asks_for_confirmation(graph):
    f = forward(
        "296/2026",
        date(2026, 12, 16),
        "Postponement of B.E. Sem 7 examinations",
        [],
        confidence=0.4,
    )
    r = check_forward(graph, f, NOW)
    assert r.verdict == Verdict.NEEDS_CONFIRMATION
    assert r.candidates and r.candidates[0].number == "296/2026"


FACTS = {
    "296#1": {
        "type": "postponed",
        "old_date": "2026-12-22",
        "new_date": "2027-01-05",
        "circular_date": "2026-12-16",
        "circular_number": "296/2026",
    },
    "fake#1": {
        "type": "fake_warning",
        "old_date": None,
        "new_date": None,
        "circular_date": "2026-11-21",
        "circular_number": None,
    },
}


def test_verify_accepts_line_grounded_in_facts():
    line = ActionLine("Your exam is now on 05/01/2027 (circular 296/2026).", ["296#1"])
    assert verify_plan([line], FACTS).accepted == [line]


def test_verify_rejects_wrong_date():
    line = ActionLine("Your exam is now on 8 January 2027.", ["296#1"])
    plan = verify_plan([line], FACTS)
    assert plan.rejected and "2027-01-08" in plan.rejected[0].reasons[0]


def test_verify_rejects_uncited_and_unknown():
    plan = verify_plan(
        [ActionLine("Relax, nothing changed.", []), ActionLine("See circular.", ["nope"])], FACTS
    )
    assert len(plan.rejected) == 2


def test_verify_rejects_unknown_circular_number():
    line = ActionLine("Follow circular 301/2026.", ["296#1"])
    assert verify_plan([line], FACTS).rejected


def test_verify_only_allows_fake_with_official_warning():
    bad = ActionLine("That forward is fake.", ["296#1"])
    good = ActionLine("SPPU said a circular-like paper was fake on 21/11/2026.", ["fake#1"])
    plan = verify_plan([bad, good], FACTS)
    assert plan.accepted == [good]
    assert plan.rejected[0].line == bad


def test_reworded_or_translated_subject_alone_is_not_an_edit(graph):
    f = forward(
        "296/2026",
        date(2026, 12, 16),
        "बी.ई. सत्र ७ परीक्षा पुढे ढकलल्याबाबत",
        [
            ev(
                "f1",
                EventType.POSTPONED,
                Topic.EXAM_SCHEDULE,
                new=date(2027, 1, 5),
                applies=[BE_2019],
            )
        ],
    )
    assert check_forward(graph, f, NOW).verdict == Verdict.MATCH


def test_claim_is_compared_with_the_matching_event_of_a_multi_event_circular():
    from notice_map.check import compare

    official = make(
        "847-2026",
        "847/2026",
        date(2026, 10, 30),
        "Exams of 31.10.2026 cancelled and moved",
        [
            ev("o1", EventType.CANCELLED, Topic.EXAM_SCHEDULE, old=date(2026, 10, 31)),
            ev(
                "o2",
                EventType.RESCHEDULED,
                Topic.EXAM_SCHEDULE,
                new=date(2026, 11, 26),
                old=date(2026, 10, 31),
            ),
        ],
    )
    forward = make(
        "forward",
        "847/2026",
        date(2026, 10, 30),
        "",
        [
            ev(
                "f1",
                EventType.RESCHEDULED,
                Topic.EXAM_SCHEDULE,
                new=date(2026, 11, 11),
                old=date(2026, 10, 31),
            )
        ],
        is_official=False,
    )
    diffs = compare(forward, official)
    assert [(d.forward, d.official) for d in diffs] == [("11 Nov 2026", "26 Nov 2026")]
