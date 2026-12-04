#!/usr/bin/env python3
"""Parse Owen, Exposition of Hebrews (5 Goold vols. XVIII, XIX, XX, XXI, XXIII)
into a staging DB with a `commentaries` table (one row per exercitation /
verse section).

Sources (ONE folder only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/owen-hebrews/
      worksofjohnowend0018owen_djvu.txt (Works XVIII, Hebrews I)
      worksofjohnowend0019owen_djvu.txt (Works XIX, Hebrews II)
      worksofjohnowend0020owen_djvu.txt (Works XX, Hebrews III)
      worksofjohnowend0021owen_djvu.txt (Works XXI, Hebrews IV)
      worksofjohnowend0023owen_djvu.txt (Works XXIII, Hebrews VI)

Output:
  ~/workspace/scripture-desk/data/staging/round4_owen.db
  (staging only; the live study.db is never touched)

Structure found by inspection (2026-11-16):
  - Vols. XVIII-XIX: Preliminary Exercitations I-XXXIV. Headings are
    standalone all-caps lines "EXERCITATION I." (XVIII: I-XXIV, 24;
    XIX: XXV-XXXIV, 10). OCR variants of the numeral (IIL for III,
    IL for II, XXXIIT for XXXIII) - ORDINAL POSITION is used, not the
    printed numeral. Exercitation II's heading carries a leading "/"
    page artifact ("/ EXERCITATION II."). The title is the all-caps
    line(s) after the heading, up to the "1." outline start. The
    editor's "SUBSIDIARY NOTE ON EXERCITATION N. / BY THE EDITOR."
    follows each exercitation's body and is included in that
    exercitation's row (it is part of the section, not a new heading).
    Each exercitation row covers the whole epistle, Hebrews 1:1-13:25
    (same precedent as the Expositor's Bible TOPICAL-WHOLE-BOOK rows).
    Vol. XIX also holds the separate treatise "A Day of Sacred Rest"
    (own Exercitations I-VI on the Sabbath) - EXCLUDED, not Hebrews
    exposition; cut at its title page ("EXERCITATIONS / CONCERNING /
    ... OF A DAY OF SACRED REST").
  - Vols. XX (Heb 1:1-3:6), XXI (Heb 3:7-5:14), XXIII (Heb 8:1-10:39):
    exposition by chapter. Chapter openings are the unique full-word
    "CHAPTER I." / "CHAPTER II." / "CHAPTER III." lines (XXIII's first
    is printed "CHAPTER VIIT." = VIII, OCR) - ordinal position maps to
    consecutive Hebrews chapters from the volume's first chapter
    (XX: 1, XXI: 3, XXIII: 8). Chapter-intro prose (CHAPTER heading to
    first Ver. marker) goes into the first verse row of that chapter.
  - Verse sections are marked "Ver. N." / "Ver. N, M." / "Ver. N-M."
    ("Ver. '7." with an OCR apostrophe; "Ver. 16," with a trailing
    comma and no second number). Each verse is usually quoted twice
    (a Greek line, then an English line) under the same marker:
    ADJACENT same-range markers merge into one row (merge window: no
    other distinct marker between them AND gap <= 300 lines; the
    widest genuine Greek/English pair gap observed is 266 lines, the
    narrowest non-pair same-range gap is 1627 lines). After the block
    quote of a verse range Owen often re-visits individual verses for
    detailed exposition (e.g. "Ver. 11-18." then "Ver. 14-15."); a
    same-range marker AFTER other distinct markers is a separate row
    (a revisit), not a merge.
  - OCR digit confusion 3<->8 in verse numbers, repaired by rule
    (all repairs logged):
      * "Ver. 8." (x2, vol. XX ch. 1, between "Ver. 1, 2." and
        "Ver. 4.") is verse 3 - the quoted text is Heb 1:3 ("Who
        being the brightness of his glory...").
      * "Ver. 8-6." (vol. XX ch. 3) is "Ver. 3-6." (invalid range,
        repaired; merges with the following "Ver. 3-6.").
      * "Ver. 18." (vol. XXIII ch. 9, between "Ver. 13-14." and
        "Ver. 14.") is verse 13 - the section exposits verse 13
        (the sacrifices of the law).
    Repair rule: a marker is suspect when its v1 jumps forward past
    the next uncovered verse AND the next distinct marker's v1 is
    lower than it (the sequence goes down after it); a suspect marker
    is repaired by the 8->3 digit substitution if that yields a
    plausible verse (the next uncovered verse, or an already-covered
    verse = a revisit). Invalid ranges (v2 < v1) are repaired the same
    way. A forward jump whose next marker goes UP is a genuine gap
    (verses with no separate Ver. section), not a misread.
  - Verses with no separate Ver. section (exposition embedded in a
    neighbouring section): Heb 1:10-12 (inside Ver. 8-9), Heb 4:14
    (inside the Ver. 13/15 span), Heb 8:7-8, 10-11, 13 (inside
    Ver. 6/9/12), Heb 10:32 (inside Ver. 30-31/33).
  - Running heads are stripped: lines containing "EPISTLE TO THE
    HEBREWS" or "AN EXPOSITION OF THE" or "[ EXERC.", bare "CHAP. X."
    lines, "[page] SUBSIDIARY NOTE [page]" lines, bare page numbers.
    Other OCR noise is kept (prior rounds kept OCR noise generally).

Row design: one row per exercitation / verse section; the row text is
headed by its own title + ref (the commentaries table has no title
column). Exercitation header: "Exercitation N. <Title> [Works Vol.
XVIII]". Verse header: "Hebrews c:v[-c:v] [Works Vol. XX]".

COVERAGE (verified against the staged files 2026-11-16): vols. XXII
(Heb 6:1-7:28) and XXIV (Heb 11:1-13:25) were NOT acquired - no
Internet Archive items exist for them under any searched pattern;
do NOT gap-fill from a later reprint without a separate decision
(the 1980 Baker reprint or the 1790/1811 pre-Goold editions would mix
editions). Vol. XXIII's tail is complete ("END OF VOL. VI." /
"END OF VOL. XXIII." present; last Ver. marker is Heb 10:39) - the
manifest's "heavily garbled" note holds only for the last ~1000 bytes
of OCR noise after the END markers.
"""
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import db as apidb  # noqa: E402  (KJV verse bounds)

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/owen-hebrews"
OUT = Path.home() / "workspace/scripture-desk/data/staging/round4_owen.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/round4_owen.log"

SOURCE_ID = "owen_hebrews"
SOURCE_TITLE = ("John Owen, An Exposition of the Epistle to the Hebrews "
                "(Goold edition, Works vols. XVIII, XIX, XX, XXI, XXIII)")
RIGHTS_BASIS = (
    "Public Domain by age; John Owen d. 1683; Goold edition 1850-1855 "
    "(editor William H. Goold d. 1897), Internet Archive _djvu.txt. "
    "PARTIAL COVERAGE - known gap, recorded not filled: vols. XXII "
    "(Heb 6:1-7:28) and XXIV (Heb 11:1-13:25) were not acquired - no "
    "Internet Archive items exist for them under any searched pattern; "
    "do NOT gap-fill from a later reprint without a separate decision "
    "(the 1980 Baker reprint or the 1790/1811 pre-Goold editions would "
    "mix editions). The 'A Day of Sacred Rest' treatise (vol. XIX "
    "tail, own Exercitations I-VI on the Sabbath) is EXCLUDED - not "
    "Hebrews exposition. Verse-level gaps (no separate 'Ver.' "
    "section; exposition embedded in a neighbouring section): "
    "Heb 1:10-12 (inside Ver. 8-9), Heb 4:14 (inside the Ver. 13/15 "
    "span), Heb 8:7-8, 10-11, 13 (inside Ver. 6/9/12), Heb 10:3-4 "
    "(inside Ver. 2), Heb 10:32 (inside Ver. 30-31/33)."
)
VERSION = "IA _djvu.txt (Goold ed.)"
TRADITION = "congregational"
TRADITION_LABEL = "Congregational (Puritan, Owen)"
BOOK = "Hebrews"
CANONICAL_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy",
    "Joshua", "Judges", "Ruth", "1 Samuel", "2 Samuel",
    "1 Kings", "2 Kings", "1 Chronicles", "2 Chronicles",
    "Ezra", "Nehemiah", "Esther", "Job", "Psalms", "Proverbs",
    "Ecclesiastes", "Song of Songs", "Isaiah", "Jeremiah",
    "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel", "Amos",
    "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah",
    "Haggai", "Zechariah", "Malachi", "Matthew", "Mark", "Luke",
    "John", "Acts", "Romans", "1 Corinthians", "2 Corinthians",
    "Galatians", "Ephesians", "Philippians", "Colossians",
    "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy",
    "Titus", "Philemon", "Hebrews", "James", "1 Peter", "2 Peter",
    "1 John", "2 John", "3 John", "Jude", "Revelation",
]
BOOK_ORDER = CANONICAL_BOOKS.index(BOOK) + 1  # 1-based; Hebrews 58

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def roman(n):
    """int -> Roman numeral (1..39)."""
    out = ""
    for val, sym in ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= val:
            out += sym
            n -= val
    return out


def read_lines(path):
    return path.read_text(encoding="utf-8", errors="replace").split("\n")


def reflow(lines):
    """Reflow hard-wrapped lines into paragraphs: join non-blank lines
    with spaces (dehyphenating word-breaks), keep blank-line paragraph
    breaks. (Same as parse_round4_maclaren.py.)"""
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
    """A running head / page furniture line, not body text."""
    t = s.strip()
    if not t:
        return False
    if "EPISTLE TO THE HEBREWS" in t:
        return True
    if "AN EXPOSITION OF THE" in t:
        return True
    if "[ EXERC." in t:
        return True
    if re.match(r"^CHAP\.\s+[IVXLCDM]+\.?\s*$", t):
        return True
    if re.match(r"^\d*\s*SUBSIDIARY NOTE\.?\s*\d*\s*$", t):
        return True
    if re.match(r"^\d+\s*$", t):
        return True
    return False


def clean(lines):
    """Drop running-head lines; return the remaining lines."""
    return [ln for ln in lines if not is_running_head(ln)]


# ---------------------------------------------------------------- exercitations

EXER_RE = re.compile(r"^\s*/?\s*EXERCITATION\s+([IVXLCDMT]+)\.?\s*$", re.IGNORECASE)


def is_caps_line(s):
    t = s.strip()
    return bool(t) and any(c.isalpha() for c in t) and not any(c.islower() for c in t)


def parse_exercitations(lines, first_number, vol_label, rows, stats):
    """Parse one exercitation volume (XVIII or XIX). lines is already cut
    at the Sacred Rest title page for XIX. first_number: 1 for XVIII,
    25 for XIX. Appends rows; returns the heading count."""
    heads = [i for i, ln in enumerate(lines) if EXER_RE.match(ln)]
    log(f"  {vol_label}: {len(heads)} EXERCITATION headings")
    for k, h in enumerate(heads):
        num = first_number + k
        # Title: consecutive all-caps lines after the heading (up to 3),
        # stopping at the first non-caps line (the "1." outline start).
        j = h + 1
        title_lines = []
        while j < len(lines) and len(title_lines) < 3:
            t = lines[j].strip()
            if t == "":
                j += 1
                continue
            if is_caps_line(t):
                title_lines.append(t)
                j += 1
            else:
                break
        title = " ".join(title_lines)
        if not title:
            log(f"    WARN {vol_label} Exercitation {roman(num)}: empty title "
                f"(heading line {h})")
            stats["warns"] = stats.get("warns", 0) + 1
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        body = clean(lines[j:end])
        text = (f"Exercitation {roman(num)}. {title} [Works Vol. {vol_label}]\n\n"
                + reflow(body))
        rows.append((SOURCE_ID, BOOK, BOOK_ORDER, 1, 1, 13, 25, text))
        stats["exercitations"] += 1
        if k < 2 or k == len(heads) - 1:
            log(f"    Exercitation {roman(num)}: {title[:70]}")
    return len(heads)


def sacred_rest_cutoff(lines):
    """Index of the 'A Day of Sacred Rest' title page in vol. XIX
    (the 'EXERCITATIONS' line that opens it), or len(lines)."""
    for i, ln in enumerate(lines):
        if ln.strip() == "EXERCITATIONS":
            if any("OF A DAY OF SACRED REST" in lines[j]
                   for j in range(i, min(i + 12, len(lines)))):
                return i
    return len(lines)


# ---------------------------------------------------------------- verse exposition

CHAP_RE = re.compile(r"^\s*CHAPTER\s+([IVXLCDMT]+)\.?\s*$", re.IGNORECASE)
VER_RE = re.compile(r"^\s*Ver\.?\s*'?(\d+)(?:\s*,\s*(\d+))?(?:\s*-\s*(\d+))?")
MERGE_WINDOW = 300  # lines; widest genuine Greek/English pair gap is 266


def repair_8_to_3(v):
    """The OCR 3<->8 confusion: '8'->'3' in a verse number (8->3,
    18->13, 28->23, 38->33). Returns the repaired number or None."""
    s = str(v)
    if "8" not in s:
        return None
    return int(s.replace("8", "3", 1))


def parse_verse_volume(lines, start_ch, vol_label, bounds, rows, stats):
    """Parse one verse-exposition volume (XX, XXI, XXIII)."""
    heads = [i for i, ln in enumerate(lines) if CHAP_RE.match(ln)]
    assert len(heads) == 3, f"{vol_label}: expected 3 CHAPTER headings, got {len(heads)}"
    printed = [CHAP_RE.match(lines[h]).group(1) for h in heads]
    log(f"  {vol_label}: CHAPTER headings printed {printed} -> "
        f"Hebrews {start_ch}, {start_ch + 1}, {start_ch + 2}")
    for k, h in enumerate(heads):
        ch = start_ch + k
        end = heads[k + 1] if k + 1 < len(heads) else len(lines)
        maxv = bounds[ch]
        # --- collect Ver. markers in this chapter section
        markers = []  # (line_idx, v1, v2)
        for i in range(h + 1, end):
            m = VER_RE.match(lines[i])
            if m:
                v1 = int(m.group(1))
                v2 = int(m.group(3) or m.group(2) or v1)
                markers.append([i, v1, v2])
        # --- repair pass: 3<->8 OCR confusion
        covered = set()
        prev_max_end = 0
        repaired = []
        for idx, (li, v1, v2) in enumerate(markers):
            expected = prev_max_end + 1
            # next distinct marker (different range) after this one
            nxt = None
            for li2, a, b in markers[idx + 1:]:
                if (a, b) != (v1, v2):
                    nxt = (a, b)
                    break
            orig = (v1, v2)
            if v2 < v1:
                # invalid range: repair v1 by 8->3
                r1 = repair_8_to_3(v1)
                if r1 is not None and r1 <= v2 and (r1 <= expected or r1 in covered):
                    log(f"    REPAIR {vol_label} Heb {ch}: Ver. {v1}-{v2} -> "
                        f"Ver. {r1}-{v2} (invalid range, 8->3)")
                    v1 = r1
                    stats["repairs"] += 1
                else:
                    log(f"    WARN {vol_label} Heb {ch}: dropping unrepairable "
                        f"invalid marker Ver. {v1}-{v2} (line {li})")
                    stats["dropped"] += 1
                    continue
            elif v1 > expected and v1 not in covered and nxt is not None and nxt[0] < v1:
                # forward jump followed by a down-step: misread, not a gap
                r1 = repair_8_to_3(v1)
                r2 = repair_8_to_3(v2) if v2 != v1 else r1
                if (r1 is not None and r2 is not None and r1 <= r2
                        and (r1 <= expected or r1 in covered)):
                    log(f"    REPAIR {vol_label} Heb {ch}: Ver. {v1}-{v2} -> "
                        f"Ver. {r1}-{r2} (forward jump, 8->3)")
                    v1, v2 = r1, r2
                    stats["repairs"] += 1
                else:
                    log(f"    WARN {vol_label} Heb {ch}: unrepairable forward "
                        f"jump Ver. {v1}-{v2} (line {li}); kept as printed")
                    stats["warns"] += 1
            if v1 > maxv:
                log(f"    WARN {vol_label} Heb {ch}: verse {v1} beyond chapter "
                    f"max {maxv}; dropping marker (line {li})")
                stats["dropped"] += 1
                continue
            if v2 > maxv:
                log(f"    CLAMP {vol_label} Heb {ch}: Ver. {v1}-{v2} end "
                    f"clamped to {maxv}")
                v2 = maxv
                stats["clamps"] += 1
            repaired.append([li, v1, v2])
            covered.update(range(v1, v2 + 1))
            prev_max_end = max(prev_max_end, v2)
        # --- merge pass: adjacent same-range markers (Greek + English)
        groups = []  # [first_line, v1, v2]
        for li, v1, v2 in repaired:
            if (groups and groups[-1][1] == v1 and groups[-1][2] == v2
                    and li - groups[-1][0] <= MERGE_WINDOW):
                stats["merged"] += 1
                continue
            groups.append([li, v1, v2])
        # --- build rows; chapter-intro prose goes into the first row
        covered_verses = set()
        for gi, (li, v1, v2) in enumerate(groups):
            body_start = h + 1 if gi == 0 else li
            body_end = groups[gi + 1][0] if gi + 1 < len(groups) else end
            body = clean(lines[body_start:body_end])
            ref = f"Hebrews {ch}:{v1}" if v1 == v2 else f"Hebrews {ch}:{v1}-{ch}:{v2}"
            text = f"{ref} [Works Vol. {vol_label}]\n\n" + reflow(body)
            rows.append((SOURCE_ID, BOOK, BOOK_ORDER, ch, v1, ch, v2, text))
            covered_verses.update(range(v1, v2 + 1))
            stats["verse_rows"] += 1
        missing = [v for v in range(1, maxv + 1) if v not in covered_verses]
        log(f"    Heb {ch}: {len(groups)} rows, verses without a separate "
            f"Ver. section: {missing if missing else 'none'}")


def main():
    bounds = apidb.get_bounds("KJV")
    assert BOOK in bounds, "Hebrews missing from KJV bounds"
    assert bounds[BOOK]["order"] + 1 == BOOK_ORDER, "book_order mismatch"
    max_verse = bounds[BOOK]["max_verse"]
    assert max_verse[1] == 14, "unexpected KJV bounds"
    rows = []
    stats = {"exercitations": 0, "verse_rows": 0, "repairs": 0,
             "merged": 0, "clamps": 0, "dropped": 0, "warns": 0}

    # --- Exercitations: vols. XVIII (I-XXIV) and XIX (XXV-XXXIV)
    log("Exercitations:")
    lines18 = read_lines(RAW / "worksofjohnowend0018owen_djvu.txt")
    n18 = parse_exercitations(lines18, 1, "XVIII", rows, stats)
    assert n18 == 24, f"XVIII: expected 24 exercitations, got {n18}"
    lines19 = read_lines(RAW / "worksofjohnowend0019owen_djvu.txt")
    cut = sacred_rest_cutoff(lines19)
    log(f"  XIX: Sacred Rest title page at line {cut} (of {len(lines19)}); "
        f"Hebrews part is lines 0-{cut}")
    n19 = parse_exercitations(lines19[:cut], 25, "XIX", rows, stats)
    assert n19 == 10, f"XIX: expected 10 exercitations, got {n19}"
    # the Sacred Rest part must hold its own Exercitations I-VI (excluded)
    rest_heads = [i for i, ln in enumerate(lines19[cut:]) if EXER_RE.match(ln)]
    log(f"  XIX: Sacred Rest part holds {len(rest_heads)} EXERCITATION "
        f"headings (excluded)")
    assert len(rest_heads) == 6, f"XIX Sacred Rest: expected 6, got {len(rest_heads)}"

    # --- Verse exposition: vols. XX, XXI, XXIII
    log("Verse exposition:")
    for fname, start_ch, vol in (
            ("worksofjohnowend0020owen_djvu.txt", 1, "XX"),
            ("worksofjohnowend0021owen_djvu.txt", 3, "XXI"),
            ("worksofjohnowend0023owen_djvu.txt", 8, "XXIII")):
        parse_verse_volume(read_lines(RAW / fname), start_ch, vol, max_verse, rows, stats)

    # --- assertions (same shape as parse_round4_maclaren.py)
    assert all(r[7].strip() for r in rows), "empty text row"
    assert all(r[3] <= r[5] and (r[3] < r[5] or r[4] <= r[6])
               for r in rows), "bad range"
    assert all(r[2] == BOOK_ORDER for r in rows), "bad book_order"
    assert all(r[1] == BOOK for r in rows), "bad book"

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
    con.close()
    log(f"STATS exercitations={stats['exercitations']} "
        f"verse_rows={stats['verse_rows']} repairs={stats['repairs']} "
        f"merged_pairs={stats['merged']} clamps={stats['clamps']} "
        f"dropped={stats['dropped']} warns={stats['warns']}")
    LOG.write_text("\n".join(LOG_LINES) + "\n")
    log(f"WROTE {OUT} ({n} rows)")


if __name__ == "__main__":
    main()
