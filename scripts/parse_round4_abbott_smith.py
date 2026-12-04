#!/usr/bin/env python3
"""Parse Abbott-Smith, Manual Greek Lexicon of the New Testament (1922
first edition) into a staging DB with a `dictionaries` table (one row
per headword entry).

Source (ONE file only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/abbott-smith-lexicon/
      abbott-smith-1922-ia-djvu.txt (1,466,579 bytes; 34,602 lines)

Output:
  ~/workspace/scripture-desk/data/staging/round4_abbott_smith.db
  (staging only; the live study.db is never touched)

Why `dictionaries`, not `lexicon` (decided 2026-11-16): the `lexicon`
table requires a Strong's number (NOT NULL) and api/study.py
lookup_word normalizes Strong's numbers; Abbott-Smith entries have no
Strong's numbers (alphabetical by Greek headword, not Strong's-keyed),
so inventing numbers would corrupt /v1/word lookups. The
`dictionaries` table (id, source_id, term, text) fits cleanly:
term = the OCR headword as printed, text = the entry (English
definition, with its morphology/forms). No new table, no new endpoint.

Structure found by inspection (2026-11-16):
  - ONLY the 1922 first edition is cleared (manifest caution flag: do
    not substitute a 1923/1937 edition). Author G. Abbott-Smith
    d. 1925; 1922 first publication, US public domain by age.
  - Main lexicon body is lines 877-31651 (1-based). Appendix A ("THE
    IRREGULAR VERBS OF THE GREEK NEW TESTAMENT", 1-based line 31653)
    and Appendix B ("ALPHABETICAL LIST OF VERBAL FORMS", 1-based line
    32279) are EXCLUDED - verb-form indexes, not headword definitions.
  - Greek headwords are OCR-garbled (zero Greek characters in the
    file; e.g. "kaBaipw", "xaGapds", "Aapdy" = Aaron, "ABadiav" =
    Abaddon). Ingest English text only, keyed by the OCR headword as
    printed (a Latin-lookalike transliteration). The entry text keeps
    the headword line (it carries the morphology: forms, gender, LXX
    citations), then the reflowed definition.
  - Segmentation is LINE-LEVEL, not paragraph-level: long entries span
    several paragraphs (e.g. "SYN.:" sub-paragraphs) and page breaks
    often fall at entry boundaries, so paragraph splitting fails. An
    entry starts at a line matching
    ^[""'' ]*[*+]{0,3} <headword> [(etymology)] [, <morphology>]
    where a morphology signal (searched in the first ~200 chars from
    the comma that ends the headword) is one of: ", -<form>", "indecl.",
    "V.S.", "(<", "WH,", "Rec.", ", 6,", ", 7,", ", ro", ", to", "--",
    "[in LXX", "prop.", "imperat.", "adv.", "subst.", "adj.", "prep.".
    The parenthetical is common (a Hebrew original or an etymology
    before the comma: '"Aapdy (Heb. ...), indecl.', 'kaBaipw
    (<(xaGapds), [in LXX...'), and omitting it loses ~650 entries,
    mostly proper names. The parenthetical can also WRAP across lines
    (a long etymology: '"ABadiav (Heb. fitax, destruction; LXX,
    drodea, only in / Wisdom Lit., ...), indecl.' -- the close is
    found in the next few lines); without that, ~40 more real entries
    are missed. A headword that is just digits (optionally one trailing
    letter: "1", "310", "71y") is a citation/page fragment, never a
    Greek word, and is rejected (removes 58 false positives); real
    digit-led headwords ("4dixnpa", "4-8.d-Kpitos") are longer and
    pass. The ", -<form>" signal is searched from the headword's own
    comma, so it catches the dash-form right after it
    ("dya8o-Troréw, -O"). A line is rejected as an entry start if the
    headword is in the BADHW stoplist (grammatical abbreviations and
    citation sigla that open continuation lines: metaph, lxx, pers,
    pass, mm, notes, ...). No DENY2 second-field check: it misfired
    on real entries whose morphology opens with a dash-form followed
    by "[in LXX" (the first alphabetic word is then "in", a deny word).
  - Page furniture is dropped from entry text: lines containing
    "MANUAL GREEK LEXICON" (page header, sometimes with a page
    number), parenthesized/bare page numbers, and single-letter
    section dividers ("A", "B", ...). The Alpha entry ("A, a, adda
    (q.v.), 76, indecl., ...") is a real entry, not a divider.
  - Known limitation (OCR noise, recorded not fixed): the IA OCR is
    rough, so ~3.5% of admitted entry starts have an English-looking
    headword (a continuation fragment whose first word + comma mimics
    an entry, e.g. "water, to spring up", "dread, strange)"), and a
    few real Greek headwords happen to read as English words
    ("dye" = deute, "pods" = podos, "crate" = hagiazo). Entries are
    keyed by the OCR headword as printed; duplicates are allowed in
    `dictionaries` (homographs / cross-references keep both rows).
    Verse-level gaps are not applicable (a lexicon, not a commentary).
"""
import re
import sqlite3
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/abbott-smith-lexicon"
OUT = Path.home() / "workspace/scripture-desk/data/staging/round4_abbott_smith.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/round4_abbott_smith.log"

SOURCE_ID = "abbott_smith"
SOURCE_TITLE = "G. Abbott-Smith, A Manual Greek Lexicon of the New Testament (1922)"
RIGHTS_BASIS = (
    "Public Domain by age; G. Abbott-Smith d. 1925; 1922 first edition "
    "(T. & T. Clark), US public domain by age. ONLY the 1922 first "
    "edition is cleared - do not substitute a 1923/1937 edition. "
    "Internet Archive item manualgreeklexic00abborich, _djvu.txt. "
    "English text only: the IA OCR carries zero Greek characters, so "
    "Greek headwords are ingested as their OCR Latin-lookalike "
    "transliteration (e.g. 'Aapdy' for Aaron, 'kaBaipw' for kathairo). "
    "Appendix A (irregular verbs) and Appendix B (alphabetical list of "
    "verbal forms) are EXCLUDED - verb-form indexes, not headword "
    "definitions. Known limitation: the IA OCR is rough, so a small "
    "number of entry starts are continuation fragments whose first "
    "word + comma mimics an entry; entries are keyed by the OCR "
    "headword as printed."
)
VERSION = "IA _djvu.txt (1922 first edition)"
ATTRIBUTION = "Internet Archive"
RETRIEVED = "2026-11-16"
TRADITION = "non-denominational"
TRADITION_LABEL = "Linguistic tool (author: Abbott-Smith)"

BODY_START = 876   # 0-based; 1-based line 877 (blank line before the "A" divider)
BODY_END = 31651   # 0-based exclusive end; Appendix A starts at 0-based 31652

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


# Grammatical abbreviations / citation sigla that open continuation
# lines, never a headword. (Additions from the 2026-11-16 prototype:
# writers, hence, usage, nt, cremer, db, rec.)
BADHW = set("""metaph lxx al prop ment xen icc etc syn cf v s.v mm wh vgt t bl m pr ls
notes pers pass act mid aor pf fut impv ind subj opt inf part pl sg gen dat acc
nom voc prep adv adj subst verb neut masc fem b d s vs writers hence usage nt
cremer db rec add scourging""".split())
# "add" and "scourging" are English words observed as continuation
# fragments (body-lines 1312, 7348), not Greek headwords.

# Morphology signals, searched in the first ~200 chars from the
# headword's comma. Order matters only for logging (first match wins).
MORPH = [", -", "indecl.", "V.S.", "(<", "WH,", "Rec.", ", 6,", ", 7,",
         ", ro", ", to", "\u2014", "[in LXX", "prop.", "imperat.",
         "adv.", "subst.", "adj.", "prep."]

ENTRY_RE = re.compile(
    r'^["\u201c\u201d\'\u2018\u2019]*[\*\u2020+]{0,3}\s*'
    r'([^\s,;:\(\)\[\]]+)\s*'
    r'(?:\([^)]*\)\s*|\[[^\]]*\]\s*)*,')
# The headword may be followed by parenthetical/bracketed groups (a
# Hebrew original, an etymology, a textual note) before the comma:
# '"Aapdy (Heb. 7I79N), indecl.', 'kaBaipw (<(xaGapds), [in LXX...'.
# The match ends at the comma that ends the headword; the morphology
# probe starts there.

ML_PAREN_RE = re.compile(
    r'^["\u201c\u201d\'\u2018\u2019]*[\*\u2020+]{0,3}\s*'
    r'([^\s,;:\(\)\[\]]+)\s*\(')
# Headword followed by an opening paren whose close is on a LATER line
# (a long etymology wrapping across lines, e.g. '"ABadiav (Heb. fitax,
# destruction; LXX, drodea, only in / Wisdom Lit., ...), indecl.').
# The signal check then uses the joined text of this line plus the
# next few lines. Without this, ~40 real entries are missed.

FRAG_RE = re.compile(r"^\d+[a-z]?$", re.IGNORECASE)
# A headword that is just digits (optionally one trailing letter) is a
# citation/page fragment ("1", "310", "71y"), never a Greek word.
# Real digit-led headwords ("4dixnpa", "4-8.d-Kpitos") are longer and
# are not caught by this. Removes 58 false positives.


def reflow(lines):
    """Reflow hard-wrapped lines into paragraphs (same as the other
    round-4 parsers)."""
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


def is_furniture(s):
    """A page-header / page-number / section-divider line, not entry text."""
    t = s.strip()
    if not t:
        return False
    if "MANUAL GREEK LEXICON" in t:
        return True
    if re.match(r"^\(\d+\)\s*$", t):
        return True
    if re.match(r"^\d+\s*$", t):
        return True
    if re.match(r"^[A-Z]\s*$", t):
        return True
    return False


def clean(lines):
    return [ln for ln in lines if not is_furniture(ln)]


def main():
    lines = (RAW / "abbott-smith-1922-ia-djvu.txt").read_text(
        encoding="utf-8", errors="replace").split("\n")
    assert len(lines) == 34602, f"unexpected line count {len(lines)}"
    assert lines[877].strip() == "A", "A-section divider not at 1-based line 878"
    assert lines[31652].strip() == "APPENDIX A", "Appendix A not at 1-based line 31653"
    assert lines[32278].strip() == "APPENDIX B", "Appendix B not at 1-based line 32279"
    body = lines[BODY_START:BODY_END]
    log(f"body lines 877-31651: {len(body)} lines; "
        f"Appendix A/B excluded")

    # --- find entry starts
    def entry_start_at(i, ln):
        """Return (headword, signal) if body line i starts an entry, else None.

        Two forms: (a) the single-line form, where the headword (plus any
        parenthetical/bracketed groups) is followed by a comma on this
        line; (b) the multi-line-parenthetical form, where the headword is
        followed by "(" whose close is on a later line, and the comma
        after that close carries a morphology signal."""
        m = ENTRY_RE.match(ln)
        if m:
            hw = m.group(1).strip("\"“”'‘’*†+.,;:")
            if hw and hw.lower() not in BADHW and not FRAG_RE.match(hw):
                probe = ("," + ln[m.end():])[:200]
                sig = next((s for s in MORPH if s in probe), None)
                if sig:
                    return hw, sig
            return None
        mm = ML_PAREN_RE.match(ln)
        if not mm:
            return None
        hw = mm.group(1).strip("\"“”'‘’*†+.,;:")
        if not hw or hw.lower() in BADHW or FRAG_RE.match(hw):
            return None
        if ')' in ln[mm.end():]:
            return None  # paren closes on this line; ENTRY_RE would have matched
        joined = ln + " " + " ".join(body[i + 1:i + 4])
        close = joined.find(')', mm.end())
        if close < 0:
            return None
        rest = joined[close + 1:close + 201].lstrip()
        if not rest.startswith(','):
            return None
        probe = "," + rest[1:200]
        sig = next((s for s in MORPH if s in probe), None)
        if sig:
            return hw, sig
        return None

    starts = []  # (body_line_idx, headword, signal)
    for i, ln in enumerate(body):
        got = entry_start_at(i, ln)
        if got:
            starts.append((i, got[0], got[1]))
    log(f"entry starts: {len(starts)}")
    from collections import Counter
    sig_counts = Counter(s for _, _, s in starts)
    log("by signal: " + ", ".join(
        f"{s!r}={n}" for s, n in sig_counts.most_common()))
    hw_counts = Counter(hw for _, hw, _ in starts)
    dups = {k: v for k, v in hw_counts.items() if v > 1}
    log(f"duplicate headwords: {len(dups)} "
        f"({sum(dups.values())} rows); most common: "
        + ", ".join(f"{k}x{v}" for k, v in
                    sorted(dups.items(), key=lambda kv: -kv[1])[:8]))
    # spot-check the first and last entries
    for i, hw, sig in starts[:3] + starts[-3:]:
        log(f"  body-line {i}: {hw!r} [{sig}] :: {body[i].strip()[:70]}")

    # --- build rows: entry text runs to the next entry start
    rows = []
    for k, (li, hw, sig) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(body)
        text = reflow(clean(body[li:end])).strip()
        rows.append((SOURCE_ID, hw, text))
    assert len(rows) == len(starts)
    assert all(r[2].strip() for r in rows), "empty text row"
    assert all(r[1].strip() for r in rows), "empty term row"

    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("""CREATE TABLE sources (
             source_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
             title TEXT NOT NULL, rights TEXT NOT NULL,
             rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT,
             tradition TEXT, tradition_label TEXT, sensitivity TEXT)""")
    con.execute("""CREATE TABLE dictionaries (
             id INTEGER PRIMARY KEY, source_id TEXT NOT NULL,
             term TEXT NOT NULL, text TEXT NOT NULL)""")
    con.execute("""CREATE INDEX idx_dictionaries_lookup
           ON dictionaries(source_id, term)""")
    con.execute("""CREATE TABLE dictionary_sources (
             source_id TEXT PRIMARY KEY, title TEXT, rights TEXT,
             rights_basis TEXT, attribution TEXT, retrieved TEXT)""")
    con.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "dictionary", SOURCE_TITLE, "Public Domain",
         RIGHTS_BASIS, VERSION, None, TRADITION, TRADITION_LABEL,
         "general"))
    con.execute(
        "INSERT INTO dictionary_sources VALUES (?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
         ATTRIBUTION, RETRIEVED))
    con.executemany(
        "INSERT INTO dictionaries (source_id, term, text) "
        "VALUES (?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM dictionaries").fetchone()[0]
    assert n == len(rows), (n, len(rows))
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n")
    log(f"WROTE {OUT} ({n} rows)")


if __name__ == "__main__":
    main()
