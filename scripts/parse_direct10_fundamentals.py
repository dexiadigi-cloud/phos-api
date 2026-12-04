#!/usr/bin/env python3
"""Parse The Fundamentals: A Testimony to the Truth (12 vols., 1910-1915)
from IA _djvu.txt OCR into a staging DB with the `theology` table.

One row per essay. Volume in the volume column, essay title in the title
column. Front matter (title pages, forewords, TOCs) and back matter
(indexes, library stamps) are excluded.

Source layout (see fundamentals/MANIFEST.md):
  vols 1,2,3,4,5,9,10,11 : single-volume scans
  vols 5-6 scan           : vol 5 duplicated here; only vol 6 is taken
                            from it (vol 5 comes from its single scan)
  vols 7-8 scan           : vol 7, then vol 8 TWICE (first copy lacks
                            ch IX); vol 8 is taken from the second copy
  vols 11-12 scan         : vol 11 duplicated here; only vol 12 is
                            taken from it (vol 11 comes from its single scan)
Volume identity for vols 3,4,5,9,10 was verified from the title-page
"VOLUME <roman>" line inside each scan's own text (see --verify notes
in the run log), not just from IA metadata.
"""
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/fundamentals"
OUT = Path.home() / "workspace/scripture-desk/data/staging/direct10_fundamentals.db"

SOURCE_ID = "fundamentals"
SOURCE_TITLE = "The Fundamentals: A Testimony to the Truth (12 vols., 1910-1915)"
RIGHTS_BASIS = ("The Fundamentals: A Testimony to the Truth, 12 vols., 1910-1915; "
                "pre-1930 US publication. Digital edition: Internet Archive "
                "_djvu.txt OCR. Retrieved 2026-11-14.")
ATTRIBUTION = "The Bible Institute of Los Angeles"

# Expected essay counts per volume (checked against each volume's TOC).
EXPECTED = {"1": 19, "2": 7, "3": 7, "4": 5, "5": 5, "6": 8,
            "7": 8, "8": 9, "9": 9, "10": 11, "11": 7, "12": 7}

CHAP_RE = re.compile(r"^\s*[:\-–]?\s*CHAPTER\s*[-–]?\s*([IVXLCDM]+)\s*\.?\s*[^A-Za-z]*$",
                     re.IGNORECASE)
BY_RE = re.compile(r"^\s*-?\s*BY\b", re.IGNORECASE)
# All-caps only: the title page reads "Volume VI" (mixed case) while the
# section header before the chapters reads "VOLUME VI".
VOLUME_RE = re.compile(r"^VOLUME\s+([IVXLCDM]+)\s*\.?\s*$")
FOREWORD_XII_RE = re.compile(r"^FOREWORD\s+TO\s+VOLUME\s+XII", re.IGNORECASE)


def caps_ratio(line):
    letters = [c for c in line if c.isalpha()]
    if len(letters) < 3:
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)


def mostly_caps(line):
    return caps_ratio(line) >= 0.75


def clean_title(lines):
    """Join wrapped all-caps title lines, de-hyphenate, tidy."""
    parts = []
    for ln in lines:
        ln = re.sub(r"\s+", " ", ln).strip()
        parts.append(ln)
    # A trailing hyphen after a short whole word (THE-, OF-, AND-) is a
    # line-wrap artifact: join with a space. Otherwise it is a word split
    # across lines (TESTA- / MENT): join directly.
    SHORT_WORDS = {"THE", "OF", "AND", "TO", "A", "AN", "IN", "FOR", "ON",
                   "BY", "WITH", "FROM", "OR", "IS", "AS", "AT"}
    title = ""
    for p in parts:
        if title and title.endswith("-"):
            stem = title[:-1].rsplit(" ", 1)[-1]
            if stem in SHORT_WORDS:
                title = title[:-1] + " " + p
            else:
                title = title[:-1] + p
        elif title:
            title = title + " " + p
        else:
            title = p
    title = title.rstrip(".").strip()
    # A hyphen after a short whole word inside one OCR line is the same
    # line-wrap artifact (THE-SCRIPTURES -> THE SCRIPTURES).
    title = re.sub(r"\b(THE|OF|AND|TO|IN|FOR|ON|BY|WITH|FROM|OR|IS|AS|AT)-(?=[A-Z])",
                   r"\1 ", title)
    return title


def norm_words(s):
    return set(re.sub(r"[^a-z0-9 ]", "", s.lower()).split())


def is_running_header(line, title):
    s = line.strip()
    if not s:
        return False
    if re.match(r"^[\d\s]+$", s):
        return True
    if re.match(r"^(the\s+)?fundamentals$", s, re.IGNORECASE):
        return True
    if re.match(r"^\d*\s*the\s+fundamentals\s*\d*$", s, re.IGNORECASE):
        return True
    m = re.match(r"^(.+?)\s+(\d{1,4})$", s)
    if m and mostly_caps(s):
        head_words = norm_words(m.group(1))
        title_words = norm_words(title)
        if head_words and (head_words <= title_words or title_words <= head_words):
            return True
    return False


# Back-matter headings that end a volume's last essay (publishers' notice,
# the "Fifteen Books" appendix and the general index in vol 12). The
# vol-2 "APPENDIX." reading list inside the Fallacies essay is essay
# content and is NOT cut.
BACK_MATTER_RES = [
    re.compile(r"^\s*PUBLISHERS\s*['\u2019]?\s*NOTICE\s*$", re.IGNORECASE),
    re.compile(r"^\s*THE\s+FIFTEEN\s+BOOKS\s+MOST\s+INDISPEN", re.IGNORECASE),
    re.compile(r"^\s*INDEX\s+OF\s+ARTICLES", re.IGNORECASE),
]


def cut_back_matter(lines):
    for i, ln in enumerate(lines):
        if any(r.match(ln) for r in BACK_MATTER_RES):
            return lines[:i]
    return lines


STAMP_RES = [
    re.compile(r"^PB-[0-9A-Za-z]+$"),
    re.compile(r".*(LIBRARY|THEOLOGY|CLAREMONT|BERKELEY|GRADUATE|GTU).*", re.IGNORECASE),
    re.compile(r"^[\d\s]+$"),
    re.compile(r"^Fundamentals$", re.IGNORECASE),
]


def strip_trailing_stamps(lines):
    """Drop library-stamp / scan-noise junk at the very end of a file-final
    section. A trailing line is junk if it matches a stamp pattern, is a
    short all-caps line, or is a short fragment containing a digit, a
    symbol, or a '|' (e.g. 'PB-3957', '5a1h', '|OZ0Z0', 'BK'). A short
    plain word such as 'Amen' is kept."""
    lines = list(lines)
    dropped = 0
    while lines and dropped < 30:
        last = lines[-1].strip()
        if not last:
            lines.pop()
            continue
        fragment = (len(last) <= 25
                    and ("|" in last
                         or not any(c.islower() for c in last)
                         or len(last) <= 3
                         or any(c.isdigit() for c in last)
                         or any(c in last for c in ":;|/\\_=+<>#@$%^&*~`")))
        if any(r.match(last) for r in STAMP_RES) or (mostly_caps(last) and len(last) <= 70) or fragment:
            lines.pop()
            dropped += 1
            continue
        break
    return lines


def clean_body(raw_lines, title, strip_stamps=False):
    out = []
    for ln in raw_lines:
        ln = re.sub(r"\s+", " ", ln).rstrip()
        if is_running_header(ln, title):
            continue
        out.append(ln)
    if strip_stamps:
        out = strip_trailing_stamps(out)
    # trim leading/trailing blank lines, collapse 3+ blank runs to 2
    text_lines = []
    blanks = 0
    started = False
    for ln in out:
        if ln == "":
            blanks += 1
            continue
        if not started:
            started = True
            blanks = 0
        if blanks:
            text_lines.extend([""] * min(blanks, 2))
            blanks = 0
        text_lines.append(ln)
    return "\n".join(text_lines).strip()


def parse_volume(lines, vol_label, file_final):
    """Find essay chapters in one volume's line slice. Returns list of
    (title, text). Chapter numbers are assigned sequentially (OCR roman
    numerals are unreliable, e.g. vol 6 ch III misread as II)."""
    starts = []  # (line_idx, numeral)
    for i, ln in enumerate(lines):
        m = CHAP_RE.match(ln)
        if m:
            starts.append((i, m.group(1).upper()))
    essays = []
    for k, (ci, _num) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        # title + author block: scan up to 12 non-blank lines past CHAPTER
        title_lines = []
        by_idx = None
        j = ci + 1
        seen = 0
        while j < end and seen < 12:
            ln = lines[j]
            if ln.strip() == "":
                j += 1
                continue
            seen += 1
            if BY_RE.match(ln):
                by_idx = j
                break
            if mostly_caps(ln):
                title_lines.append(ln)
                j += 1
                continue
            break
        if not title_lines:
            print(f"  WARN vol {vol_label}: CHAPTER at line {ci} rejected "
                  f"(no title); line={lines[ci].strip()!r}", file=sys.stderr)
            continue
        # Some essays have no single author (e.g. vol 2 ch VII, a
        # compilation of tributes): no BY line is acceptable then.
        if by_idx is None:
            j = ci + 1
            while j < end and (lines[j].strip() == "" or mostly_caps(lines[j])):
                j += 1
        else:
            # author block: BY line + following mostly-caps / By lines
            j = by_idx + 1
            while j < end:
                ln = lines[j]
                if ln.strip() == "":
                    j += 1
                    continue
                if mostly_caps(ln) or BY_RE.match(ln):
                    j += 1
                    continue
                break
        body_start = j
        title = clean_title(title_lines)
        is_last = (k == len(starts) - 1)
        body_lines = lines[body_start:end]
        if is_last:
            body_lines = cut_back_matter(body_lines)
        text = clean_body(body_lines, title,
                          strip_stamps=(is_last and file_final))
        essays.append((title, text))
    return essays


def volume_sections(fname):
    """Return list of (volume_label, lines, file_final) for one raw file."""
    text = (RAW / fname).read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    if fname == "ia-fundamentalstest00unse-vol5-6_djvu.txt":
        idx = [i for i, ln in enumerate(lines) if VOLUME_RE.match(ln)]
        assert [VOLUME_RE.match(lines[i]).group(1) for i in idx] == ["V", "VI"], idx
        return [("6", lines[idx[1]:], True)]
    if fname == "ia-fundamentalstest78unse-vol7-8_djvu.txt":
        idx = [i for i, ln in enumerate(lines) if VOLUME_RE.match(ln)]
        assert [VOLUME_RE.match(lines[i]).group(1) for i in idx] == ["VII", "VIII", "VIII"], idx
        # vol 8 appears twice; first copy (idx[1]:idx[2]) lacks ch IX.
        # Use vol 7 and the second (complete) vol 8 copy only.
        return [("7", lines[:idx[1]], False), ("8", lines[idx[2]:], True)]
    if fname == "ia-fundamentalstest1112unse-vol11-12_djvu.txt":
        idx = [i for i, ln in enumerate(lines) if FOREWORD_XII_RE.match(ln)]
        assert len(idx) == 1, idx
        return [("12", lines[idx[0]:], True)]
    vol = {"ia-fundamentalstest0001unse-vol1_djvu.txt": "1",
           "ia-fundamentalstest02chic-vol2_djvu.txt": "2",
           "ia-fundamentalstest03chic-vol3_djvu.txt": "3",
           "ia-fundamentalstest04chic-vol4_djvu.txt": "4",
           "ia-fundamentalstest05chic-vol5_djvu.txt": "5",
           "ia-fundamentalstest09chic-vol9_djvu.txt": "9",
           "ia-fundamentalstest10chic-vol10_djvu.txt": "10",
           "ia-fundamentalstest11chic-vol11_djvu.txt": "11"}[fname]
    return [(vol, lines, True)]


def main():
    files = [
        "ia-fundamentalstest0001unse-vol1_djvu.txt",
        "ia-fundamentalstest02chic-vol2_djvu.txt",
        "ia-fundamentalstest03chic-vol3_djvu.txt",
        "ia-fundamentalstest04chic-vol4_djvu.txt",
        "ia-fundamentalstest05chic-vol5_djvu.txt",
        "ia-fundamentalstest00unse-vol5-6_djvu.txt",
        "ia-fundamentalstest78unse-vol7-8_djvu.txt",
        "ia-fundamentalstest09chic-vol9_djvu.txt",
        "ia-fundamentalstest10chic-vol10_djvu.txt",
        "ia-fundamentalstest11chic-vol11_djvu.txt",
        "ia-fundamentalstest1112unse-vol11-12_djvu.txt",
    ]
    rows = []
    for fname in files:
        for vol, lines, file_final in volume_sections(fname):
            essays = parse_volume(lines, vol, file_final)
            exp = EXPECTED[vol]
            status = "OK " if len(essays) == exp else "MISMATCH"
            print(f"{status} vol {vol}: {len(essays)} essays (expected {exp}) "
                  f"from {fname}")
            for t, _ in essays:
                print(f"    [{vol}] {t}")
            assert len(essays) == exp, f"vol {vol}: got {len(essays)}, expected {exp}"
            for title, text in essays:
                assert title and text, f"empty title/text in vol {vol}: {title!r}"
                assert not re.search(r"<[a-zA-Z/][^>]*>", text), f"HTML tag in vol {vol}: {title!r}"
                rows.append((SOURCE_ID, vol, title, text))
    assert len(rows) == sum(EXPECTED.values()), len(rows)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE theology (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
                "volume TEXT, title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_theology_lookup ON theology(source_id, volume, title)")
    con.execute("CREATE TABLE theology_sources (source_id TEXT PRIMARY KEY, title TEXT, "
                "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    con.execute("INSERT INTO theology_sources VALUES (?,?,?,?,?,?)",
                (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 ATTRIBUTION, "2026-11-14"))
    con.executemany("INSERT INTO theology (source_id, volume, title, text) VALUES (?,?,?,?)",
                    rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM theology").fetchone()[0]
    print(f"WROTE {OUT} : {n} rows")
    con.close()


if __name__ == "__main__":
    main()
