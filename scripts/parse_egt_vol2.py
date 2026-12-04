#!/usr/bin/env python3
"""Parse the Expositor's Greek Testament Vol. II (Nicoll, ed., 1897)
from the Internet Archive Princeton scan into the Phos staging SQLite
db data/staging/egt_vol2.db.

Source file (data/raw_direct_20261114/expositor-greek-testament/):
  expositorsgreekt02nico_djvu.txt  - Vol. II: Acts, Romans, 1 Corinthians
    (Princeton Theological Seminary Library scan, 2009; IA date 1897;
    974 images; title page "VOLUME II", Acts by R. J. Knowling, Romans
    by James Denney, 1 Corinthians by G. G. Findlay; md5 verified
    against IA metadata 2026-11-14.)

This is the gap-fill for the direct-10 round, which ingested vols. I,
III, IV, V but not Vol. II: the staged file named expositorsgree02nico
is a second scan of Volume IV, NOT Vol. II, and must never be parsed
as Vol. II. This script reads ONLY expositorsgreekt02nico_djvu.txt.

Entry granularity, layout facts, Greek OCR cleanup, and the parse
machinery are identical to scripts/parse_direct10_egt.py (same
"Ver. N." markers, footnote folding, lookalike verse-number repair,
chapter-reset backup for missed headings, Greek-token dropping).
Stdlib only. Never writes to the live study.db.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "expositor-greek-testament"
STAGING_DB = PROJ / "data" / "staging" / "egt_vol2.db"
LOG_PATH = PROJ / "data" / "staging" / "egt_vol2.log"
SOURCE_ID = "egt"

BOOK_ORDER = {
    "Acts": 44, "Romans": 45, "1 Corinthians": 46,
}

CHAPTER_COUNTS = {
    "Acts": 28, "Romans": 16, "1 Corinthians": 16,
}

# Canonical verse counts per chapter (standard KJV numbering), used to
# reject impossible verse numbers: "Ver. 42" in Ephesians (ch. 3 has 21
# verses) is really v. 4 plus a superscript footnote number, and "Ver. σι"
# (= 51 by the sigma->5 mapping) in Ephesians 6 (24 verses) is really
# v. 11. A resolved verse above the chapter's count is a misread, never
# a real verse.
VERSE_COUNTS = {
    "Acts": [26, 47, 26, 37, 42, 15, 60, 40, 43, 48, 30, 25, 52, 28, 41,
             40, 34, 28, 41, 38, 40, 30, 35, 27, 27, 32, 44, 31],
    "Romans": [32, 29, 31, 25, 21, 23, 25, 39, 33, 21, 36, 21, 14, 23,
               33, 27],
    "1 Corinthians": [31, 16, 23, 21, 13, 20, 40, 13, 27, 33, 34, 31, 13,
                      40, 58, 24],
}


def _max_verse(book, chapter):
    counts = VERSE_COUNTS.get(book)
    if counts and 1 <= chapter <= len(counts):
        return counts[chapter - 1]
    return MAX_VERSE

# Forced chapter boundaries for 1 Corinthians (0-based line indices).
# The CHAPTER XV and XVI headings are missing/garbled in this scan's
# OCR, and ch. 15 has no "Ver. 1" marker (its commentary opens with a
# "Vv. 1, 2" section), so the chapter never advanced: in run 1 the
# whole of ch. 15 was keyed as ch. 14 (unreachable by lookup) and
# ch. 16 as ch. 15. The boundary line is the first line of the new
# chapter's own content:
#   ch. 15: "Division V.: THE RESURRECTION OF THE BODY, CHAP. xv."
#       (line 121704 1-based) -- the ch. 15 introduction; the 14:39-40
#       section ends just before it. Note the printed Greek text of
#       15:1-2 sits in the middle of the 14:38 note (page layout), so
#       the boundary cannot be at the Greek text: it goes after the
#       whole of ch. 14, and majority-Greek lines are dropped from
#       the folded pending text (see parse_book).
#   ch. 16: the Greek-text line "XVI. 1." (line 125891 1-based); the
#       chapter overview follows after the apparatus, and "Ver. 1"
#       at line 126008.
FORCED_BOUNDARIES = {
    "1 Corinthians": [(121703, 15), (125890, 16)],
}


def _greek_majority(line):
    """True if a line's letters are mostly Greek (a printed Greek-text
    or apparatus line), for dropping such lines in a forced-boundary
    preamble. Lines carrying a Ver./CHAPTER/Vv. marker are never
    dropped by the caller."""
    greek = len(re.findall(r"[\u0370-\u03ff\u1f00-\u1fff]", line))
    latin = len(re.findall(r"[A-Za-z]", line))
    return greek > 0 and greek > latin


# (file, [(book, commentary-start line, section-end line, 0-based), ...])
# in file order. The anchor is the commentary start of each book (the
# Greek-text title page), chosen so that no "Ver." marker from the book's
# introduction falls after the anchor. The section-end is the line where
# the NEXT book's section begins (its title page); the last book ends at
# the back-matter truncation (None). Verified by inspection 2026-11-14.
#   Acts 2546: Greek title "ΠΡΑΞΕΙΣ: ΑΠΟΣΤΟΛΩΝ."; CHAPTER I at 2571.
#       Ends 72833: Romans title page "ST. PAUL'S EPISTLE TO THE ROMANS".
#   Romans 74199: Greek title "ΡΩΜΑΙΟΥΣ ΕΠΙΣΤΟΛΗ."; CHAPTER I at 74206.
#       The introduction's own CHAPTER I-IV headings (72871-73761) fall
#       before the anchor and are excluded. Ends 94953: 1 Corinthians
#       title page "THE FIRST EPISTLE OF PAUL TO THE CORINTHIANS".
#   1 Corinthians 96292: Greek title "ΚΟΡΙΝΘΙΟΥΣ" ("H ΠΡΟΣ ΚΟΡΙΝΘΙΟΥΣ
#       ΕΠΙΣΤΟΛΗ ΠΡΩΤΗ."); CHAPTER I at 96386. The introduction's
#       CHAPTER I-IV headings (94962-95814) fall before the anchor.
#       Chapters XV and XVI have no usable heading (see
#       FORCED_BOUNDARIES above).
FILES = [
    ("expositorsgreekt02nico_djvu.txt", [
        ("Acts", 2546, 72833), ("Romans", 74199, 94953),
        ("1 Corinthians", 96292, None),
    ]),
]

BACK_MATTER = re.compile(
    r"Acme Library Card Pocket|UNIVERSITY OF TORONTO|UNIVERSITY PRESS")

# Chapter heading, e.g. "CHAPTER I.", "CHAPTER III].", "CuapTER IV.-Ver. 1",
# "CuarTerR I,", "CuHapTeR I.", "CHAPTeER III. 20", "CHAPTER IJ." (J = I),
# "CHAPTER [11." ([ = I), "CHAPTER II]." (] = I, Titus ch. 3),
# "CHAPTER ΧΙ]." (X = Greek chi, ] = I, Mark ch. 12), "Cuapter [1]0"
# (2 Cor. ch. 3: "[1]0" is "III." with each character garbled, the
# trailing 0 being the third I or the period), and the
# Greek-homoglyph renderings "ΟΗΑΡΤΕΕ V." (Eph. ch. 5) and
# "ΟΗΑΡΤΕΚ III"/"ΟΗΑΡΤΕΚ XI" (Lk. ch. 3, Jn ch. 11), where the whole
# word CHAPTER is OCR'd in Greek capitals (C->O, H->H, A->A, P->P, T->T,
# E->E, R->E/K). First letter must be capital C or Greek omicron
# (lowercase "chap." is a cross-reference, not a heading). The roman
# group allows OCR lookalikes (J, 1, l, [, ], 0, Greek iota/chi) which
# are normalised before parsing; "]" and "0" are ambiguous (each is a
# garbled "I" or punctuation) and are disambiguated by the expected
# next chapter -- see parse_chapter_token.
CHAP_RE = re.compile(
    r"[C\u03f9\u039f](?:[H\u0397h][Uu]?|[Uu][H\u0397h]?)?[A\u0391a]"
    r"[P\u03a1pRr][T\u03a4t]?\w*\s+"
    r"([IVXLCDM\u0399\u03a7J1l\[\]0]{1,6})(?![A-Za-z\u0391-\u03a9])")
# Verse-note marker: capital "Ver." only. Lowercase "ver." is a citation.
# The token after "Ver." is captured whole (digits, Latin/Greek lookalikes,
# suffix letters) and resolved by resolve_verse(); a stray extra period
# ("Ver..25.") is tolerated.
VER_RE = re.compile(
    r"\bVer\.\s*\.?\s*([0-9A-Za-zΑ-Ωα-ωἀ-῾]+)")
# A "Ver. N reff." marker is a footnote label (cross-references for
# verse N), not a note: "reff." / "ref." right after the marker, followed
# by any punctuation or space ("reff.", "reff.;", "ref.,").
REFF_RE = re.compile(r"^\s*\.?\s*reff?\b")
# A footnote/citation marker: the verse number is followed at once by
# a comma or semicolon and a citation ("Ver. 8, chap. xiii. 10 only.",
# "Ver. 5; Col. i. 11.", "Ver. 16, 1 Cor. ii. 17..."). A real note
# follows the number with a period and its Greek lemma; the comma is
# only OCR variation for the period. Verified 2026-11-14: of 95
# "Ver. N," / "Ver. N;" markers in the 4 parsed files, exactly 10
# match this citation pattern and all 10 are footnotes, while the
# other 85 are real notes (Greek lemma or English exposition).
# Fold footnote markers into the current entry; they never start a
# row or reset the chapter (a spurious "Ver. 8" footnote once
# created a (2 Cor 10, 8) row, which then made the real "Ver. 2"
# reset the chapter to 11 and swallowed the whole of 2 Cor 10:2-18).
FOOTNOTE_CITE_RE = re.compile(
    r"^\s*[,;]\s*(?:"
    r"chap\.?s?\.?|ch\.|cf\."
    r"|[123]\s*[A-Z][a-z]+\."
    r"|[A-Z][a-z]{1,4}\.\s*[ivxlcdm\d]"
    r"|[ivxlcdm]{1,4}\.\s*\d"
    r"|Acts\s+[ivxlcdm\d]"
    r")", re.IGNORECASE)
# Cross-chapter range heading, e.g. "Ver. 26—xvi. 11." : a section heading,
# not a verse note; folded into the following note.
XRANGE_RE = re.compile(
    r"^\s*[—–-]\s*([ivxlcdmIVXLCDM]+)\.\s*(\d+)")
# Same-chapter range, e.g. "Ver. 1-3."
SRANGE_RE = re.compile(r"^\s*[-–—]\s*(\d+)")
# Section heading, e.g. "Vv. 1-12. An apologia ..."; folded into the next note.
VV_RE = re.compile(r"\bVv\.\s+\d")

ROMAN_VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s):
    total, prev = 0, 0
    for ch in reversed(s):
        v = ROMAN_VALS.get(ch)
        if v is None:
            return None
        if v < prev:
            total -= v
        else:
            total += v
        prev = v
    return total or None


def parse_chapter_token(tok, expected=None):
    """Roman numeral with OCR lookalikes: J/1/l/[ -> I, Greek iota/chi -> I/X.

    The "]" and "0" lookalikes are ambiguous: each is a garbled "I" or
    punctuation (a period/bracket). "CHAPTER II]." is ch. III (Titus 3)
    but "CHAPTER III]." is ch. III (1 Thess. 3); "Cuapter [1]0" is
    ch. III (2 Cor. 3) with the trailing 0 as the third I or the period.
    So enumerate the readings (each ambiguous char as "I" or dropped)
    and take the one that matches the expected next chapter (current
    chapter + 1); if none matches, fall back to the punctuation reading
    (both dropped), which preserves the heading's absolute value for
    unambiguous tokens."""
    base = (tok.replace("Ι", "I").replace("Χ", "X").replace("J", "I")
            .replace("1", "I").replace("l", "I").replace("[", "I"))
    cands = set()
    for rep_bracket in ("I", ""):
        for rep_zero in ("I", ""):
            s = base.replace("]", rep_bracket).replace("0", rep_zero)
            v = _roman_value_strict(s)
            if v is not None:
                cands.add(v)
    if expected is not None and expected in cands:
        return expected
    s = base.replace("]", "").replace("0", "")
    return _roman_value_strict(s)


def _roman_value_strict(s):
    if not s or not re.fullmatch(r"[IVXLCDM]+", s):
        return None
    v = roman_to_int(s)
    return v if v is not None and 1 <= v <= 66 else None


def _roman_value(tok):
    norm = (tok.replace("Ι", "I").replace("Χ", "X").replace("J", "I")
            .replace("1", "I").replace("l", "I").replace("[", "I")
            .replace("]", "I"))
    if not re.fullmatch(r"[IVXLCDM]+", norm):
        return None
    v = roman_to_int(norm)
    return v if v is not None and 1 <= v <= 66 else None


# The printed verse numbers are Arabic, but the OCR frequently renders
# them as Greek/Latin lookalikes: "10" -> "to", "11" -> "ti"/"I1"/"Ir",
# "9" -> "g", "16" -> "t6", "12" -> "ts", "51" -> "si". Each character
# maps to a digit.
LOOKALIKE = {
    "τ": "1", "Τ": "1", "ι": "1", "Ι": "1", "I": "1", "l": "1", "t": "1",
    "ο": "0", "Ο": "0", "o": "0", "O": "0", "ὸ": "0",
    "σ": "5", "ς": "2", "α": "1", "g": "9", "G": "9",
    "ὲ": "1", "έ": "1",
}
# No NT chapter has more than 80 verses (Luke 1); anything above that is
# a merged token ("Ver. 206.", "Ver. 2323.") or a footnote number.
MAX_VERSE = 80
# Sub-verse suffix letters: "6a"/"6b" (split verse), "6f" (v. 6 and
# following). Any other trailing letter is a lookalike digit, not a
# suffix: "1g" is v. 19 (g = 9), never v. 1.
SUFFIX_LETTERS = "abcf"
APPARATUS_RE = re.compile(
    r"^\s*\.?\s*(is wanting|is omitted|omitted|is not found|wanting in)\b")


def _sequence_or_skip(prev_verse, heading_changed, tok, log, book, chapter):
    """A token that does not resolve (number lost in OCR, e.g. 'Ver. τῷ',
    'Ver. Philip'): the notes run in verse order, so the next verse is
    prev+1 -- unless a chapter heading just intervened, in which case
    the number is genuinely unknown and the marker is skipped."""
    if heading_changed or not prev_verse:
        log.append(f"unresolved-verse-marker {book} ch{chapter} {tok!r} "
                   f"(prev={prev_verse}) skipped")
        return None
    log.append(f"verse-sequence-repair {book} ch{chapter} {tok!r} "
               f"-> {prev_verse + 1}")
    return (prev_verse + 1, "repaired")


def _repaired_value(verse, prev_verse, heading_changed, tok, log, book,
                    chapter):
    """Sanity-check a lookalike-repaired verse number against the running
    sequence. A repaired number that lands on the current verse is a
    repeated note (the caller appends it to the same row); a repaired
    number that lands BEFORE the running verse cannot be right -- the
    garbled digit is really a later verse, so take prev+1."""
    if heading_changed or not prev_verse:
        return (verse, "repaired")
    if verse >= prev_verse:
        return (verse, "repaired")
    log.append(f"verse-sequence-repair {book} ch{chapter} {tok!r} "
               f"-> {prev_verse + 1} (repaired {verse} < prev {prev_verse})")
    return (prev_verse + 1, "repaired")


def _prefix_repair(s, prev_verse, tok, log, book, chapter):
    """Merged token ("206", "2323", "115"): take the longest digit prefix
    that continues the sequence."""
    for k in range(len(s) - 1, 0, -1):
        p = int(s[:k])
        if prev_verse and prev_verse < p <= prev_verse + 3:
            log.append(f"verse-prefix-repair {book} ch{chapter} "
                       f"{tok!r} -> {p}")
            return (p, "repaired")
    return _sequence_or_skip(prev_verse, False, tok, log, book, chapter)


def _digit_string(tok):
    """The digit string a token represents (plain digits, or its
    lookalike-mapped digits), or None if it has no digit reading."""
    if tok.isdigit():
        return tok
    if tok and all(ch in LOOKALIKE or ch.isdigit() for ch in tok):
        mapped = "".join(LOOKALIKE.get(ch, ch) for ch in tok)
        if mapped.isdigit():
            return mapped
    return None


def _prefix_repair_bounded(ds, prev_verse, maxv, tok, log, book, chapter):
    """Longest digit prefix of ds that is a possible verse for this
    chapter and continues the sequence; None if there is none."""
    for k in range(len(ds) - 1, 0, -1):
        p = int(ds[:k])
        if p <= maxv and (not prev_verse or prev_verse < p <= prev_verse + 3):
            log.append(f"verse-prefix-repair {book} ch{chapter} "
                       f"{tok!r} -> {p}")
            return (p, "repaired")
    return None


def _resolve_verse_raw(tok, prev_verse, heading_changed, rest, log, book, chapter):
    """Resolve a raw token after 'Ver.' to (verse, kind) or None to skip
    the marker (fold its text into the current entry).

    kind is 'clean' (plain digits/roman: a verse reset may start a new
    chapter) or 'repaired' (lookalike/sequence repair: never triggers a
    chapter reset, so a garbled 'Ver. 10' can never push the chapter on).
    """
    # 1. Plain digits, optional single suffix letter in abcf ("6a", "10a",
    #    "6f"). A trailing letter outside abcf is NOT a suffix (see 3).
    m = re.fullmatch(r"([0-9]+)([abcf])?", tok)
    if m:
        verse = int(m.group(1))
        if 1 <= verse <= MAX_VERSE:
            return (verse, "clean")
        return _prefix_repair(str(verse), prev_verse, tok, log, book, chapter)
    # 2. Pure roman numerals. In this OCR a token of bare I's is really
    #    repeated Arabic 1s: "Ver. II." after v. 10 is v. 11, not roman 2.
    if re.fullmatch(r"[IVXLCDM]+", tok):
        if set(tok) <= {"I"}:
            n = len(tok)
            if heading_changed:
                return (n, "clean")
            if tok == "II" and prev_verse and prev_verse + 1 <= 11 <= prev_verse + 5:
                log.append(f"verse-strokes-repair {book} ch{chapter} "
                           f"{tok!r} -> 11")
                return (11, "repaired")
            if n <= 3 and n >= prev_verse:
                # n == prev_verse: a repeated note for the same verse
                # (the caller appends it); n > prev_verse: the next verse.
                return (n, "clean")
            return _sequence_or_skip(prev_verse, heading_changed, tok, log,
                                     book, chapter)
        verse = roman_to_int(tok)
        if verse is not None and 1 <= verse <= MAX_VERSE:
            return (verse, "clean")
        return _sequence_or_skip(prev_verse, heading_changed, tok, log,
                                 book, chapter)
    # 3. Lookalike mapping, every character must map ("to" -> 10,
    #    "1g" -> 19, "t6" -> 16, "ts" -> 12, "si" -> 51).
    if tok and all(ch in LOOKALIKE or ch.isdigit() for ch in tok):
        mapped = "".join(LOOKALIKE.get(ch, ch) for ch in tok)
        if mapped.isdigit():
            verse = int(mapped)
            if 1 <= verse <= MAX_VERSE:
                return _repaired_value(verse, prev_verse, heading_changed,
                                       tok, log, book, chapter)
            return _prefix_repair(mapped, prev_verse, tok, log, book, chapter)
    # 4. Leading digits followed by OCR junk ("3only", "2reft", "12ὥ"):
    #    the printed number is the leading digits.
    m = re.fullmatch(r"([0-9]+)\S+", tok)
    if m:
        verse = int(m.group(1))
        if 1 <= verse <= MAX_VERSE:
            return (verse, "clean")
        return _prefix_repair(str(verse), prev_verse, tok, log, book, chapter)
    return _sequence_or_skip(prev_verse, heading_changed, tok, log,
                             book, chapter)


def resolve_verse(tok, prev_verse, heading_changed, rest, log, book, chapter):
    """Resolve a verse token, then reject any verse number the chapter
    cannot contain (see VERSE_COUNTS). A number above the chapter's
    verse count is a misread -- a merged token ("Ver. 42" = v. 4 plus a
    superscript footnote number) or a wrong lookalike ("Ver. σι" = 51
    in a 24-verse chapter) -- so repair it from the digit prefix or the
    sequence instead of inventing an impossible verse. If even prev+1
    exceeds the chapter, the marker is a footnote, not a note: skip it
    (its text is folded into the current entry by the caller)."""
    r = _resolve_verse_raw(tok, prev_verse, heading_changed, rest, log,
                           book, chapter)
    if r is None:
        return None
    verse, kind = r
    maxv = _max_verse(book, chapter)
    if verse <= maxv:
        return r
    ds = _digit_string(tok)
    if ds:
        pr = _prefix_repair_bounded(ds, prev_verse, maxv, tok, log, book,
                                    chapter)
        if pr is not None:
            return pr
    if prev_verse and prev_verse + 1 > maxv:
        log.append(f"verse-over-max-skipped {book} ch{chapter} {tok!r} "
                   f"-> {verse} (max {maxv}, prev {prev_verse})")
        return None
    return _sequence_or_skip(prev_verse, heading_changed, tok, log, book,
                             chapter)


def is_header_line(line):
    """Running headers / page furniture to drop from entry text."""
    s = line.strip()
    if not s:
        return False
    if re.fullmatch(r"\d{1,4}", s):
        return True
    if "Digitized by the Internet Archive" in s or "archive.org/details" in s:
        return True
    if len(s) < 75 and ("KATA " in s or "ΠΡΟΣ " in s or "ΕΥΑΓΓΕΛΙΟΝ" in s
                        or "ΑΠΟΚΑΛ" in s):
        return True
    if len(s) < 75 and re.match(
            r"^(THE GOSPEL|THE EPISTLE|INTRODUCTION|VOL\.)\b", s) \
            and (s.isupper() or re.search(r"\d+\s*$", s)):
        return True
    if re.fullmatch(r"[^\w\s]{1,12}", s):
        return True
    # A line with no letters at all (page furniture / OCR junk).
    if not re.search(r"[A-Za-zΑ-Ωα-ω]", s) and len(s) < 30:
        return True
    return False


def clean_entry_text(chunks, log, book, chapter, verse):
    """Join line chunks into the entry text.

    chunks: list of strings, one per source line ("" marks a blank line).
    Dehyphenates line-break splits, drops unrecoverable Greek tokens
    (Greek letter mixed with a digit), collapses whitespace.
    """
    text = "\n".join(chunks)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    # Drop unrecoverable Greek tokens: a token containing both a Greek
    # letter and a digit is OCR mush, not a word. Log each distinct one.
    dropped = []

    def _drop(m):
        tok = m.group(0)
        dropped.append(tok)
        return ""

    text = re.sub(r"\S*[Α-Ωα-ωἀ-῾]+[0-9][\S]*|\S*[0-9][Α-Ωα-ωἀ-῾]+[\S]*",
                  _drop, text)
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = re.sub(r"\n", " ", text)
    text = re.sub(r" {2,}", " ", text).strip()
    # Lone angle brackets are OCR junk, not HTML tags (e.g. "<A sign");
    # strip them so no entry carries anything tag-like.
    if "<" in text or ">" in text:
        log.append(f"angle-brackets-stripped {book} {chapter}:{verse}")
        text = text.replace("<", "").replace(">", "")
    for tok in sorted(set(dropped)):
        log.append(f"greek-drop {book} {chapter}:{verse} {tok!r}")
    return text


def parse_book(lines, book, start, end, log):
    """Parse one book's commentary lines into entries.

    Returns list of (book, sc, sv, ec, ev, text, header_note).
    """
    max_chapter = CHAPTER_COUNTS[book]
    entries = []
    chapter = 1
    prev_verse = 0
    heading_changed = False
    seen_chapter_heading = False  # first real CHAPTER heading of the book
    pending_head_idx = None  # index in pending of the last section heading
    first_row_done = False  # first verse-note row of the book created
    cur = None          # (sc, sv, ec, ev)
    cur_marker_verse = None  # verse of the Ver marker that opened cur; the
                             # entry's range start (cur[1]) may be extended back to a
                             # pending 'Vv. A-B' section start, but same-verse
                             # continuations belong to the marker verse, not the
                             # extended start.
    cur_chunks = []     # text chunks for current entry
    pending = []        # heading text folded into the next entry
    in_pending = False  # text after a section heading, before next Ver.
    in_reff = False     # inside a "Ver. N reff." footnote block
    reff_folded = 0
    pending_vv = []     # (chapter, start, chunk) of pending "Vv. A-B"
                        # section headings, for the §4.4 start extension
    bmap = dict(FORCED_BOUNDARIES.get(book, []))  # line idx -> chapter
    cur_boundary = False  # current entry pre-created at a forced boundary
    in_preamble = False   # forced-boundary preamble: drop majority-Greek
                          # lines (printed Greek text + apparatus)

    def flush():
        nonlocal cur, cur_chunks, cur_marker_verse
        if cur is None:
            return
        text = clean_entry_text(cur_chunks, log, book, cur[0], cur[1])
        if text:
            entries.append((book, cur[0], cur[1], cur[2], cur[3], text, ""))
        else:
            log.append(f"empty-text {book} {cur[0]}:{cur[1]}")
        cur = None
        cur_marker_verse = None
        cur_chunks = []

    def route(seg):
        """Route a text segment to the current entry, the pending heading
        buffer, or (inside a reff. footnote block) the current entry."""
        if in_reff and cur is not None:
            cur_chunks.append(seg)
        elif in_pending or cur is None:
            pending.append(seg)
        else:
            cur_chunks.append(seg)

    i = start
    while i < end:
        if i in bmap:
            # Forced chapter boundary: the new chapter's own content
            # starts here. Fold pending (the old chapter's trailing
            # section text) into the current entry, dropping
            # majority-Greek lines (the printed Greek text block
            # interleaved in it), then start the new chapter with a
            # pre-created verse-1 entry so the chapter's opening
            # sections (which carry no "Ver. 1" marker) are kept and
            # reachable.
            new_chapter = bmap[i]
            if cur is not None:
                kept = [s for s in pending if not _greek_majority(s)]
                if len(kept) < len(pending):
                    log.append(f"boundary-greek-dropped {book} "
                               f"{len(pending) - len(kept)} chunks before "
                               f"ch{new_chapter}")
                cur_chunks.extend(kept)
                pending = []
                pending_vv.clear()
            elif pending:
                log.append(f"boundary-pending-dropped {book} "
                           f"{len(pending)} chunks before ch{new_chapter}")
                pending.clear()
                pending_vv.clear()
            flush()
            chapter = new_chapter
            heading_changed = False
            prev_verse = 1
            first_row_done = True
            seen_chapter_heading = True
            pending_head_idx = None
            cur = (chapter, 1, chapter, 1)
            cur_marker_verse = 1
            cur_chunks = []
            cur_boundary = True
            in_preamble = True
            in_pending = False
            in_reff = False
            log.append(f"forced-boundary {book} ch{new_chapter} at line {i}")
        raw = lines[i]
        i += 1
        if is_header_line(raw):
            continue
        line = raw.rstrip()
        if not line.strip():
            route("")
            continue
        # In a forced-boundary preamble, drop majority-Greek lines
        # (the printed Greek text + apparatus) that carry no marker.
        # Lines with a Ver./CHAPTER/Vv. marker are never dropped.
        if in_preamble and not (VER_RE.search(line) or CHAP_RE.search(line)
                                or VV_RE.search(line)) \
                and _greek_majority(line):
            log.append(f"preamble-greek-dropped {book} ch{chapter}: "
                       f"{line.strip()[:80]!r}")
            continue
        # A line inside a "Ver. N reff." footnote block with no new Ver.
        # marker is footnote continuation: keep it with the current
        # entry and do NOT let footnote citations ("CHAPTER III" etc.)
        # masquerade as section headings.
        if in_reff and not VER_RE.search(line):
            route(line)
            continue
        # Walk the token matches in this line in position order.
        matches = []
        for m in CHAP_RE.finditer(line):
            matches.append((m.start(), "chap", m))
        for m in VER_RE.finditer(line):
            matches.append((m.start(), "ver", m))
        for m in VV_RE.finditer(line):
            matches.append((m.start(), "vv", m))
        matches.sort(key=lambda t: t[0])
        pos = 0
        for (mpos, kind, m) in matches:
            seg = line[pos:mpos]
            if seg:
                route(seg)
            if kind == "chap":
                in_reff = False
                in_preamble = False
                val = parse_chapter_token(m.group(1), expected=chapter + 1)
                if val is not None and val <= max_chapter:
                    # Headings are absolute: a "CHAPTER IV" corrects the
                    # counter (a garbled verse number must never push
                    # the chapter past a printed heading).
                    chapter = val
                    heading_changed = True
                elif val is not None:
                    log.append(f"chapter-heading-capped {book} "
                               f"heading {val} > {max_chapter} chapters")
                # First real chapter heading of the book: the pending
                # buffer holds the printed Greek text block and its
                # apparatus footnotes (and, for Philemon, the
                # introduction) that precede the commentary proper.
                # Drop them; the heading and the section summary that
                # follow are the entry's first paragraph. (Before this
                # fix the Greek text + footnotes polluted the first
                # rows of Mark, Luke, 2 Thessalonians, Philemon, Jude.)
                if (not seen_chapter_heading and val is not None
                        and val <= max_chapter):
                    seen_chapter_heading = True
                    if pending:
                        log.append(f"pre-heading-dropped {book} "
                                   f"{len(pending)} chunks before first "
                                   f"chapter heading")
                        pending.clear()
                        pending_vv.clear()
                # Heading text (and what follows until the next Ver.)
                # belongs with the next verse note.
                in_pending = True
                pending_head_idx = len(pending)
                pending.append(m.group(0))
                pos = m.end()
            elif kind == "vv":
                in_reff = False
                # A "Vv. 1-2" section heading when the current chapter is
                # essentially complete (prev_verse near its canonical
                # verse count) and no chapter heading intervened means
                # the next chapter has begun without a CHAPTER heading
                # (Revelation 12: no heading at all, first note "Ver. 3").
                # Sections run in verse order, so a 1-2 heading cannot
                # appear mid-chapter; and a heading that IS present sets
                # heading_changed, so this never fires for a headed
                # chapter start.
                vv_m = re.match(r"Vv\.\s+(\d+)", line[mpos:])
                if (vv_m and int(vv_m.group(1)) <= 2
                        and not heading_changed and prev_verse
                        and prev_verse >= _max_verse(book, chapter) - 2
                        and chapter < max_chapter):
                    log.append(f"vv-chapter-boundary {book} "
                               f"{chapter}->{chapter + 1} "
                               f"at Vv. {vv_m.group(1)}")
                    chapter += 1
                    heading_changed = True
                # §4.4 Vv-extension: remember a genuine "Vv. A-B" section
                # heading (heading position only -- an inline "Vv."
                # cross-reference inside prose is not a section start),
                # so the next new row can extend its start verse back
                # to the section's start verse.
                if vv_m:
                    vv_start = int(vv_m.group(1))
                    pre = CHAP_RE.sub("", line[:mpos])
                    pre = re.sub(r"\(\d+\)", "", pre)
                    if (1 <= vv_start <= _max_verse(book, chapter)
                            and not re.search(r"[A-Za-zΑ-Ωα-ω]{2,}", pre)):
                        pending_vv.append((chapter, vv_start, line[mpos:]))
                    else:
                        log.append(f"vv-heading-ignored {book} ch{chapter} "
                                   f"Vv. {vv_start} "
                                   f"{line[mpos:].strip()[:60]!r}")
                in_pending = True
                pending_head_idx = len(pending)
                pending.append(line[mpos:])
                pos = len(line)
                break
            else:  # ver marker
                tok = m.group(1)
                rest = line[m.end():]
                # Footnote label "Ver. N reff." (cross-references for
                # verse N): NOT a note. Fold its text into the current
                # entry; never start a row, never reset the chapter.
                if REFF_RE.match(rest):
                    in_reff = True
                    reff_folded += 1
                    (cur_chunks if cur is not None else pending).append(
                        line[mpos:])
                    pos = len(line)
                    break
                # Footnote/citation marker ("Ver. 8, chap. xiii. 10
                # only."): NOT a note. Fold into the current entry;
                # never start a row, never reset the chapter.
                if FOOTNOTE_CITE_RE.match(rest):
                    in_reff = True
                    log.append(f"footnote-marker-folded {book} ch{chapter} "
                               f"ver {tok!r} into {prev_verse}")
                    (cur_chunks if cur is not None else pending).append(
                        line[mpos:])
                    pos = len(line)
                    break
                # Mid-sentence cross-reference ("Ver. 11 simi-."): the
                # text after the marker is a hyphenated word fragment,
                # never a lemma or a complete word, so this is a
                # citation inside the current note, not a note start.
                # Folding it matters: a spurious high verse number
                # here swallows the following real notes via
                # backward-fold (in run 1, 1 Cor 15:5-8 were folded
                # into a premature (15,11) row and (15,12)/(15,13)
                # were repairs of the 15:9/15:10 notes).
                if re.match(r"^\s*\.?\s*[A-Za-z]+-\.?\s*$", rest):
                    log.append(f"crossref-folded {book} ch{chapter} "
                               f"ver {tok!r}")
                    route(line[mpos:])
                    pos = len(line)
                    break
                in_reff = False
                # Cross-chapter range heading ("Ver. 26—xvi. 11.") or a
                # Ver. marker immediately followed on the same line by a
                # chapter heading ("Ver. 17-CHAPTER III. Ver. 13."): a
                # section heading, not a note; fold into the next entry.
                xr = XRANGE_RE.match(rest)
                chap_ahead = CHAP_RE.search(rest)
                ver_ahead = VER_RE.search(rest)
                if xr or (chap_ahead and chap_ahead.start() <= 12 and
                          (ver_ahead is None
                           or chap_ahead.start() < ver_ahead.start())):
                    in_pending = True
                    pending_head_idx = len(pending)
                    pending.append(line[mpos:])
                    pos = len(line)
                    break
                resolved = resolve_verse(tok, prev_verse, heading_changed,
                                         rest, log, book, chapter)
                if resolved is None:
                    # Unresolvable marker: fold its text into the
                    # current entry (or pending) rather than inventing
                    # a verse number.
                    route(line[mpos:])
                    pos = len(line)
                    break
                verse, kind_v = resolved
                # Same-chapter range, e.g. "Ver. 1-3." (clamped to the
                # chapter's verse count -- a range end above it is a
                # misread, not a real verse).
                end_verse = verse
                sr = SRANGE_RE.match(rest)
                if sr and int(sr.group(1)) > verse:
                    end_verse = min(int(sr.group(1)),
                                    _max_verse(book, chapter))
                # Textual-apparatus note ("Ver. 44 is wanting in ...")
                # that jumps far ahead of the running verse: it is a
                # manuscript note about that verse, not the next note
                # in sequence; keep it with the current entry so the
                # following real note does not look like a chapter reset.
                # (Clear in_pending: this note's body lines belong with
                # the current entry, not with the pending heading.)
                if (not heading_changed and cur is not None
                        and verse > prev_verse + 5
                        and APPARATUS_RE.match(rest)):
                    log.append(f"apparatus-folded {book} ch{chapter} "
                               f"ver {verse} into {prev_verse}")
                    cur_chunks.append(line[mpos:])
                    in_pending = False
                    pos = len(line)
                    break
                # Chapter reset: verse numbers restart at a new chapter.
                # Only a cleanly read 1 or 2 may trigger this; a repaired
                # (garbled) number never may, and neither may a clean
                # backward number that is not a chapter start -- those
                # are footnote/citation markers ("Ver. 5; Col. i. 11")
                # that used to push the chapter on too early. A genuine
                # chapter start is carried by its CHAPTER heading; the
                # reset is only the backup for a missed heading, and a
                # chapter genuinely starts at v. 1 (or v. 2 when v. 1
                # has no individual note).
                if (kind_v == "clean" and verse < prev_verse
                        and not heading_changed):
                    if verse <= 2 and chapter < max_chapter:
                        log.append(f"chapter-reset {book} "
                                   f"{chapter}->{chapter + 1} at ver {verse}")
                        chapter += 1
                    else:
                        # (Clear in_pending: this folded note's body
                        # lines belong with the current entry, not with
                        # the pending heading -- otherwise the body
                        # leaks into the next entry, as Revelation 12's
                        # notes leaked into the Revelation 13:1 row.)
                        log.append(f"backward-fold {book} ch{chapter} "
                                   f"ver {verse} into {prev_verse}")
                        cur_chunks.append(line[mpos:])
                        in_pending = False
                        pos = len(line)
                        break
                # Same verse as the current entry (and no chapter change):
                # continuation / apparatus note for that verse, not a
                # new row. A section heading such as "Ver. 1-14." that
                # opened the entry is really just this verse's note.
                # (Clear in_pending: this note's body lines belong with
                # the current entry, not with the pending heading.)
                if cur is not None and cur[0] == chapter and cur_marker_verse == verse \
                        and not heading_changed:
                    cur = (cur[0], cur[1], cur[2], cur_marker_verse)
                    cur_chunks.append(line[mpos:])
                    in_pending = False
                    cur_boundary = False
                    in_preamble = False
                    pos = len(line)
                    break
                # A boundary-pre-created row covers vv. 1..(verse-1):
                # extend its end verse so the verses it discusses are
                # reachable by lookup.
                if cur is not None and cur_boundary and cur[0] == chapter \
                        and verse > cur[1]:
                    cur = (cur[0], cur[1], cur[2], verse - 1)
                    log.append(f"boundary-row-extended {book} "
                               f"{cur[0]}:{cur[1]} end -> {verse - 1}")
                cur_boundary = False
                in_preamble = False
                # The row about to be flushed is the previous row for
                # the §4.4 overlap check (its end verse is final here:
                # the boundary extension above has already run).
                prev_row = cur
                flush()
                heading_changed = False
                prev_verse = verse
                cur = (chapter, verse, chapter, end_verse)
                cur_marker_verse = verse
                # First row of a book with no CHAPTER heading seen
                # (single-chapter books: Philemon, Jude): pending holds
                # pre-commentary matter ahead of the last section
                # heading -- the introduction (Philemon) or the printed
                # Greek text + apparatus footnotes (Jude). Drop it,
                # keeping the section heading itself. If no section
                # heading was seen at all, drop the whole buffer.
                if not first_row_done:
                    first_row_done = True
                    if not seen_chapter_heading:
                        if pending_head_idx is None:
                            if pending:
                                log.append(f"pre-heading-dropped {book} "
                                           f"{len(pending)} chunks before "
                                           f"first note")
                                pending.clear()
                        elif pending_head_idx > 0:
                            log.append(f"pre-heading-dropped {book} "
                                       f"{pending_head_idx} chunks before "
                                       f"last section heading")
                            del pending[:pending_head_idx]
                # §4.4 Vv-extension: this row carries the pending
                # "Vv. A-B" section text, so extend its start verse back
                # to the section's start when that does not overlap the
                # previous row (same chapter, section start <= previous
                # row's end verse). Stale starts (chunk dropped by the
                # first-row trim above, or from another chapter) are
                # ignored; the earliest non-overlapping start wins.
                for (vvc, vvs, vvchunk) in sorted(
                        [t for t in pending_vv
                         if t[2] in pending and t[0] == chapter],
                        key=lambda t: t[1]):
                    if prev_row is not None and prev_row[2] == chapter \
                            and vvs <= prev_row[3]:
                        log.append(f"vv-extend-skipped-overlap {book} "
                                   f"ch{chapter} Vv. {vvs} <= prev end "
                                   f"{prev_row[2]}:{prev_row[3]}")
                        continue
                    if vvs < verse:
                        log.append(f"vv-extended {book} ch{chapter} "
                                   f"row start {verse} -> {vvs}")
                        cur = (chapter, vvs, chapter, end_verse)
                    break
                pending_vv.clear()
                cur_chunks = pending + [line[mpos:]]
                pending = []
                in_pending = False
                pos = len(line)
                break
        else:
            seg = line[pos:]
            if seg:
                route(seg)
            continue
        # A match consumed the rest of the line (break out of the loop).
        tail = line[pos:]
        if tail:
            route(tail)
    flush()
    if reff_folded:
        log.append(f"reff-footnotes-folded {book}: {reff_folded}")
    # Any pending heading text with no following note is dropped, not
    # invented into a row; log it if substantial.
    if pending:
        txt = " ".join(pending).strip()
        if len(txt) > 40:
            log.append(f"trailing-heading-dropped {book} ch{chapter}: "
                       f"{txt[:120]!r}")
    return entries


def main():
    log = []
    all_entries = []
    per_book = {}
    for fname, books in FILES:
        path = RAW_DIR / fname
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        # Truncate at back matter (library card pocket / colophon).
        end_all = len(lines)
        last_anchor = books[-1][1]
        for j in range(last_anchor, len(lines)):
            if BACK_MATTER.search(lines[j]):
                end_all = j
                break
        for bi, (book, anchor, sec_end) in enumerate(books):
            end = sec_end if sec_end is not None else end_all
            entries = parse_book(lines, book, anchor, end, log)
            per_book[book] = len(entries)
            all_entries.extend(entries)
            print(f"[{fname} :: {book}] {len(entries)} entries", flush=True)
    # One row per (book, chapter, verse): if the same verse got two rows
    # (a section-heading entry plus the verse's own note, or a footnote
    # marker plus the real note), concatenate their texts in file order
    # and keep the widest range. Nothing is dropped; the merge is logged.
    merged = {}
    order = []
    n_merged = 0
    for e in all_entries:
        key = (e[0], e[1], e[2])
        if key in merged:
            old = merged[key]
            end = max((old[3], old[4]), (e[3], e[4]))
            merged[key] = (old[0], old[1], old[2], end[0], end[1],
                           old[5] + "\n\n" + e[5], "")
            n_merged += 1
            log.append(f"merged-duplicate {key[0]} {key[1]}:{key[2]} "
                       f"+{len(e[5])} chars")
        else:
            merged[key] = e
            order.append(key)
    all_entries = [merged[k] for k in order]
    print(f"merged {n_merged} duplicate rows", flush=True)
    STAGING_DB.parent.mkdir(parents=True, exist_ok=True)
    if STAGING_DB.exists():
        STAGING_DB.unlink()
    conn = sqlite3.connect(str(STAGING_DB))
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE commentaries (id INTEGER PRIMARY KEY, "
        "source_id TEXT NOT NULL, book TEXT NOT NULL, "
        "book_order INTEGER NOT NULL, start_chapter INTEGER NOT NULL, "
        "start_verse INTEGER NOT NULL, end_chapter INTEGER NOT NULL, "
        "end_verse INTEGER NOT NULL, text TEXT NOT NULL)")
    cur.execute(
        "CREATE INDEX idx_commentaries_lookup ON commentaries"
        "(source_id, book_order, start_chapter, start_verse)")
    for (book, sc, sv, ec, ev, text, _h) in all_entries:
        cur.execute(
            "INSERT INTO commentaries (source_id, book, book_order, "
            "start_chapter, start_verse, end_chapter, end_verse, text) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev, text))
    conn.commit()
    cur.execute("PRAGMA integrity_check")
    print("integrity_check:", cur.fetchone()[0], flush=True)
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT book) FROM commentaries")
    print("rows, distinct books:", cur.fetchone(), flush=True)
    conn.close()
    print("TOTAL:", len(all_entries), flush=True)
    (PROJ / "data" / "staging" / "egt_vol2_rows.json").write_text(
        json.dumps(
            [{"book": b, "sc": sc, "sv": sv, "ec": ec, "ev": ev}
             for (b, sc, sv, ec, ev, _t, _h) in all_entries],
            indent=1), encoding="utf-8")
    LOG_PATH.write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"log: {LOG_PATH} ({len(log)} lines)", flush=True)
    for book, n in per_book.items():
        print(f"  {book}: {n}", flush=True)


if __name__ == "__main__":
    main()
