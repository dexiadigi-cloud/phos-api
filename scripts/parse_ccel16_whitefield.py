#!/usr/bin/env python3
"""Parse George Whitefield, Sermon Collections (1739-1797) into the Phos
staging SQLite db data/staging/ccel16_whitefield.db.

Seven collections, 126 sermons, one row per sermon keyed to its anchor
text verse; the collection + sermon number + title goes in the title
column. Stdlib only.

SOURCES (staged at data/raw_direct_20261114/whitefield-sermons/):
- Selected Sermons (CCEL plain text, 59): rule-line blocks; titles from
  the TOC numeric list (01-59) verbatim; anchor ref from the header
  ("Book ch:v -- "quote""); footnote blocks append to the preceding
  sermon. Two CCEL misprints corrected (Ps 14:10-11 -> Ps 45:10-11;
  Ps 55:45 -> Ps 105:45), both caught because the printed ref fails
  per-chapter verse-count validation. Eleven refs have no header ref
  in the CCEL file and are recovered from the sermon body or a sibling
  collection (see RECOVERY), incl. #51 (2 Cor 13:5, confirmed from
  the 1740 printing epigraph and Works vol. VI contents).
- Eighteen Sermons (1797, EEBO-TCP TEI XML, CC0, 18): <div
  type="sermon"> elements; title from the second <head>; anchor ref
  from the <epigraph><bibl> (roman numerals, e.g. "PSALM xlvi. I-6").
  Long-s normalized; <g ref="char:EOLhyphen"/> joins split words.
  The 1820 IA text is a backup and is NOT ingested.
- Five djvu collections (49), microfilm OCR: split points are fixed
  line numbers recorded in this script with their evidence (headings,
  epigraphs, running heads, doxology closes); each chunk is verified
  against its expected title/epigraph and the match quality is logged.
  Sequence order wins over the garbled printed numeral (Various
  VII/VIII swap). OCR cleanup at ingest as usual (long-s, running
  heads, bare page numbers, junk lines, library tail).

The staged editions are the nearest verified editions (1742, 1751,
1747, 1739) where the listed years have no IA holdings.
"""
import re
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "whitefield-sermons"
STAGING_DB = PROJ / "data" / "staging" / "ccel16_whitefield.db"
LOG_PATH = PROJ / "data" / "staging" / "ccel16_whitefield.log"
SOURCE_ID = "whitefield"

BOOK_ORDER = {
    "Genesis": 1, "Exodus": 2, "Leviticus": 3, "Numbers": 4, "Deuteronomy": 5,
    "Joshua": 6, "Judges": 7, "Ruth": 8, "1 Samuel": 9, "2 Samuel": 10,
    "1 Kings": 11, "2 Kings": 12, "1 Chronicles": 13, "2 Chronicles": 14,
    "Ezra": 15, "Nehemiah": 16, "Esther": 17, "Job": 18, "Psalms": 19,
    "Proverbs": 20, "Ecclesiastes": 21, "Song of Songs": 22, "Isaiah": 23,
    "Jeremiah": 24, "Lamentations": 25, "Ezekiel": 26, "Daniel": 27,
    "Hosea": 28, "Joel": 29, "Amos": 30, "Obadiah": 31, "Jonah": 32,
    "Micah": 33, "Nahum": 34, "Habakkuk": 35, "Zephaniah": 36, "Haggai": 37,
    "Zechariah": 38, "Malachi": 39, "Matthew": 40, "Mark": 41, "Luke": 42,
    "John": 43, "Acts": 44, "Romans": 45, "1 Corinthians": 46,
    "2 Corinthians": 47, "Galatians": 48, "Ephesians": 49, "Philippians": 50,
    "Colossians": 51, "1 Thessalonians": 52, "2 Thessalonians": 53,
    "1 Timothy": 54, "2 Timothy": 55, "Titus": 56, "Philemon": 57,
    "Hebrews": 58, "James": 59, "1 Peter": 60, "2 Peter": 61, "1 John": 62,
    "2 John": 63, "3 John": 64, "Jude": 65, "Revelation": 66,
}

CHAPTERS = {
    "Genesis": 50, "Exodus": 40, "Leviticus": 27, "Numbers": 36,
    "Deuteronomy": 34, "Joshua": 24, "Judges": 21, "Ruth": 4,
    "1 Samuel": 31, "2 Samuel": 24, "1 Kings": 22, "2 Kings": 25,
    "1 Chronicles": 29, "2 Chronicles": 36, "Ezra": 10, "Nehemiah": 13,
    "Esther": 10, "Job": 42, "Psalms": 150, "Proverbs": 31,
    "Ecclesiastes": 12, "Song of Songs": 8, "Isaiah": 66, "Jeremiah": 52,
    "Lamentations": 5, "Ezekiel": 48, "Daniel": 12, "Hosea": 14,
    "Joel": 3, "Amos": 9, "Obadiah": 1, "Jonah": 4, "Micah": 7,
    "Nahum": 3, "Habakkuk": 3, "Zephaniah": 3, "Haggai": 2,
    "Zechariah": 14, "Malachi": 4, "Matthew": 28, "Mark": 16,
    "Luke": 24, "John": 21, "Acts": 28, "Romans": 16,
    "1 Corinthians": 16, "2 Corinthians": 13, "Galatians": 6,
    "Ephesians": 6, "Philippians": 4, "Colossians": 4,
    "1 Thessalonians": 5, "2 Thessalonians": 3, "1 Timothy": 6,
    "2 Timothy": 4, "Titus": 3, "Philemon": 1, "Hebrews": 13,
    "James": 5, "1 Peter": 5, "2 Peter": 3, "1 John": 5, "2 John": 1,
    "3 John": 1, "Jude": 1, "Revelation": 22,
}

# Verse counts per chapter, derived 2026-11-16 from the live
# Phos DB (read-only): SELECT book, chapter, MAX(verse) FROM
# interlinear_words GROUP BY book, chapter (1,189 chapters).
# Used only to key whole-chapter refs (e.g. a sermon on an
# entire Psalm) exactly. The parser never writes to the live DB.
VERSES = {
    "Genesis": [31, 25, 24, 26, 32, 22, 24, 22, 29, 32, 32, 20, 18, 24, 21, 16, 27, 33, 38, 18, 34, 24, 20, 67, 34, 35, 46, 22, 35, 43, 55, 32, 20, 31, 29, 43, 36, 30, 23, 23, 57, 38, 34, 34, 28, 34, 31, 22, 33, 26],
    "Exodus": [22, 25, 22, 31, 23, 30, 25, 32, 35, 29, 10, 51, 22, 31, 27, 36, 16, 27, 25, 26, 36, 31, 33, 18, 40, 37, 21, 43, 46, 38, 18, 35, 23, 35, 35, 38, 29, 31, 43, 38],
    "Leviticus": [17, 16, 17, 35, 19, 30, 38, 36, 24, 20, 47, 8, 59, 57, 33, 34, 16, 30, 37, 27, 24, 33, 44, 23, 55, 46, 34],
    "Numbers": [54, 34, 51, 49, 31, 27, 89, 26, 23, 36, 35, 16, 33, 45, 41, 50, 13, 32, 22, 29, 35, 41, 30, 25, 18, 65, 23, 31, 40, 16, 54, 42, 56, 29, 34, 13],
    "Deuteronomy": [46, 37, 29, 49, 33, 25, 26, 20, 29, 22, 32, 32, 18, 29, 23, 22, 20, 22, 21, 20, 23, 30, 25, 22, 19, 19, 26, 68, 29, 20, 30, 52, 29, 12],
    "Joshua": [18, 24, 17, 24, 15, 27, 26, 35, 27, 43, 23, 24, 33, 15, 63, 10, 18, 28, 51, 9, 45, 34, 16, 33],
    "Judges": [36, 23, 31, 24, 31, 40, 25, 35, 57, 18, 40, 15, 25, 20, 20, 31, 13, 31, 30, 48, 25],
    "Ruth": [22, 23, 18, 22],
    "1 Samuel": [28, 36, 21, 22, 12, 21, 17, 22, 27, 27, 15, 25, 23, 52, 35, 23, 58, 30, 24, 42, 15, 23, 29, 22, 44, 25, 12, 25, 11, 31, 13],
    "2 Samuel": [27, 32, 39, 12, 25, 23, 29, 18, 13, 19, 27, 31, 39, 33, 37, 23, 29, 33, 43, 26, 22, 51, 39, 25],
    "1 Kings": [53, 46, 28, 34, 18, 38, 51, 66, 28, 29, 43, 33, 34, 31, 34, 34, 24, 46, 21, 43, 29, 53],
    "2 Kings": [18, 25, 27, 44, 27, 33, 20, 29, 37, 36, 21, 21, 25, 29, 38, 20, 41, 37, 37, 21, 26, 20, 37, 20, 30],
    "1 Chronicles": [54, 55, 24, 43, 26, 81, 40, 40, 44, 14, 47, 40, 14, 17, 29, 43, 27, 17, 19, 8, 30, 19, 32, 31, 31, 32, 34, 21, 30],
    "2 Chronicles": [17, 18, 17, 22, 14, 42, 22, 18, 31, 19, 23, 16, 22, 15, 19, 14, 19, 34, 11, 37, 20, 12, 21, 27, 28, 23, 9, 27, 36, 27, 21, 33, 25, 33, 27, 23],
    "Ezra": [11, 70, 13, 24, 17, 22, 28, 36, 15, 44],
    "Nehemiah": [11, 20, 32, 23, 19, 19, 73, 18, 38, 39, 36, 47, 31],
    "Esther": [22, 23, 15, 17, 14, 14, 10, 17, 32, 3],
    "Job": [22, 13, 26, 21, 27, 30, 21, 22, 35, 22, 20, 25, 28, 22, 35, 22, 16, 21, 29, 29, 34, 30, 17, 25, 6, 14, 23, 28, 25, 31, 40, 22, 33, 37, 16, 33, 24, 41, 30, 24, 34, 17],
    "Psalms": [6, 12, 8, 8, 12, 10, 17, 9, 20, 18, 7, 8, 6, 7, 5, 11, 15, 50, 14, 9, 13, 31, 6, 10, 22, 12, 14, 9, 11, 12, 24, 11, 22, 22, 28, 12, 40, 22, 13, 17, 13, 11, 5, 26, 17, 11, 9, 14, 20, 23, 19, 9, 6, 7, 23, 13, 11, 11, 17, 12, 8, 12, 11, 10, 13, 20, 7, 35, 36, 5, 24, 20, 28, 23, 10, 12, 20, 72, 13, 19, 16, 8, 18, 12, 13, 17, 7, 18, 52, 17, 16, 15, 5, 23, 11, 13, 12, 9, 9, 5, 8, 28, 22, 35, 45, 48, 43, 13, 31, 7, 10, 10, 9, 8, 18, 19, 2, 29, 176, 7, 8, 9, 4, 8, 5, 6, 5, 6, 8, 8, 3, 18, 3, 3, 21, 26, 9, 8, 24, 13, 10, 7, 12, 15, 21, 10, 20, 14, 9, 6],
    "Proverbs": [33, 22, 35, 27, 23, 35, 27, 36, 18, 32, 31, 28, 25, 35, 33, 33, 28, 24, 29, 30, 31, 29, 35, 34, 28, 28, 27, 28, 27, 33, 31],
    "Ecclesiastes": [18, 26, 22, 16, 20, 12, 29, 17, 18, 20, 10, 14],
    "Song of Songs": [17, 17, 11, 16, 16, 13, 13, 14],
    "Isaiah": [31, 22, 26, 6, 30, 13, 25, 22, 21, 34, 16, 6, 22, 32, 9, 14, 14, 7, 25, 6, 17, 25, 18, 23, 12, 21, 13, 29, 24, 33, 9, 20, 24, 17, 10, 22, 38, 22, 8, 31, 29, 25, 28, 28, 25, 13, 15, 22, 26, 11, 23, 15, 12, 17, 13, 12, 21, 14, 21, 22, 11, 12, 19, 12, 25, 24],
    "Jeremiah": [19, 37, 25, 31, 31, 30, 34, 22, 26, 25, 23, 17, 27, 22, 21, 21, 27, 23, 15, 18, 14, 30, 40, 10, 38, 24, 22, 17, 32, 24, 40, 44, 26, 22, 19, 32, 21, 28, 18, 16, 18, 22, 13, 30, 5, 28, 7, 47, 39, 46, 64, 34],
    "Lamentations": [22, 22, 66, 22, 22],
    "Ezekiel": [28, 10, 27, 17, 17, 14, 27, 18, 11, 22, 25, 28, 23, 23, 8, 63, 24, 32, 14, 49, 32, 31, 49, 27, 17, 21, 36, 26, 21, 26, 18, 32, 33, 31, 15, 38, 28, 23, 29, 49, 26, 20, 27, 31, 25, 24, 23, 35],
    "Daniel": [21, 49, 30, 37, 31, 28, 28, 27, 27, 21, 45, 13],
    "Hosea": [11, 23, 5, 19, 15, 11, 16, 14, 17, 15, 12, 14, 16, 9],
    "Joel": [20, 32, 21],
    "Amos": [15, 16, 15, 13, 27, 14, 17, 14, 15],
    "Obadiah": [21],
    "Jonah": [17, 10, 10, 11],
    "Micah": [16, 13, 12, 13, 15, 16, 20],
    "Nahum": [15, 13, 19],
    "Habakkuk": [17, 20, 19],
    "Zephaniah": [18, 15, 20],
    "Haggai": [15, 23],
    "Zechariah": [21, 13, 10, 14, 11, 15, 14, 23, 17, 12, 17, 14, 9, 21],
    "Malachi": [14, 17, 18, 6],
    "Matthew": [25, 23, 17, 25, 48, 34, 29, 34, 38, 42, 30, 50, 58, 36, 39, 28, 27, 35, 30, 34, 46, 46, 39, 51, 46, 75, 66, 20],
    "Mark": [45, 28, 35, 41, 43, 56, 37, 38, 50, 52, 33, 44, 37, 72, 47, 20],
    "Luke": [80, 52, 38, 44, 39, 49, 50, 56, 62, 42, 54, 59, 35, 35, 32, 31, 37, 43, 48, 47, 38, 71, 56, 53],
    "John": [51, 25, 36, 54, 47, 71, 53, 59, 41, 42, 57, 50, 38, 31, 27, 33, 26, 40, 42, 31, 25],
    "Acts": [26, 47, 26, 37, 42, 15, 60, 40, 43, 48, 30, 25, 52, 28, 41, 40, 34, 28, 41, 38, 40, 30, 35, 27, 27, 32, 44, 31],
    "Romans": [32, 29, 31, 25, 21, 23, 25, 39, 33, 21, 36, 21, 14, 23, 33, 27],
    "1 Corinthians": [31, 16, 23, 21, 13, 20, 40, 13, 27, 33, 34, 31, 13, 40, 58, 24],
    "2 Corinthians": [24, 17, 18, 18, 21, 18, 16, 24, 15, 18, 33, 21, 14],
    "Galatians": [24, 21, 29, 31, 26, 18],
    "Ephesians": [23, 22, 21, 32, 33, 24],
    "Philippians": [30, 30, 21, 23],
    "Colossians": [29, 23, 25, 18],
    "1 Thessalonians": [10, 20, 13, 18, 28],
    "2 Thessalonians": [12, 17, 18],
    "1 Timothy": [20, 15, 16, 16, 25, 21],
    "2 Timothy": [18, 26, 17, 22],
    "Titus": [16, 15, 15],
    "Philemon": [25],
    "Hebrews": [14, 18, 19, 16, 14, 20, 28, 13, 28, 39, 40, 29, 25],
    "James": [27, 26, 18, 17, 20],
    "1 Peter": [25, 25, 22, 19, 14],
    "2 Peter": [21, 22, 18],
    "1 John": [10, 29, 24, 21, 21],
    "2 John": [13],
    "3 John": [14],
    "Jude": [25],
    "Revelation": [20, 29, 22, 11, 14, 17, 17, 13, 21, 11, 19, 17, 18, 20, 8, 21, 18, 24, 21, 15, 27, 21],
}

BOOK_TOKENS = {
    "gen": "Genesis", "genesis": "Genesis",
    "exod": "Exodus", "ex": "Exodus", "exodus": "Exodus",
    "lev": "Leviticus", "leviticus": "Leviticus",
    "num": "Numbers", "numb": "Numbers", "numbers": "Numbers",
    "deut": "Deuteronomy", "deuteronomy": "Deuteronomy",
    "josh": "Joshua", "joshua": "Joshua",
    "judg": "Judges", "jud": "Judges", "judges": "Judges",
    "ruth": "Ruth",
    "1 sam": "1 Samuel", "1 samuel": "1 Samuel",
    "2 sam": "2 Samuel", "2 samuel": "2 Samuel",
    "1 kin": "1 Kings", "1 kings": "1 Kings",
    "2 kin": "2 Kings", "2 kings": "2 Kings",
    "1 chron": "1 Chronicles", "1 chronicles": "1 Chronicles",
    "2 chron": "2 Chronicles", "2 chronicles": "2 Chronicles",
    "ezra": "Ezra", "neh": "Nehemiah", "nehemiah": "Nehemiah",
    "esth": "Esther", "est": "Esther", "esther": "Esther",
    "job": "Job", "ps": "Psalms", "psalm": "Psalms", "psalms": "Psalms",
    "prov": "Proverbs", "proverbs": "Proverbs",
    "eccles": "Ecclesiastes", "eccl": "Ecclesiastes",
    "ecclesiastes": "Ecclesiastes",
    "song": "Song of Songs", "cant": "Song of Songs",
    "song of solomon": "Song of Songs", "song of songs": "Song of Songs",
    "sol": "Song of Songs",
    "isa": "Isaiah", "isai": "Isaiah", "isaiah": "Isaiah",
    "jer": "Jeremiah", "jeremiah": "Jeremiah",
    "lam": "Lamentations", "lamentations": "Lamentations",
    "ezek": "Ezekiel", "ezekiel": "Ezekiel",
    "dan": "Daniel", "daniel": "Daniel",
    "hos": "Hosea", "hosea": "Hosea", "joel": "Joel",
    "amos": "Amos", "obad": "Obadiah", "obadiah": "Obadiah",
    "jonah": "Jonah", "jon": "Jonah", "mic": "Micah", "micah": "Micah",
    "nah": "Nahum", "nahum": "Nahum", "hab": "Habakkuk",
    "habakkuk": "Habakkuk", "zeph": "Zephaniah", "zephaniah": "Zephaniah",
    "hag": "Haggai", "haggai": "Haggai",
    "zech": "Zechariah", "zechariah": "Zechariah",
    "mal": "Malachi", "mai": "Malachi", "malachi": "Malachi",
    "matt": "Matthew", "mat": "Matthew", "matthew": "Matthew",
    "mark": "Mark", "luke": "Luke", "john": "John",
    "st john": "John", "st matthew": "Matthew", "st mark": "Mark",
    "st luke": "Luke",
    "acts": "Acts", "rom": "Romans", "romans": "Romans",
    "1 cor": "1 Corinthians", "1 corinthians": "1 Corinthians",
    "2 cor": "2 Corinthians", "2 corinthians": "2 Corinthians",
    "gal": "Galatians", "galatians": "Galatians",
    "eph": "Ephesians", "ephesians": "Ephesians",
    "phil": "Philippians", "philippians": "Philippians",
    "col": "Colossians", "colossians": "Colossians",
    "1 thess": "1 Thessalonians", "1 thessalonians": "1 Thessalonians",
    "2 thess": "2 Thessalonians", "2 thessalonians": "2 Thessalonians",
    "1 tim": "1 Timothy", "1 timothy": "1 Timothy",
    "2 tim": "2 Timothy", "2 timothy": "2 Timothy",
    "tit": "Titus", "titus": "Titus",
    "philem": "Philemon", "philemon": "Philemon",
    "heb": "Hebrews", "hebrews": "Hebrews",
    "jam": "James", "james": "James",
    "1 pet": "1 Peter", "1 peter": "1 Peter",
    "2 pet": "2 Peter", "2 peter": "2 Peter",
    "1 john": "1 John", "2 john": "2 John", "3 john": "3 John",
    "jude": "Jude", "rev": "Revelation", "revelation": "Revelation",
}

# OCR misspellings of book names observed in the staged CCEL text
# (beyond the capital-I-for-lowercase-l case handled inline in
# parse_ref_match).
OCR_BOOK_ALIASES = {
    "maalachi": "Malachi",
    "zechaariah": "Zechariah",
}

# Roman-numeral chapter refs ("2 Corinthians v 20,21" = 2 Cor 5:20-21).
ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500,
                "m": 1000}


def roman_to_int(s):
    s = s.lower()
    total = 0
    prev = 0
    for ch in reversed(s):
        v = ROMAN_VALUES.get(ch)
        if v is None:
            return None
        total += v if v >= prev else -v
        prev = max(prev, v)
    return total if 1 <= total <= 150 else None


SMALL_WORDS = {"a", "an", "the", "and", "or", "of", "to", "in", "on",
               "for", "by", "with", "from", "at", "as", "but", "nor"}


def norm_title(raw):
    """Title-case an ALL-CAPS title; otherwise keep the printed title
    (CCEL titles are already cased), stripping a trailing period and
    bracketed footnote numbers like [5]."""
    t = re.sub(r"\s+", " ", raw).strip()
    t = re.sub(r"\s*\[\d+\]\s*", " ", t).strip()
    t = re.sub(r"\s+", " ", t).strip()
    if t.endswith(".") and not t.endswith('."'):
        t = t[:-1]
    letters = [c for c in t if c.isalpha()]
    if letters and sum(1 for c in letters if c.isupper()) >= 0.8 * len(letters):
        words = t.split(" ")
        out = []
        for k, w in enumerate(words):
            parts = w.split("-")
            done = []
            for p in parts:
                low = p.lower()
                if k not in (0, len(words) - 1) and low in SMALL_WORDS \
                        and "'" not in p:
                    done.append(low)
                else:
                    done.append(p[:1].upper() + p[1:].lower() if p else p)
            out.append("-".join(done))
        t = " ".join(out)
    return t

def book_from_token(tok):
    t = re.sub(r"[^a-z0-9 ]", "", tok.lower())
    t = re.sub(r"\s+", " ", t).strip()
    return BOOK_TOKENS.get(t)


# An anchor ref in the header region: book (full or abbreviated, with
# optional leading numeral, up to three words: "Song of Solomon") +
# chapter + ":" + verse(s). The book/chapter separator may be missing
# ("Luke15:10") or a comma ("Ezekiel, 36:27"). \s matches newlines, so
# a ref wrapped across lines still matches.
REF = re.compile(
    r"""((?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,14}(?:\s+[A-Za-z][A-Za-z\.']{1,14}){0,2})\s*,?\s*"""
    r"""(\d{1,3})\s*:\s*(\d{1,3})"""
    r"""(?:\s*[-–]\s*(?:(\d{1,3})\s*:\s*)?(\d{1,3}))?"""
    r"""(?:\s*,\s*(\d{1,3}))?""", re.X)

DELIVERED_LINE = re.compile(
    r"""DELIVERED|PUBLISHED|INTENDED\s+FOR\s+READING|PREACHED|"""
    r"""A\s+SERMON\b|BY\s+(C\.?\s*H\.?|THE\s+REV)|AT\s+THE|AT\s+\[|"""
    r"""FOR\s+THE\s+NEW\s+YEAR|FROM\s+THE\s+SICK|HELD\s+AT|"""
    r"""ON\s+(SUNDAY|SABBATH|THURSDAY|WEDNESDAY|MONDAY|TUESDAY|FRIDAY|"""
    r"""SATURDAY|LORD'?S-DAY)|BEING\s+THE\s+DAY|TOOK\s+PLACE""", re.I)


def resolve_book(m):
    """Resolve the book name of a ref match -> (book, book_abs_start)
    or (None, None). The book group is greedy, so a match like
    "and the Lord 3:16" can over-capture; resolve by trying the
    longest token first, then trimming leading words. The token is
    split on non-alphanumerics so punctuation cannot glue a preceding
    word onto the book name ("ath.'Revelation" -> "ath",
    "Revelation"; "Lord.'Luke" -> "Lord", "Luke"). book_abs_start
    is the character offset of the resolved book name inside the
    searched text, for the quote-followed check.
    """
    raw_book = m.group(1)
    words = re.findall(r"[A-Za-z0-9]+", raw_book)
    book = None
    start_k = None
    for k in range(len(words)):
        cand = " ".join(words[k:])
        book = book_from_token(cand)
        if book is not None:
            start_k = k
            break
    if book is None:
        # A leading numeral glued to the book name ("2Samuel 14:14",
        # "2Corinthians 5:10"): the regex cannot start on the digit,
        # so the match begins at the book word; prepend the digit
        # immediately before the match.
        prev = m.string[m.start() - 1] if m.start() > 0 else ""
        if prev in "123":
            for k in range(len(words)):
                cand = f"{prev} " + " ".join(words[k:])
                book = book_from_token(cand)
                if book is not None:
                    start_k = k
                    break
    if book is None:
        # OCR-mangled book names: a capital I for a lowercase l
        # ("EzekieI" for Ezekiel), plus the specific misspellings
        # observed in the staged text.
        for k in range(len(words)):
            cand = " ".join(words[k:])
            for fixed in (cand.replace("I", "l"),
                          OCR_BOOK_ALIASES.get(cand.lower())):
                if fixed:
                    book = book_from_token(fixed)
                    if book is not None:
                        start_k = k
                        break
            if book is not None:
                break
    if book is None:
        return (None, None)
    runs = list(re.finditer(r"[A-Za-z0-9]+", m.group(0)))
    book_abs_start = m.start() + runs[start_k].start() \
        if start_k < len(runs) else m.start()
    return (book, book_abs_start)


def parse_ref_match(m):
    """-> (book, sc, sv, ec, ev, book_abs_start) or None."""
    book, book_abs_start = resolve_book(m)
    if book is None:
        return None
    sc = int(m.group(2))
    sv = int(m.group(3))
    if m.group(4) is not None:
        ec = int(m.group(4))
        ev = int(m.group(5))
    elif m.group(5) is not None:
        ec = sc
        ev = int(m.group(5))
    elif m.group(6) is not None:
        ec = sc
        ev = int(m.group(6))
    else:
        ec, ev = sc, sv
    if sc == ec and ev < sv:
        ev = sv
    return (book, sc, sv, ec, ev, book_abs_start)


# Roman-numeral chapter refs: "2 Corinthians v 20,21" = 2 Cor 5:20-21.
REF_ROMAN = re.compile(
    r"""((?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,14}(?:\s+[A-Za-z][A-Za-z\.']{1,14}){0,2})\s+"""
    r"""([ivxlcdm]{1,5})\s+(\d{1,3})"""
    r"""(?:\s*[-–]\s*(\d{1,3}))?"""
    r"""(?:\s*,\s*(\d{1,3}))?""", re.I)

# Comma-separated verses without a colon, for single-chapter books
# only: "Jude 24,25" = Jude 1:24-25; "Jude 1,2" = Jude 1:1-2.
REF_COMMA = re.compile(
    r"""((?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,14}(?:\s+[A-Za-z][A-Za-z\.']{1,14}){0,2})\s+"""
    r"""(\d{1,3})\s*,\s*(\d{1,3})(?:\s*,\s*(\d{1,3}))?\s*\.?\s*$""", re.M)


def int_to_roman(n):
    out = ""
    for val, sym in ((100, "c"), (90, "xc"), (50, "l"), (40, "xl"),
                     (10, "x"), (9, "ix"), (5, "v"), (4, "iv"),
                     (1, "i")):
        while n >= val:
            out += sym
            n -= val
    return out


def parse_roman_match(m):
    """-> (book, sc, sv, ec, ev, book_abs_start) or None. The roman
    token must re-encode canonically, so a word like "civil" (which
    is all roman letters) cannot pass as a chapter."""
    ch = roman_to_int(m.group(2))
    if ch is None or int_to_roman(ch) != m.group(2).lower():
        return None
    book, book_abs_start = resolve_book(m)
    if book is None:
        return None
    sv = int(m.group(3))
    if m.group(4) is not None:
        ev = int(m.group(4))
    elif m.group(5) is not None:
        ev = int(m.group(5))
    else:
        ev = sv
    if ev < sv:
        ev = sv
    return (book, ch, sv, ch, ev, book_abs_start)


def parse_comma_match(m):
    """-> (book, sc, sv, ec, ev, book_abs_start) or None. Only for
    single-chapter books, where "Book a,b" unambiguously means
    verses a-b of chapter 1."""
    book, book_abs_start = resolve_book(m)
    if book is None or CHAPTERS.get(book) != 1:
        return None
    vs = [int(m.group(2)), int(m.group(3))]
    if m.group(4) is not None:
        vs.append(int(m.group(4)))
    sv, ev = min(vs), max(vs)
    return (book, 1, sv, 1, ev, book_abs_start)


def ref_valid(ref):
    book, sc, sv, ec, ev = ref[:5]
    maxch = CHAPTERS.get(book)
    if maxch is None or not (1 <= sc <= maxch) or not (1 <= ec <= maxch):
        return False
    if sc > ec:
        return False
    if sc == ec and ev != 0 and sv != 0 and sv > ev:
        return False
    if sv > 176 or ev > 176:
        return False
    return True


# ---------------------------------------------------------------------------
# Whitefield-specific helpers
# ---------------------------------------------------------------------------

def ref_valid_full(ref):
    """Full validation: book/chapter in range AND verse within the
    chapter's verse count (VERSES table: book -> list of per-chapter
    counts). This is what catches the two CCEL misprints (Ps 14:10-11,
    Ps 55:45) that the loose check passes."""
    book, sc, sv, ec, ev = ref[:5]
    if not ref_valid(ref):
        return False
    chapters = VERSES.get(book)
    if chapters is None:
        return False
    if not (1 <= sc <= len(chapters)) or chapters[sc - 1] < sv:
        return False
    if not (1 <= ec <= len(chapters)) or chapters[ec - 1] < ev:
        return False
    return True


def ref_tuple(book, sc, sv, ec=None, ev=None):
    return (book, sc, sv, sc if ec is None else ec,
            sv if ev is None else ev)


# ---------------------------------------------------------------------------
# CCEL Selected Sermons (59)
# ---------------------------------------------------------------------------

# Refs with no header ref in the CCEL file, recovered from the sermon
# body ("the words of the text") or a sibling collection printing the
# same sermon. Keyed by sermon number.
RECOVERY = {
    7: ("Psalms", 107, 30, 107, 31),      # Thankfulness; Various X
    11: ("Ecclesiastes", 12, 1, 12, 1),   # Early Piety; Various III
    44: ("1 Corinthians", 1, 30, 1, 30),  # Wisdom; body quotes it as
                                           # "the words of the text"
    45: ("1 Corinthians", 2, 2, 2, 2),    # Knowledge of Jesus Christ
    46: ("1 Corinthians", 6, 11, 6, 11),  # Justification; Various VII
    48: ("2 Corinthians", 2, 11, 2, 11),  # Satan's Devices
    49: ("2 Corinthians", 5, 17, 5, 17),  # On Regeneration; Various I
    50: ("2 Corinthians", 6, 16, 6, 16),  # Christians, Temples
    51: ("2 Corinthians", 13, 5, 13, 5),  # Preservative vs Reprobate
                                           # Spirit; epigraph absent in
                                           # CCEL file. Confirmed from
                                           # the 1740 printing epigraph
                                           # ("Know ye not your own
                                           # selves, how that Jesus
                                           # Christ is in you, except ye
                                           # be Reprobates"), Works vol.
                                           # VI contents "2 Cor. xiii. 5",
                                           # SermonIndex / Grace Gems.
    54: ("1 Thessalonians", 5, 25, 5, 25),  # Intercession; Various V
    55: ("2 Timothy", 3, 12, 3, 12),      # Persecution; Nine III
}

# CCEL misprints: the printed ref fails verse-count validation.
# #05 prints "Psalm 14:10-11" but the quote is Ps 45:10-11 ("Hearken,
# O daughter..."; Ps 14 has only 7 verses). #06 prints "Psalm 55:45"
# but the quote is Ps 105:45 ("That they might observe his statutes
# ..."; the Ten contents independently give Ps 105:45).
MISPRINT = {
    5: ("Psalms", 45, 10, 45, 11),
    6: ("Psalms", 105, 45, 105, 45),
}

# Footnote blocks (1-based blk numbers in the CCEL file) and the sermon
# each appends to.
FOOTNOTE_APPEND = {7: 3, 10: 5, 12: 6, 17: 10, 67: 59}

TOC_ENTRY = re.compile(r"^\s*\[(\d+)\](\d+)\.\s*(.*)$")


def parse_toc_titles(lines):
    """Titles from the TOC numeric list (01-59), verbatim; multi-line
    titles joined; [n] footnote markers stripped."""
    titles = {}
    cur = None
    for line in lines:
        m = TOC_ENTRY.match(line)
        if m:
            cur = int(m.group(2))
            titles[cur] = m.group(3).strip()
        elif cur is not None and line.strip():
            titles[cur] += " " + line.strip()
    for n in titles:
        titles[n] = re.sub(r"\s*\[\d+\]\s*", " ", titles[n]).strip()
        titles[n] = re.sub(r"\s+", " ", titles[n]).strip()
        if titles[n].endswith("."):
            titles[n] = titles[n][:-1]
    return titles


def ccel_blocks(lines):
    """Split on CCEL horizontal-rule lines; return the list of blocks
    (each a list of lines), 1-based blk numbers alongside."""
    rules = [i for i, l in enumerate(lines)
             if re.match(r"^\s*_+\s*$", l)]
    out = []
    for k, (a, b) in enumerate(zip(rules, rules[1:])):
        out.append((k + 1, lines[a + 1:b]))
    return out


def first_blank_after(lines, start):
    for i in range(start, len(lines)):
        if not lines[i].strip():
            return i
    return None


def parse_ccel(warnings):
    """-> list of (num, ref, title, text) for the 59 Selected sermons."""
    lines = (RAW_DIR / "whitefield-selected-sermons-ccel.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    blocks = dict(ccel_blocks(lines))
    toc = parse_toc_titles(blocks[3])
    if len(toc) != 59:
        warnings.append(f"CCEL: TOC parsed {len(toc)} titles, expected 59")
    # Sermon blocks are blk4-blk66; footnote blocks blk7, 10, 12, 17, 67.
    sermon_blk = {}
    n = 0
    for blk_no in range(4, 67):
        if blk_no in FOOTNOTE_APPEND:
            continue
        n += 1
        sermon_blk[n] = blk_no
    assert len(sermon_blk) == 59, len(sermon_blk)
    rows = []
    for num in range(1, 60):
        blk = blocks[sermon_blk[num]]
        head = "\n".join(blk[:18])
        ref = None
        method = None
        for m in REF.finditer(head):
            r = parse_ref_match(m)
            if r and ref_valid_full(r):
                ref = r[:5]
                method = "header"
                break
        if ref is None and num in MISPRINT:
            ref = MISPRINT[num]
            method = "misprint-corrected"
            warnings.append(
                f"CCEL #{num:02d}: printed ref fails verse-count "
                f"validation; corrected to {ref[0]} {ref[1]}:{ref[2]}"
                + (f"-{ref[4]}" if ref[4] != ref[2] else "")
                + f" ({method})")
        if ref is None and num in RECOVERY:
            ref = RECOVERY[num]
            method = "recovery"
            warnings.append(
                f"CCEL #{num:02d}: no header ref in CCEL file; recovered "
                f"{ref[0]} {ref[1]}:{ref[2]}"
                + (f"-{ref[4]}" if ref[4] != ref[2] else "")
                + " (body/sibling collection; see script RECOVERY)")
        if ref is None:
            warnings.append(f"CCEL #{num:02d}: NO REF FOUND, skipped")
            continue
        # Body starts after the first blank line following the ref line.
        # For recovery sermons (no header ref) the body starts after the
        # first blank line following the title line(s).
        ref_line = None
        if method == "recovery":
            ref_line = 1
        else:
            for i, l in enumerate(blk[:18]):
                if re.search(r"\d+\s*:\s*\d+", l):
                    ref_line = i
                    break
            if ref_line is None:
                ref_line = 2
        b = first_blank_after(blk, ref_line)
        body_lines = blk[b + 1:] if b is not None else blk[ref_line + 1:]
        text = clean_text(body_lines)
        # Append the footnote block, if any, to this sermon.
        for foot_blk, target in FOOTNOTE_APPEND.items():
            if target == num:
                foot = blocks[foot_blk]
                text += "\n\n" + clean_text(foot)
                warnings.append(
                    f"CCEL #{num:02d}: footnote block blk{foot_blk} "
                    f"appended to sermon text")
        title = toc.get(num, "")
        if not title:
            warnings.append(f"CCEL #{num:02d}: no TOC title")
        full_title = f"Selected Sermons, {num}. {title}" if title \
            else f"Selected Sermons, {num}"
        rows.append((num, ref, full_title, text, method))
    return rows

# ---------------------------------------------------------------------------
# Shared text cleanup
# ---------------------------------------------------------------------------

LONG_S = "ſ"

RUNNING_HEAD = re.compile(
    r"(?i)\bS[e3]r\.?\s+[IVXL]{1,5}\b")
LIBRARY_JUNK = ("DATE DUE", "GAYLORD", "PRINCETON", "DEMCO",
                "Date Due", "Gaylord")


def clean_text(lines):
    """OCR / plain-text cleanup shared by CCEL and djvu bodies:
    long-s -> s, drop bare page-number lines and lines with no
    alphanumerics, drop running heads, cut the trailing library tail,
    collapse 3+ blank lines, strip trailing whitespace."""
    out = []
    for raw in lines:
        l = raw.replace(LONG_S, "s").rstrip()
        s = l.strip()
        if not s:
            out.append("")
            continue
        if re.fullmatch(r"[\d\s\.\,\:\;\-\—\|\*\/\(\)\[\]\{\}<>\"'=\+_~`#@!$%&?]+",
                        s):
            continue
        if not re.search(r"[A-Za-z0-9]", s):
            continue
        if RUNNING_HEAD.search(s) and len(s.split()) <= 12:
            continue
        if any(j in s for j in LIBRARY_JUNK) and len(out) > 100:
            break
        out.append(l)
    text = "\n".join(out)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


# ---------------------------------------------------------------------------
# Eighteen Sermons (1797, TCP TEI XML, CC0, 18)
# ---------------------------------------------------------------------------

TEI_NS = "{http://www.tei-c.org/ns/1.0}"


def tcp_text(el):
    """Text of an element, in document order. A <g ref="char:EOLhyphen"/>
    joins the split word: the hyphen at the end of the preceding text
    is dropped and the following text joins without a space. Long-s
    is normalized to s."""
    parts = []
    if el.text:
        parts.append(el.text)

    def walk(node):
        for child in node:
            tag = child.tag.replace(TEI_NS, "")
            if tag == "g" and child.get("ref") == "char:EOLhyphen":
                if parts:
                    parts[-1] = parts[-1].rstrip()
                    if parts[-1].endswith("-"):
                        parts[-1] = parts[-1][:-1]
            else:
                if child.text:
                    parts.append(child.text)
                walk(child)
            if child.tail:
                parts.append(child.tail)
    walk(el)
    return "".join(parts).replace(LONG_S, "s")


ROMAN_WORD = re.compile(r"^[ivxlcdm]+$", re.I)

# Book words that appear in the TCP bibls, incl. the plural
# "REVELATIONS" and the "Epistle" filler before JOHN.
TCP_BOOK_WORDS = {
    "revelations": "Revelation", "revelation": "Revelation",
    "psalm": "Psalms", "psalms": "Psalms",
    "john": "John", "mark": "Mark", "acts": "Acts",
    "deuteronomy": "Deuteronomy", "isaiah": "Isaiah",
    "numbers": "Numbers", "exodus": "Exodus", "romans": "Romans",
    "ecclesiastes": "Ecclesiastes", "genesis": "Genesis",
}


def parse_tcp_bibl(raw, warnings, num):
    """Parse a TCP <bibl> like "PSALM xlvi. I-6.", "3 Epistle JOHN ii.",
    "MARK xvi. ver. 15, 16.", "GENESIS xxviii. 12, &c." -> ref tuple.
    The roman chapter must re-encode canonically (so a word like
    "civil" cannot pass). For single-chapter books a lone roman token
    after the book is the verse, not the chapter."""
    t = raw.replace(LONG_S, "s").lower()
    t = re.sub(r"[.,;:]", " ", t)
    t = t.replace("—", " ").replace("-", " ")
    t = t.replace("&c", " ").replace("&", " ")
    t = re.sub(r"\b(epistle|ver|verse|verses|etc|&c)\b", " ", t)
    toks = [w for w in t.split() if w]
    # Leading numeral (1/2/3) belongs to the book.
    lead = None
    if toks and toks[0] in ("1", "2", "3"):
        lead = toks.pop(0)
    book = None
    bi = None
    for i, w in enumerate(toks):
        cand = ((lead + " ") if lead else "") + w
        # Full token first, so a leading numeral is honoured ("3 john"
        # -> "3 John"); the bare-word map is only for plurals like
        # "revelations" that BOOK_TOKENS does not carry.
        b = book_from_token(cand) or TCP_BOOK_WORDS.get(w)
        if b is not None:
            book, bi = b, i
            break
    if book is None:
        warnings.append(f"TCP #{num}: cannot resolve book in bibl {raw!r}")
        return None
    rest = toks[bi + 1:]
    if not rest:
        warnings.append(f"TCP #{num}: no chapter/verse in bibl {raw!r}")
        return None
    # Chapter: first roman token (canonical re-encode check).
    ch = None
    vi = None
    for i, w in enumerate(rest):
        if ROMAN_WORD.match(w):
            v = roman_to_int(w)
            if v is not None and int_to_roman(v) == w:
                ch, vi = v, i
                break
    if ch is None:
        # No roman chapter: single-chapter book, the first token is a
        # verse (arabic or roman).
        if CHAPTERS.get(book) == 1 and rest:
            v = rest[0]
            sv = int(v) if v.isdigit() else roman_to_int(v)
            if sv is None:
                warnings.append(
                    f"TCP #{num}: cannot parse verse in bibl {raw!r}")
                return None
            ev = sv
            if len(rest) > 1:
                w = rest[1]
                ev = int(w) if w.isdigit() else roman_to_int(w) or sv
            ref = ref_tuple(book, 1, sv, 1, ev)
            return ref if ref_valid_full(ref) else None
        warnings.append(f"TCP #{num}: no roman chapter in bibl {raw!r}")
        return None
    verses = []
    for w in rest[vi + 1:]:
        if w.isdigit():
            verses.append(int(w))
        elif ROMAN_WORD.match(w):
            v = roman_to_int(w)
            if v is not None and int_to_roman(v) == w:
                verses.append(v)
    if not verses:
        # Single-chapter book where the "chapter" token is the verse
        # ("3 Epistle JOHN ii." -> 3 John 1:2).
        if CHAPTERS.get(book) == 1 and 1 <= ch <= 176:
            ref = ref_tuple(book, 1, ch, 1, ch)
            return ref if ref_valid_full(ref) else None
        warnings.append(f"TCP #{num}: no verse in bibl {raw!r}")
        return None
    sv, ev = verses[0], verses[-1]
    if CHAPTERS.get(book) == 1 and ch > 1 and ch <= 176:
        # "3 JOHN ii" -- the chapter token is the verse.
        sv, ev, ch = ch, ch, 1
    ref = ref_tuple(book, ch, sv, ch, ev)
    if not ref_valid_full(ref):
        warnings.append(f"TCP #{num}: bibl {raw!r} -> invalid ref {ref}")
        return None
    return ref


# Expected refs for the 18 TCP sermons (from the Nov 16 verification
# note); the parser checks its own parse against these and logs any
# mismatch instead of silently keying wrong.
TCP_EXPECTED = {
    1: ("Revelation", 22, 21, 22, 21),
    2: ("Psalms", 46, 1, 46, 6),
    3: ("3 John", 1, 2, 1, 2),
    4: ("Mark", 16, 15, 16, 16),
    5: ("Acts", 3, 19, 3, 19),
    6: ("Deuteronomy", 33, 12, 33, 12),
    7: ("Isaiah", 48, 10, 48, 10),
    8: ("Isaiah", 60, 19, 60, 20),
    9: ("Isaiah", 24, 15, 24, 15),
    10: ("Numbers", 23, 23, 23, 23),
    11: ("Exodus", 3, 2, 3, 3),
    12: ("Psalms", 42, 5, 42, 5),
    13: ("Romans", 6, 3, 6, 4),
    14: ("John", 5, 40, 5, 40),
    15: ("Ecclesiastes", 6, 6, 6, 6),
    16: ("Isaiah", 60, 19, 60, 19),
    17: ("Genesis", 28, 12, 28, 12),
    18: ("John", 10, 27, 10, 28),
}


def parse_tcp(warnings):
    """-> list of (num, ref, title, text, method) for the 18 sermons."""
    path = RAW_DIR / "whitefield-eighteen-sermons-1797_tcp-n25065.xml"
    tree = ET.parse(str(path))
    root = tree.getroot()
    divs = root.findall(f".//{TEI_NS}div[@type='sermon']")
    if len(divs) != 18:
        warnings.append(f"TCP: found {len(divs)} sermon divs, expected 18")
    rows = []
    for div in divs:
        num = int(div.get("n"))
        heads = [tcp_text(h).strip()
                 for h in div.findall(f"{TEI_NS}head")]
        title = heads[1] if len(heads) > 1 else (heads[0] if heads else "")
        title = norm_title(title)
        bibl_el = div.find(f".//{TEI_NS}epigraph/{TEI_NS}bibl")
        bibl = tcp_text(bibl_el).strip() if bibl_el is not None else ""
        ref = parse_tcp_bibl(bibl, warnings, num) if bibl else None
        if ref is None:
            warnings.append(f"TCP #{num}: NO REF from bibl {bibl!r}, "
                            f"using expected {TCP_EXPECTED.get(num)}")
            ref = TCP_EXPECTED.get(num)
        elif ref != TCP_EXPECTED.get(num):
            warnings.append(
                f"TCP #{num}: parsed ref {ref} != expected "
                f"{TCP_EXPECTED.get(num)} (bibl {bibl!r}); keeping parsed")
        paras = []
        for p in div.findall(f".//{TEI_NS}p"):
            paras.append(tcp_text(p).strip())
        text = clean_text("\n\n".join(paras).splitlines())
        roman = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX",
                 "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII",
                 "XVIII")[num - 1]
        full_title = (f"Eighteen Sermons, {roman}. {title}"
                      if title else f"Eighteen Sermons, {roman}")
        rows.append((num, ref, full_title, text, "tcp-bibl"))
    return rows

# ---------------------------------------------------------------------------
# djvu collections (microfilm OCR, 49 sermons)
# ---------------------------------------------------------------------------
# Split points are 0-based line numbers: the first line of each sermon.
# Evidence per split is recorded in the comments; the parser verifies
# each chunk against its expected title/epigraph fragment (logged).
# Sequence order wins over the garbled printed numeral (Various
# VII/VIII: the heading at 5501 reads "SERMON VIII" but its text is
# the Justification sermon, 1 Cor 6:11; the true VIII, Cursing,
# Matt 5:34, starts at 6262).

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV"]

# Each entry: (collection label, file, [(split_line, numeral, title, ref,
#   head_fragment), ...])
# ref = (book, sc, sv, ec, ev). head_fragment must appear (after long-s
# normalization) in the chunk's first 250 lines; a miss is logged, not
# fatal (the split evidence stands on its own).
DJVU = [
    ("Nine Sermons", "whitefield-nine-sermons-1742_djvu.txt", [
        # I: epigraph line 647 "Jeremiah xxiii. 6.", title line 650.
        (640, "I", "The Lord Our Righteousness",
         ("Jeremiah", 23, 6, 23, 6), "xxiii. 6"),
        # II: quote lines 2203-2244 (Gen 3:15) precede the heading at
        # 2225 in OCR reading order; I ends "Amen" at 2187.
        (2200, "II", "The Seed of the Woman",
         ("Genesis", 3, 15, 3, 15), "Feed of the Woman"),
        # III: title line 3961, epigraph 3963 "TOTEN iii. 12."
        (3960, "III", "Persecution Every Christian's Lot",
         ("2 Timothy", 3, 12, 3, 12), "Persecution"),
        # IV: epigraph line 5543 "GENESIS xxii. 12."
        (5540, "IV", "Abraham's Offering Up His Son Isaac",
         ("Genesis", 22, 12, 22, 12), "GENESIS xxii. 12"),
        # V: title line 7242 "Saul's Conversion:", epigraph 7249
        # "ers ix. 22." (= Acts ix. 22); running head "Sen. V." 7703.
        (7240, "V", "Saul's Conversion",
         ("Acts", 9, 22, 9, 22), "Saul's Conversion"),
        # VI: heading line 9136 "E R M 0 N VI", title 9137-9141,
        # epigraph 9147 "1 COR. I".
        (9136, "VI", "Christ the Believer's Wisdom, Righteousness, "
         "Sanctification and Redemption",
         ("1 Corinthians", 1, 30, 1, 30), "Believer's Wisdom"),
        # VII: VI ends ~10776 (garbled); VII body (Pharisee/Publican
        # parable) readable from ~10782; running head "SER. VII." 11346.
        (10770, "VII", "The Pharisee and Publican",
         ("Luke", 18, 14, 18, 14), "Pharisee"),
        # VIII: VII ends ~11956 ("laboured in vain."); VIII body
        # (Comforter's promise, John 16) readable from ~11979.
        # Running heads inside VIII read "SER. VII." (an I dropped).
        (11966, "VIII", "The Holy Spirit Convincing the World of Sin, "
         "of Righteousness, and of Judgment",
         ("John", 16, 8, 16, 8), "Comforter"),
        # IX: VIII ends ~13262 (doxology close); IX quote at 13300-13305
        # ("This day is salvation come to this house..."); Zaccheus
        # body from ~13476; running head "Sch. IX of Zaccheus" 13924.
        (13270, "IX", "The Conversion of Zaccheus",
         ("Luke", 19, 9, 19, 10), "Zaccheus"),
    ]),
    ("Ten Sermons", "whitefield-ten-sermons-1751_djvu.txt", [
        # I: heading ~668 "E R M 0 N 1", title "Christ, the Believer's
        # Husband", epigraph ~675 "Isaiah liv. 5."
        (660, "I", "Christ the Believer's Husband",
         ("Isaiah", 54, 5, 54, 5), "Believer"),
        # II: heading 3008 "hom SERMON IL.", epigraph 3016 Luke 14:22.
        # Own epigraph is 14:22-23 (CCEL gives 14:22-24 for the same
        # sermon; keyed to this collection's epigraph).
        (3008, "II", "The Gospel Supper",
         ("Luke", 14, 22, 14, 23), "xiv. 22"),
        # III: heading 4310 "SERMON HII.", epigraph 4314 Mark 10:52.
        (4310, "III", "Blind Bartimeus",
         ("Mark", 10, 52, 10, 52), "x. 52"),
        # IV: III ends ~5399 (garbled); IV body (Enoch) readable from
        # 5411 ("Walking with GD Ser. 1" running head); first "Ser. IV"
        # running head at 5747.
        (5400, "IV", "Walking with God",
         ("Genesis", 5, 24, 5, 24), "Walking with"),
        # V: IV ends ~6998 ("Amen, and Amen,"); title 7032 "The
        # Resurrection of Lazarus", epigraph 7036 "Joux Xi. 43, 44."
        (7030, "V", "The Resurrection of Lazarus",
         ("John", 11, 43, 11, 44), "Resurrection of Lazarus"),
        # VI: V ends ~9096 ("Amen."); heading 9101-9104 "SERMON, vl.",
        # epigraph 9116 "cv. 45." (= Ps 105:45).
        (9101, "VI", "Britain's Mercies, and Britain's Duty",
         ("Psalms", 105, 45, 105, 45), "cv. 45"),
        # VII: heading 10193 "S E: R M O N VII. 2,", epigraph 10206
        # 1 Cor 1:30.
        (10193, "VII", "Christ the Believer's Wisdom, Righteousness, "
         "Sanctification and Redemption",
         ("1 Corinthians", 1, 30, 1, 30), "Believer's Wisdom"),
        # VIII: heading 11530 "SE R M ON VIII.", epigraph 11534
        # Luke 18:14.
        (11530, "VIII", "The Pharisee and Publican",
         ("Luke", 18, 14, 18, 14), "Pharisee"),
        # IX: heading 12768 "SERMON Ix ff", title "of Sin,
        # Righteousness, and Judgment", epigraph "Jo Rx xvl. 8."
        (12768, "IX", "The Holy Spirit Convincing the World of Sin, "
         "of Righteousness, and of Judgment",
         ("John", 16, 8, 16, 8), "xvl. 8"),
        # X: heading 14327 "SERMON KX.", epigraph 14331 Luke 19:9.
        (14327, "X", "The Conversion of Zaccheus",
         ("Luke", 19, 9, 19, 10), "Xix, 9"),
    ]),
    ("Five Sermons", "whitefield-five-sermons-1747_djvu.txt", [
        # Most garbled of the five; no usable SERMON headings. Splits
        # sit in the garbage between one sermon's last readable body
        # and the next sermon's first readable body.
        # I: contents end ~600; body readable from 626 ("THOUGH
        # Believers..."), epigraph quote at 662 ("For thy Maker is
        # thy Husband...").
        (620, "I", "Christ the Believer's Husband",
         ("Isaiah", 54, 5, 54, 5), "THOUGH Believers"),
        # II: I's tail ends ~3500; II body ("Scope, and Contents of
        # the Parable") at 3648.
        (3560, "II", "The Gospel Supper",
         ("Luke", 14, 22, 14, 23), "Contents of the Parable"),
        # III: II body (supper parable) through ~5249; III body
        # (Bartimeus by the highway side) from ~5299.
        (5250, "III", "Blind Bartimeus",
         ("Mark", 10, 52, 10, 52), "sturdy Beggar"),
        # IV: III ends ~7050; IV body ("Walk with God") readable
        # from ~7102; running head "Sx, IV... Walking with" at 7191.
        (7080, "IV", "Walking with God",
         ("Genesis", 5, 24, 5, 24), "Walking with"),
        # V: IV closes ~7660 ("He is now enter'd into his Rest...");
        # V body ("Lazarus comes forth") from ~7675; running head
        # "Sex. V. The Resurrection of Lazarus" at 7808.
        (7665, "V", "The Resurrection of Lazarus",
         ("John", 11, 43, 11, 44), "Lazarus"),
    ]),
    ("Fifteen Sermons", "whitefield-fifteen-sermons-1794_djvu.txt", [
        # I: heading 1275.
        (1275, "I", "The Lord Our Righteousness",
         ("Jeremiah", 23, 6, 23, 6), "Righceonfneft"),
        # II: heading 2424 "SERMON //."
        (2424, "II", "The Seed of the Woman",
         ("Genesis", 3, 15, 3, 15), "Gekisis iii. 15"),
        # III: heading 3573 "SERMON It I."
        (3573, "III", "Persecution Every Christian's Lot",
         ("2 Timothy", 3, 12, 3, 12), "EVERY CHRISTIAN"),
        # IV: III ends ~4513 ("Amen."); heading 4518 "SJBRMON IF.",
        # title 4521 "RAHAM'S OFFERING UP HIS SON ISAAC", epigraph
        # 4524 "GENESIS xxii. 12."
        (4518, "IV", "Abraham's Offering Up His Son Isaac",
         ("Genesis", 22, 12, 22, 12), "OFFERING UP HIS SON ISAAC"),
        # V: IV ends ~5376; heading 5379 "SERMON K", title 5382
        # "SAUL'S CONVERSION.", epigraph 5385 "Acts ix. 22."
        (5379, "V", "Saul's Conversion",
         ("Acts", 9, 22, 9, 22), "SAUL'S CONVERSION"),
        # VI: V ends ~6760; VI body (righteousness/sanctification)
        # readable from ~6776; epigraph quote 6799-6800 ("...made unto
        # us, wisdom, righteousness, sanctification, and redemption.");
        # doxology close at ~7195.
        (6765, "VI", "Christ the Believer's Wisdom, Righteousness, "
         "Sanctification and Redemption",
         ("1 Corinthians", 1, 30, 1, 30), "golden chain"),
        # VII: heading 7208 "SERMON Vn" (= VII); Luke 18:14 quote at
        # 7220 ("this man went down to his house justified...").
        (7208, "VII", "The Pharisee and Publican",
         ("Luke", 18, 14, 18, 14), "Pharisee"),
        # VIII: heading 7963 "SERMON f^III-" (= VIII), title 7966-7968
        # "THE HOLY SPIRIT, CONVINCING [the] WORLD OF SIN,
        # RIGHTEOUSNESS AND JUDGMENT", epigraph 7971 "Jobs xvi. 8."
        (7963, "VIII", "The Holy Spirit Convincing the World of Sin, "
         "of Righteousness, and of Judgment",
         ("John", 16, 8, 16, 8), "HOLY SPIRIT, CONVINCING"),
        # IX: heading 8829.
        (8829, "IX", "The Conversion of Zaccheus",
         ("Luke", 19, 9, 19, 10), "Zaccheus"),
        # X: heading 9762, title "THE POWER OF CHRIST'S RESURRECnOi".
        (9762, "X", "The Power of Christ's Resurrection",
         ("Philippians", 3, 10, 3, 10), "POWER OF CHRIST'S RESURREC"),
        # XI: heading 10445 "SERMON XL".
        (10445, "XI", "The Indwelling of the Spirit, the Common "
         "Privilege of All Believers",
         ("John", 7, 37, 7, 39), "Indwelling"),
        # XII: heading 11303 "SERMON XIL".
        (11303, "XII", "The Eternity of Hell Torments",
         ("Matthew", 25, 46, 25, 46), "Eternity of Hell"),
        # XIII: heading 12058 "S^ERMON XIIL"; body unmistakably Family
        # Religion (Josh 24:15).
        (12058, "XIII", "The Great Duty of Family Religion",
         ("Joshua", 24, 15, 24, 15), "Family Religion"),
        # XIV: heading 12670 "S£J^MON XI" (= XIV), title 12673 "THE
        # METHOD OF GRACE", epigraph 12675 "JEREMIAH vi. 14."
        (12670, "XIV", "The Method of Grace",
         ("Jeremiah", 6, 14, 6, 14), "METHOD OF GRAC"),
        # XV: heading 13595 "SERMON XK", title "THE WISE AND FOOLISH
        # VIRGINS."
        (13595, "XV", "The Wise and Foolish Virgins",
         ("Matthew", 25, 13, 25, 13), "WISE AND FOOLISH VIRGINS"),
    ]),
    ("Various Subjects", "whitefield-sermons-various-subjects-1739_djvu.txt", [
        # Cleanest djvu file. Contents headings lines 81-227. Each body
        # heading is preceded by an "A SERMON preach'd at..." occasion
        # line; splits sit a few lines before the heading to include it.
        # I: heading 329, title "Of our New Birth in CHRIST JESUS",
        # ref "2 Go R. v. 17." (= 2 Cor 5:17).
        (319, "I", "Of Our New Birth in Christ Jesus",
         ("2 Corinthians", 5, 17, 5, 17), "New Birth"),
        # II: heading 1335. Own epigraph is Eccl 4:9-10 (CCEL gives
        # 4:9-12 for the same sermon; keyed to this collection's
        # epigraph).
        (1325, "II", "The Necessity and Benefits of Religious Society",
         ("Ecclesiastes", 4, 9, 4, 10), "Religious Society"),
        # III: heading 2350.
        (2340, "III", "The Benefits of an Early Piety",
         ("Ecclesiastes", 12, 1, 12, 1), "Early Piety"),
        # IV: occasion line 3097, heading 3108.
        (3097, "IV", "The Extent and Reasonableness of Self-Denial",
         ("Luke", 9, 23, 9, 23), "Self-Denial"),
        # V: occasion line 3882, heading 3887, epigraph "1 THESS. v. 25".
        (3882, "V", "Intercession Every Christian's Duty",
         ("1 Thessalonians", 5, 25, 5, 25), "Intercession"),
        # VI: occasion line 4672, heading 4680.
        (4672, "VI", "The Almost Christian",
         ("Acts", 26, 28, 26, 28), "ALMOST-CHRISTIAN"),
        # VII: occasion line 5494, heading 5501 reads "SERMON VIII"
        # but its text is the Justification sermon (1 Cor 6:11);
        # sequence wins over the printed numeral.
        (5494, "VII", "Of Justification by Christ",
         ("1 Corinthians", 6, 11, 6, 11), "Justification"),
        # VIII: occasion line 6257, heading 6262; Cursing, Matt 5:34.
        (6257, "VIII", "The Heinous Sin of Profane Cursing and Swearing",
         ("Matthew", 5, 34, 5, 34), "Curfing"),
        # IX: occasion line 6950, heading 6957.
        (6950, "IX", "The Great Duty of Family Religion",
         ("Joshua", 24, 15, 24, 15), "Family Religion"),
        # X: occasion line 7799, heading 7808, epigraph "PSALM cvii.
        # 30, 31".
        (7799, "X", "Thankfulness for Mercies Received, a Necessary Duty",
         ("Psalms", 107, 30, 107, 31), "Thankfulnefs"),
    ]),
]


def parse_djvu(warnings):
    """-> list of (label, ref, title, text, method) for the 49 djvu
    sermons. Each chunk is verified against its expected head
    fragment; a miss is logged (split evidence stands)."""
    rows = []
    for coll, fname, specs in DJVU:
        lines = (RAW_DIR / fname).read_text(
            encoding="utf-8", errors="replace").splitlines()
        total = len(lines)
        for k, (start, numeral, title, ref, frag) in enumerate(specs):
            end = specs[k + 1][0] if k + 1 < len(specs) else total
            chunk = lines[start:end]
            head = "\n".join(chunk[:250]).replace(LONG_S, "s")
            # Case-insensitive, whitespace-normalized: OCR varies case
            # and spacing ("New  Birth", "SELF-DENIAL", "Curfing").
            head_norm = re.sub(r"\s+", " ", head).lower()
            frag_norm = re.sub(r"\s+", " ", frag).lower()
            if frag_norm not in head_norm:
                warnings.append(
                    f"{coll} {numeral}: head-fragment {frag!r} NOT found "
                    f"in first 250 lines of chunk {start}-{end}; split "
                    f"may be off (see script comment for evidence)")
            if not ref_valid_full(ref):
                warnings.append(
                    f"{coll} {numeral}: expected ref {ref} fails "
                    f"validation; skipped")
                continue
            text = clean_text(chunk)
            if len(text) < 500:
                warnings.append(
                    f"{coll} {numeral}: cleaned text only {len(text)} "
                    f"chars (chunk {start}-{end}); check split")
            full_title = f"{coll}, {numeral}. {title}"
            rows.append((f"{coll} {numeral}", ref, full_title, text,
                         "djvu-split"))
    return rows

# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

RIGHTS_BASIS = (
    "PD by age (author d. 1770); CCEL Selected Sermons header states "
    "\"Rights: Public Domain\"; Eighteen Sermons EEBO-TCP file is CC0 "
    "per OTA record (TEI XML via TCP GitHub mirror); verified complete "
    "sermon by sermon Nov 16, 2026; staged editions are the nearest "
    "verified editions (1742, 1751, 1747, 1739).")


def main():
    warnings = []
    rows = []  # (label, book, sc, sv, ec, ev, title, text)
    counts = {}

    ccel = parse_ccel(warnings)
    counts["Selected Sermons"] = len(ccel)
    print(f"Selected Sermons: {len(ccel)} rows", flush=True)
    for num, ref, title, text, method in ccel:
        rows.append((f"Selected {num}", ref[0], ref[1], ref[2], ref[3],
                     ref[4], title, text))

    tcp = parse_tcp(warnings)
    counts["Eighteen Sermons"] = len(tcp)
    print(f"Eighteen Sermons: {len(tcp)} rows", flush=True)
    for num, ref, title, text, method in tcp:
        rows.append((f"Eighteen {num}", ref[0], ref[1], ref[2], ref[3],
                     ref[4], title, text))

    djvu = parse_djvu(warnings)
    for label, ref, title, text, method in djvu:
        coll = label.rsplit(" ", 1)[0]
        counts[coll] = counts.get(coll, 0) + 1
        rows.append((label, ref[0], ref[1], ref[2], ref[3], ref[4],
                     title, text))
    for coll in ("Nine Sermons", "Ten Sermons", "Five Sermons",
                 "Fifteen Sermons", "Various Subjects"):
        print(f"{coll}: {counts.get(coll, 0)} rows", flush=True)

    print(f"TOTAL rows: {len(rows)}", flush=True)
    bad = [(l, t) for (l, _b, _sc, _sv, _ec, _ev, _t, t) in rows
           if not t or not t.strip()]
    print(f"empty-text rows: {len(bad)} {bad}", flush=True)

    STAGING_DB.parent.mkdir(parents=True, exist_ok=True)
    if STAGING_DB.exists():
        STAGING_DB.unlink()
    conn = sqlite3.connect(str(STAGING_DB))
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE sermons (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
        "book TEXT NOT NULL, book_order INTEGER NOT NULL, "
        "start_chapter INTEGER NOT NULL, start_verse INTEGER NOT NULL, "
        "end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL, "
        "title TEXT, text TEXT NOT NULL)")
    cur.execute(
        "CREATE INDEX idx_sermons_lookup ON sermons"
        "(source_id, book_order, start_chapter, start_verse)")
    cur.execute(
        "CREATE TABLE sermon_sources (source_id TEXT PRIMARY KEY, title TEXT, "
        "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    cur.execute(
        "CREATE TABLE sources (source_id TEXT PRIMARY KEY, "
        "kind TEXT NOT NULL, title TEXT NOT NULL, rights TEXT NOT NULL, "
        "rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT, "
        "tradition TEXT, tradition_label TEXT, sensitivity TEXT)")
    cur.execute(
        "INSERT INTO sermon_sources VALUES (?,?,?,?,?,?)",
        (SOURCE_ID,
         "George Whitefield, Sermon Collections (1739-1797)",
         "Public Domain",
         RIGHTS_BASIS + " Two CCEL misprints corrected (Ps 14:10-11 -> "
         "Ps 45:10-11; Ps 55:45 -> Ps 105:45) and 11 refs recovered "
         "from body/sibling collections; see ingest log "
         "(ccel16_whitefield.log). Ten II keyed Luke 14:22-23 and "
         "Various II keyed Eccl 4:9-10, each to its own collection's "
         "epigraph.",
         "George Whitefield",
         "2026-11-14"))
    cur.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "sermon",
         "George Whitefield, Sermon Collections (1739-1797)",
         "Public Domain",
         RIGHTS_BASIS,
         None, None, "anglican", "Anglican (evangelical revivalist)",
         "general"))
    db_rows = [(SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev, title,
                text) for (_l, book, sc, sv, ec, ev, title, text) in rows]
    cur.executemany(
        "INSERT INTO sermons (source_id, book, book_order, start_chapter, "
        "start_verse, end_chapter, end_verse, title, text) "
        "VALUES (?,?,?,?,?,?,?,?,?)", db_rows)
    conn.commit()
    cur.execute("PRAGMA integrity_check")
    print("integrity_check:", cur.fetchone()[0], flush=True)
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT book) FROM sermons")
    print("rows, distinct books:", cur.fetchone(), flush=True)
    cur.execute("SELECT COUNT(*) FROM sermons WHERE text IS NULL "
                "OR TRIM(text) = '' OR title IS NULL OR TRIM(title) = ''")
    print("null/empty text-or-title rows:", cur.fetchone()[0], flush=True)
    cur.execute(
        "SELECT COUNT(*) FROM sermons WHERE start_chapter > end_chapter "
        "OR (start_chapter = end_chapter AND start_verse > end_verse)")
    print("bad ranges:", cur.fetchone()[0], flush=True)
    conn.close()
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write("Whitefield ingest log (ccel16_whitefield)\n")
        fh.write(f"total rows: {len(rows)}\n")
        fh.write(f"per-collection rows: {counts}\n")
        fh.write(f"warnings ({len(warnings)}):\n")
        for w in warnings:
            fh.write(f"  - {w}\n")
    if warnings:
        print(f"WARNINGS ({len(warnings)}), see {LOG_PATH}", flush=True)
        for w in warnings:
            print("  -", w, flush=True)


if __name__ == "__main__":
    main()
