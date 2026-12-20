from datetime import date

import pytest

from notice_map.normalize import (
    ascii_digits,
    circular_number,
    find_dates,
    norm_label,
    parse_date,
    strip_dates,
)


def test_devanagari_digits():
    assert ascii_digits("२१/११/२०२६") == "21/11/2026"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("दिनांक : २१/११/२०२६", date(2026, 11, 21)),
        ("Date: 16.12.2026", date(2026, 12, 16)),
        ("16-12-26", date(2026, 12, 16)),
        ("2027-01-05", date(2027, 1, 5)),
        ("exams on 5th January 2027", date(2027, 1, 5)),
        ("२२ डिसेंबर २०२६ पासून", date(2026, 12, 22)),
        ("31/02/2026", None),
        ("no date here", None),
        (None, None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_find_dates_keeps_order_and_dedupes():
    text = "Moved from 22/12/2026 to 5 January 2027 (earlier 22.12.2026)."
    assert find_dates(text) == [date(2026, 12, 22), date(2027, 1, 5)]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Circular No. 296/2026", "296/2026"),
        ("परिपत्रक क्र. २९६/२०२६", "296/2026"),
        ("Circular No. 0296-2026", "296/2026"),
        ("Circular 296 of 2026", "296/2026"),
        ("जा.क्र.परीक्षा/एस अँड टी/३४६०", None),
        (None, None),
    ],
)
def test_circular_number(text, expected):
    assert circular_number(text) == expected


def test_strip_dates_hides_date_parts_from_number_matching():
    assert circular_number(strip_dates("Exam on 05/01/2027")) is None


def test_norm_label():
    assert norm_label("B.E.") == norm_label("BE") == "be"


def test_listing_number_reads_only_a_number_after_the_word_circular():
    from notice_map.normalize import listing_number

    assert listing_number("परिपत्रक क्र. ७८३-२०२६ - दिनांक 23 ऑक्टोबर, 2026") == "783/2026"
    assert listing_number("परिपत्रक क्र. ८९९-२०२६ _04122026") == "899/2026"
    assert listing_number("Circular No. 296/2026") == "296/2026"
    assert listing_number("AISHE 2025-2026 Date ExtensionLetter_Final_10122026") is None
    assert listing_number("Circular_428_23.11.2026_23112026") is None
    assert listing_number(None) is None
