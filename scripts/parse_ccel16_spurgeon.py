#!/usr/bin/env python3
"""Parse C. H. Spurgeon, Sermons (63 vols., 1855-1917, CCEL plain text)
into the Phos staging SQLite db data/staging/ccel16_spurgeon.db.

One row per sermon, keyed to its anchor text verse; the sermon number
(+ title) goes in the title column. Volumes are split on the CCEL
horizontal-rule separators; each rule-block is one sermon (plus a few
non-sermon blocks, logged and excluded, and one unnumbered Exposition,
kept as its own row).

NUMBERING (verified against the printed markers, not assumed):
numbers run 1-3563 across the 63 vols. The printed "(No. N)" marker is
the authority where present (line-anchored, so "No. 34, Wilson Street"
in a publisher's address cannot false-match). Where the marker is
missing from the CCEL text (whole vols. 9-12, 33-36 and scattered
elsewhere) the number is interpolated from the sequence. Known defects
of the staged text, all logged by the run:
- combined sermons: No. 7-8, 39-40, 41-42 (vol. 1); 141-142, 154-155
  (vol. 3); 268-270 (vol. 5); 297-298 (vol. 6); 1162-1163 (vol. 20).
- letter-suffixed numbers: vol. 25 has 1451A/B, 1452A/B, 1454A/B,
  1457A/B, 1459A/B, 1461A/B, 1463A/B, 1465A/B, 1467A/B (short sermons
  from the sick chamber, 1879); vol. 27 has 1634A/B.
- numbers ABSENT from the staged text (gap between neighbouring
  markers): vol. 2 lacks 62, 67, 82, 101 (and prints No. 98 twice:
  "Making Light of Christ" and "The Exaltation of Christ" -- the
  latter is No. 101 by sequence, kept under its printed 98); vol. 6
  lacks 2 numbers; vol. 7 lacks 4; vol. 12/13 lack 727; vol. 31/32
  lack 1876; vol. 35/36 lack 2180-2181; vol. 26 lacks 1; vol. 34
  lacks 2 (all enumerated in the log).
- cross-volume duplicate: "The Two Comes" (No. 1331) is printed at
  the end of vol. 22 AND at the start of vol. 23 -- kept as two rows
  (same sermon, two volumes), like the Simeon overlap precedent.
- non-sermon blocks excluded: vol. 2 imprint/anecdote ("The Infidel's
  Sermon to the Pirates"); vol. 4 letter about sermon 221; vol. 7
  Tabernacle opening-service reports (5 blocks), "Exposition of the
  Doctrines of Grace" (Nos. 385-88, a separate exposition), and a
  4-line footnote fragment. Vol. 2's "Exposition: 1 John 3:1-10" is
  KEPT as an unnumbered row (it is Spurgeon expounding a text).
- vol. 33's two Mentone short addresses ARE numbered (the volume's
  single surviving marker, No. 1990 at the 53rd block, only fits if
  they consume numbers: 1938 + 52 = 1990).

Anchor text: the quoted verse after the Delivered/Published block.
Its ref is parsed from the header region (first 30-45 lines); the
ref may wrap across lines ("--1 / Corinthians 1:23-24."). Stdlib only.
"""
import re
import sqlite3
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "spurgeon-sermons"
STAGING_DB = PROJ / "data" / "staging" / "ccel16_spurgeon.db"
LOG_PATH = PROJ / "data" / "staging" / "ccel16_spurgeon.log"
SOURCE_ID = "spurgeon_sermons"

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


RULE = re.compile(r"^\s*_+\s*$")
# A sermon-number marker on its own line: "(No. 728)", "No. 92",
# "NO. 308", "(No. 7-8)", "(No. 1451A)". Line-anchored on purpose:
# "No. 34, Wilson Street" (a publisher's address) must not match.
MARKER = re.compile(
    r"""^\s*\(?No\.?\s+(\d+)(?:\s*[-–]\s*(\d+))?([A-Za-z])?\)?\s*$""",
    re.I)

# Header-opening lines (a header line ends the title). The "A SERMON"
# lookahead also accepts BY ("A SERMON BY THE REV. ..." -- No. 510),
# a bare "SERMON DELIVERED ..." with no "A" is a header too (No. 483),
# and so is a salutation line (No. 450's "AND A SALUTATION BY REV.
# MERLE D'AUBIGNE ..."). Before these, none of the three matched, so
# the title swept the whole block, body included.
HEADER_START = re.compile(
    r"""^\s*(\(?No\.?\s+\d|A\s+SERMON(?=\s+(DELIVERED|PUBLISHED|PREACHED|INTENDED|BY)\b|\s*$)|SERMON\s+(DELIVERED|PUBLISHED|PREACHED|INTENDED)\b|A\s+SHORT\s+ADDRESS\b|"""
    r"""AND\s+A\s+SALUTATION\b|"""
    r"""DELIVERED\b|PUBLISHED\b|PREACHED\b|INTENDED\s+FOR\s+READING\b|"""
    r"""FOR\s+THE\s+NEW\s+YEAR\b|FROM\s+THE\s+SICK\s+CHAMBER\b|"""
    r"""BY\s+C\.?\s*H\.?\s*SPURGEON\b|BY\s+THE\s+REV\b)""",
    re.I)

# Non-sermon block first lines (excluded, logged).
EXCLUDE_FIRST = (
    "EDITED BY THE REV. C. H. SPURGEON.",
    "This letter was written to accompany the publication of sermon 221",
    "Opening Services",
    "Meeting Of The Neighboring Churches",
    "Public Meeting Of Our London Baptist Brethren",
    "Public Meeting Of The Various Denominations",
    "Meeting Of Our Own Church",
    "Exposition of the Doctrines of Grace",
)

SKIP_FIRST = ("Title:", "Indexes", "Index of Scripture References",
              "Index of Scripture Commentary", "This document is from")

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


def parse_volume(vol):
    fn = RAW_DIR / f"spurgeon-sermons-vol{vol:02d}.txt"
    lines = fn.read_text(encoding="utf-8", errors="replace").splitlines()
    blocks = []
    cur = []
    for ln in lines:
        if RULE.match(ln):
            blocks.append(cur)
            cur = []
        else:
            cur.append(ln)
    blocks.append(cur)
    out = []
    for b in blocks:
        nb = [l for l in b if l.strip()]
        if not nb:
            continue
        first = nb[0].strip()
        if first.startswith(SKIP_FIRST):
            continue
        out.append(b)
    return out


def block_kind(block):
    """-> ('sermon', ...) | ('exposition', ...) | ('exclude', reason)."""
    nb = [l for l in block if l.strip()]
    first = nb[0].strip()
    for pat in EXCLUDE_FIRST:
        if first.startswith(pat):
            return ("exclude", f"non-sermon block: {first[:60]!r}")
    if first.startswith("[1] ") and len(nb) <= 6:
        return ("exclude", "footnote fragment block")
    if first.startswith("Exposition:"):
        return ("exposition", "")
    nb_head = " ".join(nb[:8])
    if "Unpublished Notes" in nb_head:
        return ("unnumbered", "unpublished notes of a sermon")
    return ("sermon", "")


def find_marker(block):
    """Line-anchored (No. N) marker in the first 16 lines, or None.
    Returns (first_num, last_num_or_None, suffix_or_None)."""
    nb = [l for l in block if l.strip()]
    for ln in nb[:16]:
        m = MARKER.match(ln)
        if m:
            first = int(m.group(1))
            if m.group(2) is not None:
                # "154-55" means 154-155; "7-8" means 7-8.
                second = m.group(2)
                last = int(str(first)[:len(str(first)) - len(second)] + second) \
                    if len(second) < len(str(first)) else int(second)
                if last < first:
                    last = first
                return (first, last, None)
            return (first, None, m.group(3))
    return None


BARE_REF = re.compile(
    r"""((?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,14}(?:\s+[A-Za-z][A-Za-z\.']{1,14}){0,2})\s*,?\s*(\d{1,3})\s*(?::\(Title\))?\s*\.?\s*$""",
    re.M)


def parse_bare_ref(nb, warnings, vol, num_label):
    """Colon-less ref fallback -> (ref, ref_start_line, ref_end_line,
    method) or (None, None, None, None). Searches the first 30 lines
    joined, so a ref wrapped across lines ("Title of Psalm" /
    "142.") still matches. A bare "Book N." line, e.g. "2 Timothy
    19." (a misprint for 2 Timothy 1:9) or "Psalm 269" (Psalm 26:9,
    no trailing period). If N fits as a chapter it is a whole-chapter
    ref, keyed to the chapter's full verse range from VERSES (e.g.
    "Psalm 129." -> Ps 129:1-8); if N exceeds the chapter count,
    split it into chapter + verse."""
    joined = "\n".join(nb[:30])
    for m in BARE_REF.finditer(joined):
        words = re.findall(r"[A-Za-z0-9]+", m.group(1))
        book = None
        for j in range(len(words)):
            book = book_from_token(" ".join(words[j:]))
            if book is not None:
                break
        if book is None:
            continue
        n = int(m.group(2))
        maxch = CHAPTERS[book]
        k = joined[:m.end()].count("\n")
        k0 = joined[:m.start()].count("\n")
        if n <= maxch:
            last = VERSES[book][n - 1]
            warnings.append(
                f"vol {vol} {num_label}: whole-chapter ref "
                f"'{book} {n}' keyed {book} {n}:1-{last}")
            return ((book, n, 1, n, last, None), k0, k,
                    "bare-ref-whole-chapter")
        for ch, v in ((n // 10, n % 10), (n // 100, n % 100)):
            if 1 <= ch <= maxch and 1 <= v <= VERSES[book][ch - 1]:
                warnings.append(
                    f"vol {vol} {num_label}: colon-less ref "
                    f"'{book} {n}' split as {book} {ch}:{v}")
                return ((book, ch, v, ch, v, None), k0, k,
                        "bare-ref-split")
        warnings.append(
            f"vol {vol} {num_label}: bare ref '{book} {n}' cannot be "
            f"split into a valid chapter:verse")
        return (None, None, None, None)
    return (None, None, None, None)


# Sermons whose anchor text is stated in words, not in a parseable
# ref, keyed by hand from the staged text (logged at parse time).
# (vol, num_label) -> (book, sc, sv, ec, ev, note, body_nb_line).
OVERRIDES = {
    (3, "No. 154-155"): ("Micah", 6, 9, 6, 9,
                    "Fast-Day Service: the block opens with an "
                    "exposition of Daniel 9:1-19 (line 51) before the "
                    "sermon on Micah 6:9 (line 242); keyed to the "
                    "sermon text, body starts at the sermon", 243),
    (23, "No. 1358"): ("Joshua", 7, 3, 7, 3,
                    "two texts stated in words: Joshua 7:3 (first) "
                    "and Joshua 8:1; keyed to the first", 6),
}


def extract_title_and_ref(block, warnings, vol, num_label):
    """-> (title, ref, body_start_line_idx, method).

    The anchor ref is the FIRST valid ref in the header (the quote
    that closes the header, normally within the first 18 lines).
    Among the candidates in the window, one immediately following a
    closing quote wins: a bare ref line can be a scripture READING
    (the Fast-Day Service opens with an exposition of Daniel 9
    before the sermon on Micah 6:9), while the sermon text follows
    its quotation. The search widens (18 -> 30 -> 100 lines) only if
    the header window has no ref at all. (An earlier version searched
    only after the Delivered/Published lines; loose unanchored
    header patterns matched body prose such as "that they" and
    pushed the window past the quote.)
    """
    nb_idx = [i for i, l in enumerate(block) if l.strip()]
    nb = [block[i] for i in nb_idx]
    # Title lines: non-blank lines before the first HEADER_START line.
    # "A Sermon ..." is a real title when it continues ("A Sermon for
    # the Time Present"); only a bare "A Sermon" line, or one followed
    # by a delivery word, starts the header (see HEADER_START).
    title_lines = []
    hdr_at = None
    title_from_anchor = False
    title_start = 0
    if nb and MARKER.match(nb[0].strip()):
        # Marker-first format (vol. 6): the title usually sits on
        # the anchor line ("Title -- \"quote\" -- Book ch:v"); keep
        # any lines between the marker and the header as a fallback.
        title_start = 1
        for k, ln in enumerate(nb[1:], start=1):
            if HEADER_START.match(ln.strip()):
                hdr_at = k
                break
            title_lines.append(ln.strip())
        title_from_anchor = True
    else:
        for k, ln in enumerate(nb):
            if HEADER_START.match(ln.strip()):
                hdr_at = k
                break
            title_lines.append(ln.strip())
    # CCEL editorial apparatus (No. 408): a prefatory note with
    # footnote URLs sitting between the title and the "A Sermon"
    # header gets swept into title_lines. A URL never occurs in a
    # sermon title, so when any collected title line carries one,
    # the title is only the first contiguous heading run (lines
    # unseparated by a blank line in the raw block); the rest is
    # apparatus and is dropped. The blank-line cut applies ONLY
    # here: heading lines are routinely blank-separated in the raw
    # text (quoted titles, series headings), so applying it
    # generally truncates or empties legitimate titles.
    if title_lines and any("http" in ln.lower() for ln in title_lines):
        run = 1
        while (run < len(title_lines)
               and nb_idx[title_start + run]
               == nb_idx[title_start + run - 1] + 1):
            run += 1
        dropped = title_lines[run:]
        title_lines = title_lines[:run]
        warnings.append(
            f"vol {vol} {num_label}: dropped CCEL editorial note "
            f"from title ({dropped[0].strip()[:60]!r})" if dropped
            else f"vol {vol} {num_label}: title lines carry a URL; "
            f"kept first heading run")
    title = ""
    if not title_from_anchor and title_lines:
        title = norm_title(" ".join(title_lines))
    # Manual overrides run before any ref search: a block can contain
    # an earlier, valid-looking ref that is not the sermon text (the
    # Fast-Day Service opens with a Daniel 9 exposition before the
    # sermon on Micah 6:9).
    ov = OVERRIDES.get((vol, num_label))
    if ov is not None:
        book, sc, sv, ec, ev, note, body_line = ov
        warnings.append(
            f"vol {vol} {num_label}: OVERRIDE {book} {sc}:{sv} ({note})")
        return (title, (book, sc, sv, ec, ev), nb_idx[body_line],
                "override")
    ref = None
    ref_start_line = None
    ref_end_line = None
    method = None
    for width, how in ((18, "header-ref"), (30, "header-ref-wide"),
                       (100, "late-ref")):
        hi = min(len(nb), width)
        joined = "\n".join(nb[:hi])
        cands = []
        for m in REF.finditer(joined):
            r = parse_ref_match(m)
            if r is not None and ref_valid(r):
                # Quote-followed? The book may sit on an indented
                # line after the quote, so look back through any
                # intervening whitespace/punctuation: the ref is
                # quote-followed when the last non-punctuation char
                # before the book name is a closing quote.
                bs = r[5]
                tail = joined[:bs].rstrip().rstrip("-–— .")
                cands.append((m, r, tail.endswith(
                    ('"', "'", "“", "”", "‘", "’"))))
        if not cands:
            continue
        quoted = [c for c in cands if c[2]]
        m, ref, _q = quoted[0] if quoted else cands[0]
        if len(cands) > 1 and quoted and quoted[0] is not cands[0]:
            warnings.append(
                f"vol {vol} {num_label}: took quote-followed ref {ref[:5]} "
                f"over earlier candidate {cands[0][1][:5]}")
        ref_start_line = joined[:m.start()].count("\n")
        ref_end_line = joined[:m.end()].count("\n")
        method = how
        break
    if ref is None:
        # Roman-numeral chapter refs ("2 Corinthians v 20,21") and
        # comma-verse refs for single-chapter books ("Jude 24,25"),
        # searched in the first 30 lines with the same
        # quote-followed preference as the colon refs.
        joined = "\n".join(nb[:30])
        for pattern, parse_fn, how in (
                (REF_ROMAN, parse_roman_match, "roman-chapter-ref"),
                (REF_COMMA, parse_comma_match, "comma-verse-ref")):
            cands = []
            for m in pattern.finditer(joined):
                r = parse_fn(m)
                if r is not None and ref_valid(r):
                    bs = r[5]
                    tail = joined[:bs].rstrip().rstrip("-–— .")
                    cands.append((m, r, tail.endswith(
                        ('"', "'", "“", "”", "‘", "’"))))
            if not cands:
                continue
            quoted = [c for c in cands if c[2]]
            m, ref, _q = quoted[0] if quoted else cands[0]
            ref_start_line = joined[:m.start()].count("\n")
            ref_end_line = joined[:m.end()].count("\n")
            method = how
            break
    if ref is None:
        # Colon-less ref fallback: a bare "Book N." line, e.g.
        # "2 Timothy 19." (a misprint for 2 Timothy 1:9). If N fits
        # as a chapter it is a whole-chapter ref; if N exceeds the
        # chapter count, split it into chapter + verse (19 -> 1:9).
        ref, ref_start_line, ref_end_line, method = parse_bare_ref(
            nb, warnings, vol, num_label)
    if ref is None:
        warnings.append(f"vol {vol} {num_label}: NO anchor ref parsed "
                        f"(title {title[:50]!r})")
        return (title, None, None, "no-ref")
    ref = ref[:5]
    if title_from_anchor:
        # Title is the text before " -- " on the anchor line (the
        # line carrying "Title -- \"quote\" -- Book ch:v"); the quote
        # can span many lines, so scan back from the ref for the
        # first line containing " -- ". If the anchor line carries
        # no title (title on its own line instead), use those lines.
        head = ""
        for ln in nb[max(0, ref_start_line - 14):ref_start_line + 1]:
            if " -- " in ln:
                head = re.split(r"\s--\s|\"|“", ln, maxsplit=1)[0]
                head = re.sub(r"^(DELIVERED|PUBLISHED|BY|AT)\b.*$",
                              "", head, flags=re.I).strip()
                break
        if head:
            title = norm_title(head)
        elif title_lines:
            title = norm_title(" ".join(title_lines))
    if len(title) > 200 and not (
            title_lines and title_lines[0].startswith("Exposition:")):
        # A sermon title is a heading, never prose: anything this
        # long means the title/body boundary still failed for this
        # block. Keep the first heading line and log it rather than
        # shipping body text as the title. (The Exposition block is
        # exempt: it has no header, so the whole block is swept into
        # the title here by design and main() replaces it with the
        # first line anyway.)
        warnings.append(
            f"vol {vol} {num_label}: title still {len(title)} chars "
            f"after boundary fix; kept first line only")
        title = norm_title(title_lines[0]) if title_lines else title[:200]
    # Body starts at the first non-blank line after the ref line.
    body_idx = None
    for k in range(ref_end_line + 1, len(nb)):
        body_idx = nb_idx[k]
        break
    return (title, ref, body_idx, method)


def clean_body(lines):
    text = "\n".join(l.rstrip() for l in lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def main():
    warnings = []
    rows = []          # (number_label, book, sc, sv, ec, ev, title, text)
    per_vol = {}
    missing_numbers = []
    duplicate_numbers = []
    next_base = 1
    suffixed_seen = set()
    prev_was_suffixed = False
    prev_suffixed_base = None

    for vol in range(1, 64):
        blocks = parse_volume(vol)
        vol_rows = 0
        vol_first = None
        for block in blocks:
            kind, why = block_kind(block)
            if kind == "exclude":
                warnings.append(f"vol {vol}: EXCLUDED block ({why})")
                continue
            marker = find_marker(block)
            if kind in ("exposition", "unnumbered"):
                label = None
                num_label = ("Exposition (unnumbered)" if kind == "exposition"
                             else "Unpublished Notes (unnumbered)")
            elif marker is not None:
                first, last, suffix = marker
                if suffix is not None:
                    label = f"{first}{suffix}"
                    if first == next_base:
                        pass
                    elif first == next_base + 1 and prev_was_suffixed \
                            and prev_suffixed_base == next_base:
                        next_base = first
                    elif first > next_base:
                        gap = [b for b in range(next_base, first)
                               if b not in suffixed_seen]
                        if gap:
                            missing_numbers.extend(gap)
                            warnings.append(
                                f"vol {vol}: numbers missing from text: "
                                f"{gap} (before No. {label})")
                        next_base = first
                    else:
                        duplicate_numbers.append(first)
                        warnings.append(
                            f"vol {vol}: duplicate/out-of-sequence marker "
                            f"No. {label} (sequence expected {next_base})")
                    suffixed_seen.add(first)
                    prev_was_suffixed = True
                    prev_suffixed_base = first
                    num_label = f"No. {label}"
                elif last is not None:
                    label = f"{first}-{last}"
                    if first == next_base:
                        pass
                    elif first > next_base:
                        gap = [b for b in range(next_base, first)
                               if b not in suffixed_seen]
                        if gap:
                            missing_numbers.extend(gap)
                            warnings.append(
                                f"vol {vol}: numbers missing from text: "
                                f"{gap} (before No. {label})")
                    else:
                        duplicate_numbers.append(first)
                        warnings.append(
                            f"vol {vol}: duplicate/out-of-sequence range "
                            f"No. {label} (sequence expected {next_base})")
                    next_base = last + 1
                    prev_was_suffixed = False
                    num_label = f"No. {label}"
                else:
                    label = str(first)
                    if first == next_base:
                        next_base = first + 1
                    elif first > next_base:
                        gap = [b for b in range(next_base, first)
                               if b not in suffixed_seen]
                        if gap:
                            missing_numbers.extend(gap)
                            warnings.append(
                                f"vol {vol}: numbers missing from text: "
                                f"{gap} (before No. {label})")
                        next_base = first + 1
                    else:
                        duplicate_numbers.append(first)
                        warnings.append(
                            f"vol {vol}: duplicate/out-of-sequence marker "
                            f"No. {label} (sequence expected {next_base})")
                    prev_was_suffixed = False
                    num_label = f"No. {label}"
            else:
                # No printed marker: interpolate from the sequence.
                if prev_was_suffixed and prev_suffixed_base == next_base:
                    label = str(next_base + 1)
                    next_base += 2
                    warnings.append(
                        f"vol {vol}: unmarked block after suffixed "
                        f"No. {prev_suffixed_base}; assigned No. {label}")
                else:
                    label = str(next_base)
                    next_base += 1
                prev_was_suffixed = False
                num_label = f"No. {label} (interpolated)"
            if vol_first is None:
                vol_first = label
            title, ref, body_idx, method = extract_title_and_ref(
                block, warnings, vol, num_label)
            if ref is None:
                warnings.append(f"vol {vol} {num_label}: SKIPPED "
                                f"(no anchor ref): {title[:60]!r}")
                continue
            if body_idx is None:
                text = ""
            else:
                text = clean_body(block[body_idx:])
            if not text:
                warnings.append(f"vol {vol} {num_label}: empty body text")
            book, sc, sv, ec, ev = ref
            if CHAPTERS[book] == 1 and sc > 1 and sc <= 176:
                # single-chapter book printed as "Jude 24" etc.
                sv, ev, sc, ec = sc, ev if ev else sc, 1, 1
            full_title = (f"No. {label}: {title}" if title else
                          f"No. {label}")
            if not title:
                warnings.append(
                    f"vol {vol} {num_label}: title line missing in "
                    f"staged text (row kept as {full_title!r})")
            if kind == "exposition":
                # The exposition block has no Delivered header, so
                # extract_title_and_ref sweeps the whole block into
                # the title; the title is just its first line.
                first_line = next((l.strip() for l in block if l.strip()),
                                  "Exposition")
                full_title = norm_title(first_line)
            elif kind == "unnumbered":
                # Title is the first line only; the "Unpublished
                # Notes of a Sermon" subtitle line is not part of it.
                first_line = next((l.strip() for l in block if l.strip()),
                                  "")
                full_title = (norm_title(first_line) +
                              " (Unpublished Notes)" if first_line
                              else "Unpublished Notes")
            rows.append((label, book, sc, sv, ec, ev, full_title, text))
            vol_rows += 1
        per_vol[vol] = (vol_rows, vol_first)
        print(f"vol {vol}: {vol_rows} rows, first={vol_first}, "
              f"next_base={next_base}", flush=True)

    print(f"TOTAL rows: {len(rows)}", flush=True)
    print(f"missing numbers ({len(missing_numbers)}): {missing_numbers}",
          flush=True)
    print(f"duplicate markers ({len(duplicate_numbers)}): "
          f"{duplicate_numbers}", flush=True)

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
         "C. H. Spurgeon, Sermons (63 vols., 1855-1917)",
         "Public Domain",
         "PD by age (1855-1917); CCEL plain-text source, credit CCEL + "
         "source link, text only (no CCEL introductions/cover art); "
         "full 63-vol. run, sermon Nos. 1-3563; Metropolitan Tabernacle "
         "Pulpit edition is a duplicate and was not taken. "
         "Numbers absent from the staged CCEL text are listed in the "
         "ingest log (ccel16_spurgeon.log); the printed marker is kept "
         "where it exists, even when duplicated (No. 98 twice, No. 1331 "
         "in vols. 22 and 23).",
         "C. H. Spurgeon",
         "2026-11-14"))
    cur.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "sermon",
         "C. H. Spurgeon, Sermons (63 vols., 1855-1917)",
         "Public Domain",
         "PD by age (1855-1917); CCEL plain-text source, credit CCEL + "
         "source link, text only (no CCEL introductions/cover art); "
         "full 63-vol. run, sermon Nos. 1-3563; Metropolitan Tabernacle "
         "Pulpit edition is a duplicate and was not taken.",
         None, None, "baptist", "Baptist (Particular, Spurgeon)",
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
    conn.close()
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write("Spurgeon ingest log (ccel16_spurgeon)\n")
        fh.write(f"total rows: {len(rows)}\n")
        fh.write(f"missing numbers ({len(missing_numbers)}): "
                 f"{missing_numbers}\n")
        fh.write(f"duplicate markers ({len(duplicate_numbers)}): "
                 f"{duplicate_numbers}\n")
        fh.write(f"per-volume rows: {per_vol}\n")
        fh.write(f"warnings ({len(warnings)}):\n")
        for w in warnings:
            fh.write(f"  - {w}\n")
    if warnings:
        print(f"WARNINGS ({len(warnings)}), see {LOG_PATH}", flush=True)
        for w in warnings[:40]:
            print("  -", w, flush=True)


if __name__ == "__main__":
    main()
