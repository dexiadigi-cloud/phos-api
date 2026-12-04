#!/usr/bin/env python3
"""Parse J. C. Ryle, Expository Thoughts on the Gospels (7 vols.,
1856-1860; IA / Google _djvu.txt scans) into the Phos staging SQLite
db data/staging/direct10_ryle.db.

Granularity: one row per expository passage, headed in the source by a
standalone line such as "MATTHEW I. 1-17." / "JOHN I. 14." (scripture
text, then exposition, then -- in the Luke and John volumes -- a
"Notes." section, all included in the passage row). Follows the
parse_v2_calvin.py pattern: stdlib only, canonical BOOK_ORDER 1..66,
front/back matter excluded, section titles folded into the text as the
first paragraph.

Heading detection has to survive three kinds of djvu damage, because
the scans also contain contents listings, running page headers
("JOHN, CHAP. I. 5", "Luke xxiv. 51.") and "Notes." repeats of the
same reference:
  - the book name is OCR-mangled as often as not ("MAEK" for MARK,
    "UJKE"/"LUKB"/"LTJKE" for LUKE), so it is matched by Levenshtein
    distance <= 2 against the expected book, never by exact spelling;
  - chapter numerals are mangled ("LUKE m." = III, "LUKE nx." = III,
    "LUKE Xn." = XII or XIX, "JOHN YI." = VI, "LUKE XIX." = IX when
    the chapter is 9) and are resolved by deterministic token
    variants, never by edit distance on the numeral itself;
  - some headers are split across lines ("MAEK I." / "-20.",
    "MATTHEW VI. 1-" / "8.") and are recovered by joining a bare
    header with the lone number / range on the following lines.
Guards that keep contents entries and running headers out:
  - the line must contain nothing but the reference;
  - the passage must be followed within 6 nonblank lines by verse
    text (a line starting with a verse number), and the first verse
    number must agree with the passage's start verse (after OCR
    correction) -- the verse text is ground truth when the header's
    start verse is garbled;
  - passages must tile each chapter in order. A header whose start
    verse is ahead of the expected verse is accepted with a gap
    warning (its text sits in the previous row); a header whose range
    reaches past the expected verse while its start is behind it is
    accepted as a correction (the previous header's end verse was
    over-read, e.g. "JOHN X. 19-39." for 19-30, and the previous row
    is truncated by the tiling). Pure duplicates are skipped.
Verse numbers in headers are OCR-cleaned (digit confusions such as
"84" for 34, "60" for 50, "163" for 63 are corrected against the
tiling and the verse text); end verses are derived from the tiling,
not trusted from the header.

Both Luke volumes are parsed and counted: vol. I (1858 Google scan)
covers Luke 1-10, vol. II (1856 Google scan) covers Luke 11-24.
Front matter (title pages, prefaces, contents, advertisements) and
back matter (publishers' ads, library stamps, scan garbage) are
excluded: rows start at the first passage heading and the last row of
each volume is cut at the first back-matter marker (or the last
English-prose line). Stdlib only.
"""
import re
import sqlite3
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "ryle-gospels"
STAGING_DB = PROJ / "data" / "staging" / "direct10_ryle.db"
SOURCE_ID = "ryle"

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

# KJV chapter verse counts.
VERSES = {
    "Matthew": [25, 23, 17, 25, 48, 34, 29, 34, 38, 42, 30, 50, 58, 36,
                39, 28, 27, 35, 30, 34, 46, 46, 39, 51, 46, 75, 66, 20],
    "Mark": [45, 28, 35, 41, 43, 56, 37, 38, 50, 52, 33, 44, 37, 72, 47,
             20],
    "Luke": [80, 52, 38, 44, 39, 49, 50, 56, 62, 42, 54, 59, 35, 35, 32,
             31, 37, 43, 48, 47, 38, 71, 56, 53],
    "John": [51, 25, 36, 54, 47, 71, 53, 59, 41, 42, 50, 50, 38, 31, 27,
             33, 26, 40, 42, 31, 25],
}

# (file, book, first chapter, last chapter)
VOLUMES = [
    ("expositorythough01ryle_djvu.txt", "Matthew", 1, 28),
    ("expositorythough02ryle_djvu.txt", "Mark", 1, 16),
    ("expositorythoug08rylegoog_djvu.txt", "Luke", 1, 10),
    ("expositorythoug05rylegoog_djvu.txt", "Luke", 11, 24),
    ("expositorythough05ryle_djvu.txt", "John", 1, 6),
    ("expositorythough06ryle_djvu.txt", "John", 7, 12),
    ("expositorythough07ryle_djvu.txt", "John", 13, 21),
]

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII",
         8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII", 13: "XIII",
         14: "XIV", 15: "XV", 16: "XVI", 17: "XVII", 18: "XVIII",
         19: "XIX", 20: "XX", 21: "XXI", 22: "XXII", 23: "XXIII",
         24: "XXIV", 25: "XXV", 26: "XXVI", 27: "XXVII", 28: "XXVIII"}

NUM_SV = r"([0-9A-Za-z\u00bb\u00a3]+)"
NUM_EV = r"([0-9A-Za-z\u00bb\u005e\u00a3]+)"
HEADER = re.compile(
    r"^([A-Za-z]{3,8})[\"\',.]?\s+([A-Za-z0-9\u03a0\u03a7\u0399]+)"
    r"(?:\s+([A-Za-z\u03a0\u03a7\u0399]+))?\.?\s*"
    + NUM_SV + r"\s*(?:[^0-9A-Za-z\s]+?\s*" + NUM_EV + r")?\.?\s*$")
# Bare header: book + chapter numeral, no verse numbers ("MAEK I.").
BARE_HEADER = re.compile(
    r"^([A-Za-z]{3,8})[\"\',.]?\s+([A-Za-z0-9\u03a0\u03a7\u0399]+)"
    r"(?:\s+([A-Za-z\u03a0\u03a7\u0399]+))?\.?\s*$")
# Header whose range is cut off by a line break ("MATTHEW VI. 1-").
DASH_HEADER = re.compile(
    r"^([A-Za-z]{3,8})[\"\',.]?\s+([A-Za-z0-9\u03a0\u03a7\u0399]+)"
    r"(?:\s+([A-Za-z\u03a0\u03a7\u0399]+))?\.?\s*"
    r"(\d+[A-Za-z]?)\s*[-–—]\s*$")
LONE_NUMBER = re.compile(r"^[-–—]?\s*(\d+)\s*\.?\s*$")
LONE_RANGE = re.compile(
    r"^(\d+[A-Za-z]?)\s*[-–—.]+?\s*(\d+[A-Za-z]?)\s*\.?\s*$")
VERSE_TEXT = re.compile(r"^(?:[A-Za-z]\s+)?\d{1,3}\s+\S")
BACK_MARK = re.compile(
    r"^(UNIVERSITY OF|Date Due|Return to desk|PLEASE DO NOT REMOVE|"
    r"ADVERTISEMENT|THIS BOOK IS DUE|AN INITIAL FINE|STAMPED BELOW|"
    r"WHAT IS WANTED|YOUNG MEN EXHORTED|STEAM PRESS)", re.I)
END_MARK = re.compile(
    r"^(Tracts and other Works|A CATALOGUE|END OF VOL|"
    r"530 BROADWAY|ROBERT CARTER|ALPHABETICAL INDEX|"
    r"In leaving the Gospel of St\. Luke)", re.I)


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def roman_val(tok):
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    if not tok or any(c not in vals for c in tok):
        return None
    tot, prev = 0, 0
    for c in reversed(tok):
        v = vals[c]
        tot = tot - v if v < prev else tot + v
        prev = max(prev, v)
    return tot


def lev(a, b):
    """Levenshtein distance (small strings only)."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > 3:
        return 4
    prev = list(range(lb + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[lb]


def book_matches(tok, book):
    """OCR-mangled book name: mostly-caps alpha token within
    Levenshtein distance 3 of the expected book name. The caps gate
    is load-bearing: without it any 4-letter word ("from", "taught")
    is within 3 edits of MARK/LUKE/JOHN and prose lines match as
    headers."""
    t = tok.upper()
    up = sum(1 for c in tok if c.isupper())
    return (t.isalpha() and 3 <= len(t) <= 8 and up >= 3
            and up >= 0.6 * len(tok) and lev(t, book.upper()) <= 3)


# Multi-character OCR merges in chapter numerals, longest first.
# "m" is III with its strokes merged, "n" is II, "in"/"ni" is III,
# "vin" is VIII, "xn" is XII (or XIX -- both are offered as
# candidates and the tiling picks the one that fits).
NUMERAL_ALIASES = (("VIN", "VIII"), ("XRA", "XIII"), ("VN", "VII"),
                   ("VM", "VIII"), ("IN", "III"), ("NI", "III"),
                   ("RA", "III"), ("NX", "III"), ("M", "III"),
                   ("N", "II"))
WHOLE_TOKEN_ALIASES = {"NX": "III", "XN": "XIX"}


def token_variants(tok):
    t = tok.upper().strip().rstrip(".,;:")
    out = {t}
    if t in WHOLE_TOKEN_ALIASES:
        out.add(WHOLE_TOKEN_ALIASES[t])
    # Alias substitutions, longest first, one application each.
    for old, new in NUMERAL_ALIASES:
        if old in t:
            out.add(t.replace(old, new, 1))
    subs = (("1", "I"), ("\u03a0", "II"), ("\u03a7", "X"),
            ("\u0399", "I"), ("L", "I"),
            ("T", "I"), ("Y", "V"), ("O", "C"), ("E", "C"),
            ("H", "I"), ("H", "II"), ("R", "I"), ("T", "X"))
    base = list(out)
    for cand in base:
        comp = cand
        for old, new in subs:
            comp = comp.replace(old, new)
        out.add(comp)
        for old, new in subs:
            out.add(cand.replace(old, new))
    s = t
    while s and s[0] not in "IVXLCDM":
        s = s[1:]
    out.add(s)
    if t.endswith("M"):
        out.add(t[:-1] + "III")
    out.add(t.replace("M", "III"))
    return {v for v in out if v}


def token_matches(tok, n):
    if any(roman_val(v) == n for v in token_variants(tok)):
        return True
    # A stray leading X: "XIX" for chapter 9.
    t = tok.upper().strip().rstrip(".,;:")
    if t.startswith("X") and len(t) > 1:
        return any(roman_val(v) == n for v in token_variants(t[1:]))
    return False


def clean_number(tok):
    """OCR verse number -> int, or None. Letter forms: I -> 1, O -> 0,
    S -> 3 (as in "IS" = 13), T -> 7, Z -> 2, B -> 8, G -> 9."""
    if tok is None:
        return None
    t = tok.strip().rstrip(".").rstrip(",")
    if not t:
        return None
    if t.startswith("^"):
        t = "4" + t[1:]
    t = t.replace("^", "").replace("\u00bb", "9").replace("\u00a3", "")
    if not t:
        return None
    if t.isdigit():
        return int(t)
    m = {"I": "1", "i": "1", "l": "1", "|": "1", "O": "0", "o": "0",
         "S": "3", "s": "3", "T": "7", "Z": "2", "z": "2", "B": "8",
         "G": "9", "a": "8"}
    t2 = "".join(m.get(c, c) for c in t)
    return int(t2) if t2.isdigit() else None


# Single-digit OCR confusions (bidirectional): each digit maps to the
# digits it is commonly misread as.
DIGIT_CONFUSIONS = {
    "8": {"3", "9"}, "3": {"8", "5"}, "6": {"5", "0"}, "5": {"6", "3"},
    "0": {"6"}, "9": {"8", "4"}, "7": {"1", "2"}, "1": {"7"},
    "4": {"9"}, "2": {"7"},
}


def _one_confusion(raw, target):
    """True if `target` equals `raw` after one single-digit confusion
    substitution (or `raw` is None / already equal)."""
    if raw is None:
        return False
    if raw == target:
        return True
    s = str(raw)
    t = str(target)
    if len(s) != len(t):
        return False
    for i, c in enumerate(s):
        if c in DIGIT_CONFUSIONS and t[i] in DIGIT_CONFUSIONS[c]:
            if s[:i] + t[i] + s[i + 1:] == t:
                return True
    return False


def confusion_variants(n):
    """All ints one single-digit OCR confusion away from n."""
    out = set()
    s = str(n)
    for i, c in enumerate(s):
        for alt in DIGIT_CONFUSIONS.get(c, ()):
            out.add(int(s[:i] + alt + s[i + 1:]))
    return out


def correct_start(raw_sv, expected):
    """Return `expected` if the parsed start verse equals it or is one
    single-digit OCR confusion away, else None."""
    if raw_sv is None:
        return None
    return expected if _one_confusion(raw_sv, expected) else None


def correct_end(raw_ev, sv, ch_max):
    """Return a sane end verse for a header end number: the number
    itself, one confusion away, or with a stray leading digit
    dropped ("163" for 63), within [sv, ch_max]; else None."""
    if raw_ev is None:
        return None
    if sv <= raw_ev <= ch_max:
        return raw_ev
    s = str(raw_ev)
    for i, c in enumerate(s):
        for alt in DIGIT_CONFUSIONS.get(c, ()): 
            cand = int(s[:i] + alt + s[i + 1:])
            if sv <= cand <= ch_max:
                return cand
    if len(s) == 3:
        cand = int(s[1:])
        if sv <= cand <= ch_max:
            return cand
    return None


def next_nonblank(lines, i, count):
    out = []
    j = i + 1
    while j < len(lines) and len(out) < count:
        s = norm(lines[j])
        if s:
            out.append(s)
        j += 1
    return out


def has_verse_text(lines, i):
    return any(VERSE_TEXT.match(s) for s in next_nonblank(lines, i, 8))


def first_verse_number(lines, i):
    """First verse number in the verse text after line i, or None."""
    for s in next_nonblank(lines, i, 8):
        m = re.match(r"^(?:[A-Za-z]\s+)?(\d{1,3})\s+\S", s)
        if m:
            return int(m.group(1))
    return None


JOINED_HEADER = re.compile(
    r"^([A-Za-z]{3,10})\.?\s*" + NUM_SV +
    r"\s*(?:[^0-9A-Za-z\s]+?\s*" + NUM_EV + r")?\.?\s*$")


LOOSE_HEADER = re.compile(
    r"^([A-Za-z]{3,8})[\"\',.]?\s+([^\s.]{1,8})\.?\s*(\d{1,3})\s*"
    r"[^0-9A-Za-z\s]+?\s*(\d{1,3})\.?\s*$")


def loose_header(lines, i, book):
    """Last-resort header parse for a chapter numeral the strict
    patterns cannot even tokenize ("MATTHEW XVJHI^I. 15-20.").
    Returns (chapter_token, sv_raw, ev_raw, i) or None. The caller
    only accepts it as the expected chapter on the tiling, so the
    unreadable numeral never has to resolve."""
    m = LOOSE_HEADER.match(norm(lines[i]))
    if not m or not book_matches(m.group(1), book):
        return None
    ch_tok = m.group(2)
    if sum(c in "IVXLCDM" for c in ch_tok.upper()) < 2:
        return None
    return ch_tok, int(m.group(3)), int(m.group(4)), i


def split_joined_header(lines, i, book, first_ch, last_ch):
    """Header with no space between book and chapter numeral
    ("LUKBVII. 1-10."). Returns (chapter_token, sv_raw, ev_raw, i)
    or None."""
    m = JOINED_HEADER.match(norm(lines[i]))
    if not m:
        return None
    tok, sv_tok, ev_tok = m.groups()
    best = None
    for k in range(3, len(tok)):
        b, ch_tok = tok[:k], tok[k:]
        if not book_matches(b, book):
            continue
        if not any(token_matches(ch_tok, n)
                   for n in range(first_ch, last_ch + 1)):
            continue
        score = (lev(b.upper(), book.upper()), -len(b))
        if best is None or score < best[0]:
            best = (score, ch_tok)
    if best is None:
        return None
    return best[1], clean_number(sv_tok), clean_number(ev_tok), i


def split_header(lines, i, book, first_ch, last_ch):
    """Recover a header split across lines. Returns
    (chapter_token, sv_raw, ev_raw, verse_from_line) or None:
      - bare header "MAEK I." followed by a lone number "-20." or a
        lone range "1-8." on a following line (start verse unknown);
      - trailing-dash header "MATTHEW VI. 1-" followed by a lone
        number "8." on a following line.
    verse_from_line is the line the verse text starts after, for the
    verse-text check."""
    s = norm(lines[i])
    m = DASH_HEADER.match(s)
    if m and book_matches(m.group(1), book):
        ch_tok = "".join(g for g in m.groups()[1:3] if g)
        for j in range(i + 1, min(i + 4, len(lines))):
            lm = LONE_NUMBER.match(norm(lines[j]))
            if lm:
                return ch_tok, clean_number(m.group(4)), \
                    clean_number(lm.group(1)), j
        # The end verse fell out of the OCR entirely ("MATTHEW VI. 1-"
        # with no "8." line): end unknown, pass B derives it.
        return ch_tok, clean_number(m.group(4)), None, i
    m = BARE_HEADER.match(s)
    if m and book_matches(m.group(1), book):
        ch_tok = "".join(g for g in m.groups()[1:3] if g)
        for j in range(i + 1, min(i + 6, len(lines))):
            ns = norm(lines[j])
            lm = LONE_NUMBER.match(ns)
            if lm:
                return ch_tok, None, clean_number(lm.group(1)), j
            rm = LONE_RANGE.match(ns)
            if rm:
                return ch_tok, clean_number(rm.group(1)), \
                    clean_number(rm.group(2)), j
            if ns:
                # A nonblank line that is neither the continuation
                # nor blank: the bare header stands alone.
                if not re.match(r"^[A-Z][A-Z ]{2,}$", ns):
                    break
        return ch_tok, None, None, i
    return None


def end_cut(lines, last_start):
    """Line index where the last row of a volume ends (exclusive)."""
    marker = None
    for j in range(last_start, len(lines)):
        s = norm(lines[j])
        if BACK_MARK.match(s) or END_MARK.match(s):
            marker = j
            break
        if re.match(r"^THE\s+\S{2,4}\.?$", s):
            squashed = re.sub(r"[^A-Z0-9]", "", s.upper())
            if squashed in ("THEEND", "THES5D", "THEEN0"):
                marker = j
                break
    hi = marker if marker is not None else len(lines)
    last_eng = last_start
    for j in range(last_start, hi):
        if len(re.findall(r"[A-Za-z]{4,}", norm(lines[j]))) >= 2:
            last_eng = j
    cut = last_eng + 1
    j = cut
    while j < hi:
        s = norm(lines[j])
        if s:
            if (len(re.findall(r"[A-Za-z]{4,}", s)) >= 1
                    and len(s) < 60):
                cut = j + 1
            else:
                break
        j += 1
    return cut


CATALOGUE_START = re.compile(r"^Tracts and other Works", re.I)
# A running header: a VER variant plus a verse range, e.g.
# "LUKE, CHAP. in. VBE. 15-20. 97".
RESUME = re.compile(r"\bV[A-Z]{2}\b.*\d+\s*[\u2014\u2013\-:]+\s*\d+")


def drop_catalogue(span):
    """Remove a publisher's-catalogue block (and the part title page
    bound with it) from a row's lines, keeping the commentary that
    resumes after it."""
    out = []
    j = 0
    while j < len(span):
        if CATALOGUE_START.match(norm(span[j])):
            k = j + 1
            while k < len(span) and not RESUME.search(norm(span[k])):
                k += 1
            j = k
            continue
        out.append(span[j])
        j += 1
    return out


def clean_text(raw_lines):
    out = [re.sub(r" {2,}", " ", ln.rstrip()) for ln in raw_lines]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return text


def parse_volume(fname, book, first_ch, last_ch):
    path = RAW_DIR / fname
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    warnings = []
    # Pass A: collect accepted (line, chapter, start_verse) in order,
    # following the tiling: first passage of a chapter starts at 1,
    # each next starts where the previous passage's range ended + 1.
    accepted = []  # (line, ch, sv, raw_ev)
    exp_ch, exp_sv = first_ch, 1
    exp_loose = False  # True when exp_sv is only a lower bound: the
    # previous accepted row's end verse was unknown.
    for i, l in enumerate(lines):
        s = norm(l)
        ch_tok = sv_raw = ev_raw = None
        verse_from = i
        m = HEADER.match(s)
        if m and book_matches(m.group(1), book):
            ch_tok = "".join(g for g in m.groups()[1:3] if g)
            sv_raw = clean_number(m.group(4))
            ev_raw = clean_number(m.group(5))
        else:
            sp = split_joined_header(lines, i, book, first_ch, last_ch)
            if sp is None:
                sp = split_header(lines, i, book, first_ch, last_ch)
            if sp is None:
                sp = loose_header(lines, i, book)
            if sp is None:
                continue
            ch_tok, sv_raw, ev_raw, verse_from = sp
        if not has_verse_text(lines, verse_from):
            continue  # contents entry / running header / Notes repeat
        fv = first_verse_number(lines, verse_from)
        # Chapter: prefer the expected chapter, else the nearest
        # forward chapter the token can denote.
        cands = [n for n in range(first_ch, last_ch + 1)
                 if token_matches(ch_tok, n)]
        if not cands:
            # Chapter numeral unreadable ("MATTHEW XVJHI^I. 15-20."):
            # accept on the tiling alone when the verse numbers fit
            # the expected chapter exactly.
            if (sum(c in "IVXLCDM" for c in ch_tok.upper()) >= 2
                    and sv_raw is not None
                    and correct_start(sv_raw, exp_sv) is not None):
                warnings.append(f"{fname} L{i}: chapter numeral "
                                f"unreadable {ch_tok!r}; accepted as "
                                f"{book} {exp_ch} on the tiling "
                                f"(header {s!r})")
                ch = exp_ch
            else:
                continue
        elif exp_ch in cands:
            ch = exp_ch
        else:
            fwd = [n for n in cands if n > exp_ch]
            if not fwd:
                warnings.append(f"{fname} L{i}: skipped duplicate/backwards "
                                f"header {s!r}")
                continue
            ch = fwd[0]
        exp = exp_sv if ch == exp_ch else 1
        ch_max = VERSES[book][ch - 1]
        # Start verse, in order of trust: the tiling; the header's
        # own number (accept-ahead with a gap warning); a correction
        # of an over-read previous end verse; the header's number one
        # confusion away (the verse text's first number bounds it,
        # since a passage cannot start after a verse its own text
        # already contains); the verse text itself; the verse text
        # one confusion away.
        sv = None
        gap = None
        if sv_raw is not None and correct_start(sv_raw, exp) is not None:
            sv = exp
        if sv is None and fv is not None and fv == exp:
            sv = exp
        if (sv is None and sv_raw is not None
                and exp <= sv_raw <= ch_max
                and (fv is None or fv >= sv_raw
                     or _one_confusion(sv_raw, fv))):
            sv = sv_raw
            if sv_raw > exp:
                gap = (exp, sv_raw - 1)
        if (sv is None and sv_raw is not None and sv_raw < exp
                and ev_raw is not None and ev_raw >= exp
                and accepted and accepted[-1][1] == ch
                and sv_raw > accepted[-1][2]):
            sv = sv_raw
            warnings.append(f"{fname} L{i}: previous end verse over-read; "
                            f"truncating previous row to {book} {ch}:"
                            f"{sv_raw - 1} (header {s!r})")
        if sv is None and sv_raw is not None:
            vs = [c for c in confusion_variants(sv_raw)
                  if exp <= c <= ch_max]
            if len(vs) == 1:
                sv = vs[0]
            elif len(vs) > 1 and fv is not None:
                fv_lim = fv if fv <= ch_max else None
                if fv_lim is None:
                    fvs = [c for c in confusion_variants(fv)
                           if exp <= c <= ch_max]
                    fv_lim = min(fvs) if fvs else ch_max
                vs2 = [c for c in vs if c <= fv_lim]
                if len(vs2) == 1:
                    sv = vs2[0]
            if sv is not None and sv > exp:
                gap = (exp, sv - 1)
        if sv is None and fv is not None and exp <= fv <= ch_max:
            sv = fv
            if fv > exp:
                gap = (exp, fv - 1)
        if sv is None and fv is not None:
            vs = [c for c in confusion_variants(fv)
                  if exp <= c <= ch_max]
            if len(vs) == 1:
                sv = vs[0]
                if sv > exp:
                    gap = (exp, sv - 1)
        if sv is None:
            warnings.append(f"{fname} L{i}: start verse {sv_raw} does not "
                            f"tile (expected {book} {ch}:{exp}); "
                            f"header {s!r} skipped")
            continue
        if accepted and accepted[-1][1] == ch and accepted[-1][2] == sv:
            warnings.append(f"{fname} L{i}: duplicate header {s!r}")
            continue
        if gap is not None and not exp_loose:
            warnings.append(f"{fname} L{i}: {book} {ch}:{gap[0]}-{gap[1]} "
                            f"have no separate header; text falls in the "
                            f"previous row (header {s!r})")
        if ch > exp_ch:
            if ch > exp_ch + 1:
                warnings.append(f"{fname} L{i}: chapter jump {exp_ch} -> "
                                f"{ch} (chapters in between have no "
                                f"accepted passage)")
            exp_ch = ch
            exp_loose = False
        accepted.append((i, ch, sv, ev_raw))
        # Next expected start: trust a sane header end verse, else
        # the following header will set it by tiling in pass B.
        ev = correct_end(ev_raw, sv, ch_max)
        if ev is not None and ev == ev_raw:
            exp_sv = ev + 1
            exp_loose = False
            if exp_sv > ch_max:
                exp_ch, exp_sv = ch + 1, 1
        else:
            # Unknown or corrected end: expect the next passage to
            # start at sv+1 at the earliest; pass B fixes the end
            # from the next start.
            exp_sv = sv + 1
            exp_loose = True
    # Pass B: end verses from tiling; warn on uncovered verses.
    entries = []
    for k, (lo, ch, sv, _ev_raw) in enumerate(accepted):
        ch_max = VERSES[book][ch - 1]
        if k + 1 < len(accepted) and accepted[k + 1][1] == ch:
            ev = accepted[k + 1][2] - 1
            if ev < sv:
                warnings.append(f"{fname}: {book} {ch}:{sv} end {ev} "
                                f"before start; clamped to chapter end")
                ev = ch_max
        else:
            ev = ch_max
        hi = (accepted[k + 1][0] if k + 1 < len(accepted)
              else end_cut(lines, lo))
        text = clean_text(drop_catalogue(lines[lo:hi]))
        if not text:
            warnings.append(f"{fname}: {book} {ch}:{sv}-{ev} empty text")
            continue
        entries.append((book, ch, sv, ch, ev, text))
    # Coverage check: every chapter in range has passages, and the
    # first passage of each chapter starts at verse 1 (gaps inside a
    # chapter are already warned in pass A).
    covered = {}
    for (_lo, ch, sv, _e) in accepted:
        covered.setdefault(ch, []).append(sv)
    for ch in range(first_ch, last_ch + 1):
        svs = sorted(covered.get(ch, []))
        if not svs:
            warnings.append(f"{fname}: {book} ch {ch}: NO passages found")
            continue
        if svs[0] != 1:
            warnings.append(f"{fname}: {book} ch {ch}: first passage "
                            f"starts at verse {svs[0]}, verses 1-"
                            f"{svs[0] - 1} uncovered")
    return entries, warnings


def main():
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
    total = 0
    all_warnings = []
    for fname, book, first_ch, last_ch in VOLUMES:
        entries, warnings = parse_volume(fname, book, first_ch, last_ch)
        all_warnings.extend(warnings)
        for (b, sc, sv, ec, ev, text) in entries:
            cur.execute(
                "INSERT INTO commentaries (source_id, book, book_order, "
                "start_chapter, start_verse, end_chapter, end_verse, text) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (SOURCE_ID, b, BOOK_ORDER[b], sc, sv, ec, ev, text))
        total += len(entries)
        print(f"[{fname}] {book} {first_ch}-{last_ch}: {len(entries)} "
              f"entries", flush=True)
    conn.commit()
    cur.execute("PRAGMA integrity_check")
    print("integrity_check:", cur.fetchone()[0], flush=True)
    cur.execute(
        "SELECT book, COUNT(*) FROM commentaries GROUP BY book ORDER BY "
        "book_order")
    print("per book:", cur.fetchall(), flush=True)
    cur.execute("SELECT COUNT(*) FROM commentaries")
    print("TOTAL:", cur.fetchone()[0], flush=True)
    conn.close()
    if all_warnings:
        print(f"WARNINGS ({len(all_warnings)}):", flush=True)
        for w in all_warnings:
            print("  -", w, flush=True)


if __name__ == "__main__":
    main()
