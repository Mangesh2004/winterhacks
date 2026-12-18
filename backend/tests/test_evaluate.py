from notice_map.evaluate import report, score

GOLD = {
    "title": "783",
    "circular_number": "783/2026",
    "issued_on": "2026-10-19",
    "is_fake_warning": False,
    "supersedes": [],
    "cites": [],
    "events": [
        {"type": "cancelled", "topic": "exam_schedule", "old_date": "2026-10-23", "new_date": None}
    ],
}


def test_perfect_extraction_scores_full_marks():
    got = {
        "number": "783/2026",
        "issued_on": "2026-10-19",
        "supersedes": [],
        "cites": [],
        "events": [dict(GOLD["events"][0])],
    }
    s = score([(GOLD, got)])
    assert all(s.accuracy(f) == 1.0 for f in s.field_hits)
    assert s.precision == s.recall == 1.0
    assert "Mistakes" not in report(s)


def test_misread_digit_and_invented_event_are_reported():
    got = {
        "number": "788/2026",  # handwritten digit misread
        "issued_on": "2026-10-19",
        "supersedes": [],
        "cites": [],
        "events": [
            {"type": "cancelled", "topic": "exam_schedule", "old_date": "2026-10-23"},
            {"type": "postponed", "topic": "result", "old_date": None, "new_date": "2026-11-01"},
        ],
    }
    s = score([(GOLD, got)])
    assert s.accuracy("circular_number") == 0.0
    assert s.recall == 1.0 and s.precision == 0.5
    text = report(s)
    assert "expected '783/2026', got '788/2026'" in text
    assert "extra event" in text
