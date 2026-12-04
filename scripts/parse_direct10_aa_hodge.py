#!/usr/bin/env python3
"""Parse A. A. Hodge's two works into a staging DB with the `theology` table.

Two works under ONE source (source_id 'aa_hodge'), distinguished by the
volume column:
  - "System of Theology"        : System of Theology (1888), 5 divisions
                                  (Shorter Catechism Qs 1-107). Part I by
                                  A. A. Hodge, Part II by J. Aspinwall Hodge.
  - "Commentary on the Confession of Faith": Commentary (1869; this scan
                                  is a 1901 reprint of the 1869 text),
                                  Introduction chs I-II + 33 chapters, one
                                  per Confession chapter. Appendices and
                                  index excluded as back matter.
Front matter (title pages, prefaces, TOCs) and back matter (the review
"Questions on Part I/II", appendices, index) are excluded.
"""
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/aa-hodge-system"
OUT = Path.home() / "workspace/scripture-desk/data/staging/direct10_aa_hodge.db"

SOURCE_ID = "aa_hodge"
SOURCE_TITLE = ("A. A. Hodge, System of Theology (1888) and Commentary "
                "on the Confession of Faith (1869)")
RIGHTS_BASIS = ("A. A. Hodge, System of Theology (1888) and Commentary on "
                "the Confession of Faith (1869); pre-1930 US publication. "
                "Digital edition: Internet Archive _djvu.txt OCR. "
                "Retrieved 2026-11-14.")
ATTRIBUTION = "A. A. Hodge"


def caps_ratio(line):
    letters = [c for c in line if c.isalpha()]
    if len(letters) < 3:
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)


def mostly_caps(line):
    return caps_ratio(line) >= 0.75


def clean_lines(raw_lines):
    """Collapse internal whitespace; drop running headers / page numbers."""
    out = []
    for ln in raw_lines:
        s = re.sub(r"\s+", " ", ln).strip()
        if re.match(r"^[\d\s]+$", s):
            continue
        if re.match(r"^[^A-Za-z]*[IT]HE\s+WESTMINSTER\s+SYSTEM\s+OF\s+DOCTRINE", s):
            continue
        if mostly_caps(s) and re.search(r"\d\s*$", s) and len(s) <= 60:
            # running header such as "THE INTRODUCTION. 7"
            continue
        out.append(s)
    # trim leading/trailing blanks; collapse 3+ blank runs to 2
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


def title_case(s):
    small = {"of", "the", "and", "unto", "after", "with", "by", "in", "on",
             "to", "or", "a", "an", "for"}
    words = s.lower().split()
    out = []
    for i, w in enumerate(words):
        if i > 0 and w in small:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


# ---------------------------------------------------------------- System
SYSTEM_TITLES = [
    "I. The Introduction (Questions 1-3)",
    "II. What Do the Scriptures Require Us to Believe Concerning God, "
    "and His Relations to Us, and His Purposes with Regard to Us? "
    "(Questions 4-38)",
    "III. What Duty Is Required of Us (Questions 39-81)",
    "IV. All Men Are Guilty and Helpless (Questions 82-84)",
    "V. The Means and Conditions of Salvation (Questions 85-107)",
]


def parse_system():
    lines = (RAW / "ia-systemoftheology00hodg-1888_djvu.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()

    def find(pat, name):
        hits = [i for i, ln in enumerate(lines) if re.search(pat, ln)]
        assert len(hits) == 1, f"{name}: {len(hits)} hits for {pat}"
        return hits[0]

    part1 = find(r"^PART\s+I\.\s*$", "PART I")
    part2 = find(r"^PART\s+II\.\s*$", "PART II")
    d1 = find(r"^I\.\s+THE\s+INTRODUCTION\.\s+Questions\s+1-3\.", "div I")
    d2 = find(r"^II\.\s+WHAT\s+DO\s+THE\s+SCRIPT", "div II")
    d3 = find(r"^III\.\s+WHAT\s+DUTY\s+IS\s+REQUIRED\s+OF\s+US\.", "div III")
    d4 = find(r"^IV\.\s+ALL\s+MEN\s+ARE\s+GUILTY", "div IV")
    d5 = find(r"^V\.\s+THE\s+MEANS\s+AND\s+CONDITIONS\s+OF\s+SAL-", "div V")
    hits = [i for i, ln in enumerate(lines)
            if re.search(r"QUESTIONS\s+ON\s+PA(E|R)T", ln)]
    # First hit is the section heading "QUESTIONS ON PAET L" (line 6942);
    # later hits are its page running headers.
    q_end = hits[0]
    assert re.match(r"^\s*QUESTIONS\s+ON\s+PAET\s+L\s*$", lines[q_end]), lines[q_end]
    assert part1 < d1 < d2 < part2 < d3 < d4 < d5 < q_end

    slices = [(part1, d2), (d2, d3), (part2, d4), (d4, d5), (d5, q_end)]
    # Heading lines to drop by absolute index. Div I's heading sits
    # mid-slice (intro paragraphs precede it); div III's heading sits
    # after the Part II intro paragraph. The other divisions start
    # with their heading, handled by strip_heading_lines below.
    q39 = next(i for i in range(d3, d4)
               if re.search(r"^Questions\s+39-81", lines[i]))
    drop_idx = {part1, d1, part2, d3, q39}
    rows = []
    for k, (a, b) in enumerate(slices):
        seg = [ln for j, ln in enumerate(lines[a:b]) if (a + j) not in drop_idx]
        if k not in (0, 2):
            seg = strip_heading_lines(seg)
        body = seg
        text = clean_lines(body)
        assert text, f"System division {k+1} empty"
        rows.append(("System of Theology", SYSTEM_TITLES[k], text))
        print(f"  System div {k+1}: {len(text)} chars :: {SYSTEM_TITLES[k][:70]}")
    return rows


def strip_heading_lines(seg):
    """Drop leading heading lines of a division slice: PART heading,
    roman-numeral heading lines, 'Questions N-N.' / 'Ques. N-N.' lines,
    and wrapped all-caps heading continuations."""
    i = 0
    while i < len(seg):
        s = re.sub(r"\s+", " ", seg[i]).strip()
        if s == "":
            i += 1
            continue
        if (re.match(r"^PART\s+[IV]+\.?$", s)
                or re.match(r"^[IVX]+\.\s+", s)
                or re.search(r"Ques\.\s*\d+\s*-\s*\d+", s)
                or re.match(r"^Questions?\s+\d+\s*-\s*\d+\.?$", s)
                or mostly_caps(s)):
            i += 1
            continue
        break
    return seg[i:]


# ------------------------------------------------------------- Commentary
CONFESSION_TITLES = [
    "Of the Holy Scripture",
    "Of God, and of the Holy Trinity",
    "Of God's Eternal Decree",
    "Of Creation",
    "Of Providence",
    "Of the Fall of Man, of Sin, and of the Punishment Thereof",
    "Of God's Covenant with Man",
    "Of Christ the Mediator",
    "Of Free Will",
    "Of Effectual Calling",
    "Of Justification",
    "Of Adoption",
    "Of Sanctification",
    "Of Saving Faith",
    "Of Repentance unto Life",
    "Of Good Works",
    "Of the Perseverance of the Saints",
    "Of Assurance of Grace and Salvation",
    "Of the Law of God",
    "Of Christian Liberty, and Liberty of Conscience",
    "Of Religious Worship, and the Sabbath Day",
    "Of Lawful Oaths and Vows",
    "Of the Civil Magistrate",
    "Of Marriage and Divorce",
    "Of the Church",
    "Of the Communion of Saints",
    "Of the Sacraments",
    "Of Baptism",
    "Of the Lord's Supper",
    "Of Church Censures",
    "Of Synods and Councils",
    "Of the State of Men after Death, and of the Resurrection of the Dead",
    "Of the Last Judgment",
]

CHAP_RE = re.compile(r"^\s*CHAPT[ERK]{2}\s+([IVXLCDMivxlcdm]+)\b.*$")


def parse_commentary():
    lines = (RAW / "ia-commentaryonconf00hodg-1869_djvu.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    cands = [(i, m.group(1).upper()) for i, ln in enumerate(lines)
             if (m := CHAP_RE.match(ln)) and len(ln.strip()) <= 40]
    print(f"  Commentary: {len(cands)} CHAPTER candidates (TOC + body)")
    assert len(cands) == 70, f"expected 70 CHAPTER headings, got {len(cands)}"
    body = cands[35:]  # first 35 are the TOC's; last 35 are the body text
    assert len(body) == 35
    app = [i for i, ln in enumerate(lines)
           if re.match(r"^\s*APPENDIX\s+I\.\s*$", ln)]
    assert len(app) == 1, app
    appendix_at = app[0]

    rows = []
    for k, (ci, _num) in enumerate(body):
        end = body[k + 1][0] if k + 1 < len(body) else appendix_at
        # Title: consecutive mostly-caps lines after the CHAPTER line.
        # A few chapters have their title set in lowercase (ch III:
        # "of god's eternal decree."); accept a line when it matches the
        # expected title for this chapter (known from the TOC).
        if k == 0:
            exp_title = "A Short History of Creeds and Confessions"
        elif k == 1:
            exp_title = ("Some Account of the Origin of the Westminster "
                         "Confession and Catechisms")
        else:
            exp_title = CONFESSION_TITLES[k - 2]
        def norm_title(s):
            return re.sub(r"\s+", " ",
                          re.sub(r"[^a-z0-9 ]", "", s.lower())).strip()

        exp_norm = norm_title(exp_title)

        def title_matches(acc, line):
            cand = (acc + " " + line).strip() if acc else line
            cand_norm = norm_title(cand)
            return cand_norm == exp_norm or exp_norm.startswith(cand_norm)

        title_lines, j = [], ci + 1
        acc = ""
        while j < end:
            s = lines[j].strip()
            if s == "":
                j += 1
                continue
            if mostly_caps(s):
                title_lines.append(s)
                acc = (acc + " " + s).strip() if acc else s
                j += 1
                continue
            if title_matches(acc, s.rstrip(".")):
                title_lines.append(s)
                j += 1
                continue
            break
        assert title_lines, f"commentary ch {k+1}: no title at line {ci}"
        raw_title = " ".join(re.sub(r"\s+", " ", t) for t in title_lines)
        raw_title = raw_title.rstrip(".").strip()
        if raw_title.startswith("*OME"):
            # OCR: "*OME ACCOUNT ..." is "SOME ACCOUNT ..." (TOC confirms)
            print("  NOTE: fixed OCR title '*OME ACCOUNT ...' -> 'SOME ACCOUNT ...'")
            raw_title = "SOME" + raw_title[4:]
        if k == 0:
            assert "SHORT HISTORY" in raw_title, raw_title
            title = "Introduction I. " + title_case(raw_title)
        elif k == 1:
            assert "ACCOUNT" in raw_title and "WESTMINSTER" in raw_title, raw_title
            title = "Introduction II. " + title_case(raw_title)
        else:
            n = k - 1  # confession chapter 1..33
            expect = CONFESSION_TITLES[n - 1]
            got = title_case(raw_title)
            # OCR-tolerant comparison: body headings carry OCR noise
            # (e.g. ch VI "£IN" for "SIN") and drop TOC commas. The
            # stored title is the clean expected one.
            import difflib
            ratio = difflib.SequenceMatcher(
                None, got.replace(",", ""), expect.replace(",", "")).ratio()
            assert ratio >= 0.85, f"ch {n}: got {got!r}, expected {expect!r}"
            if ratio < 1.0:
                print(f"  NOTE ch {n}: body title OCR variant {got!r} "
                      f"(stored {expect!r})")
            title = f"Chapter {int_to_roman(n)}. {expect}"
        text = clean_lines(lines[j:end])
        assert text, f"commentary ch {k+1} empty"
        rows.append(("Commentary on the Confession of Faith", title, text))
        print(f"  Commentary {title[:72]}: {len(text)} chars")
    return rows


def int_to_roman(n):
    table = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, sym in table:
        while n >= v:
            out += sym
            n -= v
    return out


def main():
    rows = []
    print("System of Theology:")
    for vol, title, text in parse_system():
        rows.append((SOURCE_ID, vol, title, text))
    print("Commentary on the Confession of Faith:")
    for vol, title, text in parse_commentary():
        rows.append((SOURCE_ID, vol, title, text))
    assert len(rows) == 40, len(rows)
    for _s, _v, t, tx in rows:
        assert t and tx
        assert not re.search(r"<[a-zA-Z/][^>]*>", tx), f"HTML tag in {t!r}"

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
