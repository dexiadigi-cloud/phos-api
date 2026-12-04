#!/usr/bin/env python3
"""Ingest Jewish Encyclopedia Volumes II-VI (1901-1906) into staging DBs.

Generalization of scripts/ingest_jewish_encyclopedia.py (Vol I pattern,
unchanged splitter logic): clean plain text only, tags stripped, entities
decoded, table rows(source_id, term, text). One staging DB per volume:
data/staging/encyc_jewish_encyclopedia_volN.db, source_id
jewish_encyclopedia_volN. Usage: python3 <this> <2|3|4|5|6>.

Per-volume scan differences from Vol I (all verified from the volume's
own title page / article text before splitting):
  * End marker is not uniform: Vol II "END OF VOL. II.", Vol III
    "END OF VOL. m." (roman numeral OCR'd as m), Vol IV "END OF VOL. IV.",
    Vol V "END OP VOL. V." (OF OCR'd as OP), Vol VI "END OF VOL, VI."
    (period OCR'd as comma). End detection therefore uses the tolerant
    regex END O[FP] VOL on the collapsed block text.
  * Vol IV first head OCR: "CHAZAB.S :" for CHAZARS (title page
    CHAZARS-DREYFUS CASE; article body repeatedly says Chazars).
    Term fix CHAZAB.S -> CHAZARS.
  * Head-pattern changes vs Vol I (all verified on Vols II-VI before
    final runs): colon heads may end the line (BENASH, last article of
    Vol II) or be followed by a section sign (APOCRYPHA : S I.); dash
    heads must carry a period before the dash or a capital after it, so
    body lines such as "DTOJ - neither ..." no longer split the
    APOCRYPHA article; FROM and TO join WRAP_PARTICLES (APOSTASY AND
    APOSTATES FROM JUDAISM; CHRISTIANITY IN ITS RELATION TO JUDAISM);
    heads whose parenthetical wraps across lines are joined until the
    parens balance (ESCHATOLOGY, GRANADA - both were previously lost,
    mashing ~60k and ~23k bodies onto the preceding article);
    bibliography subheads are stoplisted fuzzily (Levenshtein <= 3 to
    BIBLIOGRAPHY, catching BIBLIOGRAPHT, BIBI.IOORAPHT, ... - Vol III
    alone had ~40 such false heads); bare roman numerals are rejected
    as section labels (Vol III had 24 false 'III' articles); running
    heads containing ENCYCLOP are excluded from orphan splits (Vol III
    BIBLE EXEGESIS continuation was mislabeled THE JEWISH ENCYCLOPEDI.V).
  * Vol VI first head OCR: "G-OD :" for GOD (title page GOD-ISTRIA;
    running head "God"). Term fix G-OD -> GOD.
  * All other head forms (dash, colon, See) match Vol I.
This script writes STAGING ONLY; it never touches data/study.db, the
Vol I staging DB, or encyc_mcclintock.db.
"""
import html
import random
import re
import sqlite3
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
CONFIG = {
    # vol: (raw filename, IA item, start first-line prefix after collapse)
    "2": ("b29000488_0002_djvu.txt", "b29000488_0002", "APOCRYPHA :"),
    "3": ("jewishencyclopedia03sing_djvu.txt", "jewishencyclopedia03sing", "BENCEMERO, ISAAC :"),
    "4": ("jewishencycloped04newy_djvu.txt", "jewishencycloped04newy", "CHAZAB.S :"),
    "5": ("b29000488_0005_djvu.txt", "b29000488_0005", "DREYFUS-BRISAC, LOUIS LUCIEN :"),
    "6": ("cu31924091768238_djvu.txt", "cu31924091768238", "G-OD :"),
}
if len(sys.argv) != 2 or sys.argv[1] not in CONFIG:
    raise SystemExit("usage: ingest_jewish_encyclopedia_vols2_6.py <2|3|4|5|6>")
VOL = sys.argv[1]
RAWFILE, IA_ITEM, START_PREFIX = CONFIG[VOL]
RAW = DESK / "data" / "raw_v2" / "jewish_encyclopedia" / RAWFILE
OUT = DESK / "data" / "staging" / f"encyc_jewish_encyclopedia_vol{VOL}.db"
SOURCE_ID = f"jewish_encyclopedia_vol{VOL}"
TERM_FIXES = {"CHAZAB.S": "CHAZARS", "G-OD": "GOD", "CHAZANXTTH": "CHAZANUTH", "ISTBIA": "ISTRIA"}
END_RE = re.compile(r"END\s+O[FP]\s+VOL")

WS = re.compile(r"\s+")
TAG = re.compile(r"<[^>]+>")
PAGE_HEAD = re.compile(r"^\d{1,4}\s+THE JEWISH ENCYCLOPEDIA\s*$")
PAGE_HEAD_BARE = re.compile(r"^THE JEW\w*\s+\w*CLOPEDIA\.?\s*$")
LONE_NUM = re.compile(r"^\d{1,4}$")
PURE_JUNK = re.compile(r"^[^A-Za-z0-9]+$")
SIG_LINE = re.compile(r"^([A-Z]\.?\s*){1,4}$")
SIG_ARTIFACT = re.compile(r"^[A-Z](\.\s*[A-Z]\.?)+\s*—\s*[A-Z]\.?\s*$")
# Section labels, never article heads ("Bibliography :" subheads inside
# articles; the OCR-mangled "BUJLIOGRAPHY" variant passes the caps test
# on its own, so it is stoplisted explicitly).
HEAD_STOPLIST = {"BIBLIOGRAPHY", "BUJLIOGRAPHY"}
# Particles that can never END a headword: a caps line ending in one of
# these is a head wrapped at a word boundary ("AARON BERECHIAH BEN MOSES
# BEN" + "NEHEMIAH OF MODENA : ...").
WRAP_PARTICLES = {"BEN", "IBN", "BIN", "BAR", "BAT", "OF", "DE", "DI",
                  "VAN", "VON", "AL", "EL", "HA", "THE", "AND", "ST", "FROM", "TO"}
PARTICLE_WRAPS = [0]
# Section labels, never orphan-head splits.
ORPHAN_STOPLIST = {"CONTENTS", "INDEX", "PREFACE", "APPENDIX", "ADDENDA",
                    "ERRATA", "CORRIGENDA", "LIST OF ARTICLES",
                    "LIST OF ILLUSTRATIONS"}
CAPS_FRAGMENT = re.compile(r"^[A-Z][A-Z ,.'()\-/&?]{2,70}$")
HEAD_PATTERNS = (r"^(.{2,80}?)\.\s*—\s+",
                 r"^(.{2,80}?)\s*—\s+[A-Z0-9(\"\u00a7]",
                 r"^(.{2,80}?)\s*:\s*$",
                 r"^(.{2,80}?)\s*:\s+(?=[^a-z])",
                 r"^(.{2,80}?)\.\s+See\b")
# Stems that mark a genuine compound hyphen (keep it) when a head wraps:
# "NEO-" + "HEBRAIC" -> "NEO-HEBRAIC". Any other stem drops the hyphen:
# "PALES-" + "TINE" -> "PALESTINE".
COMPOUND_PREFIXES = {"NEO", "PRE", "POST", "ANTI", "PRO", "RE", "UN",
                     "NON", "INTER", "TRANS", "SUPER", "SUB", "CO", "DE",
                     "EX", "MID", "OVER", "UNDER", "OUT", "CROSS", "SELF",
                     "WELL", "HALF", "SEMI", "PSEUDO", "ARCH", "PAN"}


def collapse(s: str) -> str:
    return WS.sub(" ", s).strip()


def is_initials_only(head: str) -> bool:
    toks = [re.sub(r"[^A-Za-z]", "", t) for t in head.split()]
    toks = [t for t in toks if t]
    return bool(toks) and all(len(t) <= 2 for t in toks)


def lev(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 3:
        return 99
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def head_ok(head: str) -> bool:
    if not head or len(head) > 80:
        return False
    if not head[0].isalpha():
        return False
    letters_only = re.sub(r"[^A-Za-z]", "", head).upper()
    if letters_only in HEAD_STOPLIST:
        return False
    # OCR variants of BIBLIOGRAPHY (BIBLIOGRAPHT, BIBI.IOORAPHT, ...) are
    # bibliography subheads, never article heads: fuzzy-match them out.
    if lev(letters_only, "BIBLIOGRAPHY") <= 3:
        return False
    # A bare roman numeral (I, II, III, ...) is a section label inside a
    # long article (e.g. BIBLE CANON), never an article head. The same
    # holds for a head whose FIRST token is a roman numeral: verse-
    # reference lines ("XXV. 32; II Sam. ... : ...") inside the
    # BENEDICTIONS article otherwise become false heads.
    if re.fullmatch(r"[IVXLCDM]+", head.strip().rstrip(".")):
        return False
    first_tok = head.split()[0].strip(".,;:()\"'") if head.split() else ""
    if re.fullmatch(r"[IVXLCDM]+", first_tok):
        return False
    toks = head.split()
    if not toks:
        return False
    first = toks[0].strip(".,;:()\"'").strip()
    if len(first) < 2 or not first.isupper() or not any(c.isalpha() for c in first):
        return False
    if is_initials_only(head):
        return False
    caps_toks = sum(1 for t in toks
                    if t.strip(".,;:()\"'?").isupper()
                    and any(c.isalpha() for c in t))
    if caps_toks >= 2:
        return True
    letters = [c for c in head if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if c.isupper()) / len(letters) >= 0.5


def match_head(text: str):
    """Head term for one collapsed line, or None."""
    text = text.lstrip("* ").strip()
    if "CYCLO" in re.sub(r"[^A-Za-z]", "", text).upper():
        return None
    for pat in HEAD_PATTERNS:
        m = re.match(pat, text)
        if m:
            term = collapse(m.group(1))
            if head_ok(term):
                return TERM_FIXES.get(term, term)
            # Parenthetical head whose lowercase gloss drags the caps
            # ratio down (BERAKOT ("blessings"): ...): accept when the
            # stem before '(' is itself a valid headword.
            stem = term.split("(")[0].strip()
            if stem and stem != term and head_ok(stem):
                return TERM_FIXES.get(term, term)
    return None


def detect_head_at(lines, j):
    """Head term starting at lines[j], or None.

    Handles a head wrapped across two lines when lines[j] ends with a
    wrap hyphen, or ends with a name particle that can never end a head
    (BEN, IBN, OF, DE, ...). Returns (term, lines_consumed) or None.
    """
    first = collapse(lines[j]).lstrip("* ").strip()
    if not first:
        return None
    term = match_head(first)
    if term is not None:
        return term, 1
    if first.endswith("-") and j + 1 < len(lines):
        second = collapse(lines[j + 1])
        if second:
            stem = first.rsplit(" ", 1)[-1][:-1].strip(".,")
            if stem.upper() in COMPOUND_PREFIXES:
                joined = first + second
            else:
                joined = first[:-1] + second
            term = match_head(joined)
            if term is not None:
                return term, 2
    if "(" in first and first.count("(") > first.count(")"):
        joined = first
        k = j + 1
        while k < len(lines) and k < j + 9 and joined.count("(") > joined.count(")"):
            nxt = collapse(lines[k])
            if not nxt:
                break
            joined = joined + " " + nxt
            k += 1
        term = match_head(joined)
        if term is None:
            for pat in HEAD_PATTERNS:
                m = re.match(pat, joined)
                if m:
                    cand = collapse(m.group(1))
                    stem = cand.split("(")[0].strip()
                    if stem and head_ok(stem):
                        term = cand
                        break
        if term is not None:
            return term, k - j
    if j + 1 < len(lines):
        last = first.rsplit(" ", 1)[-1].strip(".,")
        if last.upper() in WRAP_PARTICLES:
            second = collapse(lines[j + 1])
            if second:
                term = match_head(first + " " + second)
                if term is not None:
                    PARTICLE_WRAPS[0] += 1
                    return term, 2
    return None


def clean_line(line: str):
    """Cleaned line, or None if the line is junk to drop."""
    s = collapse(line)
    if not s:
        return None
    if PAGE_HEAD.match(s) or PAGE_HEAD_BARE.match(s) or LONE_NUM.match(s) or PURE_JUNK.match(s):
        return None
    return s


def dehyphenate(text: str) -> str:
    def repl(m):
        word, cont = m.group(1), m.group(2)
        if cont and cont[0].isupper():
            return f"{word}-{cont}"
        return f"{word}{cont}"
    return re.sub(r"(\w)- ([A-Za-z])", repl, text)


def sortkey(term):
    return re.sub(r"[^A-Za-z0-9]", "", term).lower()


def clean_lines(raw_lines):
    """Cleaned paragraph text from raw lines, or ''."""
    lines = []
    for raw in raw_lines:
        s = clean_line(raw)
        if s is not None:
            lines.append(s)
    if not lines:
        return ""
    text = TAG.sub("", dehyphenate(" ".join(lines)))
    text = html.unescape(text)
    return collapse(text)


def main():
    raw = RAW.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", raw)
    start = None
    end = None
    for i, b in enumerate(blocks):
        fl = collapse(b.strip().split("\n")[0]) if b.strip() else ""
        if start is None and fl.startswith(START_PREFIX):
            start = i
        if END_RE.search(collapse(b)):
            end = i
            break
    if start is None or end is None:
        raise SystemExit(f"region not found: start={start} end={end}")
    print(f"article region: blocks {start}..{end} (of {len(blocks)})")

    articles = []  # (term, [paragraphs])
    cur_term = None
    cur_paras = []
    pending_fragment = None
    fragment_merges = 0
    midblock_heads = 0

    def flush():
        nonlocal cur_term, cur_paras
        if cur_term is not None:
            articles.append((cur_term, cur_paras))
        cur_term = None
        cur_paras = []

    for b in blocks[start:end]:
        blines = b.split("\n")
        # Find head lines inside this block.
        heads = []  # (line_idx, term, consumed)
        j = 0
        while j < len(blines):
            found = detect_head_at(blines, j)
            if found is not None:
                term, consumed = found
                heads.append((j, term, consumed))
                j += consumed
            else:
                j += 1
        if not heads:
            text = clean_lines(blines)
            if not text:
                continue
            # A lone caps phrase may be a head wrapped across a page
            # break (e.g. "ALTENKUNSTADT, JACOB (KOPPEL)"). Hold it for
            # the next head ONLY if it looks like a name fragment (has a
            # comma or parenthesis) and is not initials-only: signature
            # blocks ("M. K.", "J. L. S.") must never merge into a term.
            if (pending_fragment is None and CAPS_FRAGMENT.match(text)
                    and ("," in text or "(" in text)
                    and not is_initials_only(text)):
                pending_fragment = text
                continue
            if pending_fragment is not None:
                # Fragment was not a head after all; keep it as text.
                if cur_term is not None:
                    cur_paras.append(pending_fragment)
                pending_fragment = None
            if cur_term is not None:
                cur_paras.append(text)
            continue
        # Lines before the first head belong to the previous article.
        first_idx = heads[0][0]
        pre = clean_lines(blines[:first_idx])
        if pre:
            if pending_fragment is not None:
                if cur_term is not None:
                    cur_paras.append(pending_fragment)
                pending_fragment = None
            if cur_term is not None:
                cur_paras.append(pre)
        # Each head starts a new article; its text runs to the next head.
        for hi, (hidx, term, consumed) in enumerate(heads):
            if hi > 0:
                midblock_heads += 1
            nxt = heads[hi + 1][0] if hi + 1 < len(heads) else len(blines)
            if pending_fragment is not None:
                term = f"{pending_fragment} {term}"
                fragment_merges += 1
                pending_fragment = None
            flush()
            cur_term = term
            cur_paras = []
            # Head lines themselves: skip the head line(s) from the text
            # only when they carry no body; simpler and consistent with
            # the dictionary staging, keep the full remaining lines.
            seg = blines[hidx:nxt]
            text = clean_lines(seg)
            text = re.sub(r"^\*\s+", "", text)
            if text:
                cur_paras.append(text)
    flush()
    if pending_fragment is not None and articles:
        last_term, last_paras = articles[-1]
        last_paras.append(pending_fragment)
        articles[-1] = (last_term, last_paras)

    # Post-pass (runs on paragraph lists, before joining):
    #  1. Drop signature-only paragraphs anywhere (a signature can only
    #     occur at an article end; one found mid-article means the next
    #     head failed detection, and the initials are not content).
    #  2. Split at orphan caps-phrase paragraphs: a non-first paragraph
    #     that is purely an all-caps phrase is a head whose delimiter
    #     line was lost in OCR (e.g. "AARON BEN ABRAHAM BEN SAMUEL"
    #     standing alone). Splitting there recovers the article.
    #  3. Split at "See page NNN. HEAD :" pointers: the next article
    #     sometimes starts on the same OCR line as a See-page pointer.
    stripped_sigs = 0
    orphan_splits = 0
    seepage_splits = 0
    SEEPAGE = re.compile(
        r"See pages?\.?\s+\d+\.\s+([A-Z][A-Z ,.'()\-/&?]{2,70}?)\s*:")
    # A See article followed on the same paragraph by the next head:
    # "ABRAHAM BENDIG. See Bendig, Abraham. ABRAHAM BEN BENJAMIN AARON:"
    SEEHEAD = re.compile(
        r"See\s+[^.\n]{1,60}?\.\s+([A-Z][A-Z ,.'()\-/&?]{2,70}?)\s*:")
    post = []
    for term, paras in articles:
        n_before = len(paras)
        paras = [p for p in paras
                 if not (SIG_LINE.match(p) or SIG_ARTIFACT.match(p))]
        stripped_sigs += n_before - len(paras)
        # Orphan splits (do not split on the first paragraph: it carries
        # the article's own head).
        split_paras = [paras[0]] if paras else []
        new_articles = []
        cur = split_paras
        for p in paras[1:]:
            if (CAPS_FRAGMENT.match(p) and head_ok(p)
                    and len(p) >= 4
                    and "CYCLO" not in re.sub(r"[^A-Za-z]", "", p).upper()
                    and "CLOPEDIA" not in p
                    and not p.rstrip(".").endswith("NOTES")
                    and p.rstrip(".") not in ORPHAN_STOPLIST):
                if sortkey(p) == sortkey(term):
                    # Repeated page header for the same article: drop.
                    continue
                new_articles.append((term, cur))
                cur = [p]
                orphan_splits += 1
                term = p
            else:
                cur.append(p)
        new_articles.append((term, cur))
        # See-page / See-target splits inside any paragraph of any piece.
        for t2, ps in new_articles:
            out = [(t2, [])]
            for p in ps:
                m = SEEPAGE.search(p)
                if m is None:
                    m = SEEHEAD.search(p)
                if m and head_ok(m.group(1)) and m.start() > 0:
                    head = collapse(m.group(1))
                    before, after = p[:m.start(1)], p[m.start(1):]
                    out[-1][1].append(before.strip())
                    out.append((head, [after.strip()]))
                    seepage_splits += 1
                else:
                    out[-1][1].append(p)
            for t3, ps3 in out:
                ps3 = [x for x in ps3 if x]
                if ps3:
                    post.append((t3, ps3))
    # Trailing-signature strip count, recomputed on the post-pass list.
    cleaned = []
    for term, paras in post:
        while paras and (SIG_LINE.match(paras[-1]) or SIG_ARTIFACT.match(paras[-1])):
            paras.pop()
            stripped_sigs += 1
        text = "\n\n".join(paras)
        if text.strip():
            cleaned.append((term, text))

    # ---- QA ----
    n = len(cleaned)
    empty = sum(1 for _, x in cleaned if not x.strip())
    tiny = [(t, len(x)) for t, x in cleaned if 0 < len(x) < 80]
    tiny_see = sum(1 for t, x in cleaned if 0 < len(x) < 80 and "See " in x[:80])
    huge = [(t, len(x)) for t, x in cleaned if len(x) > 20000]
    initials = [t for t, _ in cleaned if is_initials_only(t)]
    dup_terms = {}
    for t, _ in cleaned:
        dup_terms[t] = dup_terms.get(t, 0) + 1
    dups = {t: c for t, c in dup_terms.items() if c > 1}
    alpha_viol = []
    prev = None
    for t, _ in cleaned:
        if prev is not None and sortkey(t) < sortkey(prev):
            alpha_viol.append((prev, t))
        prev = t
    print(f"articles: {n}")
    print(f"mid-block heads detected: {midblock_heads}")
    print(f"wrapped-head fragment merges: {fragment_merges}")
    print(f"particle-wrapped heads joined: {PARTICLE_WRAPS[0]}")
    print(f"post-pass orphan-head splits: {orphan_splits}")
    print(f"post-pass See-target splits: {seepage_splits}")
    print(f"empty texts: {empty}")
    print(f"tiny texts (<80 chars): {len(tiny)} (of which See-refs: {tiny_see})")
    print(f"huge texts (>20000 chars): {len(huge)} {huge[:12]}")
    print(f"initials-only terms (should be 0): {len(initials)} {initials[:10]}")
    print(f"duplicate terms: {len(dups)} {list(dups.items())[:12]}")
    print(f"alphabetical-order violations: {len(alpha_viol)} sample: {alpha_viol[:15]}")
    print(f"trailing signatures stripped: {stripped_sigs}")
    print(f"first article: {cleaned[0][0]!r}")
    print(f"last article: {cleaned[-1][0]!r}")
    rng = random.Random(20261102)
    print("--- 10 random samples (first 200 chars) ---")
    for term, text in rng.sample(cleaned, min(10, n)):
        print(f"[{term}] {text[:200]}")
    print("--- end samples ---")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE rows(source_id TEXT NOT NULL, term TEXT NOT NULL, text TEXT NOT NULL)")
    con.executemany(
        "INSERT INTO rows(source_id, term, text) VALUES (?,?,?)",
        [(SOURCE_ID, t, x) for t, x in cleaned],
    )
    con.commit()
    nrows = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    chk = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    print(f"staged={nrows} integrity={chk} -> {OUT}")
    assert chk == "ok" and nrows == n


if __name__ == "__main__":
    sys.exit(main())
