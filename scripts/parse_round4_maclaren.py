#!/usr/bin/env python3
"""Parse MacLaren, Expositions of Holy Scripture (15 Gutenberg ebooks)
into a staging DB with a `commentaries` table (one row per exposition).

Sources (ONE folder only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/maclaren-expositions/
      pgNNNN-8.txt (15 files; see MANIFEST.md)

Output:
  ~/workspace/scripture-desk/data/staging/round4_maclaren.db
  (staging only; the live study.db is never touched)

Structure found by inspection (2026-11-16):
  - Each Gutenberg file holds one or two "volumes" (book groups), each
    with its own CONTENTS list followed by its body. pg8070 (St. John
    Vol. I) has a lowercase "Contents" list and no uppercase CONTENTS.
  - CONTENTS entries are all-caps title lines with an optional
    parenthetical scripture ref. Formats vary by file:
      * blank-line separated, one entry per line or wrapped over 2
        lines (most files);
      * trailing page numbers after the ref, e.g.
        "HOPE AND HOLINESS (2 Cor. vii. 1)    1" (pg21190, pg24674);
      * entries run together in flowing paragraphs, several per
        paragraph (pg8068 second section: 2 Samuel / 1 Kings /
        2 Kings I-VII);
      * one entry per line with NO blank lines between entries
        (pg8070).
    Group headings (e.g. "ABRAM AND THE LIFE OF FAITH", "II.
    CORINTHIANS") have no ref. Refs use roman-numeral chapters:
    "Genesis i. 26--ii. 3", "Genesis iii. 24; Revelation xxii. 14",
    "Psalm cxix. 11; xl. 10", "1 COR. i. 18", "Matt. xxviii, 16, 17;
    1 Cor. xv. 6". Only the FIRST ref (before ';') is used; verse
    lists/ranges collapse to min-max over the span.
  - Body headings repeat the contents titles as standalone all-caps
    lines, followed by prose (usually an indented scripture quotation
    ending in an attribution like "--GENESIS i. 26-ii. 3." or
    "'--2 COR. vii. 1."). A body heading is a caps line whose next
    non-blank line is NOT another caps line; title-page lines
    ("EXPOSITIONS OF HOLY SCRIPTURE", bare book names, "ALEXANDER
    MACLAREN...") are excluded, and the file is truncated at the
    Gutenberg license footer ("*** END OF ...") before parsing.
  - Body headings are matched to contents entries in order. A contents
    entry with no matching body heading produces no row (group headings
    that never appear as body headings); a body heading with no contents
    match takes its ref from the opening quotation's attribution (first
    20 lines only, so a cross-reference quoted later in the prose
    cannot mis-key the row), else inherits the previous row's range.
  - Ref validation: chapter/verse bounds come from the KJV verses in
    data/scripture.db (api.db.get_bounds). Out-of-range end verses are
    clamped to the chapter max and logged (one real case: the printed
    "Acts xx. 22-85" - Acts 20 has 38 verses).

Row design: one row per exposition; the row text is headed by its own
title + normalized ref (the commentaries table has no title column).

COVERAGE (verified against the staged files 2026-11-16, correcting the
Nov 14 manifest): the 15 Gutenberg volumes cover 2 Samuel, 1 Kings
and 2 Kings I-VII (pg8068 second section, "SECOND SAMUEL AND THE
BOOKS OF KINGS TO SECOND KINGS VII") and 2 Peter (pg24674, 8
expositions, pp. 170-234) - the manifest's gap claim for those books
was wrong. The truly missing books are 9: Song of Solomon, 2 Timothy,
Titus, Philemon, Hebrews, James, 2-3 John, Jude, Revelation. That
9-book gap is recorded in rights_basis. Gutenberg #8070 is John Vol. I
only (title page claims Vols. I and II); #8381 is the real John Vol. II.
IA Scranton 1900 items expositionsofhol151macl (v.15, 2 Tim-James) and
expositionsofhol171macl (v.17, John V-Revelation) cover 8 of the 9 in
inventory only (NOT pulled); Song of Solomon has no IA coverage.
"""
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import db as apidb  # noqa: E402  (KJV verse bounds)

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/maclaren-expositions"
OUT = Path.home() / "workspace/scripture-desk/data/staging/round4_maclaren.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/round4_maclaren.log"

SOURCE_ID = "maclaren"
SOURCE_TITLE = ("Alexander MacLaren, Expositions of Holy Scripture "
                "(15 Gutenberg volumes)")

# Hand-verified print errors in the contents lists: the contents ref
# is wrong and the exposition's own opening quotation (whose text IS
# the passage) is right. Keyed by (file, normalized title). Verified
# 2026-11-16 against the staged files and the KJV text of the quote.
#   A RIGHTEOUSNESS NEAR AND A SWIFT SALVATION: contents says
#   "(Isaiah xlv. 12, 13)" but the opening quote is "Hearken unto
#   Me, ye stout-hearted, that are far from righteousness: I bring
#   near My righteousness; it shall not be far off, and My salvation
#   shall not tarry.'--ISAIAH xlvi. 12,13." -- Isaiah 46:12-13,
#   not 45:12-13. (The reverse case also exists -- SIN AND
#   FORGIVENESS's body attribution reads "EXODUS xxiv. 7" while its
#   contents correctly says xxxiv -- so a blanket "prefer the body"
#   rule would be wrong; corrections are hand-verified only.)
CORRECTIONS = {
    # Keys are norm_title() forms (leading article stripped).
    ("pg8069-8.txt", "RIGHTEOUSNESS NEAR AND A SWIFT SALVATION"):
        "Isaiah xlvi. 12, 13",
}
RIGHTS_BASIS = (    "Public Domain by age; Project Gutenberg ebooks (author d. 1910), "
    "text only. PARTIAL COVERAGE - known gap, recorded not filled: the "
    "15 Gutenberg volumes do not cover Song of Solomon, 2 Timothy, "
    "Titus, Philemon, Hebrews, James, 2 John, 3 John, Jude, "
    "Revelation (9 books). Verified 2026-11-16 against the staged "
    "files: 2 Samuel, 1 Kings and 2 Kings chs. I-VII ARE covered "
    "(pg8068, second section) and 2 Peter IS covered (pg24674, 8 "
    "expositions, pp. 170-234) - the Nov 14 manifest's gap claim for "
    "those books was wrong. In addition, no expositions on Joel, "
    "Obadiah, Nahum or Lamentations occur anywhere in the 15 staged "
    "volumes (verified by contents lists and full-text search, "
    "2026-11-16); Ruth has a single exposition (Ruth 1:16-22). "
    "Gutenberg #8070 is John Vol. I only "
    "(title page claims Vols. I and II); #8381 is the real John "
    "Vol. II. IA Scranton 1900 items expositionsofhol151macl (v.15, "
    "2 Tim-James) and expositionsofhol171macl (v.17, John V-Revelation) "
    "cover 8 of the 9 in inventory only (not pulled); Song of Solomon "
    "has no IA coverage."
)
ATTRIBUTION = "Project Gutenberg (https://www.gutenberg.org)"
VERSION = "Project Gutenberg ebooks"

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


CANONICAL_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
    "Joshua", "Judges", "Ruth", "1 Samuel", "2 Samuel",
    "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles",
    "Ezra", "Nehemiah", "Esther", "Job", "Psalms", "Proverbs",
    "Ecclesiastes", "Song of Songs", "Isaiah", "Jeremiah",
    "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
    "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah",
    "Haggai", "Zechariah", "Malachi", "Matthew", "Mark", "Luke",
    "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians",
    "Galatians", "Ephesians", "Philippians", "Colossians",
    "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy",
    "Titus", "Philemon", "Hebrews", "James", "1 Peter", "2 Peter",
    "1 John", "2 John", "3 John", "Jude", "Revelation",
]
BOOK_ORDER = {b: i + 1 for i, b in enumerate(CANONICAL_BOOKS)}

BOOK_ABBREV = {
    "genesis": "Genesis", "gen": "Genesis",
    "exodus": "Exodus", "exod": "Exodus", "ex": "Exodus",
    "leviticus": "Leviticus", "lev": "Leviticus",
    "numbers": "Numbers", "num": "Numbers",
    "deuteronomy": "Deuteronomy", "deut": "Deuteronomy",
    "joshua": "Joshua", "josh": "Joshua",
    "judges": "Judges", "judg": "Judges",
    "ruth": "Ruth",
    "1 samuel": "1 Samuel", "1 sam": "1 Samuel",
    "2 samuel": "2 Samuel", "2 sam": "2 Samuel",
    "1 kings": "1 Kings", "1 ki": "1 Kings",
    "2 kings": "2 Kings", "2 ki": "2 Kings",
    "1 chronicles": "1 Chronicles", "1 chron": "1 Chronicles",
    "2 chronicles": "2 Chronicles", "2 chron": "2 Chronicles",
    "ezra": "Ezra", "nehemiah": "Nehemiah", "neh": "Nehemiah",
    "esther": "Esther", "job": "Job",
    "psalms": "Psalms", "psalm": "Psalms", "ps": "Psalms",
    "proverbs": "Proverbs", "prov": "Proverbs",
    "ecclesiastes": "Ecclesiastes", "eccles": "Ecclesiastes",
    "song of solomon": "Song of Songs", "song": "Song of Songs",
    "isaiah": "Isaiah", "isa": "Isaiah",
    "jeremiah": "Jeremiah", "jer": "Jeremiah",
    "lamentations": "Lamentations", "lam": "Lamentations",
    "ezekiel": "Ezekiel", "ezek": "Ezekiel",
    "daniel": "Daniel", "dan": "Daniel",
    "hosea": "Hosea", "hos": "Hosea", "joel": "Joel",
    "amos": "Amos", "obadiah": "Obadiah", "jonah": "Jonah",
    "micah": "Micah", "nahum": "Nahum", "habakkuk": "Habakkuk",
    "zephaniah": "Zephaniah", "zeph": "Zephaniah",
    "haggai": "Haggai", "hag": "Haggai",
    "zechariah": "Zechariah", "zech": "Zechariah",
    "malachi": "Malachi", "mal": "Malachi",
    "matthew": "Matthew", "matt": "Matthew", "mat": "Matthew",
    "st. matthew": "Matthew",
    "mark": "Mark", "st. mark": "Mark",
    "luke": "Luke", "st. luke": "Luke",
    "john": "John", "st. john": "John",
    "acts": "Acts",
    "romans": "Romans", "rom": "Romans",
    "1 corinthians": "1 Corinthians", "1 cor": "1 Corinthians",
    "2 corinthians": "2 Corinthians", "2 cor": "2 Corinthians",
    "galatians": "Galatians", "gal": "Galatians",
    "ephesians": "Ephesians", "eph": "Ephesians",
    "philippians": "Philippians", "phil": "Philippians",
    "colossians": "Colossians", "col": "Colossians",
    "1 thessalonians": "1 Thessalonians", "1 thess": "1 Thessalonians",
    "2 thessalonians": "2 Thessalonians", "2 thess": "2 Thessalonians",
    "1 timothy": "1 Timothy", "1 tim": "1 Timothy",
    "2 timothy": "2 Timothy", "2 tim": "2 Timothy",
    "titus": "Titus", "philemon": "Philemon",
    "hebrews": "Hebrews", "heb": "Hebrews",
    "james": "James", "1 peter": "1 Peter", "2 peter": "2 Peter",
    "1 john": "1 John", "2 john": "2 John", "3 john": "3 John",
    "jude": "Jude", "revelation": "Revelation", "rev": "Revelation",
}

# Book-name alternation for ref parsing: longest keys first so
# "1 corinthians" wins over "1 cor" and "song of solomon" over "song".
# (A greedy generic book group would swallow the roman chapter numeral,
# e.g. "Luke xvi" as the book.)
_BOOK_ALT = "|".join(
    re.escape(k) for k in sorted(BOOK_ABBREV, key=len, reverse=True))
BOOK_RE = re.compile(
    r"^(?P<book>" + _BOOK_ALT + r")\.?[\s,]+"
    r"(?P<ch>in|iil|[ivxlcdm]+|\d+)[.,]?\s*(?P<rest>.*)$", re.IGNORECASE)

ROMAN = {
    "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7,
    "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12, "xiii": 13,
    "xiv": 14, "xv": 15, "xvi": 16, "xvii": 17, "xviii": 18, "xix": 19,
    "xx": 20, "xxi": 21, "xxii": 22, "xxiii": 23, "xxiv": 24, "xxv": 25,
    "xxvi": 26, "xxvii": 27, "xxviii": 28, "xxix": 29, "xxx": 30,
    "xxxi": 31, "xxxii": 32, "xxxiii": 33, "xxxiv": 34, "xxxv": 35,
    "xxxvi": 36, "xxxvii": 37, "xxxviii": 38, "xxxix": 39, "xl": 40,
    "xli": 41, "xlii": 42, "xliii": 43, "xliv": 44, "xlv": 45,
    "xlvi": 46, "xlvii": 47, "xlviii": 48, "xlix": 49, "l": 50,
    "li": 51, "lii": 52, "liii": 53, "liv": 54, "lv": 55, "lvi": 56,
    "lvii": 57, "lviii": 58, "lix": 59, "lx": 60, "lxi": 61,
    "lxii": 62, "lxiii": 63, "lxiv": 64, "lxv": 65, "lxvi": 66,
    "lxvii": 67, "lxviii": 68, "lxix": 69, "lxx": 70, "lxxi": 71,
    "lxxii": 72, "lxxiii": 73, "lxxiv": 74, "lxxv": 75, "lxxvi": 76,
    "lxxvii": 77, "lxxviii": 78, "lxxix": 79, "lxxx": 80,
    "lxxxi": 81, "lxxxii": 82, "lxxxiii": 83, "lxxxiv": 84,
    "lxxxv": 85, "lxxxvi": 86, "lxxxvii": 87, "lxxxviii": 88,
    "lxxxix": 89, "xc": 90, "xci": 91, "xcii": 92, "xciii": 93,
    "xciv": 94, "xcv": 95, "xcvi": 96, "xcvii": 97, "xcviii": 98,
    "xcix": 99, "c": 100, "ci": 101, "cii": 102, "ciii": 103,
    "civ": 104, "cv": 105, "cvi": 106, "cvii": 107, "cviii": 108,
    "cix": 109, "cx": 110, "cxi": 111, "cxii": 112, "cxiii": 113,
    "cxiv": 114, "cxv": 115, "cxvi": 116, "cxvii": 117, "cxviii": 118,
    "cxix": 119, "cxx": 120, "cxxi": 121, "cxxii": 122, "cxxiii": 123,
    "cxxiv": 124, "cxxv": 125, "cxxvi": 126, "cxxvii": 127,
    "cxxviii": 128, "cxxix": 129, "cxxx": 130, "cxxxi": 131,
    "cxxxii": 132, "cxxxiii": 133, "cxxxiv": 134, "cxxxv": 135,
    "cxxxvi": 136, "cxxxvii": 137, "cxxxviii": 138, "cxxxix": 139,
    "cxl": 140, "cxli": 141, "cxlii": 142, "cxliii": 143, "cxliv": 144,
    "cxlv": 145, "cxlvi": 146, "cxlvii": 147, "cxlviii": 148,
    "cxlix": 149, "cl": 150,
}


def roman_to_int(tok):
    tok = tok.strip().lower().rstrip(".")
    if tok.isdigit():
        return int(tok)
    # OCR minim misreads: "in" is iii (three minims read i+n) and
    # "iil" is iii (a minim read as l). Observed: "Matt. in. 16" for
    # Matthew iii. 16 (THE DOVE OF GOD, body quote confirms iii. 16).
    if tok in ("in", "iil"):
        return 3
    if tok not in ROMAN:
        raise ValueError(f"bad roman numeral: {tok!r}")
    return ROMAN[tok]


def is_italic_only(s):
    """A line that is entirely one italic span ("_ourselves_.",
    "_Chaps. I to VIII_", "_Annual Sermon to the Young_"): a
    sub-heading inside an exposition or a part/volume heading, never
    a body heading and never a contents entry."""
    return re.match(r"^_[^_]+_[_.]*$", s.strip()) is not None


def caps_entry_line(s):
    """A contents/body heading line: all-caps outside any parenthetical
    ref (the ref itself may be lowercase roman numerals). An unclosed
    paren (a ref wrapped onto the next line) is stripped too, so a
    wrapped contents line still tests as caps. Underscore-wrapped
    italics ("_versus_") are uppercased first: the print italicizes
    the word, Gutenberg renders it lowercase. Bracketed footnotes
    ("[Footnote: ...") are stripped the same way: a heading can
    carry one ("THE ROYAL JUBILEE [Footnote: ...")."""
    s2 = re.sub(r"\([^)]*\)", "", s)
    s2 = re.sub(r"\([^)]*$", "", s2)
    s2 = re.sub(r"\[[^\]]*\]", "", s2)
    s2 = re.sub(r"\[[^\]]*$", "", s2)
    s2 = re.sub(r"_([^_]+)_", lambda m: m.group(1).upper(), s2).strip()
    if not s2 or len(s2) < 3:
        return False
    if re.search(r"[a-z]", s2):
        return False
    return any(c.isalpha() for c in s2)


def is_ref_fragment(s):
    """A line that is only the tail of a wrapped scripture ref, e.g.
    "4)", "13.", "ii. 3)": no letters outside the roman-numeral set,
    and at least one digit, paren or period. Such a line is a
    continuation of a contents entry, never a body heading or prose."""
    t = s.strip()
    if not t:
        return False
    letters = re.sub(r"[^A-Za-z]", "", t)
    if letters and re.search(r"[^ivxlcdmIVXLCDM]", letters):
        return False
    return bool(re.search(r"[\d).]", t))


def is_contents_marker(lines, i):
    """Is lines[i] a real CONTENTS heading (not a prose line that
    happens to read "contents.")? The line must be exactly "CONTENTS"
    or "CONTENTS.", and the following lines must contain a caps
    contents entry with a parenthetical ref before any prose line
    appears. This accepts pg8069's second heading "CONTENTS." while
    rejecting a prose sentence split across lines ("...and lastly, its"
    / "contents."), which is followed by prose."""
    s = lines[i].strip().lower()
    if s not in ("contents", "contents."):
        return False
    for j in range(i + 1, min(i + 15, len(lines))):
        t = lines[j].strip()
        if not t or t == "PAGE":
            continue
        if caps_entry_line(t) and "(" in t:
            return True
        if caps_entry_line(t) or is_ref_fragment(t):
            continue
        return False
    return False


TITLEPAGE = {"EXPOSITIONS OF HOLY SCRIPTURE"}
BOOK_TITLE_RE = re.compile(
    r"^(THE BOOK OF )?(ST\. )?(GENESIS|EXODUS|LEVITICUS|NUMBERS|"
    r"DEUTERONOMY|JOSHUA|JUDGES|RUTH|SAMUEL|KINGS|CHRONICLES|EZRA|"
    r"NEHEMIAH|ESTHER|JOB|PSALMS|PROVERBS|ECCLESIASTES|ISAIAH|"
    r"JEREMIAH|EZEKIEL|DANIEL|HOSEA|JOEL|AMOS|OBADIAH|JONAH|MICAH|"
    r"NAHUM|HABAKKUK|ZEPHANIAH|HAGGAI|ZECHARIAH|MALACHI|MATTHEW|MARK|"
    r"LUKE|JOHN|ACTS|ROMANS|CORINTHIANS|GALATIANS|EPHESIANS|"
    r"PHILIPPIANS|COLOSSIANS|THESSALONIANS|TIMOTHY|TITUS|PHILEMON|"
    r"HEBREWS|JAMES|PETER|JUDE|REVELATION)$")


def is_titlepage_line(s):
    if s in TITLEPAGE or s.startswith("ALEXANDER MACLAREN"):
        return True
    return bool(BOOK_TITLE_RE.match(s))


def is_frontmatter_line(s):
    """Front-matter lines that are never exposition headings: the
    series title and the author line. Bare book names are NOT
    included: a book name can itself be an exposition title
    ("OBADIAH" is an exposition on 1 Kings 18:12), so book-name
    lines are filtered later, after the contents parse, keeping
    only those that match no contents entry."""
    return s in TITLEPAGE or s.startswith("ALEXANDER MACLAREN")


def next_nonblank(lines, i):
    j = i + 1
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    return j if j < len(lines) else None


def parse_ref(raw, fname, bounds):
    """Parse the FIRST ref in a contents parenthetical (or a quote
    attribution) into (book, start_ch, start_v, end_ch, end_v).
    Returns None if unparseable (caller logs + inherits)."""
    global _LAST_WAS_CLAMPED
    _LAST_WAS_CLAMPED = False
    raw = raw.strip()
    raw = raw.split(";")[0].strip()  # first ref only
    # Drop edition/margin tags in any spacing: ", R.V.", " R.V.",
    # "R V.", "A.V. margin". Without this, "John x. 16 R.V." and
    # "John xii. 35, 36 R V." fail to parse.
    raw = re.sub(r"[\s,]*(?:R\.?\s*V\.?|A\.?\s*V\.?)"
                 r"(?:\s+and\s+(?:R\.?\s*V\.?|A\.?\s*V\.?))?"
                 r"(?:\s+margin)?\s*$",
                 "", raw, flags=re.IGNORECASE)
    raw = raw.rstrip(",").strip()
    # Comma-separated multi-refs ("1 COR. vii. 19, GAL. v. 6, GAL. vi.
    # 15, R.V."): keep only the first ref; a comma followed by a book
    # name starts a second ref (a verse list after a comma is numeric).
    m0 = re.search(r",\s*(?=" + _BOOK_ALT + r"\b)", raw, re.IGNORECASE)
    if m0:
        raw = raw[:m0.start()].strip()
    m = BOOK_RE.match(raw)
    if not m:
        return None
    book = BOOK_ABBREV[re.sub(r"\s+", " ", m.group("book")).strip().lower()]
    try:
        ch1 = roman_to_int(m.group("ch"))
    except ValueError:
        return None
    rest = m.group("rest").strip()
    # OCR misreads a verse digit 1 as the letter l ("1-1l" for 1-11):
    # in a verse spec, an l touching a digit is a 1.
    rest = re.sub(r"(?<=\d)l", "1", rest)
    rest = re.sub(r"l(?=\d)", "1", rest)
    if not rest:
        ch_max = bounds[book]["max_verse"].get(ch1)
        if ch_max is None:
            return None
        return (book, ch1, 1, ch1, ch_max)
    # Cross-chapter form: "26--ii. 3" / "26-ii. 3". The second chapter
    # must be a ROMAN numeral: "22-24, 35-43" is a verse list in one
    # chapter, not a cross-chapter range.
    m2 = re.match(
        r"^(?P<v1>\d+)\s*-+\s*(?P<ch2>[ivxlcdm]+)[.,]?\s*(?P<v2>\d+)",
        rest, re.IGNORECASE)
    if m2:
        try:
            ch2 = roman_to_int(m2.group("ch2"))
        except ValueError:
            return None
        return clamp(book, ch1, int(m2.group("v1")), ch2,
                     int(m2.group("v2")), bounds, fname, raw)
    verses = []
    for tok in re.split(r"[,;]| and ", rest):
        tok = tok.strip().rstrip(".")
        if not tok:
            continue
        m3 = re.match(r"^(\d+)\s*-\s*(\d+)$", tok)
        if m3:
            verses += [int(m3.group(1)), int(m3.group(2))]
        elif tok.isdigit():
            verses.append(int(tok))
        else:
            return None
    if not verses:
        return None
    return clamp(book, ch1, min(verses), ch1, max(verses), bounds,
                 fname, raw)


def clamp(book, ch1, v1, ch2, v2, bounds, fname, raw):
    """Bounds-check a range against the KJV; clamp over-long end verses
    (the printed text has at least one such typo) and log it.
    Sets _LAST_WAS_CLAMPED so the caller can prefer the body's own
    attribution over a clamped (suspect) contents ref."""
    global _LAST_WAS_CLAMPED
    info = bounds.get(book)
    if info is None:
        return None
    if ch1 < 1 or ch1 > info["chapters"] or ch2 < 1 or ch2 > info["chapters"]:
        log(f"  WARN {fname}: ref out of chapters: {raw!r} ({book} {ch1}-{ch2})")
        return None
    max1 = info["max_verse"].get(ch1)
    max2 = info["max_verse"].get(ch2)
    if max1 is None or max2 is None:
        return None
    if v1 < 1:
        v1 = 1
    if v1 > max1:
        log(f"  WARN {fname}: start verse {v1} > max {max1}: {raw!r}; clamping")
        v1 = max1
        _LAST_WAS_CLAMPED = True
    if v2 > max2:
        log(f"  WARN {fname}: end verse {v2} > max {max2} ({book} {ch2}): "
            f"{raw!r}; clamping to {max2}")
        v2 = max2
        _LAST_WAS_CLAMPED = True
    if v2 < 1:
        v2 = 1
    return (book, ch1, v1, ch2, v2)


_LAST_WAS_CLAMPED = False


# Quote attribution at the end of an exposition's opening quotation:
# "'--2 COR. vii. 1." / "'—JOHN i. 1-14." / "'--1 Peter i. 1."
# (ASCII double hyphen or em/en dash; optional closing quote after
# the final period; book case varies.) Attributions often WRAP across
# lines ("'--2 Peter" / "i. 1."), so attrib_ref searches the reflowed
# first-20-lines text, not single lines; the rest must be non-empty
# (a chapter-only match is a wrap artifact, not a real attribution).
# Some attributions have NO dash at all ("'...Him.' MATT. iii. 16."),
# so the dash is optional but a closing quote must precede the book.
ATTRIB_RE = re.compile(
    r"[\"']\s*(?:--|—|–)?\s*(?P<book>" + _BOOK_ALT + r")\.?\s+"
    r"(?P<ch>in|iil|[ivxlcdm]+|\d+)[.,]?\s*(?P<rest>.{1,40}?)\.(?=[\"'\s]|$)",
    re.IGNORECASE)


def attrib_ref(chunk_lines, fname, bounds):
    """Recover the ref from the opening quotation's attribution in the
    first 20 lines of a row (the opening quote block only). The lines
    are joined first, so an attribution wrapped across two lines
    ("'--2 Peter" / "i. 1.") still matches."""
    joined = " ".join(l.strip() for l in chunk_lines[:20] if l.strip())
    m = ATTRIB_RE.search(joined)
    if not m:
        return None
    raw = (m.group("book").strip() + " " + m.group("ch") + ". "
           + m.group("rest").strip())
    return parse_ref(raw, fname, bounds)


def split_contents_block(block):
    """Split one blank-line-separated contents block into entries.

    A block is usually one entry, but pg8068's second section runs
    several entries together in one flowing paragraph. Split at each
    parenthetical ref: the entry title is the text since the previous
    ref (or block start). A block with no ref is one group heading.
    Trailing page numbers after the last ref are dropped.
    Returns (entries, trailing_title): trailing_title is the text
    after the last parenthetical ref -- the start of an entry whose
    ref wrapped onto the next line (e.g. "THE RECORD OF TWO KINGS"
    before "(1 Kings xvi. 23-33)") -- or "" if none. The caller
    carries it into the next block."""
    parens = list(re.finditer(r"\(([^)]*)\)", block))
    if not parens:
        return [(block.strip(), None)], ""
    out = []
    prev_end = 0
    for p in parens:
        title = block[prev_end:p.start()].strip()
        # A trailing page number belongs to the previous entry, not
        # to this title: strip trailing digits from the title.
        title = re.sub(r"\s+\d+\s*$", "", title)
        out.append((title, p.group(1)))
        prev_end = p.end()
    trailing = block[prev_end:].strip()
    trailing = re.sub(r"\s+\d+\s*$", "", trailing).strip()
    # A trailing fragment with no letters is just a page number
    # ("1", "355"), not a pending title; only a real title fragment
    # is carried forward.
    if not re.search(r"[A-Za-z]", trailing):
        trailing = ""
    return out, trailing


def parse_contents_entries(lines, cstart, first_head):
    """Parse the contents list between the CONTENTS line and the first
    body heading into ([(title, ref_raw_or_None)], stopped_at).

    stopped_at is the index of the first line NOT consumed as contents
    (the break line, or first_head if the scan ran to the bound); the
    caller uses it to drop false heads that sit inside the contents
    list. Lines are accumulated into blank-line-separated blocks; a
    line ending with a complete parenthetical (optionally + page
    number) flushes the block immediately, so lists with no blank
    lines between entries (pg8070) still split correctly. A line that
    is only a closing paren fragment continues the block (wrapped
    ref). A title or ref wrapped onto the next line is rejoined:
    "WHAT I THINK... OF" + "ME (Proverbs xvi. 2)", and
    "...(Exodus xxviii. 36; Zech. xiv. 20;" + "Rev. xxii. 4)".
    """
    entries = []
    buf = []
    pending = ""

    def add_block(text):
        """Split one contents block into entries, carrying a pending
        title (an entry whose ref wrapped onto the next line) forward."""
        nonlocal pending
        full = ((pending + " ") if pending else "") + text
        if not full.strip():
            return
        new_entries, trailing = split_contents_block(full)
        entries.extend(new_entries)
        pending = trailing

    def flush():
        nonlocal buf
        if buf:
            add_block(" ".join(buf))
            buf = []

    i = cstart + 1
    stopped_at = first_head
    while i < len(lines) and i <= first_head:
        s = lines[i].strip()
        if i == first_head:
            # Provisional first body heading: consume it as contents
            # only if it is mid-list (the next non-blank line is also
            # a contents line, e.g. THE KINSMAN-REDEEMER followed by
            # "'As SODOM' (Jer. lii. 1-11)"); otherwise the list ends.
            j = next_nonblank(lines, i)
            if j is None or not is_contents_like(lines[j].strip()):
                stopped_at = i
                break
        if s == "":
            flush()
            i += 1
            continue
        if s == "PAGE":
            i += 1
            continue
        if is_young_subhead(s):
            # A "_To the Young_" sub-heading never belongs in a
            # contents list; skip it rather than breaking the scan.
            i += 1
            continue
        if is_italic_only(s):
            # An entirely-italic line (a sub-heading or part heading)
            # never belongs in a contents list; skip it.
            i += 1
            continue
        if is_ref_fragment(s):
            # Tail of a wrapped ref ("4)", "13.", "ii. 3)"): continuation
            # of the previous entry, never a new entry or a break.
            buf.append(s)
            i += 1
            continue
        joined_buf = " ".join(buf)
        if buf and re.search(r"\([^)]*$", joined_buf) and ")" in s:
            # Continuation of a wrapped ref ("Rev. xxii. 4)").
            buf.append(s)
            i += 1
            continue
        if buf and "(" not in joined_buf and "(" in s:
            # Continuation of a wrapped title: the title part before
            # the paren is short ("ME (Proverbs xvi. 2)").
            title_part = s.split("(")[0].strip()
            if len(title_part.split()) <= 2 and len(title_part) <= 15:
                buf.append(s)
                i += 1
                continue
        if (not caps_entry_line(s)
                and not re.search(r"\([^)]*\)\s*\d*\s*$", s)):
            # Not a caps line and not a line ending in a complete
            # parenthetical ref (a quoted title such as
            # "'As SODOM' (Jer. lii. 1-11)"): the contents list ends.
            stopped_at = i
            break
        if re.match(r"^\([^)]*\)\s*\d*\s*$", s):
            # Bare parenthetical line: continuation of a wrapped ref.
            buf.append(s)
            flush()
        elif re.search(r"\([^)]*\)\s*\d*\s*$", s) and "(" in s:
            # Complete entry on this line (title + ref [+ page no.]):
            # flush any pending group heading first, then this entry
            # (add_block prepends a pending title from the flush).
            flush()
            add_block(s)
        else:
            buf.append(s)
        i += 1
    else:
        # Ran past first_head (consumed it as a contents line).
        stopped_at = i
    flush()
    if pending:
        # A trailing title whose ref never arrived (cut off at the
        # contents end): keep it as an entry with no ref.
        entries.append((pending, None))
    # Drop empty-title entries (artifacts of the split).
    return [(t, r) for (t, r) in entries if t], stopped_at


def is_contents_like(s):
    """A line that belongs in a contents list: a caps entry line, a
    wrapped-ref tail, a bare parenthetical, or a line ending in a
    complete parenthetical ref (quoted titles included)."""
    return (caps_entry_line(s) or is_ref_fragment(s)
            or re.match(r"^\([^)]*\)\s*\d*\s*$", s) is not None
            or re.search(r"\([^)]*\)\s*\d*\s*$", s) is not None)


def reflow(lines):
    """Reflow hard-wrapped Gutenberg lines into paragraphs: join
    non-blank lines with spaces (dehyphenating word- breaks), keep
    blank-line paragraph breaks."""
    out_paras = []
    cur = []
    for line in lines:
        s = line.rstrip()
        if s.strip() == "":
            if cur:
                out_paras.append(" ".join(cur))
                cur = []
            continue
        s = s.strip()
        if cur and cur[-1].endswith("-") and s[:1].islower():
            cur[-1] = cur[-1][:-1] + s
        else:
            cur.append(s)
    if cur:
        out_paras.append(" ".join(cur))
    return "\n\n".join(out_paras)


YOUNG_RE = re.compile(r"^_?(to|for) the young[_.]*$", re.IGNORECASE)


def is_young_subhead(s):
    """A "_To the Young_" / "_For the Young_." sub-heading inside an
    exposition (MacLaren's address to young readers). It is never a
    body heading and never a contents entry; it can sit directly
    under a real heading (OBADIAH is followed by "_To the Young_"),
    which must not hide the real heading."""
    return bool(YOUNG_RE.match(s.strip()))


def _one_word_diff(a, b):
    """True if a and b have the same words except exactly one word
    (any difference within that word: BENT/RENT, CUBE/CURE, IN/OF).
    A Gutenberg OCR error usually corrupts one word, not the title."""
    wa, wb = a.split(), b.split()
    if len(wa) != len(wb) or len(wa) < 3:
        return False
    return sum(1 for x, y in zip(wa, wb) if x != y) == 1


def title_match_kind(ct, bt):
    """How a contents title ct matches a body title bt: 0 = exact,
    1 = one is a prefix of the other, 2 = one-word OCR variant
    (or one-character edit), None = no match. Exact and prefix run
    before the fuzzy pass so a near miss never steals a true entry."""
    if ct == bt:
        return 0
    if bt.startswith(ct + " ") or ct.startswith(bt + " "):
        return 1
    if len(bt) >= 8 and (_edit1(ct, bt) or _one_word_diff(ct, bt)):
        return 2
    return None


def _edit1(a, b):
    """True if a and b differ by at most one single-character edit
    (one substitution, insertion, or deletion). Used only as a
    last-resort title match for Gutenberg OCR variants (BENT/RENT,
    CUBE/CURE, OP/OF); exact and prefix matches run first."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) <= 1
    if len(a) > len(b):
        a, b = b, a
    for k in range(len(b)):
        if b[:k] + b[k + 1:] == a:
            return True
    return False


def norm_title(t):
    """Title for matching: strip a trailing parenthetical ref, drop a
    leading article (contents "GENTLE HEROINE, A GENTILE CONVERT" vs
    body "A GENTLE HEROINE, A GENTILE CONVERT"), strip italic
    underscores and quote marks, uppercase, collapse spaces. Case
    matters: contents "'As SODOM'" vs body "'AS SODOM'"."""
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t).strip()
    t = re.sub(r"\s*\[[^\]]*\]\s*$", "", t).strip()
    t = re.sub(r"\s*\[[^\]]*$", "", t).strip()
    t = t.replace("_", " ").strip("\"'").strip()
    t = re.sub(r"^(A|AN|THE)\s+", "", t)
    return re.sub(r"\s+", " ", t).upper()


def inline_ref_of(t):
    """The ref in a body heading's own trailing parenthetical, e.g.
    "THE NEW PASSOVER (Mark xiv. 12-26)" -> "Mark xiv. 12-26"."""
    m = re.search(r"\(([^)]*)\)\s*$", t)
    return m.group(1) if m else None


def main():
    bounds = apidb.get_bounds("KJV")
    files = sorted(RAW.glob("pg*-8.txt"))
    assert len(files) == 15, [f.name for f in files]
    rows = []
    stats = {"contents_entries": 0, "contents_unmatched": 0,
             "body_headings": 0, "body_no_contents": 0,
             "ref_from_attrib": 0, "ref_inherited": 0,
             "ref_unparsed": 0, "rows_skipped_no_ref": 0,
             "rows_skipped_bad_range": 0}
    per_file = {}
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.split("\n")
        # Truncate at the Gutenberg license footer: its all-caps lines
        # would otherwise be mistaken for body headings.
        for i, l in enumerate(lines):
            if l.startswith("*** END OF") or l.startswith("***END OF"):
                lines = lines[:i]
                break
        contents_at = [i for i, l in enumerate(lines)
                       if is_contents_marker(lines, i)]
        sections = []
        for k, c in enumerate(contents_at):
            end = contents_at[k + 1] if k + 1 < len(contents_at) else len(lines)
            sections.append((c, end))
        if not sections:
            sections = [(0, len(lines))]
        file_rows = 0
        for (cstart, send) in sections:
            heads = []
            for i in range(cstart, send):
                s = lines[i].strip()
                if i == cstart:
                    # The CONTENTS line itself is never a body heading
                    # (its first entry can be lowercase, e.g. "_versus_").
                    continue
                if is_young_subhead(s):
                    # A "_To the Young_" sub-heading is never a body
                    # heading; it sits inside an exposition.
                    continue
                if is_italic_only(s):
                    # An entirely-italic line (a sub-heading such as
                    # "_ourselves_." or a part heading) is never a
                    # body heading.
                    continue
                if not caps_entry_line(s) or is_frontmatter_line(s):
                    continue
                # Table/column lines ("VERSES 6, 7.   VERSES 8, 9.")
                # are all-caps but never body headings.
                if re.search(r" {3,}", s):
                    continue
                # A line ending mid-paren is a wrapped contents entry,
                # never a body heading ("...Zech. xiv. 20;", "...(2").
                if re.search(r"\([^)]*$", s):
                    continue
                j = next_nonblank(lines, i)
                # Skip over "_To the Young_" sub-headings and
                # entirely-italic lines: the line after a real heading
                # can be one (OBADIAH is followed by "_To the Young_"),
                # and it must not hide the head.
                while (j is not None and j < send
                       and (is_young_subhead(lines[j].strip())
                            or is_italic_only(lines[j].strip()))):
                    j = next_nonblank(lines, j)
                if j is None or j >= send:
                    continue
                nj = lines[j].strip()
                # Next line is another caps line, a wrapped-ref tail
                # ("4)", "13."), or a bare parenthetical ref on its own
                # line ("(1 Peter i. 10, 11, 12) 41"): this line is a
                # contents entry, not a body heading.
                if (caps_entry_line(nj) or is_ref_fragment(nj)
                        or re.match(r"^\([^)]*\)\s*\d*\s*$", nj)):
                    continue
                heads.append(i)
            # A false head can sit inside the contents list (a contents
            # line whose next line is a quoted title, e.g.
            # THE KINSMAN-REDEEMER followed by "'As SODOM'").
            # parse_contents_entries reports where the list actually
            # ends; drop heads before that, re-parsing with the next
            # head as the bound until the list end is stable.
            parsed_entries = []
            if contents_at and heads:
                for _ in range(5):
                    first_head = heads[0] if heads else send
                    parsed_entries, stopped_at = parse_contents_entries(
                        lines, cstart, first_head)
                    if stopped_at > first_head:
                        # The bound line was itself a contents line:
                        # drop it and re-parse with the next head.
                        heads = [h for h in heads if h != first_head]
                        continue
                    break
                else:
                    stopped_at = heads[0] if heads else send
                heads = [h for h in heads if h >= stopped_at]
            # A bare book-name line ("CORINTHIANS", "ST. MATTHEW") is
            # a title-page/part heading, not an exposition -- unless
            # it is itself a contents entry ("OBADIAH" is an
            # exposition on 1 Kings 18:12). Drop titlepage heads that
            # match no contents entry.
            if parsed_entries:
                heads = [
                    h for h in heads
                    if not is_titlepage_line(lines[h].strip())
                    or any(title_match_kind(norm_title(e[0]),
                                           norm_title(lines[h].strip()))
                           is not None for e in parsed_entries)]
            first_head = heads[0] if heads else send
            stats["contents_entries"] += len(parsed_entries)
            ei = 0
            prev_range = None
            for hidx, hi in enumerate(heads):
                title = lines[hi].strip()
                # A body heading may carry its own ref in a trailing
                # parenthetical ("THE NEW PASSOVER (Mark xiv. 12-26)");
                # match on the title without it, and use it as the ref
                # when the contents entry has none.
                title_core = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
                title_core = re.sub(r"\s*\[[^\]]*\]\s*$",
                                    "", title_core).strip()
                title_core = re.sub(r"\s*\[[^\]]*$",
                                    "", title_core).strip()
                inline_ref = inline_ref_of(title)
                nxt = heads[hidx + 1] if hidx + 1 < len(heads) else send
                chunk = lines[hi + 1:nxt]
                chunk = [l for l in chunk
                         if not is_titlepage_line(l.strip())]
                ref = None
                matched = False
                bt = norm_title(title)
                # Match the body heading to its contents entry, in
                # order, preferring exact, then prefix, then a
                # one-word/one-character OCR variant. The fuzzy pass
                # only runs when no exact or prefix match exists.
                best = None
                for kind in (0, 1, 2):
                    for k in range(ei, len(parsed_entries)):
                        if (title_match_kind(
                                norm_title(parsed_entries[k][0]), bt)
                                == kind):
                            best = k
                            break
                    if best is not None:
                        break
                if best is not None:
                    k = best
                    if parsed_entries[k][1]:
                        ref = parse_ref(parsed_entries[k][1],
                                        path.name, bounds)
                        if ref is None:
                            stats["ref_unparsed"] += 1
                            log(f"  WARN {path.name}: unparsed ref "
                                f"{parsed_entries[k][1]!r} for {title!r}")
                    corr = CORRECTIONS.get((path.name, bt))
                    if corr:
                        cref = parse_ref(corr, path.name, bounds)
                        if cref is not None:
                            log(f"  NOTE {path.name}: corrected ref for "
                                f"{title!r}: {parsed_entries[k][1]!r} -> "
                                f"{corr!r} (body quote confirms)")
                            ref = cref
                    if ref is None and inline_ref:
                        ref = parse_ref(inline_ref, path.name, bounds)
                    ei = k + 1
                    matched = True
                if not matched:
                    stats["body_no_contents"] += 1
                if ref is None and inline_ref:
                    ref = parse_ref(inline_ref, path.name, bounds)
                if ref is not None and _LAST_WAS_CLAMPED:
                    # The contents ref needed clamping, so it is
                    # suspect (e.g. "Jer. 1. 34" for Jeremiah 50:34, a
                    # Gutenberg "l"->"1" typo; the body's own
                    # attribution reads "'--JER. l. 34."): prefer the
                    # attribution when it parses cleanly.
                    alt = attrib_ref(chunk, path.name, bounds)
                    if alt is not None and not _LAST_WAS_CLAMPED:
                        ref = alt
                        stats["ref_from_attrib"] += 1
                if ref is None:
                    ref = attrib_ref(chunk, path.name, bounds)
                    if ref is not None:
                        stats["ref_from_attrib"] += 1
                if ref is None:
                    ref = prev_range
                    stats["ref_inherited"] += 1
                if ref is None:
                    stats["rows_skipped_no_ref"] += 1
                    log(f"  WARN {path.name}: NO REF for {title!r}; skipping row")
                    continue
                book, ch1, v1, ch2, v2 = ref
                if not (ch1 <= ch2 and (ch1 < ch2 or v1 <= v2)):
                    stats["rows_skipped_bad_range"] += 1
                    log(f"  WARN {path.name}: BAD RANGE {ref} for {title!r}; skipping")
                    continue
                prev_range = ref
                body = reflow(chunk).strip()
                if not body:
                    log(f"  WARN {path.name}: empty body for {title!r}; skipping")
                    continue
                ref_str = (f"{book} {ch1}:{v1}" if (ch1, v1) == (ch2, v2)
                           else f"{book} {ch1}:{v1}-{ch2}:{v2}")
                header = f"{title_core} ({ref_str})"
                rows.append((SOURCE_ID, book, BOOK_ORDER[book],
                             ch1, v1, ch2, v2, header + "\n\n" + body))
                file_rows += 1
            stats["contents_unmatched"] += len(parsed_entries) - ei
            stats["body_headings"] += len(heads)
        per_file[path.name] = file_rows
        log(f"{path.name}: {file_rows} rows")

    log(f"TOTAL rows: {len(rows)}")
    log(f"stats: {stats}")
    log(f"per-file: {per_file}")
    books = sorted({r[1] for r in rows})
    log(f"books covered ({len(books)}): {', '.join(books)}")
    missing = [b for b in CANONICAL_BOOKS if b not in books]
    log(f"books with NO rows ({len(missing)}): {', '.join(missing)}")
    assert rows, "no rows parsed"
    assert all(r[7].strip() for r in rows), "empty text row"
    assert all(r[3] <= r[5] and (r[3] < r[5] or r[4] <= r[6])
               for r in rows), "bad range"
    assert all(r[2] == BOOK_ORDER[r[1]] for r in rows), "bad book_order"

    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("""CREATE TABLE sources (
             source_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
             title TEXT NOT NULL, rights TEXT NOT NULL,
             rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT,
             tradition TEXT, tradition_label TEXT, sensitivity TEXT)""")
    con.execute("""CREATE TABLE commentaries (
             id INTEGER PRIMARY KEY, source_id TEXT NOT NULL,
             book TEXT NOT NULL, book_order INTEGER NOT NULL,
             start_chapter INTEGER NOT NULL, start_verse INTEGER NOT NULL,
             end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL,
             text TEXT NOT NULL)""")
    con.execute("""CREATE INDEX idx_commentaries_lookup
           ON commentaries(source_id, book_order, start_chapter, start_verse)""")
    con.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "commentary", SOURCE_TITLE, "Public Domain",
         RIGHTS_BASIS, VERSION, None, "baptist", "Baptist (MacLaren)",
         "general"))
    con.executemany(
        "INSERT INTO commentaries (source_id, book, book_order, "
        "start_chapter, start_verse, end_chapter, end_verse, text) "
        "VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    assert n == len(rows), (n, len(rows))
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n")
    log(f"WROTE {OUT} ({n} rows)")


if __name__ == "__main__":
    main()
