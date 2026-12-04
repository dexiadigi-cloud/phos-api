#!/usr/bin/env python3
"""Parse the Baptist catechisms (Collins 1764 + Keach 1851) into a staging
DB with a `creeds` table (one row per question).

Sources (ONE folder only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/baptist-catechisms/
      keachs-catechism-1851-ia-djvu.txt   (clean, primary text)
      baptist-catechism-1764-collins-ia-djvu.txt (rough OCR, long-s)

Output:
  ~/workspace/scripture-desk/data/staging/round4_baptist_catechisms.db
  (staging only; the live study.db is never touched)

Dedup (verified against the staged files 2026-11-16): the two printings
are ONE lineage, not two independent texts, with a one-question
numbering difference. Keach 1851 has 113 questions (Q1-Q113); Collins
1764 has 114. Alignment is 1:1 through Q94; Keach Q95 = Collins Q95
("How is the Word to be read and heard..."); COLLINS Q96 ("How do
Baptism and the Lord's Supper become effectual means of Salvation?")
has NO Keach counterpart; Keach Q96 ("What is Baptism?") = Collins
Q97, through Keach Q113 (Conclusion) = Collins Q114. Row plan: 114
rows, numbered per Collins (Q1-Q114). Q96's text comes from Collins
1764 (rough OCR, long-s normalized); all other rows come from Keach
1851 (clean). The ~56 loose Collins Q-markers recovered are
cross-checked against Keach (aligned numbering, fuzzy question-text
match) and the agreement is logged.

Keach marker quirks (all handled by ordinal position, not the printed
number): Q50 is misread as "Q. 5 ." (the "0" dropped); Q19 reads
"Q. 19 ." (space before the period); Q105 has no period ("Q. 105").
The appendix after Q113 (Lord's Prayer text, hymns, Ten Commandments)
is EXCLUDED - Q113's row ends at the "THE LORD'S PRAYER." heading.
Running heads ("THE BAPTIST CATECHISM. 7" etc., with assorted leading
punctuation/page numbers) are stripped.

Q1 wording differs between the printings (verified): Keach "Who is the
first and best of beings?" vs Collins "Who is the first and chiefest
Being?" (Collins: "HO is the Fifi and Chiefeft Being?" - the "W" lost,
long-s misread as "f"). Rows use the Keach wording; the variant is
recorded here and in rights_basis.

Collins Q96 title: the question lines as printed are badly garbled
("(). 96, How do Baptiſm and the Lord's Supper * / come re means of
Salvation ?" - "become effectual" largely lost to OCR). The title uses
the reconstructed question "How do Baptism and the Lord's Supper
become effectual means of Salvation?" - every word of it is attested
in the staged Collins file itself (the answer's first line reads
"Baptiſm and the Lord's Supper become effectual means of Salvation").
The reconstruction is logged, not silently substituted.

Row design: volume "Baptist Catechism"; title "Q. N: <question text>";
text = question + answer including proof texts, reflowed.
"""
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/baptist-catechisms"
OUT = Path.home() / "workspace/scripture-desk/data/staging/round4_baptist_catechisms.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/round4_baptist_catechisms.log"

SOURCE_ID = "baptist_catechisms"
SOURCE_TITLE = ("The Baptist Catechism (Collins 1764 printing; "
                "Keach 1851 printing)")
RIGHTS_BASIS = (
    "Public Domain by age; Benjamin Keach d. 1704 (catechism first "
    "published 1695, attributed to Keach; the 1764 Collins printing "
    "and the 1851 Keach printing are one lineage - see below), "
    "Internet Archive _djvu.txt. ONE SOURCE, TWO PRINTINGS: the 1764 "
    "Collins printing (114 questions) and the 1851 Keach printing "
    "(113 questions) are a single lineage with a one-question "
    "numbering difference - Collins Q96 ('How do Baptism and the "
    "Lord's Supper become effectual means of Salvation?') has no "
    "Keach counterpart; Keach Q96 ('What is Baptism?') = Collins Q97, "
    "through Keach Q113 = Collins Q114. Rows are numbered per Collins "
    "(Q1-Q114); Q96's text is from Collins 1764, all other rows from "
    "Keach 1851. WORDING CAVEAT: no 1695 printing was found anywhere, "
    "so the 1695-vs-1764 wording identity is unverified - the 1764 "
    "printing stands in, and Q1 differs between the two staged "
    "printings (Keach 'first and best of beings' vs Collins 'first "
    "and chiefest Being'). The appendix after Q113 (Lord's Prayer "
    "text, hymns, Ten Commandments) is excluded - not catechism "
    "questions."
)
VERSION = "IA _djvu.txt"
ATTRIBUTION = "Internet Archive"
RETRIEVED = "2026-11-16"
TRADITION = "baptist"
TRADITION_LABEL = "Baptist (Collins/Keach catechisms)"
VOLUME = "Baptist Catechism"

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def read_lines(path):
    return path.read_text(encoding="utf-8", errors="replace").split("\n")


def reflow(lines):
    """Reflow hard-wrapped lines into paragraphs (same as the MacLaren /
    Owen round-4 parsers)."""
    out_paras = []
    cur = []
    for line in lines:
        s = line.rstrip()
        if s.strip() == "":
            if cur:
                out_paras.append(" ".join(cur))
                cur = []
            continue
        s = s.strip()
        if cur and cur[-1].endswith("-") and s[:1].islower():
            cur[-1] = cur[-1][:-1] + s
        else:
            cur.append(s)
    if cur:
        out_paras.append(" ".join(cur))
    return "\n\n".join(out_paras)


HEAD_RE = re.compile(r"^\s*[^A-Za-z0-9]*\d*\s*THE BAPTIST CATECHISM\.?\s*\d*\s*$")
ANS_RE = re.compile(r"^[^A-Za-z]*A\.\s")  # answer start; tolerates a stray
# leading period (Q27's answer line reads ". A. Christ executes...")


def find_answer(lines):
    """Index of the first answer line ('A. ...') in a section, or None."""
    for j, ln in enumerate(lines):
        if ANS_RE.match(ln.strip()):
            return j
    return None


def is_running_head(s):
    return bool(HEAD_RE.match(s.strip()))


def clean(lines):
    return [ln for ln in lines if not is_running_head(ln)]


def norm_long_s(s):
    """Long-s (U+017F) -> s; the Collins 1764 OCR uses long-s throughout."""
    return s.replace("\u017f", "s").replace("\u017f".upper(), "S")


def norm_words(s):
    """Lowercased alphanumeric words, for fuzzy question comparison."""
    s = norm_long_s(s).lower()
    return re.findall(r"[a-z0-9]+", s)


# ---------------------------------------------------------------- Keach

KEACH_Q_RE = re.compile(r"^\s*Q\.\s*(\d+)\s*\.?\s")


def parse_keach(lines):
    """Return (questions, appendix_line): questions is a list of
    (ordinal, printed, marker_line, question_text, answer_text)."""
    appendix = next(i for i, ln in enumerate(lines)
                    if ln.strip() == "THE LORD'S PRAYER.")
    markers = []
    for i, ln in enumerate(lines):
        if i >= appendix:
            break
        m = KEACH_Q_RE.match(ln)
        if m:
            markers.append((i, int(m.group(1))))
    assert len(markers) == 113, f"Keach: expected 113 Q markers, got {len(markers)}"
    questions = []
    for k, (li, printed) in enumerate(markers):
        ordinal = k + 1
        if printed != ordinal:
            log(f"  Keach Q{ordinal}: printed number is {printed} "
                f"(line {li}): {lines[li].strip()[:60]}")
        end = markers[k + 1][0] if k + 1 < len(markers) else appendix
        section = clean(lines[li:end])
        # split question (marker line .. "A." line) from answer ("A." .. end)
        a_idx = find_answer(section)
        assert a_idx is not None, f"Keach Q{ordinal}: no 'A.' answer line"
        q_lines = section[:a_idx]
        a_lines = section[a_idx:]
        # strip the "Q. N." prefix from the first question line
        q_lines[0] = KEACH_Q_RE.sub("", q_lines[0], count=1)
        question = reflow(q_lines).strip()
        answer = reflow(a_lines).strip()
        questions.append((ordinal, printed, question, answer))
    return questions, appendix


# ---------------------------------------------------------------- Collins

COLLINS_Q_RE = re.compile(r"^.{0,6}?Q\.\s*[-,]?(\d{1,3})\b\s*[.,]?\s*(?=\S)")
# Up to 6 chars may precede "Q." on the line (a page fragment from the
# facing page, e.g. "we Q. 19.", "QQ. 8.", "85 Q. 56:"); question text
# must follow the number, which rejects running-head fragments such as
# "C 3 - Q. 84" (a bare number with no question text after it). The
# trailing (?=\S) is a lookahead, so the same pattern strips the marker
# prefix without eating the question's first character.


def parse_collins_markers(lines):
    """Loose Q-markers in the Collins file: {number: line}. Filters
    out-of-range numbers and keeps the first occurrence of duplicates."""
    found = {}
    for i, ln in enumerate(lines):
        m = COLLINS_Q_RE.search(ln)
        if not m:
            continue
        n = int(m.group(1))
        if n < 1 or n > 114:
            log(f"  Collins: ignoring out-of-range marker Q. {n} (line {i}): "
                f"{ln.strip()[:60]}")
            continue
        if n in found:
            log(f"  Collins: duplicate marker Q. {n} (line {i}, first at "
                f"{found[n]}): {ln.strip()[:60]}")
            continue
        found[n] = i
    return found


def collins_question(lines, marker_line, next_marker_line):
    """Question text after a Collins marker: lines from the marker to
    the 'A.' answer line, reflowed, long-s normalized."""
    section = lines[marker_line:next_marker_line]
    a_idx = find_answer(section)
    q_lines = section[:a_idx] if a_idx is not None else section[:6]
    q_lines = [norm_long_s(ln) for ln in q_lines]
    q_lines[0] = COLLINS_Q_RE.sub("", q_lines[0], count=1)
    # drop a leading garble prefix on the marker line (e.g. "= YQ.g;.")
    q_lines[0] = re.sub(r"^[^A-Za-z]*", "", q_lines[0])
    return reflow(q_lines).strip()


def main():
    keach_lines = read_lines(RAW / "keachs-catechism-1851-ia-djvu.txt")
    collins_lines = read_lines(RAW / "baptist-catechism-1764-collins-ia-djvu.txt")

    log("Keach 1851 (primary text):")
    questions, appendix = parse_keach(keach_lines)
    log(f"  113 markers, appendix 'THE LORD'S PRAYER.' at line {appendix} "
        f"(0-based); Q113's row ends before it")
    log(f"  Q1: {questions[0][2]}")
    log(f"  Q113: {questions[112][2]}")
    by_ordinal = {q[0]: q for q in questions}

    log("Collins 1764 (cross-check + Q96 source):")
    markers = parse_collins_markers(collins_lines)
    log(f"  {len(markers)} unique valid loose markers recovered")
    # --- the key alignment evidence: Q94 / Q95 / Q96 / Q97
    q94, q97 = markers[94], markers[97]
    # Q96 marker: the only line with a standalone "96" between Q94 and Q97
    q96_candidates = [i for i in range(q94 + 1, q97)
                      if re.search(r"\b96\b", collins_lines[i])]
    assert len(q96_candidates) == 1, f"Q96 marker candidates: {q96_candidates}"
    q96_line = q96_candidates[0]
    log(f"  Collins Q94 at line {q94}, Q96 marker at line {q96_line}, "
        f"Q97 at line {q97}")
    # Q95 marker: the line with both 'How' and 'Word' between Q94 and Q96
    q95_candidates = [i for i in range(q94 + 1, q96_line)
                      if "How" in collins_lines[i] and "Word" in collins_lines[i]]
    assert len(q95_candidates) == 1, f"Q95 marker candidates: {q95_candidates}"
    q95_line = q95_candidates[0]
    log(f"  Collins Q95 marker at line {q95_line}")
    # Q1 variant (Collins Q1 has no recoverable marker; the question text
    # sits just before the Q2 marker)
    q1_text = " ".join(
        norm_long_s(ln).strip() for ln in collins_lines[markers[2] - 30:markers[2]]
        if "hiefe" in norm_long_s(ln).lower() or "eing" in norm_long_s(ln))
    log(f"  Collins Q1 wording (from text before Q2 marker): {q1_text[:90]}")

    # --- cross-check: every recovered Collins marker vs aligned Keach Q
    agree = disagree = 0
    for n in sorted(markers):
        aligned = n if n <= 95 else n - 1  # Collins 96 has no Keach match
        if n == 96:
            continue
        keach_q = by_ordinal[aligned][2]
        # next Collins marker after this one (for the question span)
        later = [v for k, v in markers.items() if v > markers[n]]
        next_line = min(later) if later else len(collins_lines)
        cq = collins_question(collins_lines, markers[n], next_line)
        cw, kw = norm_words(cq), norm_words(keach_q)
        shared = len(set(cw[:6]) & set(kw[:8]))
        ok = shared >= 2 or (len(cq) > 12 and
                             re.sub(r"\W+", "", norm_long_s(cq).lower())[:12]
                             in re.sub(r"\W+", "", keach_q.lower()))
        if ok:
            agree += 1
        else:
            disagree += 1
            log(f"  CROSS-CHECK DISAGREE Collins Q{n} (aligned Keach "
                f"Q{aligned}): Collins={cq[:70]!r} Keach={keach_q[:70]!r}")
    log(f"  cross-check: {agree} agree, {disagree} disagree "
        f"(of {agree + disagree} compared)")
    # the four alignment anchors, spelled out
    for cn, kn in ((94, 94), (95, 95), (97, 96)):
        log(f"  anchor Collins Q{cn} = Keach Q{kn}: "
            f"{by_ordinal[kn][2][:60]}")

    # --- Collins Q96 (the extra question): full text
    q96_section = collins_lines[q96_line:q97]
    a_idx = find_answer(q96_section)
    assert a_idx is not None, "Collins Q96: no 'A.' answer line"
    q96_raw_q = reflow([norm_long_s(ln) for ln in q96_section[:a_idx]]).strip()
    q96_answer_lines = [norm_long_s(ln) for ln in q96_section[a_idx:]]
    # drop single-character OCR-noise lines in the Collins Q96 span
    dropped = [ln.strip() for ln in q96_answer_lines
               if re.match(r"^[^A-Za-z0-9]*[A-Za-z0-9][^A-Za-z0-9]*$", ln.strip())
               and len(ln.strip()) <= 2]
    q96_answer_lines = [ln for ln in q96_answer_lines
                        if not (re.match(r"^[^A-Za-z0-9]*[A-Za-z0-9][^A-Za-z0-9]*$",
                                          ln.strip())
                                and len(ln.strip()) <= 2)]
    q96_answer = reflow(q96_answer_lines).strip()
    log(f"  Collins Q96 raw question: {q96_raw_q[:100]!r}")
    log(f"  Collins Q96: dropped {len(dropped)} single-char OCR-noise "
        f"lines: {dropped}")
    q96_question = ("How do Baptism and the Lord's Supper become effectual "
                    "means of Salvation?")
    log(f"  Collins Q96 title reconstructed (words attested in the "
        f"Collins answer line): {q96_question}")

    # --- build rows: 114, numbered per Collins; Q96 from Collins
    rows = []
    for ordinal, printed, question, answer in questions:
        if ordinal <= 95:
            collins_n = ordinal
        else:
            collins_n = ordinal + 1  # Keach Q96 = Collins Q97, ...
        title = f"Q. {collins_n}: {question}"
        text = f"Q. {collins_n}. {question}\n\n{answer}"
        rows.append((SOURCE_ID, VOLUME, title, text))
    # insert Q96 (Collins) between Q95 and Q97 (i.e. after Keach Q95)
    q96_title = f"Q. 96: {q96_question}"
    q96_text = f"Q. 96. {q96_question}\n\n{q96_answer}"
    rows.insert(95, (SOURCE_ID, VOLUME, q96_title, q96_text))
    assert len(rows) == 114, f"expected 114 rows, got {len(rows)}"
    assert [r[2].split(":")[0] for r in rows] == [f"Q. {n}" for n in range(1, 115)], \
        "row numbering is not Q1-Q114 in order"
    assert all(r[3].strip() for r in rows), "empty text row"
    assert all(r[2].strip() for r in rows), "empty title row"

    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("""CREATE TABLE sources (
             source_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
             title TEXT NOT NULL, rights TEXT NOT NULL,
             rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT,
             tradition TEXT, tradition_label TEXT, sensitivity TEXT)""")
    con.execute("""CREATE TABLE creeds (
             id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, volume TEXT,
             title TEXT NOT NULL, text TEXT NOT NULL)""")
    con.execute("""CREATE INDEX idx_creeds_lookup
           ON creeds(source_id, volume, title)""")
    con.execute("""CREATE TABLE creeds_sources (
             source_id TEXT PRIMARY KEY, title TEXT, rights TEXT,
             rights_basis TEXT, attribution TEXT, retrieved TEXT)""")
    con.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "creeds", SOURCE_TITLE, "Public Domain",
         RIGHTS_BASIS, VERSION, None, TRADITION, TRADITION_LABEL,
         "general"))
    con.execute(
        "INSERT INTO creeds_sources VALUES (?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
         ATTRIBUTION, RETRIEVED))
    con.executemany(
        "INSERT INTO creeds (source_id, volume, title, text) "
        "VALUES (?,?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0]
    assert n == len(rows), (n, len(rows))
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n")
    log(f"WROTE {OUT} ({n} rows)")


if __name__ == "__main__":
    main()
