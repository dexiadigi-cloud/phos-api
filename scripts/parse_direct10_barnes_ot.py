#!/usr/bin/env python3
"""Parse Albert Barnes, Notes on the Old Testament (Daniel, Isaiah, Job,
Psalms; 8 IA _djvu.txt vols.) into the Phos staging SQLite db
data/staging/direct10_barnes_ot.db.

Granularity: one row per chapter (Isaiah / Job / Daniel) and one row per
psalm (Psalms), i.e. start_verse 0 / end_verse 0 = whole chapter/psalm,
following the parse_v2_calvin.py pattern (stdlib only, canonical
BOOK_ORDER 1..66, front/back matter excluded, section titles folded into
the text as the first paragraph).

Source structure (IA ABBYY OCR, double-spaced):
  - Isaiah / Job / Daniel: each chapter opens with an intro heading
    "CHAPTER <roman>." followed (usually) by an ANALYSIS section; some
    chapters share one analysis ("ANALYSIS OF CHAPTERS VI. AND VII."),
    in which case the later chapter opens with its scripture-text heading
    ("CHAPTER <roman>." followed by a page number, then verse text).
    Running headers repeat "CHAPTER <roman>." on every page, so headers
    are found by walking the expected chapter sequence, not by counting.
  - Psalms: each psalm opens with an intro heading "PSALM <roman>."
    followed by intro prose, and/or a text heading followed by the psalm
    title ("A Psalm of David.", "A Song of degrees.") and verse 1 text.
    Running headers repeat the psalm heading on every page, and the OCR
    mangles many roman numerals (Ps 103 "cni."/"cm.", Ps 110 "ex.",
    Ps 123 "CXXIIl.", Ps 148 "CXLYIII."), so headings are found by
    walking the expected psalm sequence with a tolerant roman match plus
    a lookahead test (intro prose / title / verse-1 marker) that rejects
    running headers (which are followed by verse text v>=2 or a
    verse-numbered note).
Ps 103 and Ps 110 were flagged in the verification log as missed by a
heading regex; both are present in Psalms vol. 3 (intro headings at
"PSALM cni." and "PSALM ex.") and are recovered here.

Front matter (title pages, prefaces, introductions) and back matter
(library stamps, date-due slips) are excluded: rows start at the first
section heading and the last row of each volume is cut at the first
back-matter marker (or the last English-prose line).
Stdlib only.
"""
import re
import sqlite3
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "barnes-ot-notes"
STAGING_DB = PROJ / "data" / "staging" / "direct10_barnes_ot.db"
SOURCE_ID = "barnes_ot"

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

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII",
         8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII", 13: "XIII",
         14: "XIV", 15: "XV", 16: "XVI", 17: "XVII", 18: "XVIII",
         19: "XIX", 20: "XX", 21: "XXI", 22: "XXII", 23: "XXIII",
         24: "XXIV", 25: "XXV", 26: "XXVI", 27: "XXVII", 28: "XXVIII",
         29: "XXIX", 30: "XXX", 31: "XXXI", 32: "XXXII", 33: "XXXIII",
         34: "XXXIV", 35: "XXXV", 36: "XXXVI", 37: "XXXVII", 38: "XXXVIII",
         39: "XXXIX", 40: "XL", 41: "XLI", 42: "XLII", 43: "XLIII",
         44: "XLIV", 45: "XLV", 46: "XLVI", 47: "XLVII", 48: "XLVIII",
         49: "XLIX", 50: "L", 51: "LI", 52: "LII", 53: "LIII", 54: "LIV",
         55: "LV", 56: "LVI", 57: "LVII", 58: "LVIII", 59: "LIX", 60: "LX",
         61: "LXI", 62: "LXII", 63: "LXIII", 64: "LXIV", 65: "LXV",
         66: "LXVI", 67: "LXVII", 68: "LXVIII", 69: "LXIX", 70: "LXX",
         71: "LXXI", 72: "LXXII", 73: "LXXIII", 74: "LXXIV", 75: "LXXV",
         76: "LXXVI", 77: "LXXVII", 78: "LXXVIII", 79: "LXXIX", 80: "LXXX",
         81: "LXXXI", 82: "LXXXII", 83: "LXXXIII", 84: "LXXXIV",
         85: "LXXXV", 86: "LXXXVI", 87: "LXXXVII", 88: "LXXXVIII",
         89: "LXXXIX", 90: "XC", 91: "XCI", 92: "XCII", 93: "XCIII",
         94: "XCIV", 95: "XCV", 96: "XCVI", 97: "XCVII", 98: "XCVIII",
         99: "XCIX", 100: "C", 101: "CI", 102: "CII", 103: "CIII",
         104: "CIV", 105: "CV", 106: "CVI", 107: "CVII", 108: "CVIII",
         109: "CIX", 110: "CX", 111: "CXI", 112: "CXII", 113: "CXIII",
         114: "CXIV", 115: "CXV", 116: "CXVI", 117: "CXVII", 118: "CXVIII",
         119: "CXIX", 120: "CXX", 121: "CXXI", 122: "CXXII", 123: "CXXIII",
         124: "CXXIV", 125: "CXXV", 126: "CXXVI", 127: "CXXVII",
         128: "CXXVIII", 129: "CXXIX", 130: "CXXX", 131: "CXXXI",
         132: "CXXXII", 133: "CXXXIII", 134: "CXXXIV", 135: "CXXXV",
         136: "CXXXVI", 137: "CXXXVII", 138: "CXXXVIII", 139: "CXXXIX",
         140: "CXL", 141: "CXLI", 142: "CXLII", 143: "CXLIII",
         144: "CXLIV", 145: "CXLV", 146: "CXLVI", 147: "CXLVII",
         148: "CXLVIII", 149: "CXLIX", 150: "CL"}

# (file, book, first chapter/psalm, last chapter/psalm)
VOLUMES = [
    ("notescriticalexp18471barn_djvu.txt", "Isaiah", 1, 35),
    ("notescriticalexp18472barn_djvu.txt", "Isaiah", 36, 66),
    ("notescriticalill01barn_djvu.txt", "Job", 1, 21),
    ("notescriticalill02barn_djvu.txt", "Job", 22, 42),
    ("notescriticalexp187101barn_djvu.txt", "Psalms", 1, 41),
    ("notescriticalexp187102barn_djvu.txt", "Psalms", 42, 89),
    ("notescriticalexp03barnuoft_djvu.txt", "Psalms", 90, 150),
    ("practicaldaniel00barnrich_djvu.txt", "Daniel", 1, 12),
]

CHAP_HEAD = re.compile(r"^CHAPT[A-Za-z]*\.?\s+(\S+?)\.?$")
PSALM_HEAD = re.compile(
    r"^(?:\d+\s+)?PSAL[A-Za-z]*\s+([A-Za-z]+)\.?(?:\s+\d+)?\s*$")
BACK_MARK = re.compile(
    r"^(UNIVERSITY OF|Date Due|Return to desk|PLEASE DO NOT REMOVE|"
    r"ADVERTISEMENT|THIS BOOK IS DUE|AN INITIAL FINE|STAMPED BELOW)",
    re.I)
TITLE_RE = re.compile(
    r"^(A Psalm|A Song|To the chief|Maschil|Michtam|A Prayer|Shiggaion|"
    r"Upon|For the|A Psalm or Song|Al-taschith|The Lord|Praise ye|"
    r"Bless the Lord|Unto thee|O Lord|Hear|Give ear|Save me|"
    r"How long|In thee)", re.I)
INTRO_START = re.compile(
    r"^(This|The|It|In|There|As|For|But|When|If)\b")


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def roman_val(tok):
    """Strict roman-numeral value, or None if not a valid numeral."""
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    if not tok or any(c not in vals for c in tok):
        return None
    tot, prev = 0, 0
    for c in reversed(tok):
        v = vals[c]
        tot = tot - v if v < prev else tot + v
        prev = max(prev, v)
    return tot


def token_variants(tok):
    """OCR-tolerant variants of a roman-numeral token.

    Observed confusions: I read as L / 1 / t, II as IL / IIL / m,
    III as cni / cm, V as Y, X as r, C as e / O, V as Y.
    Each variant is a candidate string; matching tries all of them.
    """
    t = tok.upper().replace(" ", "")
    out = {t}
    for old, new in (("L", "I"), ("1", "I"), ("Π", "I"), ("Χ", "X"),
                     ("T", "I"), ("Y", "V"), ("O", "C"), ("N", "II"),
                     ("E", "C")):
        out.add(t.replace(old, new))
    if t.endswith("M"):
        out.add(t[:-1] + "III")
    out.add(t.replace("M", "III"))
    return {v for v in out if v}


def token_matches(tok, n):
    return any(roman_val(v) == n for v in token_variants(tok))


def next_nonblank(lines, i, count):
    out = []
    j = i + 1
    while j < len(lines) and len(out) < count:
        s = norm(lines[j])
        if s:
            out.append(s)
        j += 1
    return out


def is_analysis_line(s):
    """True if the line looks like a Barnes ANALYSIS / AUTHENTICITY heading."""
    if "AUTHENTICITY" in s:
        return True
    if not re.search(r"ANALYS", s):
        return False
    if len(s) > 90:
        return False
    return (s.startswith("ANALYS") or "ANALYSIS OF" in s
            or re.match(r"^[\\$g§]?\s*\d+\.\s*ANALYS", s) is not None
            or s.startswith(("OENERAL", "GENERAL")))


def analysis_first_chapter(s):
    """First chapter numeral named in an ANALYSIS line, or None.

    Looks only after CHAPTERS / CHS. / CHAPTER so that "ANALYSIS OF
    VS. 1-14." yields nothing.
    """
    m = re.search(r"\b(?:CHAPTERS|CHS\.?|CHAPTER)\b\s*(.*)$", s)
    if not m:
        return None
    for tok in re.findall(r"[A-Za-z]+", m.group(1)):
        for v in token_variants(tok):
            val = roman_val(v)
            if val is not None:
                return val
    return None


def find_chapter_starts(lines, first, last):
    """Return {chapter: line_idx} for one chapter-structured volume."""
    cands = []  # (line_idx, token)
    for i, l in enumerate(lines):
        m = CHAP_HEAD.match(norm(l))
        if m:
            cands.append((i, m.group(1)))
    # Pass 1: anchors = heading followed by an ANALYSIS / AUTHENTICITY
    # heading within the next 6 nonblank lines.
    anchors = {}
    for (i, tok) in cands:
        nxt = next_nonblank(lines, i, 6)
        ana = [s for s in nxt if is_analysis_line(s)]
        if not ana:
            continue
        vals = {roman_val(v) for v in token_variants(tok)}
        vals.discard(None)
        if not vals:
            continue
        named = analysis_first_chapter(ana[0])
        if named is not None and named in vals:
            v = named
        elif len(vals) == 1:
            v = next(iter(vals))
        else:
            continue
        if v not in anchors:
            anchors[v] = i
    # Pass 2: walk the expected sequence; an anchor wins when it comes
    # after the previous start, else the first exact/variant match.
    starts, warnings = {}, []
    pos = 0
    prev_line = -1
    for n in range(first, last + 1):
        if n in anchors and anchors[n] > prev_line:
            starts[n] = anchors[n]
            pos = next(k for k, (i, _t) in enumerate(cands)
                       if i == anchors[n]) + 1
            prev_line = anchors[n]
            continue
        found = None
        for k in range(pos, len(cands)):
            i, tok = cands[k]
            if token_matches(tok, n):
                found = i
                pos = k + 1
                break
        if found is None:
            warnings.append(f"chapter {n}: no heading found")
            continue
        starts[n] = found
        prev_line = found
    return starts, warnings


PSALM_TITLE_WORDS = ("A Psalm", "A Song", "To the chief", "Maschil",
                     "Michtam", "A Prayer", "Shiggaion", "Upon ",
                     "For the ", "A Psalm or Song", "Al-taschith")


def psalm_is_start(lines, i):
    """Lookahead test: is the PSALM heading at line i a section start
    (intro heading or text heading) rather than a running header?

    Accepts if, within the next 8 nonblank lines, there is intro prose
    (first 3 lines, long, starting This/The/...), a psalm title, or a
    verse-1 marker (a short line starting "1" -- verse text; the
    verse-1 commentary "1. ..." is long, so it does not count).
    Running headers are followed by verse text v>=2, a verse-numbered
    note "N. ..." (N>=2), or a mid-sentence continuation fragment.
    """
    nxt = next_nonblank(lines, i, 8)
    for k, s in enumerate(nxt):
        if k < 3 and len(s) > 50 and INTRO_START.match(s):
            return True
        if s.startswith(PSALM_TITLE_WORDS):
            return True
        if s == "1" or (re.match(r"^1[.\s]", s) and len(s) < 70):
            return True
    return False


def find_psalm_starts(lines, first, last):
    """Return {psalm: line_idx} for one Psalms volume."""
    cands = []  # (line_idx, token)
    for i, l in enumerate(lines):
        m = PSALM_HEAD.match(norm(l))
        if m:
            cands.append((i, m.group(1)))
    starts, warnings = {}, []
    pos = 0
    for n in range(first, last + 1):
        found = None
        k = pos
        while k < len(cands):
            i, tok = cands[k]
            if token_matches(tok, n + 1) and psalm_is_start(lines, i):
                # A convincing start for the NEXT psalm: this one is
                # missing from the OCR headings; stop and record it.
                break
            if token_matches(tok, n) and psalm_is_start(lines, i):
                found = i
                pos = k + 1
                break
            k += 1
        if found is None:
            # Fallback: first fuzzy-matching candidate, lookahead or not.
            for k in range(pos, len(cands)):
                i, tok = cands[k]
                if token_matches(tok, n):
                    found = i
                    pos = k + 1
                    warnings.append(
                        f"psalm {n}: fallback start at line {i} "
                        f"(lookahead test failed)")
                    break
        if found is None:
            warnings.append(f"psalm {n}: no heading found")
            continue
        starts[n] = found
    return starts, warnings


def end_cut(lines, last_start):
    """Line index where the last row of a volume ends (exclusive).

    First back-matter marker after the last start bounds the search;
    the cut is the line after the last English-prose line before that
    marker (this also drops scan-artifact garbage that sits between
    the commentary and a library stamp), extended by at most a short
    tail line (e.g. a closing quotation fragment with a single long
    word). With no marker, the cut is the line after the last
    English-prose line in the file.
    """
    marker = None
    for j in range(last_start, len(lines)):
        s = norm(lines[j])
        if BACK_MARK.match(s):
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


def clean_text(raw_lines):
    out = []
    for ln in raw_lines:
        s = re.sub(r" {2,}", " ", ln.rstrip())
        out.append(s)
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def parse_volume(fname, book, first, last):
    path = RAW_DIR / fname
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if book == "Psalms":
        starts, warnings = find_psalm_starts(lines, first, last)
    else:
        starts, warnings = find_chapter_starts(lines, first, last)
    entries = []  # (book, ch, text)
    ordered = sorted(starts)
    for pos_n, n in enumerate(ordered):
        lo = starts[n]
        if pos_n + 1 < len(ordered):
            hi = starts[ordered[pos_n + 1]]
        else:
            hi = end_cut(lines, lo)
        text = clean_text(lines[lo:hi])
        if not text:
            warnings.append(f"{book} {n}: empty text")
            continue
        entries.append((book, n, text))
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
    for fname, book, first, last in VOLUMES:
        entries, warnings = parse_volume(fname, book, first, last)
        all_warnings.extend(f"{fname}: {w}" for w in warnings)
        for (b, ch, text) in entries:
            cur.execute(
                "INSERT INTO commentaries (source_id, book, book_order, "
                "start_chapter, start_verse, end_chapter, end_verse, text) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (SOURCE_ID, b, BOOK_ORDER[b], ch, 0, ch, 0, text))
        total += len(entries)
        print(f"[{fname}] {book} {first}-{last}: {len(entries)} entries "
              f"(expected {last - first + 1})", flush=True)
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
