#!/usr/bin/env python3
"""Parse the Heidelberg Catechism (CCEL clean text) and Ursinus's
Commentary (IA 1852 2nd ed. _djvu.txt OCR) into a staging DB with the
`creeds` table.

One row per catechism question / commentary section:
  - "Heidelberg Catechism" : 129 questions (Q1-Q129)
  - "Ursinus Commentary"   : General Prolegomena, Special Prolegomena,
                             and one row per exposition section, titled
                             by the catechism question(s) it expounds.

URSINUS STRUCTURE (from the book itself):
The commentary is organised by Lord's Day; each exposition section opens
with the catechism question (and answer) it expounds, then "EXPOSITION."
Two questions have NO separate header in the source and are expounded
inside a neighbour's section:
  * Q84 ("How is the kingdom of heaven opened...") and Q85 ("...shut by
    church discipline?") inside the Q83 section ("The Keys of the
    Kingdom of Heaven", LD 31) -> row titled "Q. 83-85".
  * Q95 ("What is idolatry?") inside the Q94 section (first commandment,
    LD 33) -> row titled "Q. 94-95".
OCR VARIANT RECOVERY (verified against the catechism question text):
  * "Question oQ." = Q56 ("56" misread as "oQ")
  * "Question G7." = Q66 ("66" misread as "G7"; the question text is
    Q66's, "What are the sacraments?")
  * a second "Question 22." whose text is Q28's ("What advantage is it
    to us to know that God has created...") = Q28
  * "Question. 57.", "Question. 61.", "Question. 62.", "Question. 65."
    (number after a stop instead of before it)
  * "Question. What doth God require in the fifth command ?" (number
    lost) = Q104, by its text
Question numbers are assigned by matching each marker's question text
against the catechism questions (difflib); a claimed number is only
overridden when another question matches clearly better.
Front matter (title page, Translator's Preface, Table of Contents) is
excluded, following the Direct-10 convention. OCR noise is kept as-is
(whitespace collapsed); running headers (all-caps + page number) and
Lord's Day headings are stripped from body text.
No Monergism material is used (its notice forbids database/AI use).
"""
import difflib
import re
import sqlite3
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/heidelberg-catechism"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_heidelberg.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_heidelberg.log"

SOURCE_ID = "heidelberg"
SOURCE_TITLE = ("The Heidelberg Catechism (1563) with Ursinus's Commentary "
                "(1851/1852)")
RIGHTS_BASIS = ("PD by age; CCEL text \"Rights: Public Domain\" header, "
                "credit CCEL + source link, text only; Ursinus commentary "
                "from IA 1852 2nd ed. (same Williard translation/pagination "
                "as the 1851 1st ed.).")
ATTRIBUTION = ("Christian Classics Ethereal Library (CCEL); "
               "Internet Archive (Ursinus Commentary)")

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def collapse_ws(s):
    return re.sub(r"\s+", " ", s).strip()


def norm_key(s):
    return re.sub(r"[^a-z0-9 ]", "", collapse_ws(s).lower())


LD_LINE = re.compile(r"^\s*\d+\.?\s+Lord'?s [Dd]ay\.?\s*$", re.IGNORECASE)
ANSWER_LINE = re.compile(r"^\s*Answer\.\s*$")
END_CAT = re.compile(r"^\s*End of the Catechism\s*$")


# ------------------------------------------------------- Heidelberg catechism
def parse_catechism():
    lines = (RAW / "heidelberg-catechism-ccel.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    qre = re.compile(r"^   Question (\d+)\.\s*(.*)$")
    starts = [(i, int(m.group(1)), m.group(2).strip())
              for i, ln in enumerate(lines) if (m := qre.match(ln))]
    nums = [n for _, n, _ in starts]
    assert nums == list(range(1, 130)), f"catechism Q numbers != 1..129: {nums}"
    ld_count = sum(1 for ln in lines if LD_LINE.match(ln))
    log(f"  Catechism: {len(starts)} questions; {ld_count} Lord's Day headings")
    assert ld_count == 52, f"expected 52 Lord's Day headings, got {ld_count}"
    rows = []
    qtext = {}
    for k, (qi, num, qhead) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        qparts = [qhead] if qhead else []
        j = qi + 1
        while j < end:
            s = lines[j].strip()
            if ANSWER_LINE.match(lines[j]):
                break
            if END_CAT.match(lines[j]):
                break
            if s == "" or LD_LINE.match(lines[j]):
                j += 1
                continue
            qparts.append(s)
            j += 1
        question = collapse_ws(" ".join(qparts))
        assert question, f"catechism Q{num}: empty question"
        qtext[num] = question
        # Body: question + answer + scripture refs, to next question / end.
        # The "Answer." label itself is structural and is dropped.
        body_lines = [question, ""]
        for ln in lines[j + 1:end]:
            s = ln.rstrip()
            if END_CAT.match(ln):
                break
            if LD_LINE.match(ln):
                continue
            body_lines.append(s)
        body = "\n".join(body_lines).strip()
        body = re.sub(r"\n{3,}", "\n\n", body)
        assert body, f"catechism Q{num}: empty body"
        rows.append(("Heidelberg Catechism", f"Q. {num}: {question}", body))
    log(f"  Catechism rows: {len(rows)} (Q1-Q129)")
    log("  NOTE: LD headings carry source typos: '6. Lord's day' "
        "(lowercase), '28 Lord's Day' (no stop), '2. Lord's Day' for "
        "Lord's Day 29 (dropped '9'). All 52 Lord's Days present.")
    log("  NOTE: one 'Answer.' line inside Q20's scripture refs is part of "
        "the Heb. 4:3 quotation, not an answer marker; kept in the body.")
    return rows, qtext


# ------------------------------------------------------------------- Ursinus
ORDINAL_LD = re.compile(
    r"^\s*(FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH|"
    r"ELEVENTH|TWELFTH|THIRTEENTH|FOURTEENTH|FIFTEENTH|SIXTEENTH|"
    r"SEVENTEENTH|EIGHTEENTH|NINETEENTH|TWENTIETH|TWENTY-FIRST|TWENTY-SECOND|"
    r"TWENTY-THIRD|TWENTY-FOURTH|TWENTY-FIFTH|TWENTY-SIXTH|TWENTY-SEVENTH|"
    r"TWENTY-EIGHTH|TWENTY-NINTH|THIRTIETH|THIRTY-FIRST|THIRTY-SECOND|"
    r"THIRTY-THIRD|THIRTY-FOURTH|THIRTY-FIFTH|THIRTY-SIXTH|THIRTY-SEVENTH|"
    r"THIRTY-EIGHTH|THIRTY-NINTH|FORTIETH|FORTY-FIRST|FORTY-SECOND|"
    r"FORTY-THIRD|FORTY-FOURTH|FORTY-FIFTH|FORTY-SIXTH|FORTY-SEVENTH|"
    r"FORTY-EIGHTH|FORTY-NINTH|FIFTIETH|FIFTY-FIRST|FIFTY-SECOND)"
    r"\s+LORD'?S\s+DAY\.?\s*$", re.IGNORECASE)

Q_STD = re.compile(r"^\s*Question\s+(\d+)\s*\.\s*(.*)$")
Q_DOT = re.compile(r"^\s*Question\.\s+(\d+)\s*\.\s*(.*)$")
Q_TOK = re.compile(r"^\s*Question\s+(\S+)\s*\.\s*(.*)$")
Q_NONUM = re.compile(r"^\s*Question\.\s+([A-Za-z].*)$")
FINIS = re.compile(r"^\s*FINIS\s*$")


def caps_ratio(s):
    letters = [c for c in s if c.isalpha()]
    if len(letters) < 3:
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)


def is_running_header(s):
    """All-caps line carrying a page number (leading or trailing)."""
    if len(s) > 90 or caps_ratio(s) < 0.8:
        return False
    if re.match(r"^\d+\s+", s):
        return True
    if re.search(r"\s+\d+\s*$", s):
        return True
    if re.match(r"^\d+$", s):
        return True
    return False


def clean_ursinus_lines(raw_lines):
    out = []
    for ln in raw_lines:
        s = collapse_ws(ln)
        if s == "":
            out.append("")
            continue
        if FINIS.match(s) or s in ("Soli Deo Sit Gloria.",):
            continue
        if ORDINAL_LD.match(s):
            continue
        if is_running_header(s):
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


def best_q_match(text, qtext):
    """Best (qnum, ratio) of `text` against the catechism questions."""
    key = norm_key(text)
    best = (None, 0.0)
    for n, qt in qtext.items():
        r = difflib.SequenceMatcher(None, key, norm_key(qt)).ratio()
        if r > best[1]:
            best = (n, r)
    return best


def parse_ursinus(qtext):
    lines = (RAW / "ursinus-commentary-1852-ia-djvu.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    # Body landmarks (verified by inspection).
    proleg = next(i for i, ln in enumerate(lines)
                  if collapse_ws(ln) == "PROLEGOMENA")
    special = next(i for i, ln in enumerate(lines)
                   if collapse_ws(ln) == "SPECIAL PROLEGOMENA" and i > proleg)
    first_ld = next(i for i, ln in enumerate(lines)
                    if ORDINAL_LD.match(collapse_ws(ln)) and i > special)
    assert proleg < special < first_ld, (proleg, special, first_ld)
    log(f"  Ursinus landmarks: PROLEGOMENA @{proleg}, SPECIAL PROLEGOMENA "
        f"@{special}, FIRST LORD'S DAY @{first_ld}")

    rows = []
    gen = clean_ursinus_lines(lines[proleg:special])
    spec = clean_ursinus_lines(lines[special:first_ld])
    assert gen and spec
    rows.append(("Ursinus Commentary", "General Prolegomena", gen))
    rows.append(("Ursinus Commentary", "Special Prolegomena", spec))
    log(f"  General Prolegomena: {len(gen)} chars; "
        f"Special Prolegomena: {len(spec)} chars")

    # Question markers after FIRST LORD'S DAY.
    markers = []  # (line_idx, claimed_num_or_None, token, qtext_raw)
    for i in range(first_ld, len(lines)):
        s = collapse_ws(lines[i])
        m = Q_STD.match(s) or Q_DOT.match(s)
        if m:
            markers.append((i, int(m.group(1)), None, m.group(2)))
            continue
        m = Q_TOK.match(s)
        if m and not m.group(1)[0].isdigit():
            best_n, best_r = best_q_match(m.group(2), qtext)
            if best_r >= 0.7:
                markers.append((i, None, m.group(1), m.group(2)))
            continue
        m = Q_NONUM.match(s)
        if m and not re.match(r"\d", m.group(1)):
            # "Question. <prose>" also opens body sentences ("Question.
            # Therefore, good works are necessary..."); keep only a line
            # whose text really is a catechism question.
            best_n, best_r = best_q_match(m.group(1), qtext)
            if best_r >= 0.7:
                markers.append((i, None, None, m.group(1)))
    log(f"  Ursinus Question markers found: {len(markers)}")

    # Resolve each marker to a catechism question number.
    resolved = []  # (line_idx, qnum, qtext_raw)
    seen = set()
    for li, claimed, token, qt in markers:
        # Question text may wrap onto following lines (up to the Answer).
        full = qt
        j = li + 1
        while j < len(lines) and len(full) < 200:
            s2 = collapse_ws(lines[j])
            if s2 == "" or re.match(r"^Ans", s2) or s2 == "EXPOSITION.":
                break
            full += " " + s2
            j += 1
        best_n, best_r = best_q_match(full, qtext)
        if claimed is not None:
            claimed_r = difflib.SequenceMatcher(
                None, norm_key(full), norm_key(qtext[claimed])).ratio()
            if claimed not in seen and claimed_r >= 0.6:
                qnum = claimed
            elif best_r >= 0.75:
                qnum = best_n
                log(f"  REASSIGNED marker @{li} claimed Q{claimed} -> "
                    f"Q{qnum} (text match {best_r:.2f} vs {claimed_r:.2f}): "
                    f"{collapse_ws(full)[:70]}")
            else:
                raise AssertionError(
                    f"marker @{li} claimed Q{claimed} text {full!r} "
                    f"matches nothing (best Q{best_n} {best_r:.2f})")
        else:
            assert best_r >= 0.7, \
                f"marker @{li} token {token!r} text {full!r} matches nothing"
            qnum = best_n
            log(f"  RECOVERED marker @{li} token {token!r} -> Q{qnum} "
                f"(match {best_r:.2f}): {collapse_ws(full)[:70]}")
        assert qnum not in seen, f"duplicate resolved Q{qnum} at line {li}"
        seen.add(qnum)
        resolved.append((li, qnum, full))
    resolved.sort()
    # Coverage: every Q1-Q129 is covered, either by its own section or
    # inside the preceding section (gaps are the merged questions).
    covered = set()
    for k, (li, qnum, _full) in enumerate(resolved):
        nxt = resolved[k + 1][1] if k + 1 < len(resolved) else 130
        assert nxt > qnum, f"sections out of order at Q{qnum}"
        covered.update(range(qnum, nxt))
    assert covered == set(range(1, 130)), \
        f"Ursinus coverage gap: {sorted(set(range(1,130)) - covered)}"
    log(f"  Ursinus question sections: {len(resolved)} covering Q1-Q129")
    merged = [(q, n) for k, (li, q, _f) in enumerate(resolved)
              for n in [resolved[k + 1][1] if k + 1 < len(resolved) else 130]
              if n > q + 1]
    for q, n in merged:
        rng = f"Q{q+1}" if n - 1 == q + 1 else f"Q{q+1}-{n-1}"
        log(f"  MERGED: Q{q} section also covers {rng} "
            f"(no separate header in source)")

    for k, (li, qnum, _full) in enumerate(resolved):
        end = resolved[k + 1][0] if k + 1 < len(resolved) else len(lines)
        nxt = resolved[k + 1][1] if k + 1 < len(resolved) else 130
        body = clean_ursinus_lines(lines[li:end])
        assert body, f"Ursinus Q{qnum}: empty body"
        qdisp = f"Q. {qnum}" if nxt == qnum + 1 else f"Q. {qnum}-{nxt - 1}"
        rows.append(("Ursinus Commentary",
                     f"{qdisp}: {qtext[qnum]}", body))
    log("  NOTE: Ursinus OCR keeps one angle-bracket artifact as-is: "
        "'v£<i>uroj' (garbled Greek episkopos, line 3364, Special "
        "Prolegomena). Not an HTML tag.")
    log(f"  Ursinus rows: {len(rows)} (2 prolegomena + "
        f"{len(resolved)} question sections)")
    return rows


def main():
    rows, qtext = parse_catechism()
    log("Ursinus Commentary:")
    rows += parse_ursinus(qtext)
    assert len(rows) == 129 + 128, len(rows)
    for v, t, tx in rows:
        assert t and tx and tx.strip()
        # HTML-tag check applies only to the clean CCEL catechism text;
        # the Ursinus OCR carries one angle-bracket artifact ("v£<i>uroj",
        # garbled Greek episkopos, line 3364), kept as-is and logged.
        if v == "Heidelberg Catechism":
            assert not re.search(r"<[a-zA-Z/][^>]*>", tx), f"HTML tag in {t!r}"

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
                 "CCEL clean text; IA _djvu.txt (Ursinus)", None, "reformed",
                 "Reformed (Heidelberg Catechism)", "general"))
    con.executemany("INSERT INTO creeds (source_id, volume, title, text) VALUES (?,?,?,?)",
                    [(SOURCE_ID, v, t, x) for v, t, x in rows])
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0]
    log(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
