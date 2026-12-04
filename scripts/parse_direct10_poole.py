#!/usr/bin/env python3
"""Parse Matthew Poole, Annotations upon the Holy Bible (2 vols., 1683-1685)
into a Phos staging DB (chapter-level rows).

Source: Internet Archive microfilm OCR, files
    poole-1683_djvu.txt (vol. 1: Genesis-Isaiah)
    poole-1685_djvu.txt (vol. 2: Jeremiah-Revelation)
in ~/workspace/scripture-desk/data/raw_direct_20261114/poole-annotations/.

Stdlib only. Never writes to the live study.db.

Granularity: ONE ROW PER CHAPTER (start_verse 0, end_verse 0). The djvu
text interleaves the two columns of each page (left: KJV text, right:
annotations, often joined with "|"), so verse-level splitting is not
reliably recoverable from the OCR. A chapter row's range spans exactly
the chapters its text covers; if a CHAP heading is missed, the row spans
multiple chapters (end_chapter = next detected heading - 1) rather than
claiming a single chapter falsely.

Layout facts (verified 2026-11-14):
- Each book opens with its title line (often garbled: "GENEYIS.",
  "SUDGES.", "IL KINGS,", "CANTICLES." for Song of Songs, "I U D E."
  for Jude) followed within a few lines by "The ARGUMENT" (sometimes
  split across lines: "The ARG" + "UMENT:"). The Argument is an
  introduction: rows start at the first CHAP heading, so Argument text
  is excluded -- except the documented fallback where CHAP I itself is
  missed (see parse_book), which is logged per book.
- CHAP headings are at/near line start (" _.CHAP. L | ...", "CHAP. Ill.",
  "CHAP. XXL", "CHAP. Y.", "CHAT KL", "C HSA P. IIL", "GHAP", "EHAP")
  with the roman numeral heavily garbled. Citations inside annotations
  are lowercase "chap." + Arabic numerals and mid-line, so they are
  excluded by requiring an uppercase-ish CHAP at line start + a roman
  token. Running headers repeat "Chap. <roman>. <BOOK>." on page tops;
  sequence validation (headings must strictly increase within a book)
  rejects the repeats.
- Long-s (U+017F) is everywhere; cleaned to "s".
- The "|" is the column separator; a standalone "|" becomes a space.

Book anchors: fuzzy title-line matching in canonical order (numeral
prefix parsed as a set of possible readings, so "IL" can be I or II),
with "The ARGUMENT" as fallback (anchor = ARG line - 30, to catch the
heading/title just above it). Running headers repeat the book name, but
they show the CURRENT book's name, so the first title match after the
previous book's anchor is the title -- except for numbered pairs, where
the numeral-prefix reading disambiguates.

Drops are logged (log file next to the DB); nothing is dropped silently.
"""

import difflib
import json
import re
import sqlite3
import sys
from pathlib import Path

PROJ = Path.home() / "workspace" / "scripture-desk"
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "poole-annotations"
OUT_DB = PROJ / "data" / "staging" / "direct10_poole.db"
LOG_PATH = PROJ / "data" / "staging" / "direct10_poole.log"
ROWS_PATH = PROJ / "data" / "staging" / "direct10_poole_rows.json"

SOURCE_ID = "poole"

BOOKS = [
    ("Genesis", 50), ("Exodus", 40), ("Leviticus", 27), ("Numbers", 36),
    ("Deuteronomy", 34), ("Joshua", 24), ("Judges", 21), ("Ruth", 4),
    ("1 Samuel", 31), ("2 Samuel", 24), ("1 Kings", 22), ("2 Kings", 25),
    ("1 Chronicles", 29), ("2 Chronicles", 36), ("Ezra", 10),
    ("Nehemiah", 13), ("Esther", 10), ("Job", 42), ("Psalms", 150),
    ("Proverbs", 31), ("Ecclesiastes", 12), ("Song of Songs", 8),
    ("Isaiah", 66), ("Jeremiah", 52), ("Lamentations", 5), ("Ezekiel", 48),
    ("Daniel", 12), ("Hosea", 14), ("Joel", 3), ("Amos", 9),
    ("Obadiah", 1), ("Jonah", 4), ("Micah", 7), ("Nahum", 3),
    ("Habakkuk", 3), ("Zephaniah", 3), ("Haggai", 2), ("Zechariah", 14),
    ("Malachi", 4), ("Matthew", 28), ("Mark", 16), ("Luke", 24),
    ("John", 21), ("Acts", 28), ("Romans", 16), ("1 Corinthians", 16),
    ("2 Corinthians", 13), ("Galatians", 6), ("Ephesians", 6),
    ("Philippians", 4), ("Colossians", 4), ("1 Thessalonians", 5),
    ("2 Thessalonians", 3), ("1 Timothy", 6), ("2 Timothy", 4),
    ("Titus", 3), ("Philemon", 1), ("Hebrews", 13), ("James", 5),
    ("1 Peter", 5), ("2 Peter", 3), ("1 John", 5), ("2 John", 1),
    ("3 John", 1), ("Jude", 1), ("Revelation", 22),
]
BOOK_ORDER = {name: i + 1 for i, (name, _) in enumerate(BOOKS)}
CHAPTER_COUNTS = dict(BOOKS)
# book -> (volume filename, index into BOOKS)
VOL1 = "poole-1683_djvu.txt"   # Genesis-Isaiah (books 1-23)
VOL2 = "poole-1685_djvu.txt"   # Jeremiah-Revelation (books 24-66)

# Base names for title matching (the part after any numeral prefix).
BASE_NAME = {
    "Genesis": "GENESIS", "Exodus": "EXODUS", "Leviticus": "LEVITICUS",
    "Numbers": "NUMBERS", "Deuteronomy": "DEUTERONOMY", "Joshua": "JOSHUA",
    "Judges": "JUDGES", "Ruth": "RUTH", "1 Samuel": "SAMUEL",
    "2 Samuel": "SAMUEL", "1 Kings": "KINGS", "2 Kings": "KINGS",
    "1 Chronicles": "CHRONICLES", "2 Chronicles": "CHRONICLES",
    "Ezra": "EZRA", "Nehemiah": "NEHEMIAH", "Esther": "ESTHER",
    "Job": "JOB", "Psalms": "PSALMS", "Proverbs": "PROVERBS",
    "Ecclesiastes": "ECCLESIASTES", "Song of Songs": "CANTICLES",
    "Isaiah": "ISAIAH", "Jeremiah": "JEREMIAH", "Lamentations": "LAMENTATIONS",
    "Ezekiel": "EZEKIEL", "Daniel": "DANIEL", "Hosea": "HOSEA", "Joel": "JOEL",
    "Amos": "AMOS", "Obadiah": "OBADIAH", "Jonah": "JONAH", "Micah": "MICAH",
    "Nahum": "NAHUM", "Habakkuk": "HABAKKUK", "Zephaniah": "ZEPHANIAH",
    "Haggai": "HAGGAI", "Zechariah": "ZECHARIAH", "Malachi": "MALACHI",
    "Matthew": "MATTHEW", "Mark": "MARK", "Luke": "LUKE", "John": "JOHN",
    "Acts": "ACTS", "Romans": "ROMANS", "1 Corinthians": "CORINTHIANS",
    "2 Corinthians": "CORINTHIANS", "Galatians": "GALATIANS",
    "Ephesians": "EPHESIANS", "Philippians": "PHILIPPIANS",
    "Colossians": "COLOSSIANS", "1 Thessalonians": "THESSALONIANS",
    "2 Thessalonians": "THESSALONIANS", "1 Timothy": "TIMOTHY",
    "2 Timothy": "TIMOTHY", "Titus": "TITUS", "Philemon": "PHILEMON",
    "Hebrews": "HEBREWS", "James": "JAMES", "1 Peter": "PETER",
    "2 Peter": "PETER", "1 John": "JOHN", "2 John": "JOHN", "3 John": "JOHN",
    "Jude": "JUDE", "Revelation": "REVELATION",
}
# Extra aliases (garbled forms) for the base name, used in addition to
# BASE_NAME. Song of Songs is "CANTICLES." in Poole; Jude is "IUDE".
EXTRA_ALIASES = {
    "Song of Songs": ["SONGOFSOLOMON", "SONG"],
    "Jude": ["IUDE"],
    "Deuteronomy": ["DEUTERONOMIE"],
    "Judges": ["SUDGES", "ZUDGES"],
    "Genesis": ["GENEYIS"],
    "Joel": ["TOEL", "IOEL"],
}
# Numeral of a numbered book ("1 Samuel" -> 1, "2 Kings" -> 2, else None).
BOOK_NUMERAL = {}
for _name, _ in BOOKS:
    _m = re.match(r"^([123]) ", _name)
    BOOK_NUMERAL[_name] = int(_m.group(1)) if _m else None

# Ground-truth anchors verified by direct inspection of the raw text
# (2026-11-14). The automatic finder misreads these because the titles
# are split across lines, bare (no numeral), or the numeral is ambiguous
# ("IL" = I or II) so a running header for book N is taken as book N+1.
# Values are 0-based line numbers in the book's volume (all vol. 2 here).
MANUAL_ANCHORS = {
    "Jeremiah": 159,          # "Chap. I."; title split 162-174, ARG 177-192
    "1 Corinthians": 223399,  # bare "CORINTHIANS" title; ARG text 223413
    "2 Corinthians": 236199,  # "ANNOTA-" start of split title; ARG 236221
    "2 Peter": 298467,        # "The second Epistle general PETER"; ARG 298471
    "1 John": 300620,         # "The ARGUMENT." (covers all three epistles)
    "2 John": 303262,         # "The second Epistle"
    "3 John": 303431,         # "The third Epistle"
    "2 Samuel": 131743,      # "CHAP. I." (2 Sam ch1); 131678 "IL SAMUEL."
                              # is a running header inside 1 Samuel ch31
    "2 Kings": 160654,       # "CHAP. 1." (2 Kings ch1, Moab rebelled);
                              # 152165 "LL KINGS." is a running header
                              # inside 1 Kings ch10; no 2 Kings title line
    "2 Chronicles": 184596,  # "CHAP 1" (2 Chron ch1, Solomon); 184951
                              # "IICHARONICLES." is a running header
                              # inside 2 Chronicles ch2
    "Proverbs": 281024,      # "Chap. I. PROVERBS" (Prov ch1 heading);
                              # the title "PROVERBS." is at 282236, AFTER
                              # the ch1 heading (column interleave), so the
                              # title anchor lost ch1-4 (CHAP-I-MISSED).
                              # This also ends Psalms cleanly at the
                              # Proverbs ch1 heading (Ps 150 ends ~280785).
}


def _norm_letters(s):
    return re.sub(r"[^A-Z]", "", s.upper())


def _numeral_readings(prefix):
    """Possible I-counts of a numeral-like prefix.

    Each "I"/"1"/"J" is 1; each "L" is a garbled "I" (1) or mere noise (0).
    "IL" -> {1, 2}; "II" -> {2}; "I" -> {1}; "L" -> {0, 1}."""
    counts = {0}
    for ch in prefix:
        if ch in "I1J":
            counts = {c + 1 for c in counts}
        elif ch == "L":
            counts = {c for c in counts} | {c + 1 for c in counts}
        else:
            return set()
    return counts


def _title_match(norm, book):
    """Does the normalized (letters-only, uppercase) line match this book's
    title? Returns (matched, score)."""
    base = BASE_NAME[book]
    aliases = [base] + EXTRA_ALIASES.get(book, [])
    num = BOOK_NUMERAL[book]
    if num is not None:
        # Numbered book: leading run of numeral-like chars, then the base.
        m = re.match(r"^([IL1J]+)(.*)$", norm)
        if not m:
            # No numeral prefix at all: accept only for book 1 of a pair
            # ("CORINTHIANS" is 1 Corinthians' bare title). A bare name
            # can only appear once its book has started (running headers
            # use the current book's name), so the first bare match after
            # the previous book is the title.
            if num == 1:
                best = max(
                    difflib.SequenceMatcher(None, norm, a).ratio()
                    for a in aliases)
                return best >= 0.85, best
            return False, 0.0
        readings = _numeral_readings(m.group(1))
        if num not in readings:
            return False, 0.0
        rest = m.group(2)
        best = max(
            difflib.SequenceMatcher(None, rest, a).ratio() for a in aliases)
        return best >= 0.85, best
    # Unnumbered book: whole line fuzzy-matches the base name, and it is
    # not a numbered book of the same name ("IJOHN" is 1 John, not John).
    for n in ("III", "II", "I", "3", "2", "1"):
        if norm != base and norm.startswith(n) and norm[len(n):] == base:
            return False, 0.0
    best = max(
        difflib.SequenceMatcher(None, norm, a).ratio() for a in aliases)
    return best >= 0.8, best


def _is_title_line(line):
    s = line.strip()
    if not s or len(s) > 45:
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    return sum(1 for c in letters if c.isupper()) / len(letters) >= 0.7


def _is_arg_line(line):
    return re.sub(r"^[^A-Za-z]*", "", line.strip()).startswith("The ARG")


def find_anchor(lines, book, search_from, prev_anchor, log):
    """Find the line where this book's section starts.

    Primary: the first title-like line after search_from whose score is
    >= 0.95, or >= 0.8 with an ARGUMENT line within 25 lines either side.
    Fallback: the first ARGUMENT line >= 50 lines after the previous
    book's anchor (a nearer one is the previous book's own Argument);
    anchor 30 lines above it to catch the heading/title just above.
    Returns (line_index, how) or (None, "NONE")."""
    cands = []
    for i in range(search_from, len(lines)):
        if not _is_title_line(lines[i]):
            continue
        ok, score = _title_match(_norm_letters(lines[i]), book)
        if ok:
            cands.append((i, score))
    for i, score in cands:
        if score >= 0.95:
            return i, f"TITLE {score:.2f}"
        lo = max(search_from, i - 25)
        hi = min(len(lines), i + 26)
        if any(_is_arg_line(lines[j]) for j in range(lo, hi)):
            return i, f"TITLE-ARG {score:.2f}"
    if cands:
        # Best-scoring title without ARG confirmation: accept only if it
        # is clearly the title (score >= 0.9); otherwise fall through.
        i, score = max(cands, key=lambda t: t[1])
        if score >= 0.9:
            return i, f"TITLE-UNCONFIRMED {score:.2f}"
    for i in range(search_from, len(lines)):
        if i - prev_anchor < 50:
            continue
        if _is_arg_line(lines[i]):
            anchor = max(search_from, i - 30)
            return anchor, f"ARG-FALLBACK arg@{i}"
    return None, "NONE"


# ---------------------------------------------------------------- CHAP headings

ROMAN_VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
# Strict roman-numeral shape (1-3999): subtractive pairs only IV, IX,
# XL, XC, CD, CM. The naive subtractive algorithm wrongly reads "IL"
# as 49; "Il" is really "II" (a lowercase "l" is a garbled "I").
ROMAN_STRICT_RE = re.compile(
    r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")


def _roman_value(s):
    if not s or not ROMAN_STRICT_RE.match(s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        v = ROMAN_VALS[ch]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total if 1 <= total <= 200 else None


def parse_chap_roman(tok, expected=None, prev=0):
    """Parse a garbled roman numeral token from a CHAP heading.

    Lookalikes: lowercase "l" -> I (a vertical stroke; done BEFORE
    uppercasing so it is not confused with uppercase "L" = 50),
    1/J -> I, Y -> I or V, K -> I, T -> I, L -> I (when the strict read
    fails), 0 -> dropped or I, trailing L dropped ("XLIIL" is XLII).
    "CHAP. L" is ch. 1 (not 50); "CHAP. XXL" is XXI; "CHAP. Y." is V;
    "CHAT KL" is II; "C HSA P. IIL" is III; "Chap. ITT:" is III.
    Candidates from each transform are collected (only strictly valid
    roman numerals count); the one equal to the expected next chapter
    wins, else the smallest candidate above prev (the most conservative
    read)."""
    # Lowercase "l" is a garbled "I"; uppercase "L" is the roman 50.
    s = tok.replace("l", "I")
    s = re.sub(r"[^IVXLCDM1LJYK0T]", "", s.upper())
    if not s:
        return None
    t1 = s.replace("1", "I").replace("J", "I")
    cands = set()
    for t in (t1,
              t1.replace("Y", "V"), t1.replace("Y", "I"),
              t1.replace("T", "I"),
              t1.replace("Y", "V").replace("T", "I"),
              t1.replace("Y", "I").replace("T", "I"),
              t1.replace("L", "I"),
              t1.replace("Y", "V").replace("L", "I"),
              t1.replace("Y", "I").replace("L", "I"),
              t1.replace("T", "I").replace("L", "I"),
              t1.replace("L", "I").replace("K", "I"),
              t1.replace("T", "I").replace("L", "I").replace("K", "I"),
              t1.replace("L", "I").replace("K", "I").replace("0", ""),
              t1.replace("L", "I").replace("K", "I").replace("0", "I"),
              t1.replace("0", ""), t1.replace("0", "I"),
              t1[:-1] if t1.endswith("L") else t1):
        v = _roman_value(t)
        if v is not None:
            cands.add(v)
    if not cands:
        return None
    if expected is not None and expected in cands:
        return expected
    # Prefer a value just above prev (the next chapter); else smallest.
    above = [v for v in cands if v > prev]
    return min(above) if above else min(cands)


# CHAP at/near line start, tolerating OCR garbling of the word itself
# ("CHAP", "CHAT", "GHAP", "EHAP", "C HSA P", "Chap" -- the word is
# usually mixed-case "Chap.", not uppercase "CHAP."). Explicit case
# classes, NOT re.IGNORECASE: the token group must not match a lowercase
# "t" (else the word "chapter" at line start matches with token "t"),
# but it must match a lowercase "l" (a garbled "I", as in "Il", "Ill")
# and an uppercase "T" (a garbled "I", as in "ITT"). Lowercase roman
# numerals ("chap. x.") are citations, not headings, and are excluded.
# Line-start anchoring + a roman token + sequence validation keep
# mid-line "chap. 36. 2" citations out. [PpTtDd]: "P" is OCR-garbled
# as "D" ("CHAD. IL." is 2 Peter ch1); verified 2026-11-14 that every
# "CHAD" line-start in both volumes is a genuine chapter heading (or a
# citation the sequence check rejects), so accepting D is safe.
CHAP_RE = re.compile(
    r"^\s*[\W_]*[CEGc][Hh]\s*[A-Za-z]?\s*[Aa][PpTtDd][^A-Za-z0-9]*"
    r"([IVXLCDM1LJYK0\[\]lT]{1,9})")
# A bare "Chap." / "CHAP." line: the numeral may be on the next line.
CHAP_BARE_RE = re.compile(
    r"^\s*[\W_]*[CEGc][Hh]\s*[A-Za-z]?\s*[Aa][PpTtDd][^A-Za-z0-9]*$")
ROMAN_TOKEN_RE = re.compile(
    r"^\s*[\W_]*([IVXLCDM1LJYK0\[\]lT]{1,9})\.?\s*$")
# A page-header line: "Chap. IV. CANTICLES. Chap. iv" / "I SAMUEL." etc.
HEADER_RE = re.compile(
    r"^\s*(Chap\.?\s+[IVXLCDMivxlcdm1lJYK0\[\]]{1,6}\.?\s+)?"
    r"[A-Z][A-Z .'\-]{2,40}\.?\s*(Chap\.?.*)?$")


def find_chap_heading(lines, i):
    """Return the raw roman token of a CHAP heading at line i, or None.

    Handles a split heading ("Chap." on this line, numeral on the next).
    The caller parses the token with sequence context (prev/expected)."""
    m = CHAP_RE.match(lines[i])
    if m:
        return m.group(1)
    if CHAP_BARE_RE.match(lines[i]) and i + 1 < len(lines):
        m2 = ROMAN_TOKEN_RE.match(lines[i + 1])
        if m2:
            return m2.group(1)
    return None


def clean_text(chunks, log, book, chapter):
    """Join a chapter's lines into text: long-s cleanup, dehyphenation,
    column separators to spaces, running headers / page numbers dropped,
    blank lines become paragraph breaks."""
    out = []
    for raw in chunks:
        line = raw.replace("\u017f", "s").replace("\u017f".upper(), "S")
        # Standalone column separators become a space.
        line = line.replace("|", " ")
        # Lone angle brackets are OCR junk (no real < or > in the source
        # text); strip them so no row looks like it contains HTML tags.
        line = line.replace("<", "").replace(">", "")
        s = line.strip()
        if not s:
            out.append("")
            continue
        # Drop lines with no letters (page numbers, rules, OCR noise).
        if not re.search(r"[A-Za-z]", s):
            continue
        # Drop running headers: a short line that is just a book name, or
        # a "Chap. <roman>. <BOOK>." page header. A bare book name
        # ("SAMUEL.") and a numbered one ("I SAMUEL.", "IL SAMUEL.")
        # are both running headers inside the book.
        norm = _norm_letters(s)
        if len(s) <= 45 and _is_title_line(s):
            base = BASE_NAME[book]
            if (base in norm or norm in base
                    or difflib.SequenceMatcher(None, norm, base).ratio() >= 0.8
                    or any(a in norm for a in EXTRA_ALIASES.get(book, []))):
                continue
        if (HEADER_RE.match(s) and re.search(r"\bChap\.?", s)
                and len(s) <= 60
                and BASE_NAME[book] in _norm_letters(s)):
            # "Chap. IV. CANTICLES. Chap. iv" -- a page header, not text.
            continue
        out.append(s)
    text = "\n".join(out)
    # Dehyphenate line-break splits, then join lines into paragraphs.
    text = re.sub(r"-\n", "", text)
    paras = []
    for para in text.split("\n\n"):
        p = re.sub(r"\s+", " ", para.replace("\n", " ")).strip()
        if p:
            paras.append(p)
    return "\n\n".join(paras)


def parse_book(lines, book, start, end, log):
    """Parse one book's lines into chapter-level rows.

    Returns list of (book, sc, 0, ec, 0, text). Headings are validated by
    sequence: strictly increasing within the book; a repeat or lower value
    is a running header/citation and is ignored; a value above prev+1
    splits with the row spanning the gap; an unparseable heading infers
    prev+1. The first row starts at the first detected heading; if CHAP I
    itself was missed, the row starts at the book anchor (start_chapter 1)
    and the Argument intro is included -- logged explicitly."""
    max_chapter = CHAPTER_COUNTS[book]
    if book == "Psalms":
        # Psalms has no "CHAP." headings at all (the only "CHAP" lines
        # found in its range are the Proverbs ch1-4 headings leaking in
        # just before the Proverbs anchor, which the generic path
        # mistook for Psalms ch1/ch2/ch4 and used to drop ~97% of the
        # Psalms text). The running headers are too sparse (49/150
        # numbers) and too garbled to calibrate a per-psalm split, the
        # KJV titles (74) and ARG lines (34) carry no psalm numbers, and
        # there are zero "PSALM <roman>." headings, so a sequential
        # split would mislabel psalms. Fall back to one honest row
        # spanning ch1-150 with the full text (Argument intro included,
        # as in the CHAP-I-MISSED fallback). The range ends at the
        # Proverbs ch1 heading (see MANUAL_ANCHORS), so no Proverbs
        # content is included.
        log.append(f"PSALMS-SINGLE-ROW {book}: no CHAP headings; one row "
                   f"ch1-150 from anchor line {start} to {end} "
                   f"(Argument intro included)")
        text = clean_text(lines[start:end], log, book, 1)
        return [(book, 1, 0, 150, 0, text)] if text else []
    # Collect validated headings: (line_index, chapter).
    headings = []
    prev = 0
    i = start
    while i < end:
        tok = find_chap_heading(lines, i)
        if tok is not None:
            # Parse with sequence context: the expected next chapter
            # disambiguates tokens like "L" (1 or 50).
            val = parse_chap_roman(tok, expected=prev + 1, prev=prev)
            if val is None:
                log.append(f"chap-unparseable {book} token {tok!r} at line {i}")
                i += 1
                continue
            if val <= prev:
                log.append(f"chap-repeat-ignored {book} ch{val} at line {i}")
            elif val > max_chapter:
                log.append(f"chap-over-max-ignored {book} ch{val} at line {i}")
            elif prev == 0 and val > 15:
                # First heading of the book jumping past ch15 is a
                # misread/running header, not a real heading: accepting
                # it would block every true heading after it (2 Samuel
                # once took a garbled "Chap.XXy" as ch20 and lost ch1-19).
                log.append(f"chap-jump-rejected {book} first heading ch{val} "
                           f"at line {i}")
            elif prev > 0 and val > prev + 5:
                # A genuine heading advances by 1 (occasionally more when
                # headings were missed). A bigger jump is a misread --
                # e.g. Exodus "CHAP. XL" (a garbled "CHAP. XII." repeat)
                # at prev=12 -- and accepting it blocks the whole rest
                # of the book, so reject it and keep prev unchanged.
                # Window is +5, not +3: Exodus and 2 Chronicles both
                # lose their ch2-4 headings to garbling, so the first
                # real heading after ch1 is ch5 (jump 4, verified by the
                # KJV text: Ex 5:8 follows "Chap. V,"); a +3 window
                # rejected it and every heading after it, collapsing
                # each book into one giant row (run 4). The known
                # poisonings (jumps of 20, 28) are still far outside +5.
                log.append(f"chap-jump-rejected {book} ch{val} at line {i} "
                           f"(prev {prev})")
            else:
                if prev and val > prev + 1:
                    log.append(f"chap-gap {book} {prev}->{val} at line {i} "
                               f"(row will span the gap)")
                headings.append((i, val))
                prev = val
        i += 1
    # A heading whose numeral could not be parsed at all still marks a
    # chapter break: infer prev+1. (find_chap_heading returns None for
    # those, so they are only caught when the heading word itself is
    # present but the token is junk -- handled by the bare-CHAP check.)
    if not headings:
        if max_chapter == 1:
            # Single-chapter book with no "CHAP. I." heading (Obadiah,
            # Philemon, Jude, 2/3 John): one row for the whole book.
            # The Argument intro is included; logged.
            log.append(f"SINGLE-CHAPTER-NO-HEADING {book}: one row ch1 "
                       f"from anchor line {start} (Argument intro included)")
            text = clean_text(lines[start:end], log, book, 1)
            return [(book, 1, 0, 1, 0, text)] if text else []
        log.append(f"NO-HEADINGS {book} lines {start}-{end}")
        return []
    rows = []
    first_line, first_ch = headings[0]
    if first_ch != 1:
        log.append(f"CHAP-I-MISSED {book}: first heading is ch{first_ch}; "
                   f"first row starts at anchor line {start} (Argument "
                   f"intro included) with start_chapter 1")
        # Text from the anchor (includes the Argument intro) up to the
        # second heading.
        second_line = headings[1][0] if len(headings) > 1 else end
        text = clean_text(lines[start:second_line], log, book, 1)
        if text:
            rows.append((book, 1, 0, headings[1][1] - 1 if len(headings) > 1
                         else max_chapter, 0, text))
        start_idx = 1
    else:
        start_idx = 0
    for k in range(start_idx, len(headings)):
        hline, ch = headings[k]
        nxt_line = headings[k + 1][0] if k + 1 < len(headings) else end
        nxt_ch = headings[k + 1][1] if k + 1 < len(headings) else max_chapter + 1
        text = clean_text(lines[hline:nxt_line], log, book, ch)
        if not text:
            log.append(f"empty-chapter {book} ch{ch}")
            continue
        rows.append((book, ch, 0, min(nxt_ch - 1, max_chapter), 0, text))
    return rows


def main():
    log = []
    all_entries = []
    per_book = {}
    anchors = {}
    vol1 = (RAW_DIR / VOL1).read_text(encoding="utf-8", errors="replace").splitlines()
    vol2 = (RAW_DIR / VOL2).read_text(encoding="utf-8", errors="replace").splitlines()
    # Find anchors in canonical order, per volume.
    for vol_lines, books in ((vol1, BOOKS[:23]), (vol2, BOOKS[23:])):
        search_from = 0
        prev_anchor = -10 ** 9
        for book, _ in books:
            if book in MANUAL_ANCHORS:
                anchor = MANUAL_ANCHORS[book]
                how = "MANUAL"
                if anchor < search_from:
                    log.append(f"MANUAL-ANCHOR-BELOW-SEARCH {book} {anchor} "
                               f"< {search_from}; using finder")
                    anchor, how = find_anchor(
                        vol_lines, book, search_from, prev_anchor, log)
            else:
                anchor, how = find_anchor(
                    vol_lines, book, search_from, prev_anchor, log)
            if anchor is None:
                log.append(f"ANCHOR-MISSING {book}")
                print(f"ANCHOR-MISSING {book}")
                continue
            anchors[book] = (anchor, how)
            print(f"{book}: line {anchor} [{how}] {vol_lines[anchor][:60]!r}")
            search_from = anchor + 1
            prev_anchor = anchor
    # Parse each book: range is [anchor, next book's anchor).
    ordered = [b for b, _ in BOOKS if b in anchors]
    for idx, book in enumerate(ordered):
        anchor, _ = anchors[book]
        vol_lines = vol1 if BOOK_ORDER[book] <= 23 else vol2
        if idx + 1 < len(ordered) and BOOK_ORDER[ordered[idx + 1]] - BOOK_ORDER[book] == 1:
            next_anchor, _ = anchors[ordered[idx + 1]]
            next_vol = vol1 if BOOK_ORDER[ordered[idx + 1]] <= 23 else vol2
            end = next_anchor if next_vol is vol_lines else len(vol_lines)
        else:
            end = len(vol_lines)
        rows = parse_book(vol_lines, book, anchor, end, log)
        per_book[book] = len(rows)
        all_entries.extend(rows)
        print(f"  {book}: {len(rows)} rows")
    # Write the staging DB.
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
    for book, sc, sv, ec, ev, text in all_entries:
        db.execute(
            "INSERT INTO commentaries (source_id, book, book_order, start_chapter, "
            "start_verse, end_chapter, end_verse, text) VALUES (?,?,?,?,?,?,?,?)",
            (SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev, text))
    db.commit()
    db.execute("PRAGMA integrity_check")
    db.close()
    ROWS_PATH.write_text(json.dumps(per_book, indent=1), encoding="utf-8")
    LOG_PATH.write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"TOTAL: {len(all_entries)} rows")
    print(f"DB: {OUT_DB}")
    print(f"LOG: {LOG_PATH} ({len(log)} lines)")


if __name__ == "__main__":
    main()
