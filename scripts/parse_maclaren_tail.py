#!/usr/bin/env python3
"""Parse the MacLaren tail: IA Scranton 1900 vols. v.15 and v.17
(expositionsofhol151macl / expositionsofhol171macl) into a staging DB
with a `commentaries` table (one row per exposition).

Sources:
  ~/workspace/scripture-desk/data/raw_direct_20261114/maclaren-tail/
      expositionsofhol151macl_djvu.txt (1,520,529 B,
          md5 4342330484a771d409999273a7891ca0)
      expositionsofhol171macl_djvu.txt (1,160,598 B,
          md5 0af7e56d1c37f8433668b01286a3291f)
  S. S. Scranton Co., Hartford, 1900. Author d. 1910: US public
  domain by age.

Output:
  ~/workspace/scripture-desk/data/staging/maclaren_tail.db (+ log)
  (staging only; the live study.db is never touched)

Coverage (verified from the contents lists before parsing):
  v.15 part A: 2 Timothy (14), Titus (7), Philemon (1),
      Hebrews chs. II-VI (21). v.15 part B: Hebrews chs. VII-end
      (39), James (10). v.17: 1 John ch. 5 only (5), 2 John (1),
      3 John (4), Jude (3), Revelation (31). 136 contents entries.
  Rows: 133 -- the 4 "ARTICLES OF THE NEW COVENANT" contents
      entries (Heb. viii. 10, 10, 11, 12; sections I-IV) share ONE
      body heading, so they merge into a single row keyed
      Hebrews 8:10-8:12 (only sections I and IV have display
      subheads; splitting at prose "II."/"III." markers would
      invent boundaries, so the exposition stays whole).
  That closes 8 of the 9-book Round-4 gap; Song of Solomon has no
  IA coverage (IA search returned 0 hits) and stays missing.
  Joel, Obadiah, Nahum, Lamentations have no MacLaren expositions
  in these volumes either (none in the contents lists).

How the IA files differ from the Round-4 Gutenberg files
(scripts/parse_round4_maclaren.py, whose ref-parsing core this
adapts -- see there for the shared design):
  - The file is TWO physical volumes bound in one scan (v.15: part A
    2 Tim-Heb VI, then a fresh title page + contents for part B
    Heb VII-James). v.17 is one volume + a general Index to all 32
    volumes at the end (from the "INDEX" line after the body), which
    must be excluded. There is no Gutenberg license footer.
  - Several CONTENTS lists precede the bodies (v.15 has two lists
    before part-A body; v.17's list runs over 3 pages with repeated
    "CONTENTS" page headers). Contents entries are therefore parsed
    globally, in file order, not one-list-per-body-section.
  - Contents lines are MIXED-case OCR (small caps), one entry per
    line, with the ref in parens and a trailing page number; some
    entries wrap over 2-3 lines (title fragment, ref fragment) and
    page numbers are sometimes displaced onto their own lines.
    A title fragment ending in a dangling word (THAT, OF, THE...)
    or an unclosed paren continues; a complete title followed by a
    new title-like line flushes the previous entry as ref-less
    (its ref then comes from the body's own opening quotation --
    this is the FIELD/QUEEN case: the contents OCR lost the FIELD
    ref and attached "(Heb. vi.9)" to QUEEN; FIELD is keyed from
    its quote, "HEs. vi. 7.").
  - Body headings ARE all-caps (like Gutenberg) but may wrap over
    2 lines ("A VETERAN'S COUNSELS TO / A YOUNG SOLDIER") and the
    Victor's / Triumphant series carry roman-numeral prefixes
    ("II.-THE VICTOR'S LIFE-CROWN", "I-TRIUMPHANT CERTAINTIES")
    on both contents and body sides; the prefix is stripped for
    matching. Contents titles are much noisier than Gutenberg's,
    so matching adds a difflib-ratio tier (kind 3) after Round 4's
    exact / prefix / one-word tiers.
  - Running heads sit mid-body on every page ("v.4] THE TRUE AIM
    OF LIFE 49", "50 II. TIMOTHY (CH. I.", "402 HEBREWS ..."):
    they are stripped from row text by pattern, and they fail the
    caps-heading test (lowercase verse refs) or match no contents
    entry, so they never become rows.
  - Ref quirks, all logged: single-chapter books keyed by verse
    only ("Jude 8", "2John3", "Phil. 19" = Philemon 1:19 --
    "Phil." is Philemon here, NOT Philippians); missing spaces
    ("Jamesi. 4", "Titusii.11,12", "1 Johnv. 20"); chapter
    misreads ("Rev. Lu 4, 5", "Rev. L 5" = Rev. i; "HEnB. yi. 9"
    = Heb. vi. 9; "Heb. vi.ll" = vi. 11); "Heb. ix. 11-14,2428"
    (dash lost; clamps to 11-28); "2 Tim. iv.68" (dash lost;
    clamped, then the body's own attribution gives iv. 6-8).
  - A ";" second ref that is a BARE verse range in the SAME
    chapter extends the row's range ("Rev. xxi. 1-7; 22-27" ->
    21:1-27; "2 Tim. iv. 1-5; 16-18" -> 4:1-18). A second ref
    with its own chapter ("2 Tim. i. 1-7; iii. 14-17",
    "Heb. iii. 1; xii. 3") is NOT keyed, following Round 4's
    first-ref-only rule; the unkeyed passage is noted in the log.

Row design: one row per exposition; the row text is headed by its
own title + normalized ref (the commentaries table has no title
column). Same as Round 4.
"""
import difflib
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import db as apidb  # noqa: E402  (KJV verse bounds)

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/maclaren-tail"
OUT = Path.home() / "workspace/scripture-desk/data/staging/maclaren_tail.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/maclaren_tail.log"

FILES = ["expositionsofhol151macl_djvu.txt",
         "expositionsofhol171macl_djvu.txt"]

SOURCE_ID = "maclaren"
SOURCE_TITLE = ("Alexander MacLaren, Expositions of Holy Scripture "
                "(2 Scranton 1900 volumes: v.15 and v.17)")
RIGHTS_BASIS = (
    "Public Domain by age; S. S. Scranton Co., Hartford, 1900 edition "
    "(author d. 1910), Internet Archive scans, text only. TAIL "
    "VOLUMES: v.15 (2 Timothy, Titus, Philemon, Hebrews chs. II-end, "
    "James) and v.17 (1 John ch. 5, 2 John, 3 John, Jude, Revelation)."
)
ATTRIBUTION = "Internet Archive (https://archive.org)"
VERSION = "Scranton 1900 edition (IA scans)"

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

# As Round 4, except: "phil" is PHILEMON here (Philemon 19; no
# Philippians exposition occurs in these two volumes), and the
# IA misreads "rey" (Rev.), "henb"/"hes" (Heb.) are added.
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
    "philippians": "Philippians", "philip": "Philippians",
    "colossians": "Colossians", "col": "Colossians",
    "1 thessalonians": "1 Thessalonians", "1 thess": "1 Thessalonians",
    "2 thessalonians": "2 Thessalonians", "2 thess": "2 Thessalonians",
    "1 timothy": "1 Timothy", "1 tim": "1 Timothy",
    "2 timothy": "2 Timothy", "2 tim": "2 Timothy",
    "titus": "Titus", "philemon": "Philemon", "phil": "Philemon",
    "philem": "Philemon", "phiz": "Philemon",
    "hebrews": "Hebrews", "heb": "Hebrews", "henb": "Hebrews",
    "hes": "Hebrews", "hen": "Hebrews",
    "james": "James", "1 peter": "1 Peter", "2 peter": "2 Peter",
    "1 john": "1 John", "1john": "1 John",
    "2 john": "2 John", "2john": "2 John",
    "3 john": "3 John", "3john": "3 John",
    "jude": "Jude", "revelation": "Revelation", "rev": "Revelation",
    "rey": "Revelation",
    # OCR book variants seen in opening-quotation attributions:
    # "Trrus ii. 13" / "TirTus ii. 14" = Titus; "PHIz. 19" =
    # Philemon; "HEn. ii. 10" = Hebrews.
    "trrus": "Titus", "tirtus": "Titus",
}

_BOOK_ALT = "|".join(
    re.escape(k) for k in sorted(BOOK_ABBREV, key=len, reverse=True))
# Separator between book and chapter is optional: "Jamesi. 4",
# "1 Johnv. 20", "3 John2".
BOOK_RE = re.compile(
    r"^(?P<book>" + _BOOK_ALT + r")\.?[\s,]*"
    r"(?P<ch>yi|lu|in|iil|fii|[ivxlcdm]+|\d+)[.,]?\s*(?P<rest>.*)$",
    re.IGNORECASE)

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

# Hand-verified corrections (body opening quotation confirms):
#   A FIELD WHICH THE LORD HATH BLESSED: the contents OCR lost its
#   ref and attached "(Heb. vi.9)" to the next entry (QUEEN); the
#   quote reads "'The earth, which drinketh in the rain...'--HEs.
#   vi. 7." Used only if the contents ref is absent and the
#   attribution does not already supply it.
CORRECTIONS = {
    "A FIELD WHICH THE LORD HATH BLESSED": "Heb. vi. 7",
    # A FAITHFUL GOD: contents entry "FAIRARVUR GOP" (2 Tim. ii.13)
    # is too corrupt for any matching tier (ratio 0.56), and the
    # body's own attribution is garbled ("2 Tn. iL. 18": verse
    # misread 13 -> 18), so the ref is recorded here from the
    # contents list. The quoted text ("He abideth faithful: He
    # cannot deny Himself") is 2 Tim. 2:13.
    "FAITHFUL GOD": "2 Tim. ii. 13",
}


def roman_to_int(tok):
    tok = tok.strip().lower().rstrip(".")
    if tok.isdigit():
        return int(tok)
    if tok in ("in", "iil", "fii"):
        # "in"/"iil": iii with i misread as n/l; "fii": first i
        # misread as f ("HEB. fii. 7,8" = iii. 7, 8).
        return 3
    if tok == "yi":  # "HEnB. yi. 9": v misread as y
        return 6
    if tok in ("lu", "l"):  # "(Rev. Lu 4, 5)", "(Rev. L 5)": I misread
        return 1
    if tok not in ROMAN:
        raise ValueError(f"bad roman numeral: {tok!r}")
    return ROMAN[tok]


_LAST_WAS_CLAMPED = False


def _split_lost_dash(v, maxv):
    """A verse number whose dash was lost in OCR ("68" for 6-8,
    "2428" for 24-28): split into two equal halves, both valid
    verses in order. Returns (a, b) or None."""
    s = str(v)
    if v <= maxv or len(s) < 2 or len(s) % 2:
        return None
    a, b = int(s[:len(s) // 2]), int(s[len(s) // 2:])
    if 1 <= a < b <= maxv:
        return (a, b)
    return None


def clamp(book, ch1, v1, ch2, v2, bounds, fname, raw):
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
        sp = _split_lost_dash(v1, max1)
        if sp is not None and v1 == v2:
            # "2 Tim. iv.68": one token, two verses 6-8.
            log(f"  NOTE {fname}: lost-dash verse {v1!r} split to "
                f"{sp[0]}-{sp[1]}: {raw!r}")
            v1, v2 = sp
        else:
            log(f"  WARN {fname}: start verse {v1} > max {max1}: {raw!r}; clamping")
            v1 = max1
            _LAST_WAS_CLAMPED = True
    if v2 > max2:
        sp = _split_lost_dash(v2, max2)
        if sp is not None:
            # "Heb. ix. 11-14,2428": the 2428 token is 24-28.
            log(f"  NOTE {fname}: lost-dash verse {v2!r} split, end "
                f"verse {sp[1]}: {raw!r}")
            v2 = sp[1]
        else:
            log(f"  WARN {fname}: end verse {v2} > max {max2} ({book} {ch2}): "
                f"{raw!r}; clamping to {max2}")
            v2 = max2
            _LAST_WAS_CLAMPED = True
    if v2 < 1:
        v2 = 1
    return (book, ch1, v1, ch2, v2)


def _parse_verses(rest):
    """Verse list after the chapter: returns sorted verse ints or None.
    An all-l token ("ll") is verse 11 (lowercase L for 1). "&" is
    an OCR separator ("8&9" = 8, 9)."""
    rest = rest.replace("&", ",")
    rest = re.sub(r"(?<=\d)l", "1", rest)
    rest = re.sub(r"l(?=\d)", "1", rest)
    verses = []
    for tok in re.split(r"[,;]| and ", rest):
        tok = tok.strip().rstrip(".")
        if not tok:
            continue
        if re.fullmatch(r"l+", tok, re.IGNORECASE):
            verses.append(int("1" * len(tok)))
            continue
        m3 = re.match(r"^(\d+)\s*-\s*(\d+)$", tok)
        if m3:
            verses += [int(m3.group(1)), int(m3.group(2))]
        elif tok.isdigit():
            verses.append(int(tok))
        else:
            return None
    return verses or None


def parse_ref(raw, fname, bounds):
    """Parse the FIRST ref into (book, ch1, v1, ch2, v2) or None.
    A ';' second part that is a bare verse range in the same chapter
    extends the range (Rev. xxi. 1-7; 22-27 -> 21:1-27); a second
    part with its own chapter is ignored (Round 4 first-ref rule).
    Single-chapter books keyed by verse only ("Jude 8" -> 1:8)."""
    global _LAST_WAS_CLAMPED
    _LAST_WAS_CLAMPED = False
    raw = raw.strip()
    parts = raw.split(";")
    first = parts[0].strip()
    extra_verses = None
    if len(parts) > 1:
        # Bare verse range in the same chapter? e.g. "22-27".
        tail = parts[1].strip()
        if re.fullmatch(r"[\d,\s\-–]+", tail):
            extra_verses = _parse_verses(tail)
            if extra_verses is not None:
                log(f"  NOTE {fname}: ';' second range {tail!r} extends "
                    f"first ref {first!r} (same chapter)")
        else:
            log(f"  NOTE {fname}: ';' second ref {tail!r} NOT keyed "
                f"(first ref only: {first!r})")
    raw = first
    raw = re.sub(r"[\s,]*(?:R\.?\s*V\.?|A\.?\s*V\.?)"
                 r"(?:\s+and\s+(?:R\.?\s*V\.?|A\.?\s*V\.?))?"
                 r"(?:\s+margin)?\s*$",
                 "", raw, flags=re.IGNORECASE)
    raw = raw.rstrip(",").strip()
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
    info = bounds.get(book)
    if info is None:
        return None
    if not rest:
        # Chapter only, or verse-only for a single-chapter book:
        # "Jude 8" parses as ch=8; Jude has 1 chapter, so it is v.8.
        if ch1 > info["chapters"] and info["chapters"] == 1:
            return clamp(book, 1, ch1, 1, ch1, bounds, fname, raw)
        ch_max = info["max_verse"].get(ch1)
        if ch_max is None:
            return None
        return (book, ch1, 1, ch1, ch_max)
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
    verses = _parse_verses(rest)
    if verses is None:
        return None
    if ch1 > info["chapters"] and info["chapters"] == 1:
        # "Jude 20, 21": the chapter token was the first verse.
        verses = [ch1] + verses
        ch1 = 1
    if extra_verses:
        verses = verses + extra_verses
    return clamp(book, ch1, min(verses), ch1, max(verses), bounds,
                 fname, raw)


# Opening-quotation attribution, IA form: curly quotes, wrapped
# across lines, book abbrevs incl. "HEs.", "HEnB.", trailing comma
# ("—James ii, 23,"). The lines are joined first; the capture ends
# at a period, comma, quote or line end.
ATTRIB_RE = re.compile(
    r"['\u2018\u2019\u201c\u201d]\s*(?:--|—|–)?\s*"
    r"(?P<book>" + _BOOK_ALT + r")\.?[\s,]+"
    r"(?P<ch>yi|lu|in|iil|fii|[ivxlcdm]+|\d+)[.,]?\s*(?P<rest>.{0,40}?)"
    # The capture must run past commas inside a verse list ("1, 2",
    # "24, 25"): a comma ends it only when NOT followed by a digit.
    # The old lookahead stopped at the first comma, so "xii. 1, 2"
    # truncated to verse 1 (CLOUD OF WITNESSES keyed 12:1, not 12:1-2).
    r"(?=\.[‘’”\s]|,(?!\s*\d)|$)",
    re.IGNORECASE)


def attrib_ref(chunk_lines, fname, bounds, max_lines=40):
    """Recover the ref from the opening quotation's attribution in
    the first max_lines lines of a row (the opening quote block
    only)."""
    joined = " ".join(l.strip() for l in chunk_lines[:max_lines] if l.strip())
    m = ATTRIB_RE.search(joined)
    if not m:
        return None
    raw = (m.group("book").strip() + " " + m.group("ch") + ". "
           + m.group("rest").strip())
    return parse_ref(raw, fname, bounds)


def caps_entry_line(s):
    """As Round 4: all-caps outside any parenthetical ref; an
    unclosed paren or bracket is stripped too. IA running heads
    ("v.4] THE TRUE AIM OF LIFE 49", "402 HEBREWS ...") carry a
    lowercase verse ref, so they fail this test; heads with a
    bracket ("2 I. JOHN [CH. V.") are excluded by the caller."""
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


GROUP_BOOKS = {
    "TIMOTHY", "TITUS", "PHILEMON", "HEBREWS", "JAMES", "JUDE",
    "REVELATION", "JOHN", "PETER", "THE EPISTLES OF JOHN",
}
GROUP_RE = re.compile(
    r"^(?:[IVXL]+\.?\s+|Il\.?\s+|Ii\.?\s+)?"
    r"(THE\s+)?(SECOND\s+|FIRST\s+|THIRD\s+)?"
    r"(TIMOTHY|TITUS|PHILEMON|HEBREWS|JAMES|JUDE|REVELATION|JOHN|"
    r"PETER|EPISTLES OF JOHN)\.?$",
    re.IGNORECASE)


def is_group_heading(s):
    t = s.strip()
    # Page-marker prefix ("vi TITUS", "viii JAMES:"): strip it first.
    t = re.sub(r"^[ivx]{1,4}\s+", "", t, flags=re.IGNORECASE)
    t = re.sub(r"[.:\s]+$", "", t).strip()
    return bool(GROUP_RE.match(t)) or t.upper() in GROUP_BOOKS


def is_titlepage_line(s):
    if s in ("EXPOSITIONS OF HOLY SCRIPTURE",) or s.startswith("ALEXANDER MACLAREN"):
        return True
    return bool(re.match(
        r"^(THE BOOK OF )?(ST\. )?(GENESIS|EXODUS|LEVITICUS|NUMBERS|"
        r"DEUTERONOMY|JOSHUA|JUDGES|RUTH|SAMUEL|KINGS|CHRONICLES|EZRA|"
        r"NEHEMIAH|ESTHER|JOB|PSALMS|PROVERBS|ECCLESIASTES|ISAIAH|"
        r"JEREMIAH|EZEKIEL|DANIEL|HOSEA|JOEL|AMOS|OBADIAH|JONAH|MICAH|"
        r"NAHUM|HABAKKUK|ZEPHANIAH|HAGGAI|ZECHARIAH|MALACHI|MATTHEW|MARK|"
        r"LUKE|JOHN|ACTS|ROMANS|CORINTHIANS|GALATIANS|EPHESIANS|"
        r"PHILIPPIANS|COLOSSIANS|THESSALONIANS|TIMOTHY|TITUS|PHILEMON|"
        r"HEBREWS|JAMES|PETER|JUDE|REVELATION)$", s))


def next_nonblank(lines, i):
    j = i + 1
    while j < len(lines) and lines[j].strip() == "":
        j += 1
    return j if j < len(lines) else None


def reflow(lines):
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


# --- running-head stripping (row text only) ------------------------------- #
RUNNING_HEAD_RES = [
    # "v.4] THE TRUE AIM OF LIFE 49" / "vs.8,9] MANHOOD CROWNED IN JESUS 227"
    re.compile(r"^\s*[vV]{1,2}[sS]?\.?\s*[\d,\-–]+\s*\]?\s+.*\s+\d+\s*$"),
    # "50 II. TIMOTHY (CH. I." / "420 JAMES [CX. M." / "2 I. JOHN [CH. V."
    re.compile(r"^\s*\d+\s+[A-Z][A-Z .]+\s*[\[\(]?\s*C[HX]\.?.*$"),
    re.compile(r"^\s*\d+\s+[IVX]+\.?\s+[A-Z][A-Z ]+\s*[\[\(]"),
    # "402 HEBREWS 'fou. va." -- number + book + junk (lowercase tail)
    re.compile(r"^\s*\d+\s+(HEBREWS|JAMES|REVELATION|JUDE|TIMOTHY|JOHN)\b.*$"),
    # A bare book/group name alone on a line mid-body ("HEBREWS",
    # "+ HEBREWS", "JAMES") -- page header, never prose.
    re.compile(r"^[\+\s]*[A-Z][A-Z .]{2,}$"),
]
RUNNING_HEAD_BOOKS = {
    "HEBREWS", "JAMES", "REVELATION", "JUDE", "II. TIMOTHY",
    "I. JOHN", "II. JOHN", "III. JOHN", "TITUS", "PHILEMON",
    "THE EPISTLES OF JOHN",
}


def is_running_head(s):
    t = s.strip()
    if not t:
        return False
    if re.match(r"^[vV]{1,2}[sS]?\.?\s*[\d,\-–]+\s*\]?\s+.*\s+\d+\s*$", t):
        return True
    if re.match(r"^\d+\s+.*[\[\(]\s*C[HX]\.?", t):
        return True
    if re.match(r"^\d+\s+(HEBREWS|JAMES|REVELATION|JUDE|TIMOTHY|JOHN)\b", t):
        return True
    if t.lstrip("+ ").strip().upper() in RUNNING_HEAD_BOOKS:
        return True
    if re.match(r"^\d+\s+[IVX]+\.?\s+[A-Z]", t) and "[" in t:
        return True
    return False


def strip_running_heads(lines):
    return [l for l in lines if not is_running_head(l)]


# --- title matching (Round 4 tiers 0-2 + difflib tier 3) ------------------ #
ROMAN_PREFIX_RE = re.compile(
    # The separator after the numeral is REQUIRED: a bare "L" must
    # not be stripped from "LAODICEA"/"LAOPICGA" (the old `[.\-—_]*`
    # stole it, dropping the title below the kind-3 length floor).
    r"^(?:[IVXL1l]+[.\-—_]+\s*)+", re.IGNORECASE)


def norm_title(t):
    # Curly quotes/apostrophes must fold to straight ones first:
    # "VICTOR’S" vs "VICTOR'S" cost ~0.05 in the kind-3 ratio and
    # put LIFE-NAMES (0.6977) below the 0.70 floor.
    t = (t.replace("’", "'").replace("‘", "'")
          .replace("“", '"').replace("”", '"'))
    t = re.sub(r"\s*\([^)]*\)\s*$", "", t).strip()
    t = re.sub(r"\s*\[[^\]]*\]\s*$", "", t).strip()
    t = re.sub(r"\s*\[[^\]]*$", "", t).strip()
    t = t.replace("_", " ").strip("\"'").strip()
    t = ROMAN_PREFIX_RE.sub("", t)
    t = re.sub(r"^(A|AN|THE)\s+", "", t)
    return re.sub(r"\s+", " ", t).upper()


def _one_word_diff(a, b):
    wa, wb = a.split(), b.split()
    if len(wa) != len(wb) or len(wa) < 3:
        return False
    diffs = [(x, y) for x, y in zip(wa, wb) if x != y]
    if len(diffs) != 1:
        return False
    # The differing words must themselves be OCR-similar ("GOP" vs
    # "GOD", "OROWNED" vs "CROWNED"). Without this, "PURPOSE OF
    # GRACE" vs "SCHOOL OF GRACE" counted as a one-word difference
    # and stole SCHOOL's entry (kind 2 beats its own kind-3 match),
    # shifting every later Titus/Hebrews ref by one entry.
    x, y = diffs[0]
    return difflib.SequenceMatcher(None, x, y).ratio() >= 0.5


def _edit1(a, b):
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


def title_match_kind(ct, bt):
    """0 exact, 1 prefix, 2 one-word/one-char OCR variant,
    3 difflib ratio >= 0.70 with token counts within 1, else None.
    (0.70, not 0.80: the IA contents OCR corrupts whole words --
    "LAOPICGA" for LAODICEA is 0.75, "PAVUU'S DYINE CONFIPENOR"
    for PAUL'S DYING CONFIDENCE is 0.72. Matching is in-order
    from the current entry, and kinds 0-2 run first, so a 0.70
    tier can only claim an entry no exact/prefix/one-word match
    wanted.)"""
    if ct == bt:
        return 0
    # Prefix tier needs a >= 2-word shorter title: the contents OCR
    # truncated "THE TRUE IDEAL" to "TRUE" (the "[DEAL" fragment
    # was stripped), and bare "TRUE" prefix-matched ANY body title
    # starting with TRUE, stealing TRUE AIM's entry and jumping the
    # in-order pointer past 40 entries.
    if (min(len(ct.split()), len(bt.split())) >= 2
            and (bt.startswith(ct + " ") or ct.startswith(bt + " "))):
        return 1
    if len(bt) >= 8 and (_edit1(ct, bt) or _one_word_diff(ct, bt)):
        return 2
    if abs(len(ct.split()) - len(bt.split())) <= 1 and len(bt) >= 8:
        if difflib.SequenceMatcher(None, ct, bt).ratio() >= 0.70:
            return 3
    return None


DANGLING = {
    "THAT", "OF", "THE", "AND", "TO", "FOR", "WITH", "FROM", "IN",
    "ON", "BY", "AS", "WHO", "WHICH", "HIS", "HER", "ITS", "OUR",
    "YOUR", "MY", "IS", "ARE", "BE", "INTO", "UNTO", "AT", "OR",
    "A", "AN",
}


def _clean_contents_line(s):
    """Strip a trailing page number / dot leaders after a closed ref
    paren, and trailing dot leaders. Returns the cleaned line."""
    s = s.strip()
    # "(...)" then junk: keep through the closing paren.
    m = re.search(r"\(([^)]*)\)", s)
    if m:
        return s[:m.end()].strip()
    s = re.sub(r"[.\s°•·]+$", "", s).strip()
    s = re.sub(r"\s+\d+\s*$", "", s).strip()
    return s


def _looks_like_ref_paren(text):
    """Does text contain a parenthetical that parses as a ref (or
    looks like one: book abbrev + roman/digit)? The book abbrev may
    run straight into the chapter with no space ("Titusii.11,12",
    "Jamesi. 4", "1 Johnv. 20", "2John3"), so the trailing boundary
    after the abbrev allows a roman numeral or digit to follow."""
    m = re.search(r"\(([^)]*)\)", text)
    if not m:
        return False
    inner = m.group(1)
    # No \b before the book: "2John3" has no word boundary between
    # the digit and the book name, and \b made the whole paren test
    # fail (line 111 swallowed line 112's entry). A letter before
    # the abbrev still blocks it, so "johnson" cannot match.
    # The lookahead after the abbrev also allows a COMMA: the book
    # is sometimes followed by ", xii. 1" instead of ". xii. 1"
    # (that comma form swallowed WEIGHTS and GREAT HOPES entries).
    return bool(re.search(
        r"(?i)(?<![A-Za-z])(gen|exod?|lev|num|deut|josh|judg|ruth|sam|kings?|chron|"
        r"ezra|neh|esth|job|ps|prov|eccles|song|isa|jer|lam|ezek|dan|"
        r"hos|joel|amos|obad|jonah|micah|nahum|hab|zeph|hag|zech|mal|"
        r"matt|mark|luke|john|acts|rom|cor|gal|eph|phil|col|thess|tim|"
        r"titus|philem?|heb|henb|hes|james|peter|jude|rev|rey)"
        r"(?=[.,\s\d ivxlcdm]|$)",
        inner))


def parse_contents(lines, fname, index_start=None):
    """Parse ALL contents entries in one file, in order.
    Returns (entries, content_spans) where entries is a list of
    (title, ref_raw_or_None, line_no) and content_spans is a list of
    (start, end) line ranges occupied by contents blocks (to exclude
    from body-heading scanning). Contents blocks at or after
    index_start (the general Index) are not exposition contents and
    are skipped entirely."""
    entries = []
    spans = []
    contents_at = [i for i, l in enumerate(lines)
                   if l.strip() in ("CONTENTS", "CONTENTS.")]
    if index_start is not None:
        contents_at = [c for c in contents_at if c < index_start]
    parsed_first = []  # norm titles of entries parsed so far
    for c in contents_at:
        block_start = c
        buf = []  # lines of the entry being accumulated

        def flush():
            nonlocal buf
            if not buf:
                return
            text = " ".join(buf).strip()
            buf = []
            if not text:
                return
            m = re.search(r"\(([^)]*)\)", text)
            if m:
                title = text[:m.start()].strip()
                title = re.sub(r"\s+\d+\s*$", "", title).strip()
                ref = m.group(1)
            else:
                title, ref = text, None
            # "[" is the small-caps letter I misread: "[DEAL" is
            # "IDEAL" (the TRUE IDEAL entry). Without this the
            # title normalizes to bare "TRUE".
            title = re.sub(r"\[([A-Z])", r"I\1", title)
            title = re.sub(r"\s+", " ", title).strip(" .°•·")
            if not title or not re.search(r"[A-Za-z]", title):
                return
            # A merged entry whose title contains a later body title
            # is split by the caller (needs the heading list); here
            # just record it.
            entries.append((title, ref, c))
            parsed_first.append(norm_title(title))

        def body_start_here(i):
            """Is lines[i] the start of the body (group heading +
            caps title, or a caps title matching a parsed entry)?"""
            s = lines[i].strip()
            if is_group_heading(s):
                for k in range(i + 1, min(i + 6, len(lines))):
                    t = lines[k].strip()
                    if not t or t in ("PAGE", "paca"):
                        continue
                    if caps_entry_line(t) and not is_group_heading(t):
                        return True
                    if t:
                        return False
                return False
            if caps_entry_line(s) and not is_group_heading(s):
                nt = norm_title(s)
                if nt in parsed_first:
                    # Followed by a quote line within a few lines?
                    for k in range(i + 1, min(i + 6, len(lines))):
                        t = lines[k].strip()
                        if t.startswith(("\u2018", "'", '"', "*")):
                            return True
                    return False
            return False

        i = c + 1
        end = len(lines)
        while i < len(lines):
            s = lines[i].strip()
            if i in contents_at and i != c:
                end = i
                break
            if body_start_here(i):
                end = i
                break
            if s == "":
                i += 1
                continue
            if s in ("PAGE", "paca"):
                i += 1
                continue
            # A bare ref-continuation line ("13, R.V.)", "22-27)",
            # "2 2)"): continuation of a wrapped ref. This check
            # must run BEFORE the junk skips below: such lines have
            # no uppercase letter and would otherwise be dropped.
            if buf and re.search(r"\([^)]*$", " ".join(buf)):
                if ")" in s:
                    buf.append(s)
                    flush()
                    i += 1
                    continue
                if re.match(r"^[\d,\s\-–R\.V]+\)", s):
                    buf.append(s)
                    flush()
                    i += 1
                    continue
            if re.match(r"^[ivx]{1,4}\s+CONTENTS", s, re.IGNORECASE):
                i += 1
                continue
            if re.match(r"^[ivx]{1,4}\s+[A-Z]", s) and not is_group_heading(s):
                # Page header inside the contents ("vi HEBREWS ot fs").
                i += 1
                continue
            if not re.search(r"[A-Z]", s) and "(" not in s:
                # Lowercase-only junk line ("raan", "od 6:", "ie").
                i += 1
                continue
            if not re.search(r"[A-Za-z]", s):
                # Digits/symbols only: displaced page numbers ("342").
                i += 1
                continue
            if len(s) <= 2 and "(" not in s:
                i += 1
                continue
            if is_group_heading(s):
                flush()
                i += 1
                continue
            if re.match(r"^[ivx]{1,4}\s+", s, re.IGNORECASE) and "(" not in s:
                # Bare page marker ("vi", "viii") -- skip.
                i += 1
                continue
            if "(" in s and _looks_like_ref_paren(s):
                # Entry (possibly wrapped): append, then flush if
                # the paren is closed on this line.
                buf.append(_clean_contents_line(s))
                if re.search(r"\([^)]*\)", " ".join(buf)):
                    flush()
                i += 1
                continue
            if "(" in s and re.search(r"\([^)]*$", s):
                # Unclosed paren: start/continue a wrapped ref.
                buf.append(s)
                i += 1
                continue
            # Title-like line (no paren). If the buffer holds a
            # complete title (not dangling, no unclosed paren),
            # this starts a NEW entry: flush the old one ref-less.
            if buf:
                joined = " ".join(buf)
                if (not re.search(r"\([^)]*$", joined)
                        and joined.split()[-1].strip(".,").upper()
                        not in DANGLING):
                    flush()
            buf.append(s)
            i += 1
        flush()
        spans.append((block_start, end))
    return entries, spans


def split_merged_entries(entries, headings):
    """A contents entry whose title concatenates two body headings
    (FIELD + QUEEN) is split: the first heading keeps no ref, the
    second keeps the paren ref. BOTH parts must match a known body
    heading (kind <= 3) -- a leading OCR fragment ("Tus" for THE)
    is not a heading, so "Tus CHRISTIAN'S WITNESSES TO CHARACTER"
    is NOT split. headings is the list of body-heading norm titles
    in order."""
    def matches_heading(nt):
        return any(title_match_kind(h, nt) is not None
                   for h in headings if h)

    out = []
    for (title, ref, line_no) in entries:
        nt = norm_title(title)
        split_at = None
        for h in headings:
            if h and h != nt and (" " + h) in (" " + nt):
                split_at = h
                break
        if split_at is None:
            out.append((title, ref, line_no))
            continue
        words = title.split()
        hwords = split_at.split()
        first = rest = None
        if norm_title(" ".join(words[:len(hwords)])) == split_at:
            first = " ".join(words[:len(hwords)])
            rest = " ".join(words[len(hwords):])
        else:
            pos = title.upper().find(split_at)
            if pos > 0:
                first = title[:pos].strip()
                rest = title[pos:].strip()
        if (first and rest and matches_heading(norm_title(first))
                and matches_heading(norm_title(rest))):
            out.append((first, None, line_no))
            out.append((rest, ref, line_no))
            log(f"  NOTE split merged contents entry: {title!r} -> "
                f"{first!r} (no ref) + {rest!r} ({ref!r})")
        else:
            out.append((title, ref, line_no))
    return out


def heading_core(s):
    """Strip OCR noise around a body heading before the caps test:
    a mixed-case roman prefix ("IlII—THE VICTORS LIFE-SECRET"),
    up to 3 leading all-lowercase words ("he RESISTING UNTO
    BLOOD") and up to 3 trailing all-lowercase words ("REFUSING
    GOD'S VOICE if ss"). Used for tests only; the stored title
    keeps its roman prefix (see heading_title)."""
    s = s.strip()
    s = re.sub(r"^(?:[IVXL1li]+[.\-—_]+)\s*", "", s)
    toks = s.split()
    n = 0
    while toks and n < 3 and toks[0].islower():
        toks.pop(0)
        n += 1
    n = 0
    while toks and n < 3 and toks[-1].islower():
        toks.pop()
        n += 1
    return " ".join(toks)


def heading_title(s):
    """The stored title: strip only the leading/trailing lowercase
    noise words, never the roman prefix (siblings keep theirs:
    "II.—TRIUMPHANT CERTAINTIES")."""
    toks = s.strip().split()
    n = 0
    while toks and n < 3 and toks[0].islower():
        toks.pop(0)
        n += 1
    n = 0
    while toks and n < 3 and toks[-1].islower():
        toks.pop()
        n += 1
    return " ".join(toks)


def scan_headings(lines, exclude_spans, index_start):
    """Collect body-heading candidates: (start_line, end_line, title).
    Consecutive caps lines join into one wrapped title; group
    headings, title-page lines, bracketed running heads and bare
    roman numerals are skipped."""
    heads = []
    i = 0
    n = len(lines)
    while i < n:
        if index_start is not None and i >= index_start:
            break
        if any(a <= i < b for (a, b) in exclude_spans):
            i += 1
            continue
        s = lines[i].strip()
        core = heading_core(s)
        if not core or not caps_entry_line(core):
            i += 1
            continue
        if "[" in s or "]" in s:
            i += 1
            continue
        if "(CH" in core.upper() or "[CH" in core.upper():
            # Running head ("50 II. TIMOTHY (CH. I.", "B06 REVELATION
            # (cH. 1."): never a body heading.
            i += 1
            continue
        # A parenthetical whose first token is not a book abbrev
        # ("(on. xn", "(cH. 1.") is a running-head chapter tag, not
        # a heading's own ref ("(Mark xiv. 12-26)" keeps its book).
        _paren_bad = False
        for _m in re.finditer(r"\((\S{1,12}?)[.,]", core):
            _tok = _m.group(1).lower().rstrip(".")
            if (_tok not in BOOK_ABBREV
                    and not re.fullmatch(r"[ivxlcdm]+", _tok)):
                _paren_bad = True
        if _paren_bad:
            i += 1
            continue
        # Running heads end with a page number ("... COVENANT 45",
        # "RESISTING UNTO BLOOD 213—", ". 5) DIVINE WISDOM 867").
        # No real body heading ends in a digit.
        if re.search(r"\d\s*$", re.sub(r"[^\w\s]+$", "", core).strip()):
            i += 1
            continue
        # Junk fragments ("B43", "SSE", "| D", "OO —") have fewer
        # than 5 letters; the shortest real title is CROWN (5).
        if len(re.sub(r"[^A-Za-z]", "", core)) < 5:
            i += 1
            continue
        if re.match(r"^\d", core):
            i += 1
            continue
        if re.search(r" {3,}", core):
            i += 1
            continue
        if re.match(r"^[IVXLCDM]+[.)]?$", core):
            i += 1
            continue
        if is_titlepage_line(core) or is_group_heading(core):
            i += 1
            continue
        # Join consecutive caps lines (a wrapped title), ADJACENT
        # lines only: title-page lines are separated by blanks and
        # must never join ("DUKE UNIVERSITY / DIVINITY SCHOOL /
        # LIBRARY / GIFT OF" is four lines, not one heading).
        parts = [heading_title(s)]
        j = i
        while len(parts) < 3:
            k = j + 1
            if k is None or k >= n:
                break
            if index_start is not None and k >= index_start:
                break
            if any(a <= k < b for (a, b) in exclude_spans):
                break
            t = lines[k].strip()
            tc = heading_core(t)
            if not tc or not caps_entry_line(tc):
                break
            if "[" in t or "]" in t or "(CH" in tc.upper():
                break
            if re.match(r"^\d", tc) or re.search(r" {3,}", tc):
                break
            if re.match(r"^[IVXLCDM]+[.)]?$", tc):
                break
            if is_titlepage_line(tc) or is_group_heading(tc):
                break
            parts.append(heading_title(t))
            j = k
        joined_title = " ".join(parts)
        if is_titlepage_line(joined_title):
            i = j + 1
            continue
        # The line after the title must not be another caps line
        # (that would be a contents block, not a body heading) --
        # unless it was already joined above. TWO caps lines must
        # follow: a real heading followed by ONE other heading
        # (ARTICLES + its "I." subhead) is legitimate; a run of 3+
        # caps lines is a contents/group block.
        nxt = next_nonblank(lines, j)
        if nxt is not None and nxt < n:
            ns = heading_core(lines[nxt].strip())
            if (caps_entry_line(ns) and "[" not in ns and "]" not in ns
                    and not re.match(r"^\d", ns)
                    and not is_titlepage_line(ns)
                    and not is_group_heading(ns)
                    and not re.match(r"^[IVXLCDM]+[.)]?$", ns)):
                nxt2 = next_nonblank(lines, nxt)
                ns2 = (heading_core(lines[nxt2].strip())
                       if nxt2 is not None and nxt2 < n else "")
                if (nxt2 is not None and caps_entry_line(ns2)
                        and "[" not in ns2 and "]" not in ns2
                        and not re.match(r"^\d", ns2)
                        and not is_titlepage_line(ns2)
                        and not is_group_heading(ns2)
                        and not re.match(r"^[IVXLCDM]+[.)]?$", ns2)):
                    # Unjoined caps lines follow: this run is
                    # probably a contents/group block, not a
                    # heading. Skip the first line and rescan.
                    i += 1
                    continue
        heads.append((i, j, joined_title))
        i = j + 1
    return heads


def main():
    bounds = apidb.get_bounds("KJV")
    rows = []
    stats = {"contents_entries": 0, "contents_unmatched": 0,
             "body_headings": 0, "body_no_contents": 0,
             "ref_from_attrib": 0, "ref_from_correction": 0,
             "ref_inherited": 0, "ref_unparsed": 0,
             "rows_skipped_no_ref": 0, "rows_skipped_bad_range": 0,
             "match_kind": {0: 0, 1: 0, 2: 0, 3: 0}}
    per_file = {}
    audit_mismatch = []
    for fname in FILES:
        path = RAW / fname
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.split("\n")
        # The general Index (v.17) starts at an "INDEX" line whose
        # front matter (within 1000 lines) names the index itself.
        # The title-page "INDEX" (line 80) has no such following
        # matter and is not the index start.
        index_start = None
        for i, l in enumerate(lines):
            if l.strip() != "INDEX":
                continue
            window = "\n".join(lines[i:i + 1000])
            if ("PREFACE TO THE INDEX" in window
                    or "INDEX TO MACLAREN" in window):
                index_start = i
                break
        entries, spans = parse_contents(lines, fname, index_start)
        heads = scan_headings(lines, spans, index_start)
        heading_titles = [norm_title(h[2]) for h in heads]
        entries = split_merged_entries(entries, heading_titles)
        log(f"{fname}: {len(entries)} contents entries, "
            f"{len(heads)} body-heading candidates, "
            f"index_start={index_start}")
        stats["contents_entries"] += len(entries)
        stats["body_headings"] += len(heads)
        ei = 0
        prev_range = None
        file_rows = 0
        # Pass 1: resolve every heading candidate to a ref (or none).
        # A candidate becomes a row only on a contents match or on
        # its OWN opening quotation; it never inherits a ref, so a
        # running head or title-page line can never steal the
        # previous exposition's ref.
        resolved = []  # (hidx, hi, hj, title, ref or None, matched)
        for hidx, (hi, hj, title) in enumerate(heads):
            nxt = heads[hidx + 1][0] if hidx + 1 < len(heads) else len(lines)
            if index_start is not None:
                nxt = min(nxt, index_start)
            chunk = lines[hj + 1:nxt]
            chunk = [l for l in chunk
                     if not is_titlepage_line(l.strip())]
            chunk = strip_running_heads(chunk)
            ref = None
            matched = False
            bt = norm_title(title)
            best = None
            best_kind = None
            for kind in (0, 1, 2, 3):
                for k in range(ei, len(entries)):
                    if title_match_kind(norm_title(entries[k][0]), bt) == kind:
                        best = k
                        best_kind = kind
                        break
                if best is not None:
                    break
            if best is not None:
                k = best
                stats["match_kind"][best_kind] += 1
                if best_kind >= 2:
                    log(f"  MATCH kind {best_kind} {fname}: contents "
                        f"{entries[k][0]!r} -> body {title!r}")
                if entries[k][1]:
                    ref = parse_ref(entries[k][1], fname, bounds)
                    if ref is None:
                        stats["ref_unparsed"] += 1
                        log(f"  WARN {fname}: unparsed ref "
                            f"{entries[k][1]!r} for {title!r}")
                ei = k + 1
                matched = True
                # Duplicate-title merge: the contents lists THE
                # ARTICLES OF THE NEW COVENANT four times (one per
                # section I-IV) but the body has ONE heading for all
                # four sections (only I and IV have display subheads).
                # Merge following same-title entries into this row
                # -- unless the NEXT heading matches one of them
                # (TRIUMPHANT CERTAINTIES x3 and the VICTOR series
                # have a heading each, so they are never merged).
                merged = []
                while (ei < len(entries)
                       and norm_title(entries[ei][0]) == norm_title(entries[k][0])):
                    nxt_title = (norm_title(heads[hidx + 1][2])
                                 if hidx + 1 < len(heads) else None)
                    if (nxt_title is not None
                            and title_match_kind(
                                norm_title(entries[ei][0]), nxt_title)
                            is not None):
                        break
                    merged.append(entries[ei])
                    ei += 1
                if merged:
                    refs = [ref] if ref is not None else []
                    for (mt, mref, _ln) in merged:
                        if mref:
                            mr = parse_ref(mref, fname, bounds)
                            if mr is not None:
                                refs.append(mr)
                            else:
                                stats["ref_unparsed"] += 1
                                log(f"  WARN {fname}: unparsed merged ref "
                                    f"{mref!r} for {title!r}")
                    if refs:
                        book0 = refs[0][0]
                        assert all(r[0] == book0 for r in refs), refs
                        lo = min((r[1], r[2]) for r in refs)
                        hi_ = max((r[3], r[4]) for r in refs)
                        ref = (book0, lo[0], lo[1], hi_[0], hi_[1])
                    log(f"  NOTE {fname}: merged {len(merged) + 1} "
                        f"same-title contents entries into one row: "
                        f"{title!r} -> {ref}")
            if not matched:
                stats["body_no_contents"] += 1
                log(f"  NOTE {fname}: body heading with no contents "
                    f"match: {title!r} (line {hi})")
            if ref is not None and _LAST_WAS_CLAMPED:
                alt = attrib_ref(chunk, fname, bounds)
                if alt is not None and not _LAST_WAS_CLAMPED:
                    log(f"  NOTE {fname}: clamped contents ref replaced "
                        f"by attribution for {title!r}: {ref} -> {alt}")
                    ref = alt
                    stats["ref_from_attrib"] += 1
            if ref is None and matched:
                ref = attrib_ref(chunk, fname, bounds)
                if ref is not None:
                    stats["ref_from_attrib"] += 1
            if ref is None and not matched:
                # An unmatched heading (title page, running head,
                # index matter) may only become a row on its OWN
                # opening quotation, in the first lines, and never
                # by inheriting the previous row's ref. EXCEPTION:
                # a roman-numeral-prefixed heading ("I. GOD'S
                # WRITING ON THE HEART", "IV. FORGIVENESS...") is
                # an internal section head, not an exposition: a
                # real roman-prefixed exposition (VICTOR /
                # TRIUMPHANT series) always has a contents entry,
                # so an unmatched one must never quote-key into a
                # spurious row (the ARTICLES sections I-IV share
                # one row; IV's quote would otherwise make a
                # second Hebrews 8:12 row).
                if re.match(r"^[IVXL1li]+[.\-—_]\s+", title):
                    log(f"  NOTE {fname}: roman-prefixed subhead, not "
                        f"a row: {title!r} (line {hi})")
                    first = ""
                else:
                    first = next((l.strip() for l in chunk if l.strip()), "")
                if first.startswith(("\u2018", "'", '"', "*")):
                    ref = attrib_ref(chunk, fname, bounds, max_lines=6)
                    if ref is not None:
                        stats["ref_from_attrib"] += 1
                        log(f"  NOTE {fname}: unmatched heading keyed "
                            f"by its own quote: {title!r} -> {ref}")
            if ref is None and bt in CORRECTIONS:
                ref = parse_ref(CORRECTIONS[bt], fname, bounds)
                if ref is not None:
                    stats["ref_from_correction"] += 1
                    log(f"  NOTE {fname}: correction applied for "
                        f"{title!r}: {CORRECTIONS[bt]!r} -> {ref}")
            if ref is None and matched:
                ref = prev_range
                stats["ref_inherited"] += 1
                if ref is not None:
                    log(f"  NOTE {fname}: inherited ref {ref} for "
                        f"{title!r} (contents entry had no usable ref)")
            if ref is None:
                stats["rows_skipped_no_ref"] += 1
                log(f"  WARN {fname}: NO REF for {title!r}; skipping row")
            else:
                book, ch1, v1, ch2, v2 = ref
                if not (ch1 <= ch2 and (ch1 < ch2 or v1 <= v2)):
                    stats["rows_skipped_bad_range"] += 1
                    log(f"  WARN {fname}: BAD RANGE {ref} for {title!r}; skipping")
                    ref = None
                else:
                    prev_range = ref
            resolved.append((hidx, hi, hj, title, ref, matched))
        stats["contents_unmatched"] += len(entries) - ei
        # Pass 2: rebuild rows from ACCEPTED headings only, so a
        # rejected candidate (running head, subhead, junk) never
        # truncates the preceding exposition's text.
        accepted = [r for r in resolved if r[4] is not None]
        for aidx, (hidx, hi, hj, title, ref, matched) in enumerate(accepted):
            title_core = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
            title_core = re.sub(r"\s*\[[^\]]*\]\s*$", "", title_core).strip()
            title_core = re.sub(r"\s*\[[^\]]*$", "", title_core).strip()
            nxt = (accepted[aidx + 1][1] if aidx + 1 < len(accepted)
                   else len(lines))
            if index_start is not None:
                nxt = min(nxt, index_start)
            chunk = lines[hj + 1:nxt]
            chunk = [l for l in chunk
                     if not is_titlepage_line(l.strip())]
            chunk = strip_running_heads(chunk)
            if aidx + 1 == len(accepted):
                # The file ends in scanner noise after the last
                # exposition ("OS —— ee", Demco label); cut it.
                for ci, cl in enumerate(chunk):
                    if re.match(r"^OS\s+—+", cl.strip()):
                        chunk = chunk[:ci]
                        log(f"  NOTE {fname}: cut trailing scanner noise "
                            f"at line {hj + 1 + ci} in last row")
                        break
            book, ch1, v1, ch2, v2 = ref
            # Opening-quote audit: the body's own attribution should
            # overlap the row ref (it usually quotes only the first
            # verse). A disjoint attribution is a real red flag.
            alt = attrib_ref(chunk, fname, bounds)
            if alt is not None and alt[0] != book:
                audit_mismatch.append((fname, title, ref, alt))
                log(f"  AUDIT {fname}: attribution book {alt[0]} != row "
                    f"book {book} for {title!r}")
            elif alt is not None and alt != ref:
                overlap = not (alt[3] < ch1 or (alt[3] == ch1 and alt[4] < v1)
                               or alt[1] > ch2 or (alt[1] == ch2 and alt[2] > v2))
                if not overlap:
                    audit_mismatch.append((fname, title, ref, alt))
                    log(f"  AUDIT {fname}: attribution {alt} DISJOINT from "
                        f"row ref {ref} for {title!r}")
                else:
                    log(f"  AUDIT-OK {fname}: attribution {alt} overlaps "
                        f"row ref {ref} for {title!r}")
            body = reflow(chunk).strip()
            if not body:
                log(f"  WARN {fname}: empty body for {title!r}; skipping")
                continue
            ref_str = (f"{book} {ch1}:{v1}" if (ch1, v1) == (ch2, v2)
                       else f"{book} {ch1}:{v1}-{ch2}:{v2}")
            header = f"{title_core} ({ref_str})"
            rows.append((SOURCE_ID, book, BOOK_ORDER[book],
                         ch1, v1, ch2, v2, header + "\n\n" + body))
            file_rows += 1
        per_file[fname] = file_rows
        log(f"{fname}: {file_rows} rows")

    log(f"TOTAL rows: {len(rows)}")
    log(f"stats: {stats}")
    log(f"per-file: {per_file}")
    books = sorted({r[1] for r in rows})
    log(f"books covered ({len(books)}): {', '.join(books)}")
    from collections import Counter
    per_book = Counter(r[1] for r in rows)
    log(f"per-book: {dict(sorted(per_book.items(), key=lambda kv: BOOK_ORDER[kv[0]]))}")
    missing = [b for b in CANONICAL_BOOKS if b not in books]
    log(f"books with NO rows ({len(missing)}): {', '.join(missing)}")
    log(f"opening-quote audit mismatches: {len(audit_mismatch)}")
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
