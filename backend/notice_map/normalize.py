"""Turn the messy text found on circulars into comparable values.

SPPU circulars mix Marathi and English, Devanagari and ASCII digits, and many
date and number formats. Everything downstream compares the normalised forms
produced here, never raw strings.
"""

from __future__ import annotations

import re
from datetime import date

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_MONTHS = {
    # English
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    # Marathi
    "जानेवारी": 1, "फेब्रुवारी": 2, "मार्च": 3, "एप्रिल": 4, "मे": 5, "जून": 6,
    "जुलै": 7, "ऑगस्ट": 8, "सप्टेंबर": 9, "ऑक्टोबर": 10, "नोव्हेंबर": 11,
    "डिसेंबर": 12,
}  # fmt: skip

_NUMERIC_DATE = re.compile(r"\b(\d{1,2})\s*[./\-]\s*(\d{1,2})\s*[./\-]\s*(\d{2,4})\b")
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
# Devanagari vowel signs are combining marks, which \w does not match, so the
# month word is spelled out as Latin letters or the Devanagari block.
_WORD_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-zऀ-ॿ]+)\.?,?\s+(\d{4})\b")
_CIRCULAR_NO = re.compile(r"(\d{1,5})\s*[/\-–]\s*(\d{4})")
_CIRCULAR_NO_OF = re.compile(r"(\d{1,5})\s+of\s+(\d{4})", re.IGNORECASE)


def ascii_digits(text: str) -> str:
    """Replace Devanagari digits with ASCII digits."""
    return text.translate(_DEVANAGARI_DIGITS)


def _safe_date(year: int, month: int, day: int) -> date | None:
    if year < 100:
        year += 2000
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_date(text: str | None) -> date | None:
    """Parse the first date in ``text``. Day comes before month (Indian usage)."""
    if not text:
        return None
    t = ascii_digits(text)
    if m := _ISO_DATE.search(t):
        return _safe_date(int(m[1]), int(m[2]), int(m[3]))
    if m := _NUMERIC_DATE.search(t):
        return _safe_date(int(m[3]), int(m[2]), int(m[1]))
    for m in _WORD_DATE.finditer(t):
        month = _MONTHS.get(m[2].lower())
        if month:
            return _safe_date(int(m[3]), month, int(m[1]))
    return None


def find_dates(text: str | None) -> list[date]:
    """Every date mentioned in ``text``, in order of appearance, without duplicates."""
    if not text:
        return []
    t = ascii_digits(text)
    found: list[tuple[int, date]] = []
    for m in _ISO_DATE.finditer(t):
        if d := _safe_date(int(m[1]), int(m[2]), int(m[3])):
            found.append((m.start(), d))
    for m in _NUMERIC_DATE.finditer(t):
        if d := _safe_date(int(m[3]), int(m[2]), int(m[1])):
            found.append((m.start(), d))
    for m in _WORD_DATE.finditer(t):
        month = _MONTHS.get(m[2].lower())
        if month and (d := _safe_date(int(m[3]), month, int(m[1]))):
            found.append((m.start(), d))
    out: list[date] = []
    for _, d in sorted(found, key=lambda pair: pair[0]):
        if d not in out:
            out.append(d)
    return out


def strip_dates(text: str) -> str:
    """Remove numeric dates so their parts are not mistaken for circular numbers."""
    t = ascii_digits(text)
    t = _ISO_DATE.sub(" ", t)
    return _NUMERIC_DATE.sub(" ", t)


def circular_number(text: str | None) -> str | None:
    """Normalise a circular reference such as 'Circular No. २९६/२०२६' to '296/2026'."""
    if not text:
        return None
    t = ascii_digits(text)
    m = _CIRCULAR_NO.search(t) or _CIRCULAR_NO_OF.search(t)
    if not m:
        return None
    return f"{int(m[1])}/{m[2]}"


_LISTED_NO = re.compile(r"(?:परिपत्रक|circular)\s*(?:क्र\.?|no\.?|number)?\s*[:.]?\s*", re.IGNORECASE)


def listing_number(title: str | None) -> str | None:
    """The circular number in a listing title such as 'परिपत्रक क्र. ७८३-२०२६ - ...'.

    Only a number right after the word circular counts, so titles like
    'AISHE 2025-2026' or a trailing upload date are not mistaken for one.
    """
    if not title:
        return None
    m = _LISTED_NO.search(title)
    return circular_number(title[m.end() : m.end() + 20]) if m else None


def circular_sort_key(number: str | None) -> tuple[int, int]:
    """(year, serial) for a normalised circular number, for ordering within a day."""
    if not number or "/" not in number:
        return (0, 0)
    serial, year = number.split("/", 1)
    try:
        return (int(year), int(serial))
    except ValueError:
        return (0, 0)


def norm_label(text: str | None) -> str:
    """Lower-case label with punctuation and spaces removed: 'B.E.' -> 'be'."""
    if not text:
        return ""
    return re.sub(r"[\s.\-_/()]+", "", text.lower())
