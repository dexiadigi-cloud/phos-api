#!/usr/bin/env python3
"""Parse Owen, Exposition of Hebrews - Williams 1790 edition GAP-FILL
into a staging DB with a `commentaries` table (one row per verse block).

Gap-fill for the Goold-edition source `owen_hebrews` (Round 4, 182 rows;
missing Heb 6:1-7:28 and 11:1-13:25). Jeremiah decided Nov 16, 2026 to
fill from the 1790/1811 pre-Goold editions; ONE edition is used for both
gap volumes: the 1790 Williams edition (London: T. Pitcher, ed. Edward
Williams, "REVISED AND ABRIDGED").

Sources (ONE folder only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/owen-hebrews-pregoold/
      expositionofepis03owen_djvu.txt (1790 vol. III, Heb 5:1-9:28)
      expositionofepis04owen_djvu.txt (1790 vol. IV, Heb 10:1-13:25)

Output:
  ~/workspace/scripture-desk/data/staging/round4b_owen_gapfill.db
  (staging only; the live study.db is never touched)

Structure found by inspection (2026-11-17):
  - Each verse block has a standalone heading "Verse N." / "Verses N-M."
    (roman or arabic numerals; OCR variants: "V^r", "VePs.se", "Vr^RSE",
    "Vj:rse", "i" for 1, "S" for 8, "y" for 7, em-dash vs hyphen vs
    comma), followed by the quoted verse text (caps or lowercase), a
    section outline, then section exposition, running to the next block
    heading. Headings are often split across a page break: a bare
    "Verse"/"Verses"/garbled fragment ("Verse$", "VERSli", "Yj:rses",
    "Vol. IV. N n Verse") on one page, the numbered heading on the
    next. The block table below records, for every block, the 1-based
    line of the FIRST fragment line of its heading (or of the quote,
    where the heading carries no recoverable numeral: Heb 11:7, Heb
    12:2) and an anchor substring that must appear within the next 16
    lines; the parser FAILS if any anchor is not found (guards against
    file drift / off-by-one errors).
  - Chapter-first blocks: Heb 6 opens "Cha?. VL Ver. I-3." (OCR);
    Heb 7 opens with standalone "CHAP. VII." then "Verses i-3.";
    Heb 11/12/13 open with standalone "CHAPTER XI./XII./XIIL"
    then "Verse i.". Chapter-intro prose is inside the first verse
    block of each chapter (the section 1 exposition), so no separate
    intro row is needed.
  - Sub-headings INSIDE a block's span are full blocks in their own
    right (quote + outline + exposition), e.g. Heb 7:12 ("VeP^SE I2v"),
    Heb 7:14 ("Vj:rse 14."), Heb 7:26 ("Vr^RSE 26."), Heb 11:2
    ("VtRSE 2."), Heb 11:10 ("Vjerse 10."), Heb 11:22 ("Ver / SE 22,").
    Result: EVERY verse in the five gap chapters has its own row
    (alone or in a multi-verse block); there are NO embedded-only
    verses. The coverage assertion below enforces this.
  - Repairs (printed numeral -> parsed, all quote-verified, logged):
      Heb 11:13 printed "Verse 15." (its quote is Heb 11:13; the real
        v15 heading follows at its own line) - the 3/5 confusion.
      Heb 11:30 printed "Verse 2^," (quote is the Jericho verse).
      Heb 7:13 printed "Verse i^*" (quote is Heb 7:13).
      Heb 13:17 printed "Verses 15 - ly." (ly = 17).
      Heb 13:22 printed "Verses ^2 - 25." (^2 = 22).
      Heb 6:8 printed "Verses 7, S." (S = 8).
      Heb 6:12 printed "Verses 9-^1 2," (^1 2 = 12).
      Heb 12:13 printed "Verses 12, i^," (i^ = 13).
      Heb 12:16 printed "Verses i6, 17," (i6 = 16).
      Heb 12:18 printed "Verses i8, 19." (i8 = 18).
      Heb 13:11 printed "Verses i i, 12." (i i = 11).
      Roman "i" = 1, "i i" = 11 throughout.
  - Heb 11:35 is split across two blocks: the 33-35 block quotes
    v33-35a ("Women received their dead raised to life again") and
    the 35-37 block quotes v35b-37 ("and others were tortured...").
    Both rows are kept (like Round 4 revisits); the union coverage
    counts v35 once.
  - Overlap chapters (Heb 5, 8, 9, 10) are already in the Goold rows
    and are NOT parsed here. Chapter ends: ch 6 ends the line before
    "CHAP. VII."; ch 7 ends the line before "CHAR VIIL"; ch 11 ends
    the line before "CHAPTER XII."; ch 12 ends the line before
    "CHAPTER XIIL"; ch 13 ends the line before "FINIS." (the INDEX
    that follows is back matter, excluded).
  - Running heads are stripped: lines containing "EPISTLE TO THE
    HEBREWS" or "AN EXPOSITION OF THE", standalone "CHAPTER X." /
    "CHAP. X." lines, bare page numbers. The substring checks run on
    whitespace-collapsed text: the DJVU lines use irregular
    double-spacing, and a literal single-space check missed nearly
    every running head on the first run (246 + 269 leaked
    occurrences). Other OCR noise is kept (prior rounds kept OCR
    noise generally).

Row design: one row per verse block; the row text is headed by its own
ref (the commentaries table has no title column). Header:
"Hebrews c:v[-c:v] [Williams 1790, Vol. III]" (or Vol. IV).
"""
import hashlib
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import db as apidb  # noqa: E402  (KJV verse bounds)

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/owen-hebrews-pregoold"
OUT = Path.home() / "workspace/scripture-desk/data/staging/round4b_owen_gapfill.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/round4b_owen_gapfill.log"

SOURCE_ID = "owen_hebrews"
SOURCE_TITLE = ("John Owen, An Exposition of the Epistle to the Hebrews "
                "(Williams 1790 edition gap-fill, Hebrews 6-7, 11-13)")
RIGHTS_BASIS = (
    "Public Domain by age; John Owen d. 1683; editor Edward Williams "
    "d. 1813; Williams edition London 1790 (T. Pitcher), 'REVISED AND "
    "ABRIDGED', Internet Archive _djvu.txt. GAP-FILL ONLY: Hebrews "
    "6:1-7:28 and 11:1-13:25 from the 1790 Williams edition, filling "
    "the gap left by the Goold edition (Works vols. XXII and XXIV not "
    "acquired). The Williams text is an ABRIDGMENT of Owen, not the "
    "full Goold text; the edition mix with the 1854 Goold vols. is "
    "recorded here and on the source row. Every verse in the five gap "
    "chapters has its own verse-block row; no verse is embedded-only. "
    "One heading misread repaired by quote: Heb 11:13 printed "
    "'Verse 15.' (see parser log)."
)
VERSION = "IA _djvu.txt (Williams 1790 ed.)"
TRADITION = "congregational"
TRADITION_LABEL = "Congregational (Puritan, Owen)"
BOOK = "Hebrews"
BOOK_ORDER = 58

# md5s from the manifest (verified against IA metadata)
EXPECTED_MD5 = {
    "expositionofepis03owen_djvu.txt": "962b8af11e76f1d9a3373755efa18b1c",
    "expositionofepis04owen_djvu.txt": "a699fe2c8eeb89654643a0403a9f1724",
}
EXPECTED_LINES = {  # split("\n") counts (wc -l + 1: trailing newline)
    "expositionofepis03owen_djvu.txt": 28391,
    "expositionofepis04owen_djvu.txt": 27025,
}

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def read_lines(path):
    return path.read_text(encoding="utf-8", errors="replace").split("\n")


def reflow(lines):
    """Reflow hard-wrapped lines into paragraphs: join non-blank lines
    with spaces (dehyphenating word-breaks), keep blank-line paragraph
    breaks. (Same as parse_round4_owen.py.)"""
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


def is_running_head(s):
    """A running head / page furniture line, not body text.
    NOTE: the DJVU lines use irregular double-spacing ("EPISTLE  TO
    THE  HEBREWS"), so substring checks run on whitespace-collapsed
    text; a literal single-space check misses nearly every running
    head in these files (found 246 + 269 leaked occurrences on the
    first run)."""
    t = s.strip()
    if not t:
        return False
    t2 = re.sub(r"\s+", " ", t)
    if "EPISTLE TO THE HEBREWS" in t2:
        return True
    if "EPISTLE" in t2:
        # All-caps EPISTLE occurs in body text only inside running
        # heads (the verse range + "EPISTLE TO THE HEBREWS" + page
        # number); "HEBREWS" itself is often OCR-garbled
        # (HEBREV/S, HELREWS, HEBRElWS, TH§ HEBREWS), so the
        # full-phrase check above misses ~22 of them.
        return True
    if "HEBREWS" in t2:
        # All-caps HEBREWS never occurs in body text: no quoted verse
        # contains the word, and Owen's prose uses mixed-case
        # "Hebrews". Catches running heads whose "EPISTLE" is itself
        # OCR-garbled (EPIStLE, EP^I-STLE, tPISTLE, EPISTLK, or
        # lowercase "epistle").
        return True
    if "EXPOSITION" in t2:
        # All-caps EXPOSITION likewise occurs only in running heads
        # ("AN EXPOSITION OF THE Chap. X"); body text has lowercase
        # "exposition"/"expofition". Catches garbled variants
        # (THfi, TIVE, TH2, TH£, TKS, TPIE, ANEXPOSITION).
        return True
    if "epistle to the hebrews" in t2.lower():
        # Case-insensitive catch-all: verified against the raw files
        # that EVERY line containing this phrase in the gap spans is
        # a running head ("Ver. N-M. ... EPISTLE TO THE HEBREWS.
        # <page>"); no body line uses the phrase. Catches the last
        # straggler, "Ver.!j^\\ epistle to the Hebrews. 3^7", where
        # both "Ver." and "epistle" are lowercase/garbled.
        return True
    if "AN EXPOSITION OF THE" in t2:
        return True
    if re.match(r"^CHAP\.\s+[IVXLCDM]+\.?\s*$", t):
        return True
    if re.match(r"^CHAPTER\s+[IVXLCDM]+\.?\s*$", t):
        return True
    if re.match(r"^CHAP\.\s*$", t):
        return True
    if re.match(r"^\d+\s*$", t):
        return True
    return False


def clean(lines):
    """Drop running-head lines; return the remaining lines."""
    return [ln for ln in lines if not is_running_head(ln)]


def norm_ws(s):
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- block table
# (chapter, v1, v2, start_line_1based, anchor_substring, note)
# start_line is the first fragment line of the block heading (or of the
# quote where the heading carries no recoverable numeral: Heb 11:7,
# Heb 12:2). anchor must appear (whitespace-collapsed, case-insensitive)
# within the 16 lines starting at start_line.
BLOCKS_III = [
    # Hebrews 6
    (6, 1, 3, 4550, "Ver. I — 3", "ch 6 opens 'Cha?. VL Ver. I-3.' (OCR)"),
    (6, 4, 6, 6053, "Verses 4 — 6.", ""),
    (6, 7, 8, 6771, "Verses 7, S.", "REPAIR printed 'S' = 8"),
    (6, 9, 12, 8009, "Verses 9-^1 2,", "REPAIR printed '^1 2' = 12"),
    (6, 13, 16, 9857, "Verses 13 — 16.", ""),
    (6, 17, 20, 10536, "Verses 17 — 20.", ""),
    # Hebrews 7
    (7, 1, 3, 11405, "Verses i — 3.", "heading split: bare 'Verses' 11405, 'CHAP. VII.' 11410, range 11412"),
    (7, 4, 5, 12850, "Verses 4, 5,", "heading split: bare 'Verse$' 12850, range 12856"),
    (7, 6, 10, 13311, "Verses 6 — 10.", "heading split: 'Yj:rses' 13311, range 13317"),
    (7, 11, 11, 13856, "Verse i i.", "roman 'i i' = 11"),
    (7, 12, 12, 14573, "VeP^SE I2v", "sub-heading inside v11 span; quote is Heb 7:12"),
    (7, 13, 13, 14854, "Verse i^*", "REPAIR printed 'i^*' = 13 (quote-verified)"),
    (7, 14, 14, 14938, "Vj:rse 14.", "sub-heading inside v13 span; quote is Heb 7:14"),
    (7, 15, 17, 15038, "Verse 15— -17-", ""),
    (7, 18, 19, 15383, "Verse 18, 19.", ""),
    (7, 20, 22, 15887, "Verses 20 — 22.", ""),
    (7, 23, 24, 16579, "Verses 23, 24.", "heading split: bare 'Verses,' 16579, range 16585"),
    (7, 25, 25, 16827, "Verse 25.", ""),
    (7, 26, 26, 17479, "Vr^RSE 26.", "sub-heading inside v25 span; quote is Heb 7:26"),
    (7, 27, 27, 17837, "Verse 27.", ""),
    (7, 28, 28, 18122, "Verse 28,", ""),
]
# chapter end lines (1-based, inclusive): line before the next chapter's
# opening marker. ch 6: before "CHAP. VII." (11410); ch 7: before
# "CHAR VIIL" (18298).
END_III = {6: 11404, 7: 18297}

BLOCKS_IV = [
    # Hebrews 11
    (11, 1, 1, 5018, "Verse i,", "ch 11 opens 'CHAPTER XI.' 5016, 'Verse i,' 5018"),
    (11, 2, 2, 5340, "VtRSE 2.", "heading split: bare 'Vexse' 5340, 'VtRSE 2.' 5345"),
    (11, 3, 3, 5452, "Verse 3.", ""),
    (11, 4, 4, 5618, "Verse 4.", "heading split: bare 'Verse' 5618, range 5624"),
    (11, 5, 5, 5952, "Verse 5.", "heading split: 'Ver se' 5952, range 5958"),
    (11, 6, 6, 6269, "Verses 6,", ""),
    (11, 7, 7, 6530, "FAITH NOAH", "heading split across page break ('VERSli' / 'VtR' / 'SE'), numeral only in running head 'Ver. 7'' 6533; anchor is the v7 quote ('feV FAITH NOAH' in OCR)"),
    (11, 8, 8, 6894, "Verse 8.", ""),
    (11, 9, 9, 7237, "Verse 9.", ""),
    (11, 10, 10, 7466, "Vjerse 10.", "sub-heading inside v9 span; quote is Heb 11:10"),
    (11, 11, 11, 7643, "Verse i i.", ""),
    (11, 12, 12, 7859, "Verse 12.", "heading split: 'Y 3 Verse' 7859, range 7865"),
    (11, 13, 13, 7989, "Verse 15.", "REPAIR printed '15' = 13 (quote is Heb 11:13 'these all died in faith'; real v15 heading follows at 8313)"),
    (11, 14, 14, 8233, "Verse 14.", ""),
    (11, 15, 15, 8313, "Verse 15.", ""),
    (11, 16, 16, 8420, "Verse 16.", ""),
    (11, 17, 19, 8731, "Verses 17 — 19.", "heading split: bare 'Verses' 8731, range 8737"),
    (11, 20, 20, 9271, "Verse 20.", "heading split: 'Verss' 9271, range 9277"),
    (11, 21, 21, 9406, "Verse 21.", "heading split: 'C C 2 VERSii' 9406, range 9412"),
    (11, 22, 22, 9603, "SE 22,", "heading split: 'Ver' 9603, 'SE 22,' 9606; quote is Heb 11:22"),
    (11, 23, 23, 9840, "Verse 23.", ""),
    (11, 24, 26, 10073, "Verses 24 — -26.", ""),
    (11, 27, 27, 10585, "Verse 27.", "heading split: 'F f 2 Verse' 10585, range 10591"),
    (11, 28, 28, 10718, "Verse 28.", "heading split: 'Verss,' 10718, range 10724"),
    (11, 29, 29, 10869, "Verse 29.", ""),
    (11, 30, 30, 11049, "Verse 2^,", "REPAIR printed '2^' = 30 (quote is the Jericho verse)"),
    (11, 31, 31, 11153, "Verse 31.", ""),
    (11, 32, 32, 11365, "Verse 32.", ""),
    (11, 33, 35, 11498, "Verse 33—35.", "quotes v33-35a ('Women received their dead raised to life again')"),
    (11, 35, 37, 11803, "Verses 35—37-", "quotes v35b-37 ('and others were tortured...'); v35 split across the two blocks"),
    (11, 38, 38, 12152, "Verse 38.", "heading split: 'VtRSE' 12152, range 12158"),
    (11, 39, 40, 12273, "Verses 39, 40.", ""),
    # Hebrews 12
    (12, 1, 1, 12564, "Verse i.", "ch 12 opens 'CHAPTER XII.' 12562, 'Verse i.' 12564"),
    (12, 2, 2, 13156, "UNTO JESUS", "heading split across page break ('Vol. IV. N n Verse' / 'Ver' / 'SE'), numeral lost; anchor is the v2 quote ('iOOKING UNTO JESUS THE AUTHOR AND FINISHER' in OCR)"),
    (12, 3, 3, 13391, "Verse 3.", ""),
    (12, 4, 4, 13579, "Verse 4,", ""),
    (12, 5, 5, 13705, 'Verse 5".', ""),
    (12, 6, 6, 13924, "Verse 6.", ""),
    (12, 7, 7, 14079, "Verse 7.", ""),
    (12, 8, 8, 14167, "Verse 8.", ""),
    (12, 9, 10, 14296, "Verses 9, 10.", "heading split: bare 'Verses' 14296, range 14302"),
    (12, 11, 11, 14488, "Verse ii.", "heading split: bare 'Verse' 14488, range 14494"),
    (12, 12, 13, 14709, "Verses 12, i^,", "REPAIR printed 'i^' = 13 (quote continues 'AND MAKE STRAIGHT', v13)"),
    (12, 14, 14, 14987, "Verse 14.", "heading split: bare 'Verse' 14987, range 14993"),
    (12, 15, 15, 15129, "Verse 15.", "heading split: 'Vol. IV. SI Verss' 15129, range 15135"),
    (12, 16, 17, 15335, "Verses i6, 17,", "REPAIR printed 'i6' = 16"),
    (12, 18, 19, 15707, "Verses i8, 19.", "heading split: bare 'Verses' 15707, range 15713; REPAIR printed 'i8' = 18"),
    (12, 20, 21, 16220, "Verse 20, 21.", ""),
    (12, 22, 24, 16357, "Verses 22 — 24.", ""),
    (12, 25, 25, 17163, "Verses 25.", ""),
    (12, 26, 27, 17400, "Verses 26, 27.", ""),
    (12, 28, 29, 17582, "Verses 28, 29.", "heading split: 'A a a 2 Verses' 17582, range 17588"),
    # Hebrews 13
    (13, 1, 1, 17888, "Verse i.", "ch 13 opens 'CHAPTER XIIL' 17886, 'Verse i.' 17888"),
    (13, 2, 2, 18052, "VePs.se 2.", "heading split: bare 'Verse' 18052, 'VePs.se 2.' 18058"),
    (13, 3, 3, 18226, "Verse 3.", ""),
    (13, 4, 4, 18391, "Verse 4.", "heading split: bare 'Verse' 18391, range 18397"),
    (13, 5, 6, 18620, "Verses 5, 6.", "heading split: 'Vol. IV. D a d V£Rse' 18620, range 18626"),
    (13, 7, 7, 18909, "Verse 7.", "heading split: bare 'Verse' 18909, range 18915"),
    (13, 8, 8, 19037, "Verse 8.", ""),
    (13, 9, 9, 19182, "Verse 9.", "heading split: bare 'Verse' 19182, range 19188"),
    (13, 10, 10, 19465, "Verse 10.", ""),
    (13, 11, 12, 19595, "Verses i i, 12.", "REPAIR printed 'i i' = 11"),
    (13, 13, 14, 19778, "Verses 13, 14.", ""),
    (13, 15, 17, 19958, "Verses 15 — ly.", "heading split: 'Y£RSES' 19958, range 19964; REPAIR printed 'ly' = 17"),
    (13, 18, 19, 20502, "Verses 18, 19.", ""),
    (13, 20, 21, 20635, "Verses 20, 21.", ""),
    (13, 22, 25, 20920, "Verses ^2 — 25.", "REPAIR printed '^2' = 22"),
]
# chapter end lines (1-based, inclusive): ch 11: before "CHAPTER XII."
# (12562); ch 12: before "CHAPTER XIIL" (17886); ch 13: before "FINIS."
# (21090; the INDEX that follows is back matter, excluded).
END_IV = {11: 12561, 12: 17885, 13: 21089}

EXPECTED_ROWS = {6: 6, 7: 15, 11: 32, 12: 20, 13: 15}
EXPECTED_MAXV = {6: 20, 7: 28, 11: 40, 12: 29, 13: 25}


def verify_anchor(lines, start, anchor, label):
    window = "\n".join(lines[start - 1:start + 15])
    if norm_ws(anchor).lower() not in norm_ws(window).lower():
        raise AssertionError(
            f"ANCHOR FAIL {label}: {anchor!r} not found in lines "
            f"{start}-{start + 15}")
    return True


def parse_volume(lines, blocks, ends, vol_label, rows, stats):
    """Build rows from one volume's block table. blocks is a list of
    (ch, v1, v2, start_1based, anchor, note); ends maps ch -> last
    1-based line (inclusive) of that chapter."""
    by_ch = {}
    for b in blocks:
        by_ch.setdefault(b[0], []).append(b)
    for ch in sorted(by_ch):
        blist = sorted(by_ch[ch], key=lambda b: b[3])
        assert blist[0][3] > 0
        for k, (c, v1, v2, start, anchor, note) in enumerate(blist):
            end = (blist[k + 1][3] - 1 if k + 1 < len(blist)
                   else ends[ch])
            assert end >= start, f"Heb {ch}:{v1}: end {end} < start {start}"
            verify_anchor(lines, start, anchor, f"Heb {ch}:{v1}-{v2}")
            if note:
                log(f"    Heb {ch}:{v1}-{v2} (line {start}): {note}")
            body = clean(lines[start - 1:end])
            ref = (f"Hebrews {ch}:{v1}" if v1 == v2
                   else f"Hebrews {ch}:{v1}-{ch}:{v2}")
            text = (f"{ref} [Williams 1790, Vol. {vol_label}]\n\n"
                    + reflow(body))
            rows.append((SOURCE_ID, BOOK, BOOK_ORDER, ch, v1, ch, v2, text))
            stats["verse_rows"] += 1
        log(f"    Heb {ch}: {len(blist)} rows "
            f"(lines {blist[0][3]}-{ends[ch]})")


def main():
    bounds = apidb.get_bounds("KJV")
    assert BOOK in bounds, "Hebrews missing from KJV bounds"
    assert bounds[BOOK]["order"] + 1 == BOOK_ORDER, "book_order mismatch"
    max_verse = bounds[BOOK]["max_verse"]
    for ch, mv in EXPECTED_MAXV.items():
        assert max_verse[ch] == mv, f"Heb {ch}: KJV max {max_verse[ch]} != {mv}"

    # --- verify inputs (md5 + line counts from the manifest)
    files = {}
    for fname in ("expositionofepis03owen_djvu.txt",
                  "expositionofepis04owen_djvu.txt"):
        path = RAW / fname
        data = path.read_bytes()
        md5 = hashlib.md5(data).hexdigest()
        assert md5 == EXPECTED_MD5[fname], f"{fname}: md5 {md5} != manifest"
        lines = data.decode("utf-8", errors="replace").split("\n")
        assert len(lines) == EXPECTED_LINES[fname], (
            f"{fname}: {len(lines)} lines != manifest "
            f"{EXPECTED_LINES[fname]}")
        files[fname] = lines
        log(f"INPUT {fname}: {len(data)} bytes, md5 {md5} OK, "
            f"{len(lines)} lines")

    lines3 = files["expositionofepis03owen_djvu.txt"]
    lines4 = files["expositionofepis04owen_djvu.txt"]

    # --- chapter boundary assertions (1-based lines)
    assert "CHAP" in lines3[11410 - 1] and "VII" in lines3[11410 - 1], \
        "vol III: 'CHAP. VII.' not at line 11410"
    assert "CHAR" in lines3[18298 - 1] and "VII" in lines3[18298 - 1], \
        "vol III: 'CHAR VIIL' (ch 8) not at line 18298"
    assert "CHAPTER" in lines4[5016 - 1] and "XL" in lines4[5016 - 1], \
        "vol IV: 'CHAPTER XL' (OCR for XI) not at line 5016"
    assert "CHAPTER" in lines4[12562 - 1] and "XII" in lines4[12562 - 1], \
        "vol IV: 'CHAPTER XII.' not at line 12562"
    assert "CHAPTER" in lines4[17886 - 1] and "XII" in lines4[17886 - 1], \
        "vol IV: 'CHAPTER XIIL' not at line 17886"
    assert "FINIS" in lines4[21090 - 1], \
        "vol IV: 'FINIS.' not at line 21090"
    log("BOUNDARIES OK: CHAP. VII. 11410, CHAR VIIL 18298, CHAPTER XI. 5016, "
        "CHAPTER XII. 12562, CHAPTER XIIL 17886, FINIS. 21090 (all 1-based)")

    rows = []
    stats = {"verse_rows": 0}

    log("Vol. III (Hebrews 6-7):")
    parse_volume(lines3, BLOCKS_III, END_III, "III", rows, stats)
    log("Vol. IV (Hebrews 11-13):")
    parse_volume(lines4, BLOCKS_IV, END_IV, "IV", rows, stats)

    # --- per-chapter row counts
    for ch, exp in EXPECTED_ROWS.items():
        got = sum(1 for r in rows if r[3] == ch)
        assert got == exp, f"Heb {ch}: {got} rows, expected {exp}"
        log(f"COUNT Heb {ch}: {got} rows (expected {exp}) OK")

    # --- coverage: union of row ranges must cover EVERY verse; any verse
    # with no own row is listed as embedded (with the row that carries
    # it) - and fails loudly, since inspection found none.
    for ch, mv in EXPECTED_MAXV.items():
        covered = {}
        for r in rows:
            if r[3] == ch:
                for v in range(r[4], r[6] + 1):
                    covered.setdefault(v, []).append(
                        f"Heb {ch}:{r[4]}-{r[6]}" if r[4] != r[6]
                        else f"Heb {ch}:{r[4]}")
        missing = [v for v in range(1, mv + 1) if v not in covered]
        assert not missing, (
            f"COVERAGE FAIL Heb {ch}: verses with no row: {missing}")
        log(f"COVERAGE Heb {ch}: 1-{mv} fully covered, "
            f"0 verses without an own row (embedded: none)")

    # --- row assertions (same shape as parse_round4_owen.py)
    assert all(r[7].strip() for r in rows), "empty text row"
    assert all(r[3] <= r[5] and (r[3] < r[5] or r[4] <= r[6])
               for r in rows), "bad range"
    assert all(r[2] == BOOK_ORDER for r in rows), "bad book_order"
    assert all(r[1] == BOOK for r in rows), "bad book"
    assert all(r[0] == SOURCE_ID for r in rows), "bad source_id"
    assert all(1 <= r[4] <= max_verse[r[3]] and 1 <= r[6] <= max_verse[r[3]]
               for r in rows), "verse out of KJV bounds"
    seen = set()
    for r in rows:
        key = (r[3], r[4], r[6])
        assert key not in seen, f"duplicate row range Heb {key}"
        seen.add(key)

    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("""CREATE TABLE sources (
             source_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
             title TEXT NOT NULL, rights TEXT NOT NULL,
             rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT,
             tradition TEXT, tradition_label TEXT, sensitivity TEXT)""")
    con.execute("""CREATE TABLE commentaries (
             id INTEGER PRIMARY KEY, source_id TEXT NOT NULL,
             book TEXT NOT NULL, book_order INTEGER NOT NULL,
             start_chapter INTEGER NOT NULL, start_verse INTEGER NOT NULL,
             end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL,
             text TEXT NOT NULL)""")
    con.execute("""CREATE INDEX idx_commentaries_lookup
           ON commentaries(source_id, book_order, start_chapter, start_verse)""")
    con.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, "commentary", SOURCE_TITLE, "Public Domain",
         RIGHTS_BASIS, VERSION, None, TRADITION, TRADITION_LABEL,
         "general"))
    con.executemany(
        "INSERT INTO commentaries (source_id, book, book_order, "
        "start_chapter, start_verse, end_chapter, end_verse, text) "
        "VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    assert n == len(rows), (n, len(rows))
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    # --- spot-checks: read 2 rows back from the written DB
    def spot(ch, v1, v2, must_contain, label):
        row = con.execute(
            "SELECT text FROM commentaries WHERE start_chapter=? "
            "AND start_verse=? AND end_verse=?", (ch, v1, v2)).fetchone()
        assert row, f"spot-check {label}: row not found"
        flat = re.sub(r"\s+", " ", row[0])
        assert must_contain.lower() in flat.lower(), (
            f"spot-check {label}: {must_contain!r} not in row text")
        log(f"SPOT-CHECK {label}: OK ({len(row[0])} chars)")
        log(f"  excerpt: {flat[:400]}")

    spot(6, 4, 6, "impossible", "Heb 6:4-6 (apostasy passage)")
    spot(11, 1, 1, "substance of things hoped for", "Heb 11:1 (v1 row; "
         "brief's '11:1-5' block is per-verse in Williams: v1 own row)")
    con.close()

    log(f"STATS verse_rows={stats['verse_rows']} total_rows={n}")
    LOG.write_text("\n".join(LOG_LINES) + "\n")
    log(f"WROTE {OUT} ({n} rows)")


if __name__ == "__main__":
    main()
