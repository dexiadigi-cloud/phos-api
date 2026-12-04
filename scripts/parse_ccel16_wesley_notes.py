#!/usr/bin/env python3
"""Parse John Wesley, Explanatory Notes upon the Bible (1754/1765),
from the staged CCEL HTML into a Phos staging DB
(data/staging/ccel16_wesley_notes.db).

Source: data/raw_direct_20261114/wesley-notes/html/ (3,109 CCEL HTML
files, url-inventory.txt). Stdlib only. Never writes to the live
study.db. Re-runnable (deletes the staging DB and rebuilds it).

Layout facts (verified 2026-11-16 by full census of all 3,109 files):
- Volume pages notes.i.html (NT) / notes.ii.html (OT) / notes.iii.html
  (Indexes) + 2 Prefaces + 66 book title pages + 64 book introductions
  (every book except Deuteronomy and Joshua) are front matter and are
  EXCLUDED (logged). The 2 index pages (notes.iii.i.html,
  notes.iii.ii.html) are excluded.
- Book order follows the filename: OT books are notes.ii.<roman> with
  roman ii..xl = Genesis..Malachi; NT books are notes.i.<roman> with
  roman ii..xxviii = Matthew..Revelation.
- Chapter pages are keyed by FILENAME, never by the navbar title:
  15 commentary/intro pages carry a STALE navbar chapter (always the
  previous chapter, e.g. Joshua 7's commentary is titled "Chapter VI";
  Proverbs 31's pages are titled "Chapter XXXI" and are filed under
  stub xii; Micah 1's commentary is titled "Chapter IV"). Every stale
  title was verified against the page's own verse content (first-note
  topic matches the filename chapter). The stale titles are logged.
- Per-book filename base: OT chapters sit at stub roman = chapter+1,
  EXCEPT Deuteronomy and Joshua (no book introduction, so stub roman =
  chapter). NT chapters sit at roman = chapter+1, EXCEPT Matthew
  (its .ii file is the "ST. MATTHEW" stub, so chapters sit at
  roman = chapter+2). Single-chapter NT books (Philemon, 2-3 John,
  Jude) carry chapter 1 in the .ii file itself.
- OT chapters normally split into an "Introduction to Chapter N" page
  (.i) and a "Commentary on Chapter N" page (.ii). The two pages are
  concatenated in order and segmented as one stream. The intro page
  carries the chapter summary and a List1 outline; its numbered
  List2 items and numbered plain paragraphs are OUTLINE sections
  ("1. He assures Moses it should now be done, ver. 7-9."), NOT verse
  notes, and are folded into the following note -- with ONE exception:
  Genesis 1, whose two List2 items ("1. Observe here.", "2. Where we
  have an account of the first matter, and the first Mover.") are
  genuine verse headings with List3 sub-points. The distinction is
  structural and was verified against all 75 arabic List2 items and
  all 34 plain numbered intro paragraphs in the corpus: an outline
  item cites verses ("ver. N") or sits on a page whose List2
  numbering restarts; a verse heading does neither. A plain numbered
  intro paragraph is a verse note only if it has the "N. Topic -
  exposition" dash or cites no verse (Exodus 1 and Leviticus 1, whose
  single .i files hold the genuine notes). The commentary page
  continues the same verse numbering. 12 chapters have a single page
  only (Exodus 1, Leviticus 1, 1 Chronicles 14 and 18, Psalms 70, 100
  and 117, Isaiah 36, 37 and 39: commentary only; 2 Samuel 22:
  introduction only; Obadiah 1: the stub file itself is the
  commentary). The 10 chapters whose whole commentary is one summary
  paragraph (2 Samuel 22, 1 Chronicles 14/18, Psalms 70/100/117,
  Isaiah 36/37/39) yield one chapter-spanning summary row each,
  honestly keyed, so no staged text is dropped.
- Proverbs is COMPRESSED: chapters 1-9 have their own pages, the
  chapter-10 commentary page (notes.ii.xxi.xi.ii.html) also carries
  chapters 11-30 under bare roman-numeral headings XI..XXX, and
  chapter 31 sits in the xii files. Chapters 12-30 have no separate
  files; their notes are recovered from the chapter-10 file. Handled
  explicitly (see PROVERBS_COMPRESSED).
- SOURCE GAPS (no files at all, hence no rows): 2 Samuel 24 (whole
  chapter) is the only true gap. Proverbs 12-31 as separate pages are
  recovered (chapters 11-30 from the chapter-10 file, chapter 31
  from the xii files), so nothing is missing there.
- Verse markers are paragraph starts. A plain <p> matching
  "N." / "N, M, K." / "N-M." starts a verse note; List2 paragraphs
  are markers only when they are verse headings (see above);
  List1/List3-List7 paragraphs and roman List2 items are sub-points
  or outline and are folded into the current row. A chapter summary
  can spill onto the commentary page (2 Kings 1: the intro page's
  summary ends mid-sentence and the commentary page opens with its
  item "2. God's message to him, ver. 3-8..."): a numbered paragraph
  before the first verse note that is pure outline -- no "N. Topic -
  exposition" dash, citing verses, and either ending in a verse
  reference or citing three or more -- is folded into the pending
  text, not taken as a marker. A marker is normally accepted when
  its first number is strictly greater than the current verse.
  Three backward cases are handled explicitly:
  (a) a commentary-page paragraph restating a verse the intro page
  already headed is retro-folded into that intro row (Genesis 1:
  "1. A chaos was the first matter" joins row 1); (b) a genuine
  verse note out of order in the source opens its own row, sorted
  into place at the end (Judges 5: vv. 15-16 after v. 17; the second
  "17." note appends to the existing v. 17 row); (c) anything else
  backward is a sub-point restarting at 1 (Mt 6 Lord's Prayer
  petitions, Daniel 8 kingdoms) and folds into the current row.
  Case (b) is told from case (c) by lookahead: when a backward
  number with no row yet starts a run n, n+1, ... whose later
  numbers mostly already have rows, the run re-enumerates covered
  verses -- it is a sub-point block (Mt 6: the "4. Give us" petition
  would otherwise open a spurious row 4, since v. 4 has no note of
  its own; Daniel 1: the four reasons for refusing the king's meat
  under v. 8), so the whole run folds into the current row.
  A marker is rejected when its number exceeds the chapter's verse
  count (Job 39's "33. Blood" -- a mis-numbered eagle note -- folds
  into the v. 29 row). A few notes lack the period after the number
  ("19 And declared", "25 Blessed, &c.", "8, probably..."): those
  are accepted as markers when the number is within the chapter and
  the following word is not a book abbreviation ("1 Tim.", "2 Sam.")
  or an ordinal ("1st", "5thly", "25th of September"); each is
  logged, and each then goes through the same backward handling as
  a dotted marker (Acts 9's "19 And declared" sits after the v. 27
  note in the source, so it opens an out-of-order row 19).
- Chapter-intro prose and outlines before the first marker are folded
  into the chapter's first verse row (EGT precedent: headings fold
  into the following note). Book introductions are excluded, not
  folded (e.g. Matthew's introduction is 110 paragraphs; folding it
  into Mt 1:1 would mis-key it).
- Row end verses tile the chapter: a row runs from its start verse to
  the next row's start verse minus 1; the last row of a chapter runs
  to the chapter's last verse (standard KJV verse counts, asserted
  against the known totals OT 23145 / NT 7957 / whole Bible 31102).
  Verses with no note of their own fall inside the preceding note
  (Trench/EGT precedent).
- CCEL chrome (header/footer/nav/scripts, scripRef link markup) is
  stripped: only <p> text inside div.book-content is kept, link text
  kept inline (e.g. "Isaiah xxxiv, 11").
"""
import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
HTML_DIR = (PROJ / "data" / "raw_direct_20261114" / "wesley-notes" / "html")
OUT_DB = PROJ / "data" / "staging" / "ccel16_wesley_notes.db"
LOG_PATH = PROJ / "data" / "staging" / "ccel16_wesley_notes.log"

SOURCE_ID = "wesley_notes"
SOURCE_ROW = {
    "source_id": SOURCE_ID,
    "kind": "commentary",
    "title": "John Wesley, Explanatory Notes upon the Bible (1754/1765)",
    "rights": "Public Domain",
    "rights_basis": ("PD by age (Wesley d. 1791); CCEL source, credit CCEL "
                     "+ source link, text only; complete CCEL pull NT 317 pp. "
                     "+ OT 2,789 pp. + 3 index pp."),
    "tradition": "methodist",
    "tradition_label": "Methodist (Wesleyan-Arminian)",
    "sensitivity": "general",
}
ATTRIBUTION = ("Christian Classics Ethereal Library (CCEL), "
               "https://ccel.org/ccel/wesley/notes.i.html and "
               "https://ccel.org/ccel/wesley/notes.ii.html")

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
OT_BOOKS = list(BOOK_ORDER)[:39]
NT_BOOKS = list(BOOK_ORDER)[39:]

# Canonical verse counts per chapter (standard KJV numbering).
# NT copied verbatim from scripts/parse_direct10_egt.py VERSE_COUNTS.
VERSE_COUNTS = {
    "Genesis": [31, 25, 24, 26, 32, 22, 24, 22, 29, 32, 32, 20, 18, 24, 21,
                16, 27, 33, 38, 18, 34, 24, 20, 67, 34, 35, 46, 22, 35, 43,
                55, 32, 20, 31, 29, 43, 36, 30, 23, 23, 57, 38, 34, 34, 28,
                34, 31, 22, 33, 26],
    "Exodus": [22, 25, 22, 31, 23, 30, 25, 32, 35, 29, 10, 51, 22, 31, 27,
               36, 16, 27, 25, 26, 36, 31, 33, 18, 40, 37, 21, 43, 46, 38,
               18, 35, 23, 35, 35, 38, 29, 31, 43, 38],
    "Leviticus": [17, 16, 17, 35, 19, 30, 38, 36, 24, 20, 47, 8, 59, 57, 33,
                  34, 16, 30, 37, 27, 24, 33, 44, 23, 55, 46, 34],
    "Numbers": [54, 34, 51, 49, 31, 27, 89, 26, 23, 36, 35, 16, 33, 45, 41,
                50, 13, 32, 22, 29, 35, 41, 30, 25, 18, 65, 23, 31, 40, 16,
                54, 42, 56, 29, 34, 13],
    "Deuteronomy": [46, 37, 29, 49, 33, 25, 26, 20, 29, 22, 32, 32, 18, 29,
                    23, 22, 20, 22, 21, 20, 23, 30, 25, 22, 19, 19, 26, 68,
                    29, 20, 30, 52, 29, 12],
    "Joshua": [18, 24, 17, 24, 15, 27, 26, 35, 27, 43, 23, 24, 33, 15, 63,
               10, 18, 28, 51, 9, 45, 34, 16, 33],
    "Judges": [36, 23, 31, 24, 31, 40, 25, 35, 57, 18, 40, 15, 25, 20, 20,
               31, 13, 31, 30, 48, 25],
    "Ruth": [22, 23, 18, 22],
    "1 Samuel": [28, 36, 21, 22, 12, 21, 17, 22, 27, 27, 15, 25, 23, 52, 35,
                 23, 58, 30, 24, 42, 15, 23, 29, 22, 44, 25, 12, 25, 11, 31,
                 13],
    "2 Samuel": [27, 32, 39, 12, 25, 23, 29, 18, 13, 19, 27, 31, 39, 33, 37,
                 23, 29, 33, 43, 26, 22, 51, 39, 25],
    "1 Kings": [53, 46, 28, 34, 18, 38, 51, 66, 28, 29, 43, 33, 34, 31, 34,
                34, 24, 46, 21, 43, 29, 53],
    "2 Kings": [18, 25, 27, 44, 27, 33, 20, 29, 37, 36, 21, 21, 25, 29, 38,
                20, 41, 37, 37, 21, 26, 20, 37, 20, 30],
    "1 Chronicles": [54, 55, 24, 43, 26, 81, 40, 40, 44, 14, 47, 40, 14, 17,
                     29, 43, 27, 17, 19, 8, 30, 19, 32, 31, 31, 32, 34, 21,
                     30],
    "2 Chronicles": [17, 18, 17, 22, 14, 42, 22, 18, 31, 19, 23, 16, 22, 15,
                     19, 14, 19, 34, 11, 37, 20, 12, 21, 27, 28, 23, 9, 27,
                     36, 27, 21, 33, 25, 33, 27, 23],
    "Ezra": [11, 70, 13, 24, 17, 22, 28, 36, 15, 44],
    "Nehemiah": [11, 20, 32, 23, 19, 19, 73, 18, 38, 39, 36, 47, 31],
    "Esther": [22, 23, 15, 17, 14, 14, 10, 17, 32, 3],
    "Job": [22, 13, 26, 21, 27, 30, 21, 22, 35, 22, 20, 25, 28, 22, 35, 22,
            16, 21, 29, 29, 34, 30, 17, 25, 6, 14, 23, 28, 25, 31, 40, 22,
            33, 37, 16, 33, 24, 41, 30, 24, 34, 17],
    "Psalms": [6, 12, 8, 8, 12, 10, 17, 9, 20, 18, 7, 8, 6, 7, 5, 11, 15,
               50, 14, 9, 13, 31, 6, 10, 22, 12, 14, 9, 11, 12, 24, 11, 22,
               22, 28, 12, 40, 22, 13, 17, 13, 11, 5, 26, 17, 11, 9, 14, 20,
               23, 19, 9, 6, 7, 23, 13, 11, 11, 17, 12, 8, 12, 11, 10, 13,
               20, 7, 35, 36, 5, 24, 20, 28, 23, 10, 12, 20, 72, 13, 19, 16,
               8, 18, 12, 13, 17, 7, 18, 52, 17, 16, 15, 5, 23, 11, 13, 12,
               9, 9, 5, 8, 28, 22, 35, 45, 48, 43, 13, 31, 7, 10, 10, 9, 8,
               18, 19, 2, 29, 176, 7, 8, 9, 4, 8, 5, 6, 5, 6, 8, 8, 3, 18,
               3, 3, 21, 26, 9, 8, 24, 13, 10, 7, 12, 15, 21, 10, 20, 14, 9,
               6],
    "Proverbs": [33, 22, 35, 27, 23, 35, 27, 36, 18, 32, 31, 28, 25, 35, 33,
                 33, 28, 24, 29, 30, 31, 29, 35, 34, 28, 28, 27, 28, 27, 33,
                 31],
    "Ecclesiastes": [18, 26, 22, 16, 20, 12, 29, 17, 18, 20, 10, 14],
    "Song of Songs": [17, 17, 11, 16, 16, 13, 13, 14],
    "Isaiah": [31, 22, 26, 6, 30, 13, 25, 22, 21, 34, 16, 6, 22, 32, 9, 14,
               14, 7, 25, 6, 17, 25, 18, 23, 12, 21, 13, 29, 24, 33, 9, 20,
               24, 17, 10, 22, 38, 22, 8, 31, 29, 25, 28, 28, 25, 13, 15,
               22, 26, 11, 23, 15, 12, 17, 13, 12, 21, 14, 21, 22, 11, 12,
               19, 12, 25, 24],
    "Jeremiah": [19, 37, 25, 31, 31, 30, 34, 22, 26, 25, 23, 17, 27, 22, 21,
                 21, 27, 23, 15, 18, 14, 30, 40, 10, 38, 24, 22, 17, 32, 24,
                 40, 44, 26, 22, 19, 32, 21, 28, 18, 16, 18, 22, 13, 30, 5,
                 28, 7, 47, 39, 46, 64, 34],
    "Lamentations": [22, 22, 66, 22, 22],
    "Ezekiel": [28, 10, 27, 17, 17, 14, 27, 18, 11, 22, 25, 28, 23, 23, 8,
                63, 24, 32, 14, 49, 32, 31, 49, 27, 17, 21, 36, 26, 21, 26,
                18, 32, 33, 31, 15, 38, 28, 23, 29, 49, 26, 20, 27, 31, 25,
                24, 23, 35],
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
    "Matthew": [25, 23, 17, 25, 48, 34, 29, 34, 38, 42, 30, 50, 58, 36,
                39, 28, 27, 35, 30, 34, 46, 46, 39, 51, 46, 75, 66, 20],
    "Mark": [45, 28, 35, 41, 43, 56, 37, 38, 50, 52, 33, 44, 37, 72, 47, 20],
    "Luke": [80, 52, 38, 44, 39, 49, 50, 56, 62, 42, 54, 59, 35, 35, 32,
             31, 37, 43, 48, 47, 38, 71, 56, 53],
    "John": [51, 25, 36, 54, 47, 71, 53, 59, 41, 42, 57, 50, 38, 31, 27,
             33, 26, 40, 42, 31, 25],
    "Acts": [26, 47, 26, 37, 42, 15, 60, 40, 43, 48, 30, 25, 52, 28, 41,
             40, 34, 28, 41, 38, 40, 30, 35, 27, 27, 32, 44, 31],
    "Romans": [32, 29, 31, 25, 21, 23, 25, 39, 33, 21, 36, 21, 14, 23, 33,
               27],
    "1 Corinthians": [31, 16, 23, 21, 13, 20, 40, 13, 27, 33, 34, 31, 13,
                      40, 58, 24],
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
    "Revelation": [20, 29, 22, 11, 14, 17, 17, 13, 21, 11, 19, 17, 18,
                   20, 8, 21, 18, 24, 21, 15, 27, 21],
}

ROMAN_MAP = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def roman_to_int(s):
    s = s.lower()
    total = 0
    prev = 0
    for ch in reversed(s):
        v = ROMAN_MAP[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


def int_to_roman(n):
    out = ""
    for v, s in [(100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"),
                 (9, "ix"), (5, "v"), (4, "iv"), (1, "i")]:
        while n >= v:
            out += s
            n -= v
    return out


# Books whose OT chapters sit at stub roman = chapter (no book intro).
OT_BASE1 = {"Deuteronomy", "Joshua"}
# Proverbs: ch-10 commentary file also carries chs 11-30 under bare
# roman headings XI..XXX; ch 31 sits in the xii files.
PROV_COMM10 = "notes.ii.xxi.xi.ii.html"

NUM_RE = re.compile(r"^(\d+(?:\s*[,–—-]\s*\d+)*)\.\s*")
VER_REF_RE = re.compile(r"ver\.?\s*\d", re.I)
COMMA_RE = re.compile(r"^(\d+)\s*,\s+(\S.*)$")
SPACE_RE = re.compile(r"^(\d+)\s+([A-Za-z][A-Za-z'’\-]*)\b")
BARE_ROMAN_RE = re.compile(r"^[IVXLCDM]+$")
# Words after a bare number that prove it is NOT a verse marker.
NOPLACE_WORDS = {
    "Sam", "Tim", "Kings", "Chron", "Cor", "John", "Matt", "Luke", "Gen",
    "Exod", "Lev", "Num", "Deut", "Josh", "Judg", "Ruth", "Ezra", "Neh",
    "Esth", "Job", "Ps", "Prov", "Eccl", "Song", "Isa", "Jer", "Lam",
    "Ezek", "Dan", "Hos", "Joel", "Amos", "Obad", "Jonah", "Micah",
    "Nahum", "Hab", "Zeph", "Hag", "Zech", "Mal", "Acts", "Rom", "Gal",
    "Eph", "Phil", "Col", "Thess", "Heb", "James", "Peter", "Jude", "Rev",
    "chap", "ver", "Ver", "CHAP", "st", "nd", "rd", "th",
}


class BodyParser(HTMLParser):
    """Collect (class, text) of every <p> inside div.book-content."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_book = False
        self.depth = 0
        self.skip = 0
        self.paras = []
        self.cur = None
        self.cur_cls = None

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "div" and "book-content" in d.get("class", ""):
            self.in_book = True
            self.depth = 1
            return
        if not self.in_book:
            return
        if tag == "div":
            self.depth += 1
        if tag == "p":
            self.cur = []
            self.cur_cls = d.get("class")
        if tag == "br" and self.cur is not None:
            self.cur.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1
            return
        if self.skip or not self.in_book:
            return
        if tag == "p" and self.cur is not None:
            self.paras.append((self.cur_cls, "".join(self.cur)))
            self.cur = None
        if tag == "div":
            self.depth -= 1
            if self.depth == 0:
                self.in_book = False

    def handle_data(self, data):
        if self.in_book and self.cur is not None and not self.skip:
            self.cur.append(data)


def read_paras(path):
    p = BodyParser()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    out = []
    for cls, text in p.paras:
        text = re.sub(r"[ \t]+", " ", text).strip()
        if text:
            out.append((cls, text))
    return out


def nav_title(path):
    html = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'book_navbar_title[^>]*>(.*?)</td>', html, re.S)
    if not m:
        return "?"
    return " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split())


def parse_number_list(tok):
    return [int(x) for x in re.split(r"[,–—-]", tok) if x.strip()]


def segment_chapter(book, chapter, paras, log):
    """Segment one chapter's ordered (class, text, origin) stream into
    verse rows. Returns [(start_verse, end_verse, text)].

    origin is 'intro' (OT chapter-introduction page) or 'comm'
    (commentary page / NT page / stub-as-commentary)."""
    maxv = VERSE_COUNTS[book][chapter - 1]
    # A chapter-intro page numbers its List2 items 1, 2, 3... either
    # as verse headings (Genesis 1 only) or as outline sections. A
    # restart in the List2 numbering (a second run starting at 1)
    # proves the page is outlining.
    list2_nums = []
    for cls, text, _org in paras:
        if cls == "List2":
            m = NUM_RE.match(text)
            if m:
                nums = parse_number_list(m.group(1))
                if nums:
                    list2_nums.append(nums[0])
    list2_restart = any(b <= a for a, b in zip(list2_nums, list2_nums[1:]))

    rows = {}        # start_verse -> [para texts]
    row_origin = {}  # start_verse -> origin of the opening para
    pending = []     # paras before any row exists
    cur = None       # current row's start verse
    n_outline = 0    # intro-page outline items folded, for the log

    def decide(cls, text, origin):
        """('marker', n, is_noperiod) if this para opens a verse note,
        else ('fold', reason, False). reason is 'outline' for
        intro-page outline items, 'overmax' for numbers past the
        chapter, else None. is_noperiod is True only for the
        comma/space rules: a verse note whose number lacks the
        period. Such a para is never a sub-point (sub-points in this
        corpus are all dotted), so a backward one rejoins its own
        row rather than the current row (Ezra 4:6)."""
        if cls == "List2":
            m = NUM_RE.match(text)
            if not m:
                return ("fold", None, False)
            nums = parse_number_list(m.group(1))
            if not nums:
                return ("fold", None, False)
            n = nums[0]
            # Outline section, not a verse heading: the page restarts
            # its List2 numbering, or this item cites verses ("ver.").
            if list2_restart or VER_REF_RE.search(text):
                return ("fold", "outline", False)
            if n < 1 or n > maxv:
                log.append(f"overmax-fold {book} {chapter}: "
                           f"{text[:70]!r}")
                return ("fold", "overmax", False)
            return ("marker", n, False)
        if cls is not None:
            return ("fold", None, False)
        m = NUM_RE.match(text)
        if m:
            nums = parse_number_list(m.group(1))
            if not nums or nums[0] > maxv:
                log.append(f"overmax-fold {book} {chapter}: "
                           f"{text[:70]!r}")
                return ("fold", "overmax", False)
            n = nums[0]
            if " - " not in text and VER_REF_RE.search(text):
                if origin == "intro":
                    # Intro-page outline item ("1. ... ver. 1-4.").
                    return ("fold", "outline", False)
                if cur is None:
                    # Commentary page, before the first verse note:
                    # a chapter summary spilling over (2 Kings 1) is
                    # pure outline -- a run of topic+verse-range
                    # pairs. A genuine first note merely cites a
                    # verse mid-text, so require the outline shape:
                    # ends in a verse reference, or cites 3+.
                    refs = VER_REF_RE.findall(text)
                    tail = text.rstrip().rstrip(".").rstrip()
                    if len(refs) >= 3 or re.search(
                            r"ver\.?\s*\d[\d,\-–—; ]*$", tail, re.I):
                        return ("fold", "outline", False)
            return ("marker", n, False)
        m = COMMA_RE.match(text)
        if m:
            n = int(m.group(1))
            if 1 <= n <= maxv:
                log.append(f"noperiod-marker {book} {chapter}:{n} "
                           f"(comma): {text[:70]!r}")
                return ("marker", n, True)
            return ("fold", None, False)
        m = SPACE_RE.match(text)
        if m:
            n = int(m.group(1))
            word = m.group(2)
            if word in NOPLACE_WORDS:
                return ("fold", None, False)
            if 1 <= n <= maxv:
                log.append(f"noperiod-marker {book} {chapter}:{n} "
                           f"(space): {text[:70]!r}")
                return ("marker", n, True)
            return ("fold", None, False)
        return ("fold", None, False)

    def cand_num(cls, text, origin):
        """Marker-candidate number for lookahead only: like decide()
        but independent of the current row (no monotonicity, no
        logging). Returns the number or None."""
        if cls == "List2":
            m = NUM_RE.match(text)
            if not m:
                return None
            nums = parse_number_list(m.group(1))
            if not nums:
                return None
            if list2_restart or VER_REF_RE.search(text):
                return None
            n = nums[0]
            return n if 1 <= n <= maxv else None
        if cls is not None:
            return None
        m = NUM_RE.match(text)
        if m:
            nums = parse_number_list(m.group(1))
            if not nums:
                return None
            n = nums[0]
            if not 1 <= n <= maxv:
                return None
            if origin == "intro" and " - " not in text and \
                    VER_REF_RE.search(text):
                return None
            return n
        m = COMMA_RE.match(text)
        if m:
            n = int(m.group(1))
            return n if 1 <= n <= maxv else None
        m = SPACE_RE.match(text)
        if m:
            n = int(m.group(1))
            if m.group(2) in NOPLACE_WORDS:
                return None
            return n if 1 <= n <= maxv else None
        return None

    for i, (cls, text, origin) in enumerate(paras):
        kind, val, is_noperiod = decide(cls, text, origin)
        if kind == "fold":
            if val == "outline":
                n_outline += 1
            if cur is None:
                pending.append(text)
            else:
                rows[cur].append(text)
            continue
        n = val
        if cur is None:
            rows[n] = [text]
            row_origin[n] = origin
            cur = n
        elif n == cur:
            rows[cur].append(text)
            log.append(f"same-verse-fold {book} {chapter}:{n}: "
                       f"{text[:70]!r}")
        elif n > cur:
            if n in rows:
                # A second note for a verse already seen (forward
                # step, e.g. Judges 5's second "17.").
                rows[n].append(text)
                log.append(f"repeat-note {book} {chapter}:{n}: "
                           f"{text[:70]!r}")
            else:
                rows[n] = [text]
                row_origin[n] = origin
                cur = n
        else:  # n < cur: backward number
            if (n in rows and row_origin[n] == "intro"
                    and origin == "comm"):
                # The commentary page restates a verse the intro
                # page already headed (Genesis 1: "1. A chaos...").
                rows[n].append(text)
                log.append(f"retro-fold {book} {chapter}:{n} into "
                           f"intro row {n}: {text[:70]!r}")
            elif n not in rows:
                # Genuine verse note out of order in the source
                # (Judges 5: vv. 15-16 after v. 17): its own row.
                # But a restarted 1, 2, 3... enumeration is a
                # sub-point block, not verse notes: look ahead at
                # the maximal ascending run starting at n. If the
                # run has length >= 2 and a strict majority of its
                # later numbers already have rows, it re-enumerates
                # covered verses (Mt 6 petitions, Dan 1 reasons)
                # -- fold the run into the current row instead.
                run = [n]
                expect = n + 1
                j = i + 1
                while j < len(paras):
                    cn = cand_num(*paras[j])
                    if cn is None:
                        j += 1
                        continue
                    if cn == expect:
                        run.append(cn)
                        expect += 1
                        j += 1
                    else:
                        break
                rest = run[1:]
                if len(run) >= 2 and rest and \
                        sum(1 for x in rest if x in rows) * 2 > len(rest):
                    rows[cur].append(text)
                    log.append(f"subpoint-block {book} {chapter}:"
                               f"{run[0]}-{run[-1]} into {cur}: "
                               f"{text[:70]!r}")
                else:
                    rows[n] = [text]
                    row_origin[n] = origin
                    log.append(f"out-of-order-row {book} {chapter}:{n} "
                               f"(after {cur}): {text[:70]!r}")
                    cur = n
            else:
                # Sub-point restarting at 1 (Mt 6 petitions, Dan 8
                # kingdoms): belongs with the current discussion.
                # Except a noperiod note, which is never a sub-point:
                # it rejoins its own row (Ezra 4:6).
                if is_noperiod:
                    rows[n].append(text)
                    log.append(f"noperiod-repeat {book} {chapter}:{n} "
                               f"into row {n}: {text[:70]!r}")
                else:
                    rows[cur].append(text)
                    log.append(f"backward-fold {book} {chapter}:{n} "
                               f"into {cur}: {text[:70]!r}")
    if n_outline:
        log.append(f"intro-outline {book} {chapter}: {n_outline} "
                   f"outline items folded into notes")
    if not rows:
        if pending:
            # No verse markers at all: the chapter's whole commentary
            # is one summary paragraph (Psalms 70/100/117, 1 Chr
            # 14/18, Isaiah 36/37/39, 2 Samuel 22). Preserve it as
            # a single chapter-spanning row, honestly keyed.
            text = "\n\n".join(t.strip() for t in pending if t.strip())
            if text:
                log.append(f"summary-row {book} {chapter} (1-{maxv}): "
                           f"chapter summary only, no verse notes")
                return [(1, maxv, text)], pending
        return [], pending
    starts = sorted(rows)
    if pending:
        # Intro prose/outlines go into the chapter's first verse row.
        rows[starts[0]] = pending + rows[starts[0]]
    out = []
    for i, sv in enumerate(starts):
        ev = (starts[i + 1] - 1) if i + 1 < len(starts) else maxv
        if ev < sv:
            log.append(f"RANGE-CLAMP {book} {chapter}:{sv} ev {ev} "
                       f"-> {sv}")
            ev = sv
        text = "\n\n".join(t.strip() for t in rows[sv] if t.strip())
        if not text:
            log.append(f"EMPTY-MARKER {book} {chapter}:{sv}")
            continue
        out.append((sv, ev, text))
    return out, pending


def main():
    log = []
    # Assert the verse-count table against the known Bible totals.
    ot_total = sum(sum(v) for b, v in VERSE_COUNTS.items()
                   if b in OT_BOOKS)
    nt_total = sum(sum(v) for b, v in VERSE_COUNTS.items()
                   if b in NT_BOOKS)
    assert ot_total == 23145, f"OT verse total {ot_total} != 23145"
    assert nt_total == 7957, f"NT verse total {nt_total} != 7957"
    assert len(VERSE_COUNTS) == 66
    CHAPTER_COUNTS = {
        "Genesis": 50, "Exodus": 40, "Leviticus": 27, "Numbers": 36,
        "Deuteronomy": 34, "Joshua": 24, "Judges": 21, "Ruth": 4,
        "1 Samuel": 31, "2 Samuel": 24, "1 Kings": 22, "2 Kings": 25,
        "1 Chronicles": 29, "2 Chronicles": 36, "Ezra": 10, "Nehemiah": 13,
        "Esther": 10, "Job": 42, "Psalms": 150, "Proverbs": 31,
        "Ecclesiastes": 12, "Song of Songs": 8, "Isaiah": 66,
        "Jeremiah": 52, "Lamentations": 5, "Ezekiel": 48, "Daniel": 12,
        "Hosea": 14, "Joel": 3, "Amos": 9, "Obadiah": 1, "Jonah": 4,
        "Micah": 7, "Nahum": 3, "Habakkuk": 3, "Zephaniah": 3, "Haggai": 2,
        "Zechariah": 14, "Malachi": 4, "Matthew": 28, "Mark": 16,
        "Luke": 24, "John": 21, "Acts": 28, "Romans": 16,
        "1 Corinthians": 16, "2 Corinthians": 13, "Galatians": 6,
        "Ephesians": 6, "Philippians": 4, "Colossians": 4,
        "1 Thessalonians": 5, "2 Thessalonians": 3, "1 Timothy": 6,
        "2 Timothy": 4, "Titus": 3, "Philemon": 1, "Hebrews": 13,
        "James": 5, "1 Peter": 5, "2 Peter": 3, "1 John": 5, "2 John": 1,
        "3 John": 1, "Jude": 1, "Revelation": 22,
    }
    for b in BOOK_ORDER:
        assert len(VERSE_COUNTS[b]) == CHAPTER_COUNTS[b], b
    log.append(f"verse-count table OK: OT {ot_total}, NT {nt_total}, "
               f"total {ot_total + nt_total}")

    files = sorted(HTML_DIR.glob("*.html"))
    assert len(files) == 3109, f"expected 3109 files, got {len(files)}"
    log.append(f"staged files: {len(files)} (matches url-inventory)")

    rows = []  # (book, sc, sv, ec, ev, text)
    per_book = {}
    excluded = {"volume": 0, "preface": 0, "book_title": 0,
                "book_intro": 0, "stub": 0, "index": 0}
    stale_nav = 0
    n_intro_folded = 0

    def nav_chapter(n):
        m = re.match(
            r"^(?:Introduction to|Commentary (?:on|of|On)) Chapter "
            r"([IVXLCDM]+|\d+)$", n)
        if m:
            t = m.group(1)
            return int(t) if t.isdigit() else roman_to_int(t)
        if re.fullmatch(r"[IVXLCDM]+", n):
            return roman_to_int(n)
        if re.fullmatch(r"\d+", n):
            return int(n)
        return None

    # ---- OT ----
    for bi, book in enumerate(OT_BOOKS):
        broman = int_to_roman(bi + 2)
        base = 1 if book in OT_BASE1 else 2
        nch = len(VERSE_COUNTS[book])
        book_rows = 0
        for ch in range(1, nch + 1):
            if book == "Proverbs" and 11 <= ch <= 30:
                # Recovered from the chapter-10 commentary file in the
                # ch-10 branch below, not from separate files.
                continue
            r = int_to_roman(ch + base - 1)
            stub = HTML_DIR / f"notes.ii.{broman}.{r}.html"
            intro = HTML_DIR / f"notes.ii.{broman}.{r}.i.html"
            comm = HTML_DIR / f"notes.ii.{broman}.{r}.ii.html"
            if book == "Proverbs" and ch == 31:
                # Chapter 31 sits in the xii files (stub roman xii).
                intro = HTML_DIR / "notes.ii.xxi.xii.i.html"
                comm = HTML_DIR / "notes.ii.xxi.xii.ii.html"
            paras = []
            kind = []
            if intro.exists():
                n = nav_title(intro)
                nc = nav_chapter(n)
                if nc is not None and nc != ch:
                    log.append(f"stale-nav {book} {ch}: {intro.name} "
                               f"nav={n!r}")
                    stale_nav += 1
                if n.startswith("Introduction to Chapter"):
                    paras.extend((c, t, "intro")
                                 for c, t in read_paras(intro))
                    kind.append("intro")
                    n_intro_folded += 1
                elif n.startswith("Commentary"):
                    paras.extend((c, t, "comm")
                                 for c, t in read_paras(intro))
                    kind.append("comm-only")
                else:
                    log.append(f"UNEXPECTED-INTRO-NAV {book} {ch}: "
                               f"{intro.name} nav={n!r}")
            if comm.exists():
                n = nav_title(comm)
                nc = nav_chapter(n)
                if nc is not None and nc != ch:
                    log.append(f"stale-nav {book} {ch}: {comm.name} "
                               f"nav={n!r}")
                    stale_nav += 1
                paras.extend((c, t, "comm")
                             for c, t in read_paras(comm))
                kind.append("comm")
            if not paras and stub.exists():
                # Stub carrying verse notes (Obadiah 1).
                sp = read_paras(stub)
                if sp:
                    paras.extend((c, t, "comm") for c, t in sp)
                    kind.append("stub-as-comm")
                    log.append(f"stub-as-comm {book} {ch}: {stub.name}")
            if not paras:
                log.append(f"NO-ROWS {book} {ch} (no chapter pages)")
                continue
            if book == "Proverbs" and ch == 10:
                # Split the compressed file at bare roman headings
                # XI..XXX into per-chapter streams.
                streams = {10: []}
                cur_ch = 10
                for cls, text, org in paras:
                    if cls is None and BARE_ROMAN_RE.match(text):
                        rn = roman_to_int(text)
                        if 11 <= rn <= 30:
                            cur_ch = rn
                            streams[cur_ch] = []
                            continue
                        log.append(f"bare-roman-folded Proverbs 10: "
                                   f"{text!r}")
                    streams[cur_ch].append((cls, text, org))
                for cch in sorted(streams):
                    crows, _ = segment_chapter(
                        book, cch, streams[cch], log)
                    for sv, ev, text in crows:
                        rows.append((book, cch, sv, cch, ev, text))
                        book_rows += 1
                log.append("proverbs-compressed: chs 10-30 recovered "
                           "from notes.ii.xxi.xi.ii.html")
                continue
            crows, _ = segment_chapter(book, ch, paras, log)
            if not crows:
                log.append(f"NO-ROWS {book} {ch} (pages present, no "
                           f"verse markers; kinds={kind})")
                continue
            for sv, ev, text in crows:
                rows.append((book, ch, sv, ch, ev, text))
                book_rows += 1
        per_book[book] = book_rows
        print(f"[{book}] {book_rows} rows", flush=True)

    # ---- NT ----
    for bi, book in enumerate(NT_BOOKS):
        broman = int_to_roman(bi + 2)
        base = 3 if book == "Matthew" else 2
        nch = len(VERSE_COUNTS[book])
        book_rows = 0
        for ch in range(1, nch + 1):
            r = int_to_roman(ch + base - 1)
            page = HTML_DIR / f"notes.i.{broman}.{r}.html"
            if not page.exists():
                log.append(f"NO-ROWS {book} {ch} (no chapter page)")
                continue
            n = nav_title(page)
            nc = nav_chapter(n)
            if nc is not None and nc != ch:
                log.append(f"stale-nav {book} {ch}: {page.name} "
                           f"nav={n!r}")
                stale_nav += 1
            paras = [(c, t, "comm") for c, t in read_paras(page)]
            if not paras:
                log.append(f"NO-ROWS {book} {ch} (empty chapter page)")
                continue
            crows, _ = segment_chapter(book, ch, paras, log)
            if not crows:
                log.append(f"NO-ROWS {book} {ch} (no verse markers)")
                continue
            for sv, ev, text in crows:
                rows.append((book, ch, sv, ch, ev, text))
                book_rows += 1
        per_book[book] = book_rows
        print(f"[{book}] {book_rows} rows", flush=True)

    # Excluded front matter (counted, not parsed for rows). parts =
    # filename segments after "notes".
    for f in files:
        parts = f.name[:-5].split(".")[1:]
        if len(parts) == 1 and parts[0] in ("i", "ii"):
            excluded["volume"] += 1
        elif parts[0] == "iii":
            excluded["index"] += 1
        elif parts in (["i", "i"], ["ii", "i"]):
            excluded["preface"] += 1
        elif len(parts) == 2:
            excluded["book_title"] += 1
        elif len(parts) == 3 and parts[2] == "i":
            n = nav_title(f)
            if n.startswith("Introduction to ") and \
                    not n.startswith("Introduction to Chapter"):
                excluded["book_intro"] += 1
            # else: a chapter-1 stub (Deuteronomy/Joshua), not front
            # matter; counted with stubs below.
    n_stubs = 0
    for f in files:
        parts = f.name[:-5].split(".")[1:]
        if len(parts) == 3 and parts[0] == "ii":
            n = nav_title(f)
            is_book_intro = (parts[2] == "i"
                             and n.startswith("Introduction to ")
                             and not n.startswith("Introduction to Chapter"))
            if not is_book_intro and not read_paras(f):
                n_stubs += 1
    log.append(f"excluded front matter: {excluded} + {n_stubs} bare "
               f"chapter stubs (0 paras, genuine nav stubs)")
    assert (sum(excluded.values()) + n_stubs
            + 1  # Matthew "ST. MATTHEW" stub (3-seg, vol i, 0 paras)
            + 260  # NT chapter pages (3-seg, vol i, with paras)
            + 1803  # OT chapter intro/commentary pages (4-seg)
            + 1  # Obadiah stub-as-commentary (3-seg, vol ii, with paras)
            == 3109), "file reconciliation"
    log.append(f"stale navbar titles logged: {stale_nav}")
    log.append(f"chapters with an intro page folded in: {n_intro_folded}")

    # Duplicate-key check.
    keys = [(b, sc, sv) for (b, sc, sv, ec, ev, t) in rows]
    assert len(keys) == len(set(keys)), "duplicate (book,ch,verse) keys"
    # Range + tiling check per chapter.
    by_chapter = {}
    for b, sc, sv, ec, ev, t in rows:
        assert sc == ec, f"multi-chapter row {b} {sc}-{ec}"
        assert 1 <= sv <= ev <= VERSE_COUNTS[b][sc - 1], \
            f"bad range {b} {sc}:{sv}-{ev}"
        assert t and t.strip(), f"empty text {b} {sc}:{sv}"
        by_chapter.setdefault((b, sc), []).append((sv, ev))
    for (b, sc), spans in by_chapter.items():
        spans.sort()
        for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
            assert e1 + 1 == s2, \
                f"tiling gap/overlap {b} {sc}: {s1}-{e1} then {s2}-{e2}"
        assert spans[-1][1] == VERSE_COUNTS[b][sc - 1], \
            f"last row does not reach chapter end {b} {sc}: {spans[-1]}"
    log.append(f"tiling OK: {len(by_chapter)} chapters, "
               f"{len(rows)} rows, 0 gaps/overlaps")

    # ---- write staging DB ----
    if OUT_DB.exists():
        OUT_DB.unlink()
    db = sqlite3.connect(str(OUT_DB))
    db.execute(
        "CREATE TABLE commentaries (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
        "book TEXT NOT NULL, book_order INTEGER NOT NULL, start_chapter INTEGER NOT NULL, "
        "start_verse INTEGER NOT NULL, end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL, "
        "text TEXT NOT NULL)")
    db.execute(
        "CREATE INDEX idx_commentaries_lookup ON commentaries"
        "(source_id, book_order, start_chapter, start_verse)")
    db.execute(
        "CREATE TABLE commentary_sources (source_id TEXT PRIMARY KEY, title TEXT, "
        "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    db.execute(
        "CREATE TABLE sources (source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
        "title TEXT NOT NULL, rights TEXT NOT NULL, rights_basis TEXT NOT NULL, "
        "version TEXT, sha256 TEXT, tradition TEXT, tradition_label TEXT, "
        "sensitivity TEXT)")
    db.execute(
        "INSERT INTO commentary_sources (source_id, title, rights, rights_basis, "
        "attribution, retrieved) VALUES (?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_ROW["title"], SOURCE_ROW["rights"],
         SOURCE_ROW["rights_basis"], ATTRIBUTION, "2026-11-14"))
    db.execute(
        "INSERT INTO sources (source_id, kind, title, rights, rights_basis, "
        "version, sha256, tradition, tradition_label, sensitivity) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_ROW["kind"], SOURCE_ROW["title"],
         SOURCE_ROW["rights"], SOURCE_ROW["rights_basis"], None, None,
         SOURCE_ROW["tradition"], SOURCE_ROW["tradition_label"],
         SOURCE_ROW["sensitivity"]))
    for book, sc, sv, ec, ev, text in rows:
        db.execute(
            "INSERT INTO commentaries (source_id, book, book_order, start_chapter, "
            "start_verse, end_chapter, end_verse, text) VALUES (?,?,?,?,?,?,?,?)",
            (SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev, text))
    db.commit()
    print("integrity:",
          db.execute("PRAGMA integrity_check").fetchone()[0])
    print("rows:",
          db.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0])
    print("empty:",
          db.execute("SELECT COUNT(*) FROM commentaries WHERE text IS NULL "
                     "OR TRIM(text)=''").fetchone()[0])
    print("bad ranges:",
          db.execute("SELECT COUNT(*) FROM commentaries WHERE "
                     "start_verse > end_verse OR start_chapter != end_chapter "
                     "OR start_verse < 1").fetchone()[0])
    db.close()
    LOG_PATH.write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"TOTAL: {len(rows)} rows")
    print(f"DB: {OUT_DB}")
    print(f"LOG: {LOG_PATH} ({len(log)} lines)")
    for book, n in per_book.items():
        print(f"  {book}: {n}")


if __name__ == "__main__":
    main()
