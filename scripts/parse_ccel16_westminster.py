#!/usr/bin/env python3
"""Parse the Westminster Standards (CCEL clean texts) into a staging DB
with the `creeds` table.

One row per chapter / catechism question:
  - "Westminster Confession of Faith" : 33 chapters (1647 text)
  - "Larger Catechism"               : 196 questions
  - "Shorter Catechism"              : 107 questions

CONFESSION VARIANT RULE (PCUS reading throughout):
The CCEL Confession file interleaves the PCUS and UPCUSA recensions in a
parallel text: each section carries a "CHAPTER N (PCUS)" heading and a
"CHAPTER M (UPCUSA)" heading, and the body interleaves bracketed
alternates such as "[PCUS are they] [UPCUSA they are]". The PCUS reading
is used throughout:
  * paired "[PCUS X] [UPCUSA Y]" (either order, incl. the "[PCUSA ...]"
    typo for UPCUSA) -> X
  * standalone "[UPCUSA ...]" -> dropped
  * standalone "[PCUS ...]" -> inner text kept, brackets dropped
The two 1903 PCUS-added chapters (PCUS ch IX "Of the Holy Spirit" and
ch X "Of the Gospel") are NOT part of the 1647 Confession and are
excluded, as is the UPCUSA-only "Of Marriage and Divorce" section
(UPCUSA ch XXIV, a revised text) and the UPCUSA Declaratory Statement.
The 33 retained chapters are numbered in the standard 1647 order
(PCUS XI-XXXV map to standard IX-XXXIII). Book of Confessions reference
numbers ("[6.001]" etc.) are editorial apparatus and are stripped.
Chapter III keeps the PCUS title "Of God's Eternal Decrees" (plural);
the 1647 original reads "Decree" (singular).
"""
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/westminster-standards"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_westminster.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_westminster.log"

SOURCE_ID = "westminster"
SOURCE_TITLE = ("The Westminster Standards: Confession of Faith (1647) + "
                "Larger and Shorter Catechisms")
RIGHTS_BASIS = ("PD by age; CCEL clean-text source, credit CCEL + source "
                "link, text only (no CCEL introductions/cover art); "
                "Confession file interleaves PCUS/UPCUSA variants in "
                "brackets - PCUS reading used throughout. PCUS-only "
                "chapters IX-X (1903 additions, 'Of the Holy Spirit' and "
                "'Of the Gospel') and the UPCUSA-only Marriage and "
                "Divorce section and Declaratory Statement are excluded; "
                "the 33 chapters of the 1647 Confession are retained in "
                "standard order.")
ATTRIBUTION = "Christian Classics Ethereal Library (CCEL)"

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7,
         "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13,
         "XIV": 14, "XV": 15, "XVI": 16, "XVII": 17, "XVIII": 18, "XIX": 19,
         "XX": 20, "XXI": 21, "XXII": 22, "XXIII": 23, "XXIV": 24, "XXV": 25,
         "XXVI": 26, "XXVII": 27, "XXVIII": 28, "XXIX": 29, "XXX": 30,
         "XXXI": 31, "XXXII": 32, "XXXIII": 33, "XXXIV": 34, "XXXV": 35}


def int_to_roman(n):
    table = [(10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, sym in table:
        while n >= v:
            out += sym
            n -= v
    return out


def parse_numeral(tok):
    tok = tok.strip()
    if tok.isdigit():
        return int(tok)
    return ROMAN[tok.upper()]


def collapse_ws(s):
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- variants
# A variant span never crosses a blank line, so forbid "\n\n" inside a match.
SPAN = r"((?:(?!\n\n).)*?)"
PAIRED_PCUS_FIRST = re.compile(r"\[PCUS\s+" + SPAN + r"\]\s*\[UPCUSA\s+" + SPAN + r"\]",
                               re.DOTALL)
PAIRED_UPCUSA_FIRST = re.compile(r"\[UPCUSA\s+" + SPAN + r"\]\s*\[PCUS\s+" + SPAN + r"\]",
                                 re.DOTALL)
PAIRED_PCUSA_TYPO = re.compile(r"\[PCUS\s+" + SPAN + r"\]\s*\[PCUSA\s+" + SPAN + r"\]",
                               re.DOTALL)
STANDALONE_UPCUSA = re.compile(r"\[(?:UPCUSA|PCUSA)\s+" + SPAN + r"\]", re.DOTALL)
STANDALONE_PCUS = re.compile(r"\[PCUS\s+" + SPAN + r"\]", re.DOTALL)
REF_LINE = re.compile(r"^\s*\[6\.\d+(?:\s*/\s*6\.\d+)?\]\s*$")


def resolve_variants(text):
    """Resolve all PCUS/UPCUSA bracket alternates to the PCUS reading."""
    n_paired = 0
    for rx, keep in ((PAIRED_PCUS_FIRST, 1), (PAIRED_UPCUSA_FIRST, 2),
                     (PAIRED_PCUSA_TYPO, 1)):
        text, n = rx.subn(lambda m: m.group(keep), text)
        n_paired += n
    text, n_up = STANDALONE_UPCUSA.subn("", text)
    text, n_pc = STANDALONE_PCUS.subn(lambda m: m.group(1), text)
    return text, n_paired, n_up, n_pc


def clean_confession_body(seg_lines):
    """Drop ref-number lines, resolve variants, tidy whitespace."""
    kept = []
    for ln in seg_lines:
        if REF_LINE.match(ln):
            continue
        kept.append(ln)
    text = "\n".join(kept)
    text, n_paired, n_up, n_pc = resolve_variants(text)
    assert "[PCUS" not in text and "[UPCUSA" not in text and "[PCUSA" not in text, \
        "unresolved variant bracket left in confession body"
    assert "[6." not in text, "reference number left in confession body"
    # tidy: collapse intra-line whitespace runs, drop empty-line runs > 2
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n")]
    out, blanks = [], 0
    for ln in lines:
        if ln == "":
            blanks += 1
            continue
        if blanks:
            out.extend([""] * min(blanks, 1))
            blanks = 0
        out.append(ln)
    return "\n".join(out).strip(), n_paired, n_up, n_pc


EXPECTED_TITLES = [
    "Of the Holy Scripture",
    "Of God, and of the Holy Trinity",
    "Of God's Eternal Decrees",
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
    "Of Repentance Unto Life",
    "Of Good Works",
    "Of The Perseverance of the Saints",
    "Of the Assurance of Grace and Salvation",
    "Of the Law of God",
    "Of Christian Liberty and Liberty of Conscience",
    "Of Religious Worship and the Sabbath Day",
    "Of Lawful Oaths and Vows",
    "Of the Civil Magistrate",
    "Of Marriage and Divorce",
    "Of the Church",
    "Of the Communion of the Saints",
    "Of the Sacraments",
    "Of Baptism",
    "Of the Lord's Supper",
    "Of Church Censures",
    "Of Synods and Councils",
    "Of the State of Man After Death and of the Resurrection of the Dead",
    "Of the Last Judgment",
]

DENOM_LINES = {
    "presbyterian church",
    "in the united states",
    "the united presbyterian church",
    "in the united states of america",
}


def parse_confession():
    text = (RAW / "westminster-confession-ccel.txt").read_text(
        encoding="utf-8", errors="replace")
    sections = re.split(r"(?m)^\s*_+\s*$", text)
    log(f"Confession: {len(sections)} rule-separated segments")
    rows = {}
    skipped = []
    n_paired = n_up = n_pc = 0
    for seg in sections:
        m = re.search(r"CHAPTER\s+([IVXLCDM0-9]+)\s+\(PCUS\)", seg)
        if not m:
            continue
        pcus_num = parse_numeral(m.group(1))
        if pcus_num in (9, 10):
            skipped.append(f"PCUS ch {int_to_roman(pcus_num)} "
                           f"(1903 addition, excluded)")
            continue
        std_num = pcus_num if pcus_num <= 8 else pcus_num - 2
        lines = seg.splitlines()
        # Title: first non-blank line after the CHAPTER heading block.
        hi = next(i for i, ln in enumerate(lines) if "CHAPTER" in ln and "(PCUS)" in ln)
        j = hi + 1
        title = None
        while j < len(lines):
            s = lines[j].strip()
            if s == "" or "CHAPTER" in s and "(UPCUSA)" in s:
                j += 1
                continue
            if s.lower().rstrip(".") in DENOM_LINES:
                j += 1
                continue
            title = s
            break
        assert title, f"no title found for PCUS ch {pcus_num}"
        title_clean, _a, _b, _c = resolve_variants(title)
        title_clean = collapse_ws(title_clean)
        body, p, u, c = clean_confession_body(lines[j + 1:])
        n_paired += p
        n_up += u
        n_pc += c
        assert body, f"empty body for PCUS ch {pcus_num}"
        assert std_num not in rows, f"duplicate standard ch {std_num}"
        rows[std_num] = (title_clean, body)
    for s in skipped:
        log(f"  SKIP: {s}")
    log(f"  UPCUSA-only Marriage and Divorce section (UPCUSA ch XXIV) "
        f"and Declaratory Statement excluded (no PCUS heading)")
    assert sorted(rows) == list(range(1, 34)), f"chapter gaps: {sorted(rows)}"
    for n in range(1, 34):
        got = rows[n][0]
        exp = EXPECTED_TITLES[n - 1]
        assert got == exp, f"ch {n}: title {got!r} != expected {exp!r}"
    log(f"  Variant resolutions: {n_paired} paired, {n_up} standalone "
        f"UPCUSA dropped, {n_pc} standalone PCUS kept")
    out = []
    for n in range(1, 34):
        title, body = rows[n]
        out.append(("Westminster Confession of Faith",
                    f"Chapter {int_to_roman(n)}. {title}", body))
        log(f"  Ch {int_to_roman(n)}: {len(body)} chars :: {title}")
    return out


# ------------------------------------------------------------- catechisms
def parse_catechism(fname, qre, are, volume, expect):
    lines = (RAW / fname).read_text(encoding="utf-8", errors="replace").splitlines()
    starts = [(i, int(m.group(1)), m.group(2).strip())
              for i, ln in enumerate(lines) if (m := qre.match(ln))]
    nums = [n for _, n, _ in starts]
    assert nums == list(range(1, expect + 1)), \
        f"{volume}: question numbers {nums[:5]}...{nums[-5:]} != 1..{expect}"
    rows = []
    for k, (qi, num, qhead) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        # Question text: same-line remainder + wrapped lines up to Answer.
        qparts = [qhead] if qhead else []
        j = qi + 1
        ans_idx = None
        while j < end:
            s = lines[j].strip()
            if are.match(lines[j]):
                ans_idx = j
                break
            if s == "":
                j += 1
                continue
            if s.startswith("_"):
                break  # rule separator: CCEL footer
            qparts.append(s)
            j += 1
        assert ans_idx is not None, f"{volume} Q{num}: no Answer found"
        _am0 = are.match(lines[ans_idx])
        if len(_am0.groups()) == 2:
            assert int(_am0.group(1)) == num, \
                f"{volume} Q{num}: answer number {_am0.group(1)}"
        question = collapse_ws(" ".join(qparts))
        # Answer body: from Answer line to next question / footer.
        am = are.match(lines[ans_idx])
        ans_first = (am.group(len(am.groups())) or "").strip()
        body_lines = [ans_first] if ans_first else []
        for ln in lines[ans_idx + 1:end]:
            if ln.strip().startswith("_"):
                break  # CCEL footer rule
            body_lines.append(ln.rstrip())
        answer = "\n".join(body_lines).strip()
        # trim trailing blank lines, collapse 3+ blank runs to 1
        answer = re.sub(r"\n{3,}", "\n\n", answer)
        assert question and answer, f"{volume} Q{num}: empty question/answer"
        assert not re.search(r"<[a-zA-Z/][^>]*>", answer), f"{volume} Q{num}: HTML?"
        rows.append((volume, f"Q. {num}: {question}",
                     question + "\n\n" + answer))
    log(f"  {volume}: {len(rows)} questions (Q1-Q{expect})")
    return rows


LARGER_Q = re.compile(r"^   Question (\d+):\s*(.*)$")
LARGER_A = re.compile(r"^   Answer:\s*(.*)$")
SHORTER_Q = re.compile(r"^   Q(\d+)[.:]\s*(.*)$")
SHORTER_A = re.compile(r"^   A(\d+)[.:]\s*(.*)$")


def main():
    rows = []
    log("Westminster Confession of Faith:")
    rows += parse_confession()
    log("Larger Catechism:")
    rows += parse_catechism("westminster-larger-catechism-ccel.txt",
                            LARGER_Q, LARGER_A, "Larger Catechism", 196)
    log("Shorter Catechism:")
    rows += parse_catechism("westminster-shorter-catechism-ccel.txt",
                            SHORTER_Q, SHORTER_A, "Shorter Catechism", 107)
    assert len(rows) == 33 + 196 + 107, len(rows)
    for _v, t, tx in rows:
        assert t and tx and tx.strip()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE creeds (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
                "volume TEXT, title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_creeds_lookup ON creeds(source_id, volume, title)")
    con.execute("CREATE TABLE creeds_sources (source_id TEXT PRIMARY KEY, title TEXT, "
                "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                "title TEXT NOT NULL, rights TEXT NOT NULL, rights_basis TEXT NOT NULL, "
                "version TEXT, sha256 TEXT, tradition TEXT, tradition_label TEXT, "
                "sensitivity TEXT)")
    con.execute("INSERT INTO creeds_sources VALUES (?,?,?,?,?,?)",
                (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 ATTRIBUTION, "2026-11-14"))
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (SOURCE_ID, "creeds", SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 "CCEL clean text", None, "presbyterian",
                 "Presbyterian (Westminster Standards)", "general"))
    con.executemany("INSERT INTO creeds (source_id, volume, title, text) VALUES (?,?,?,?)",
                    [(SOURCE_ID, v, t, x) for v, t, x in rows])
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0]
    log(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
