#!/usr/bin/env python3
"""Parse Charles Hodge, Commentaries on Romans (1871 rev. ed.),
Ephesians (1856), 2 Corinthians (1860 first ed.) -- 3 IA _djvu.txt vols.
-- into the Phos staging SQLite db data/staging/direct10_hodge_pauline.db.

Granularity follows each book's own structure (parse_v2_calvin.py
pattern: stdlib only, canonical BOOK_ORDER 1..66, front/back matter
excluded, section titles folded into the text as the first paragraph):
  - Romans: one row per section headed "ROMANS <ch>. <v>-<v>." (33
    sections; ANALYSIS + COMMENTARY with "Verse N." notes). A section
    row starts at its chapter's "CHAPTER <n>." + CONTENTS heading when
    it is the first section of that chapter. Verse numbers in headers
    are OCR-cleaned (e.g. "IT" = 17); unparseable ends are fixed by
    tiling (next section start - 1, or the chapter's verse count).
  - Ephesians / 2 Corinthians: one row per chapter (start_verse 0 /
    end_verse 0 = whole chapter), starting at "CHAPTER <roman>."
    (OCR variants: "CHAPTER L" = I, "CHAPTER. IL" = II, "CHAPTER It."
    = II, "CHAPTER 1P." = III, "CHAPTER YV." = V, "CHAPTER XIL" = XII).
    Each chapter prints its scripture text, then verse-by-verse notes
    ("V. 1." / "1. ..." paragraphs).
Front matter (title pages, prefaces, introductions, and the Greek text
that opens the Ephesians / 2 Corinthians scans) and back matter
(library stamps, Greek tail) are excluded: rows start at the first
section/chapter heading and the last row of each volume is cut at the
first back-matter marker (or the last English-prose line).
Romans is the 1871 revised edition ("REVISED, AND IN GREAT MEASURE
REWRITTEN" on its title page); 2 Corinthians is the 1860 first
edition, not the 1963 reprint. Stdlib only.
"""
import re
import sqlite3
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "hodge-pauline"
STAGING_DB = PROJ / "data" / "staging" / "direct10_hodge_pauline.db"
SOURCE_ID = "hodge_pauline"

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

ROM_VERSES = {1: 32, 2: 29, 3: 31, 4: 25, 5: 21, 6: 23, 7: 25, 8: 39,
              9: 33, 10: 21, 11: 36, 12: 21, 13: 14, 14: 23, 15: 33,
              16: 27}

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII",
         8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII", 13: "XIII",
         14: "XIV", 15: "XV", 16: "XVI"}

ROM_SECTION = re.compile(
    r"^[A-Za-z]*OMANS\s+([IVXLCDM]+)\.\s*(\S+)\s*[-–—]\s*(\S+)\.?$",
    re.I)
CHAP_HEAD = re.compile(
    r"^(?:CHAPT[A-Za-z]*|C[A-Za-z]{1,4}APT[A-Za-z]*)\.?\s+(\S+?)\.?$")
BACK_MARK = re.compile(
    r"^(UNIVERSITY OF|Date Due|Return to desk|PLEASE DO NOT REMOVE|"
    r"ADVERTISEMENT|THIS BOOK IS DUE|AN INITIAL FINE|STAMPED BELOW)",
    re.I)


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


def token_variants(tok):
    """OCR-tolerant variants of a roman-numeral token.

    Observed confusions: I read as L / 1 / t, II as IL / IIL,
    III as 1P (pi = II), V as YV, X as Greek chi, XII as XIL.
    Variants: the raw token, single substitutions, the fully composed
    form (all substitutions applied in sequence, so "1P" -> "III"),
    and the token with leading non-roman glyphs stripped ("YV" -> "V").
    No edit-distance matching: a short token such as "IV" must never
    match "V" (that mis-assigned a running header in the first run).
    """
    t = tok.upper().strip().rstrip(".,;:")
    out = {t}
    subs = (("1", "I"), ("\u03a0", "II"), ("\u03a7", "X"),
            ("\u0399", "I"), ("L", "I"),
            ("T", "I"), ("Y", "V"), ("O", "C"), ("N", "II"), ("E", "C"))
    comp = t
    for old, new in subs:
        comp = comp.replace(old, new)
    out.add(comp)
    for old, new in subs:
        out.add(t.replace(old, new))
    # (strip leading chars that are not roman numerals)
    s = t
    while s and s[0] not in "IVXLCDM":
        s = s[1:]
    out.add(s)
    if t.endswith("M"):
        out.add(t[:-1] + "III")
    out.add(t.replace("M", "III"))
    return {v for v in out if v}


def token_matches(tok, n):
    return any(roman_val(v) == n for v in token_variants(tok))


def clean_number(tok):
    """OCR verse number -> int, or None.

    Letter/digit confusions in these scans: I/l -> 1, O -> 0, S -> 5,
    Z -> 2, T -> 7, B -> 8, G -> 9, A -> 4. A bare "U" (Rom 13, where
    "14" collapsed to one glyph) returns None and is fixed by tiling.
    """
    t = tok.strip().rstrip(".").rstrip(",")
    if not t:
        return None
    m = {"I": "1", "l": "1", "|": "1", "O": "0", "o": "0", "S": "5",
         "s": "5", "Z": "2", "z": "2", "T": "7", "B": "8", "G": "9",
         "A": "4"}
    t = "".join(m.get(c, c) for c in t)
    return int(t) if t.isdigit() else None


def next_nonblank(lines, i, count):
    out = []
    j = i + 1
    while j < len(lines) and len(out) < count:
        s = norm(lines[j])
        if s:
            out.append(s)
        j += 1
    return out


def end_cut(lines, last_start):
    """Line index where the last row of a volume ends (exclusive).

    First back-matter marker after the last start bounds the search;
    the cut is then the line after the last English-prose line before
    that marker (this also drops scan-artifact garbage that sits
    between the commentary and a library stamp). With no marker, the
    cut is the line after the last English-prose line in the file.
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
    out = [re.sub(r" {2,}", " ", ln.rstrip()) for ln in raw_lines]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return text


def parse_romans():
    path = RAW_DIR / "commentaryonepis187100hodg_djvu.txt"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    warnings = []
    # Collect section headers in file order.
    raw = []
    for i, l in enumerate(lines):
        m = ROM_SECTION.match(norm(l))
        if m:
            ch = roman_val(m.group(1).upper())
            sv = clean_number(m.group(2))
            ev = clean_number(m.group(3))
            raw.append((i, ch, sv, ev, norm(l)))
    # Chapter headers (for extending a chapter's first section backwards
    # to include its CONTENTS heading).
    chap_heads = []
    for i, l in enumerate(lines):
        m = CHAP_HEAD.match(norm(l))
        if m:
            chap_heads.append((i, m.group(1)))
    sections = []  # (start_line, ch, sv, ev)
    for idx, (i, ch, sv, ev, _txt) in enumerate(raw):
        if ch is None:
            warnings.append(f"Romans header at line {i}: unparseable "
                            f"chapter")
            continue
        if sv is None:
            # Infer from tiling: previous section end + 1, or 1.
            sv = sections[-1][3] + 1 if sections else 1
            warnings.append(f"Romans {ch} header at line {i}: start "
                            f"verse inferred as {sv}")
        if ev is None or ev < sv or ev > ROM_VERSES.get(ch, 99):
            nxt = raw[idx + 1] if idx + 1 < len(raw) else None
            if nxt is not None and nxt[1] == ch and nxt[2] is not None:
                ev = nxt[2] - 1
            else:
                ev = ROM_VERSES.get(ch)
            warnings.append(f"Romans {ch}:{sv} header at line {i}: end "
                            f"verse inferred as {ev}")
        # Validate tiling against the previous section.
        if sections:
            pch, pev = sections[-1][1], sections[-1][3]
            expect = pev + 1 if pch == ch else 1
            if sv != expect:
                warnings.append(f"Romans {ch}:{sv} at line {i}: expected "
                                f"start {expect} after {pch}:{pev}")
        start_line = i
        if not sections or sections[-1][1] != ch:
            # First section of a chapter: pull back to its CHAPTER
            # heading (CONTENTS) when one is nearby.
            for (hi, tok) in reversed(chap_heads):
                if hi < i and i - hi <= 80 and token_matches(tok, ch):
                    start_line = hi
                    break
            else:
                warnings.append(f"Romans ch {ch}: no CHAPTER heading "
                                f"found before section at line {i}")
        sections.append((start_line, ch, sv, ev))
    entries = []
    for k, (lo, ch, sv, ev) in enumerate(sections):
        hi = (sections[k + 1][0] if k + 1 < len(sections)
              else end_cut(lines, lo))
        text = clean_text(lines[lo:hi])
        if not text:
            warnings.append(f"Romans {ch}:{sv}-{ev}: empty text")
            continue
        entries.append(("Romans", ch, sv, ch, ev, text))
    return entries, warnings


def parse_chapter_book(fname, book, n_chapters):
    path = RAW_DIR / fname
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    warnings = []
    cands = []
    for i, l in enumerate(lines):
        m = CHAP_HEAD.match(norm(l))
        if m:
            cands.append((i, m.group(1)))
    starts = {}
    pos = 0
    for n in range(1, n_chapters + 1):
        found = None
        for k in range(pos, len(cands)):
            i, tok = cands[k]
            if token_matches(tok, n):
                found = i
                pos = k + 1
                break
        if found is None:
            warnings.append(f"{book} ch {n}: no heading found")
            continue
        starts[n] = found
    entries = []
    ordered = sorted(starts)
    for p, n in enumerate(ordered):
        lo = starts[n]
        hi = (starts[ordered[p + 1]] if p + 1 < len(ordered)
              else end_cut(lines, lo))
        text = clean_text(lines[lo:hi])
        if not text:
            warnings.append(f"{book} ch {n}: empty text")
            continue
        entries.append((book, n, 0, n, 0, text))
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
    jobs = []
    rom, w = parse_romans()
    jobs.append(("Romans (1871 rev. ed.)", rom, w))
    eph, w = parse_chapter_book(
        "commentaryon00hodg_djvu.txt", "Ephesians", 6)
    jobs.append(("Ephesians (1856)", eph, w))
    cor, w = parse_chapter_book(
        "expositionofseco00hodgrich_djvu.txt", "2 Corinthians", 13)
    jobs.append(("2 Corinthians (1860)", cor, w))
    for label, entries, warnings in jobs:
        all_warnings.extend(f"{label}: {w}" for w in warnings)
        for (b, sc, sv, ec, ev, text) in entries:
            cur.execute(
                "INSERT INTO commentaries (source_id, book, book_order, "
                "start_chapter, start_verse, end_chapter, end_verse, text) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (SOURCE_ID, b, BOOK_ORDER[b], sc, sv, ec, ev, text))
        total += len(entries)
        print(f"[{label}] {len(entries)} entries", flush=True)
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
