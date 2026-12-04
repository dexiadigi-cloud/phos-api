#!/usr/bin/env python3
"""Parse Charles Hodge's Systematic Theology (3 vols., 1871-1873) from
the CCEL clean texts into a staging DB with the `theology` table.

One row per chapter: Volume I, Introduction chs. I-VI + Part I
(Theology Proper) chs. I-XIII = 19; Volume II, Part II (Anthropology)
chs. I-IX + Part III (Soteriology) chs. I-XIV = 23; Volume III,
Part III (continued) chs. XV-XX + Part IV (Eschatology) chs. I-IV = 10.
Total 52 rows.

Source layout (see hodge-systematic-theology/MANIFEST.md):
  - Each file opens with front matter and a Contents listing the same
    chapters (excluded). Body chapters are the CHAPTER headings after
    the Contents; each is followed by its title line, a rule line, and
    '§ 1. ...' body text. The IA complete-set OCR is a modern GLH
    Publishing reprint scan and is NOT read (CCEL is primary).
  - Each volume ends with footnotes, then CCEL 'Indexes' + link list
    (excluded).

Decisions (see ccel16_hodge_systematic.log):
  - Titles are the BODY chapter titles (title-cased), not the Contents
    titles, where they differ ('THE KNOWLEDGE OF GOD' vs Contents
    'KNOWLEDGE OF GOD'; 'THE ORIGIN OF THE SOUL' vs 'ORIGIN OF THE
    SOUL'; 'THE RESURRECTION' vs 'RESURRECTION'; 'ANTI-THEISTIC
    THEORIES' vs Contents 'ANTI--THEISTIC THEORIES').
  - The part-heading block + part-introduction paragraph at a part
    boundary (e.g. vol. II 'PART III. -- SOTERIOLOGY.' + 'Under this
    head are included...') belongs to the part, not to the preceding
    chapter, and is cut from the preceding chapter's tail.
  - Rule lines and the 'SYSTEMATIC THEOLOGY' running header are
    stripped from chapter texts; chapter endnotes ([n] ...) are kept
    as part of the chapter.
"""
import re
import sqlite3
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/hodge-systematic-theology"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_hodge_systematic.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_hodge_systematic.log"

SOURCE_ID = "hodge_systematic"
SOURCE_TITLE = "Charles Hodge, Systematic Theology (3 vols., 1871)"
RIGHTS_BASIS = ("PD by age; CCEL clean-text source, vols. 1-3, credit CCEL "
                "+ source link, text only (no CCEL introductions/cover art).")

CHAP_RE = re.compile(r"^\s*CHAPTER\s+([IVX]+)\.\s*$")
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX"]

# (volume label, file, body-start line (1-based, first body CHAPTER),
#  part-heading line (1-based) dividing the two parts, expected numerals,
#  part labels in order)
VOLUMES = [
    ("Volume I", "ccel-theology1.txt", 650, 8777,
     ["I", "II", "III", "IV", "V", "VI",
      "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
      "XII", "XIII"],
     ["Introduction", "Part I (Theology Proper)"]),
    ("Volume II", "ccel-theology2.txt", 568, 13802,
     ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX",
      "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
      "XII", "XIII", "XIV"],
     ["Part II (Anthropology)", "Part III (Soteriology)"]),
    ("Volume III", "ccel-theology3.txt", 415, 31193,
     ["XV", "XVI", "XVII", "XVIII", "XIX", "XX", "I", "II", "III", "IV"],
     ["Part III (Soteriology)", "Part IV (Eschatology)"]),
]


def title_case(s):
    small = {"of", "the", "and", "in", "on", "to", "a", "an", "for", "by",
             "with", "or", "at", "from", "unto", "as", "is"}
    words = s.lower().split()
    out = []
    for i, w in enumerate(words):
        if i > 0 and w in small:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def is_rule(line):
    s = line.strip()
    return len(s) > 5 and set(s) == {"_"}


def clean_body(raw_lines):
    out = []
    for ln in raw_lines:
        s = re.sub(r"\s+", " ", ln).strip()
        if is_rule(s) or s == "SYSTEMATIC THEOLOGY":
            continue
        out.append(s)
    res, blanks, started = [], 0, False
    for ln in out:
        if ln == "":
            blanks += 1
            continue
        if not started:
            started = True
            blanks = 0
        if blanks:
            res.extend([""] * min(blanks, 2))
            blanks = 0
        res.append(ln)
    return "\n".join(res).strip()


def parse_volume(vol_label, fname, body_start, part_div, expected, parts, log):
    lines = (RAW / fname).read_text(
        encoding="utf-8", errors="replace").splitlines()
    # Body chapters: CHAPTER lines at/after the body start.
    heads = [(i, m.group(1)) for i, ln in enumerate(lines)
             if (m := CHAP_RE.match(ln)) and i + 1 >= body_start]
    got = [num for _i, num in heads]
    assert got == expected, \
        f"{vol_label}: chapter numerals {got} != expected {expected}"
    # Last chapter ends at the CCEL 'Indexes' heading.
    idx = [i for i, ln in enumerate(lines)
           if ln.strip() == "Indexes" and i > heads[-1][0]]
    assert len(idx) == 1, f"{vol_label}: Indexes headings {len(idx)}"
    end_of_book = idx[0]
    log.append(f"{vol_label}: {len(heads)} body chapters, Indexes at line "
               f"{end_of_book + 1}")
    part_split = len(expected) // 2 if len(parts) == 2 else None
    # Number of chapters in the first part: count numerals before the
    # part-division line.
    n_first = sum(1 for i, _n in heads if i + 1 < part_div)
    rows = []
    for k, (ci, num) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else end_of_book
        seg = lines[ci:end]
        # Title: consecutive non-blank, non-rule lines after CHAPTER.
        j = 1
        while j < len(seg) and seg[j].strip() == "":
            j += 1
        title_lines = []
        while j < len(seg) and seg[j].strip() and not is_rule(seg[j]):
            title_lines.append(seg[j].strip())
            j += 1
        assert title_lines, f"{vol_label} ch {num}: no title"
        if len(title_lines) > 1:
            log.append(f"{vol_label} ch {num}: wrapped title: {title_lines!r}")
        raw_title = " ".join(title_lines).rstrip(".").strip()
        raw_title = re.sub(r"\s+", " ", raw_title)
        # Body: after the title/rule block. Cut at a 'SYSTEMATIC
        # THEOLOGY' running-header line: everything from there is the
        # next part's heading block, not this chapter.
        body_lines = seg[j:]
        cut = None
        for t, ln in enumerate(body_lines):
            if ln.strip() == "SYSTEMATIC THEOLOGY":
                cut = t
                break
        if cut is not None:
            log.append(f"{vol_label} ch {num}: cut part-heading block at "
                       "tail (SYSTEMATIC THEOLOGY line)")
            body_lines = body_lines[:cut]
        text = clean_body(body_lines)
        assert text, f"{vol_label} ch {num}: empty text"
        part = parts[0] if k < n_first else parts[1]
        title = f"{part}, Chapter {num}: {title_case(raw_title)}"
        if not text.startswith("§ 1"):
            if text.startswith("§ 3. Certainty Consistent with Liberty."):
                log.append(f"{title}: NOTE the chapter opens "
                           "with an introductory essay mis-headed '§ 3' in "
                           "the source; the real §§ 1-3 follow in order "
                           "(§ 3 repeats at its proper place). Source "
                           "misprint, text complete.")
            else:
                log.append(f"{title}: opens with an "
                           "introductory paragraph before § 1")
        rows.append((SOURCE_ID, vol_label, title, text))
        log.append(f"  {vol_label} {title} ({len(text)} chars)")
    assert len(rows) == len(expected)
    return rows


def main():
    log = []
    rows = []
    for vol_label, fname, body_start, part_div, expected, parts in VOLUMES:
        rows += parse_volume(vol_label, fname, body_start, part_div,
                             expected, parts, log)
    assert len(rows) == 52, len(rows)
    for _s, _v, t, tx in rows:
        assert t and tx
        assert not re.search(r"<[a-zA-Z/][^>]*>", tx), f"HTML tag in {t!r}"
    log.append("TOTAL hodge_systematic rows: 52 (vol I 19, vol II 23, vol III 10)")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE theology (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
                "volume TEXT, title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_theology_lookup ON theology(source_id, volume, title)")
    con.execute("CREATE TABLE theology_sources (source_id TEXT PRIMARY KEY, title TEXT, "
                "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, "
                "kind TEXT NOT NULL, title TEXT NOT NULL, rights TEXT NOT NULL, "
                "rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT, "
                "tradition TEXT, tradition_label TEXT, sensitivity TEXT)")
    con.execute("INSERT INTO theology_sources VALUES (?,?,?,?,?,?)",
                (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 "Charles Hodge", "2026-11-14"))
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (SOURCE_ID, "theology", SOURCE_TITLE, "Public Domain",
                 RIGHTS_BASIS, None, None, "presbyterian",
                 "Presbyterian (Old School, Princeton)", "general"))
    con.executemany("INSERT INTO theology (source_id, volume, title, text) VALUES (?,?,?,?)",
                    rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM theology").fetchone()[0]
    print(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
