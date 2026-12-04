#!/usr/bin/env python3
"""Split New Schaff-Herzog Encyclopedia Vols VI, VII, VIII (scan OCR)
into per-volume staging DBs. STAGING ONLY; never touches study.db.

Sources (Internet Archive, Google scans, Funk & Wagnalls original
edition; IA metadata for all three gives publisher "New York : Funk
and Wagnalls Co.", metadata year 1910, date 1908, possible-copyright-
status NOT_IN_COPYRIGHT; title pages themselves read Copyright 1910,
published Feb 1910 (Vol VI), May 1910 (Vol VII), Oct 1910 (Vol VIII)):
  Vol VI:  newschaffherzog30haucgoog (Harvard; djvu.txt md5
           bd19b574df19e00818935596412ae864, matching IA metadata)
           NOTE: the first-listed Vol VI candidate,
           newschaffherzog28haucgoog, could not be metadata-checked
           (fetch timed out) and was not retried; this alternate
           candidate was verified instead and is Vol 6 in IA metadata.
  Vol VII: newschaffherzog00haucgoog (Harvard; djvu.txt md5
           554f6e690fc025706879794a2c310e7d, matching IA metadata)
  Vol VIII: newschaffherzog21haucgoog (NYPL; djvu.txt md5
           d2c04e7b9cd6a41f63d9e9c23b48fb44, matching IA metadata)
Raw files: data/raw_v2/schaff_herzog_scan/<identifier>_djvu.txt
Output:    data/staging/encyc_schaff_herzog_vol{6,7,8}.db
           (table rows(source_id, term, text); source_ids
           schaff_herzog_vol6 / _vol7 / _vol8, distinct from the
           existing CCEL source_id schaff_herzog)

Headword format, verified against the scans (differs from CCEL ThML
and from the JE/McClintock patterns):
  * Heads are all-caps (small caps in print), at a paragraph start,
    often as a standalone block, e.g. "JESUITS." / "MORALITY, MORAL
    LAW." with the body in following blocks, or inline, e.g.
    "INNOCENTS, FEAST OF THE HOLY: A church festival ..."
    "MORALITIES. See Religious Dramas."
  * A head may carry a pronunciation segment after a comma, in
    mixed/lower case or in parentheses, e.g.
    "MORAN, mo-ran', PATRICK FRANCIS:" and
    "LIUTPRAND, ItTt'prand:" and 'MORIAH (" appearance of
    Jehovah ") :'. The term kept is the full head as printed
    (pronunciation included), matching the CCEL staging habit of
    keeping the head as it appears at the start of the text.
  * Page breaks interrupt the flow with guide words, a header line
    ("THE NEW SCHAFF-HERZOG" on right pages, "RELIGIOUS
    ENCYCLOPEDIA" on left pages) and a page number. Those lines
    are stripped before splitting; a single-token capitalised
    guide line immediately before a header line is stripped too.
    Body lines are long and/or end in punctuation, so that rule
    does not eat body text.
  * Traps handled explicitly: section numerals ("III. History ...")
    are never heads (pure roman numerals are stoplisted); OCR
    years misread as caps tokens ("ISM", "ISBO", "IMS" for 1891,
    1880, 1895 etc. inside bibliographies) are stoplisted as
    single-token heads; "BIBLIOGRAPHY" and its OCR variants are
    never heads; article-end signatures ("M. K.") are initials-
    only and never heads.
Cleaning: tags stripped (none expected), entities decoded,
line-end hyphens dehyphenated (lowercase continuation drops the
hyphen, uppercase continuation keeps it), whitespace normalised,
paragraph breaks kept as blank lines. No tags are introduced.

Usage: python3 ingest_sh_scan_vol678.py [--vol 6|7|8|all]
Prints a per-volume QA report (counts, suspicious cases, 10 random
samples with seed 20261102) and writes the staging DBs.
"""
import html
import random
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
RAWDIR = DESK / "data" / "raw_v2" / "schaff_herzog_scan"
OUTDIR = DESK / "data" / "staging"

CFG = {
    "6": dict(identifier="newschaffherzog30haucgoog",
              source_id="schaff_herzog_vol6",
              start=r"INNOCENTS,\s+FEAST\s+OF\s+THE\s+HOLY:",
              end=r"END\s+OF\s+VOL\s+VI\."),
    "7": dict(identifier="newschaffherzog00haucgoog",
              source_id="schaff_herzog_vol7",
              start=r"LIUTPRAND,",
              end=r"END\s+OF\s+VOL\.\s+VII\."),
    "8": dict(identifier="newschaffherzog21haucgoog",
              source_id="schaff_herzog_vol8",
              start=r"MORALITY,\s+MORAL\s+LAW\.",
              end=r"END\s+OF\s+VOLUME\s+VIII\."),
}

WS = re.compile(r"\s+")
TAG = re.compile(r"<[^>]+>")
HEADER_LINES = {"THE NEW SCHAFF-HERZOG", "RELIGIOUS ENCYCLOPEDIA",
                "SCHAFF-HERZOG ENCYCLOPEDIA"}
PAGE_NUM = re.compile(r"^[0-9oO\*\-xX]{1,6}$")
GUIDE_LINE = re.compile(r"^[A-Z][A-Za-z]{0,30}$")
ROMAN = {"I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII"}
ROMAN_TOKEN = re.compile(r"^[IVXLCDM]{2,}$")
# OCR misreads of years (1891->ISM, 1880->ISBO, 1895->IMS, 1888->IS8S,
# 1890 variants) inside bibliographies: short tokens starting with I
# whose letters are all year-digit confusions. ISIS is a real word
# and is whitelisted.
YEAR_GARBLE = re.compile(r"^I[SBM][SBOQM]{0,2}$")
YEAR_WHITELIST = {"ISIS"}
INITIALS_DOTS = re.compile(r"^([A-Z]\.){2,}[A-Z]?$")


def is_header_line(s: str) -> bool:
    """A page-header line, allowing OCR variants of the header words."""
    if s in HEADER_LINES:
        return True
    if len(s) <= 40 and ("SCHAFF-HERZO" in s or "RELIGIOUS ENCYCLOP" in s):
        return True
    toks = s.split()
    # OCR variants: "REUGIOUS ENCYCLOPEDIA", "THE NEW SCHAFF-HERZOT".
    if len(toks) == 2 and toks[1].startswith("ENCYCLOP") \
            and toks[0].startswith("R") and len(toks[0]) >= 7:
        return True
    if len(toks) == 3 and toks[0] == "THE" and toks[1] == "NEW" \
            and toks[2].startswith("SCHAFF"):
        return True
    return False


def collapse(s: str) -> str:
    return WS.sub(" ", s).strip()


def is_initials_only(head: str) -> bool:
    toks = [re.sub(r"[^A-Za-z]", "", t) for t in head.split()]
    toks = [t for t in toks if t]
    return bool(toks) and all(len(t) <= 2 for t in toks)


def head_ok(head: str) -> bool:
    """True if `head` (without its terminator) looks like a headword."""
    if not head or len(head) > 90:
        return False
    core = re.sub(r"\(.*?\)", "", head).strip()
    if not core:
        return False
    stripped = collapse(core).upper().rstrip(".")
    if stripped in ROMAN:
        return False
    if stripped.startswith("BIBLIO"):
        return False
    if stripped in {"CONTENTS", "INDEX", "PREFACE", "APPENDIX"}:
        return False
    if "SCHAFF" in stripped or "ENCYCLOPEDIA" in stripped:
        return False
    if "§" in core or "■" in core:
        return False
    # Section references, not heads: "III. In Japan", "II., 3", "VIIL Roads".
    if re.search(r"\b[IVXLCDM]{1,5}[.,]\s*[,)]", core):
        return False
    # A semicolon never occurs in a printed headword; it marks a
    # citation fragment ("ISSZ; A", "ITSS; E") mistaken for a head.
    if ";" in core:
        return False
    # Reject only symbols that never occur in a printed headword or
    # its pronunciation (block characters, guillemets, daggers, etc.).
    # Pronunciation OCR uses ^, accents and digit-like symbols, and
    # names use umlauts, so those must NOT be rejected.
    if any(ch in core for ch in "■§«»†‡*#@<>_=+|\\!?"):
        return False
    toks = core.split()
    first = toks[0].strip(".,;:()\"'")
    # First token must be fully caps. (Relaxing this let OCR-garbled
    # "Bibliography" labels, which are mixed-case small caps, split
    # articles; a garbled first token like "LAiriGAH" for LANIGAN is
    # the rarer loss, and its body still lands in the neighbouring
    # article rather than spawning a false split.)
    if len(first) < 2 or not first.isupper() or not any(c.isalpha() for c in first):
        return False
    # Fuzzy Bibliography: OCR garbles of the small-caps label
    # ("BiBUoaRAPHT", "BIBUOARAPHT") as a single token.
    if len(toks) == 1 and len(re.sub(r"[^A-Za-z]", "", first)) >= 8 \
            and re.sub(r"[^A-Za-z]", "", first).upper().startswith("BIB"):
        return False
    if ROMAN_TOKEN.match(first):
        return False
    if INITIALS_DOTS.match(first) or INITIALS_DOTS.match(stripped.replace(" ", "")):
        return False
    # A head that is only a dotted abbreviation ("LL.D.") is a
    # biography-line fragment, not an article head.
    if re.fullmatch(r"[A-Z]{1,3}\.[A-Z]{0,3}\.?", stripped):
        return False
    if is_initials_only(core):
        return False
    # Year misreads: a first token like ISM/ISBO/IMS.
    if first not in YEAR_WHITELIST and YEAR_GARBLE.match(first):
        return False
    # Citation digit tokens: a token starting with two or more digits
    # that is not a year after a comma ("SYNOD OF, 1672" is a real
    # head) marks a citation fragment ("NKZ. 19(M, pp"). Digit-like
    # pronunciation symbols ("v1", "6rt", "8ARFAT") do not match this
    # shape and are allowed.
    for m in re.finditer(r"[0-9][A-Za-z0-9()]*", core):
        tok = re.sub(r"[^A-Za-z0-9]", "", m.group(0))
        if re.match(r"^[0-9]{2,}[A-Z]{0,2}$", tok):
            # A year after a comma is legitimate in a head.
            if m.start() >= 2 and core[m.start() - 2:m.start()] == ", ":
                continue
            return False
    letters = [c for c in core if c.isalpha()]
    if not letters:
        return False
    if sum(1 for c in letters if c.isupper()) / len(letters) < 0.5:
        return False
    return True


HEAD_COLON = re.compile(r"^(.{2,90}?)\s*:\s*(?=[A-Z\"“(]|$)")
HEAD_PERIOD = re.compile(r"^(.{2,90}?)\.\s+(?:See\b|(?=[A-Z]))")
HEAD_STANDALONE = re.compile(r"^(.{2,90}?)[.:]\s*$")


def match_head(text: str):
    """(term, end_offset) for a head at the start of `text`, or None.

    The head's own text is kept in the article body (as in the CCEL
    staging, where the text starts with the headword).
    """
    for pat in (HEAD_COLON, HEAD_PERIOD, HEAD_STANDALONE):
        m = pat.match(text)
        if m and head_ok(m.group(1)):
            return collapse(m.group(1)), m.end()
    return None


def strip_page_markers(raw: str) -> str:
    """Drop page-break debris lines from the raw scan text."""
    lines = raw.split("\n")
    drop = set()
    for i, raw_line in enumerate(lines):
        if is_header_line(collapse(raw_line)):
            drop.add(i)
            # Following page-number line.
            j = i + 1
            while j < len(lines) and not collapse(lines[j]):
                j += 1
            if j < len(lines) and PAGE_NUM.match(collapse(lines[j])):
                drop.add(j)
            # Up to two preceding single-token guide lines.
            popped = 0
            k = i - 1
            while k >= 0 and popped < 2:
                s = collapse(lines[k])
                if not s:
                    k -= 1
                    continue
                if GUIDE_LINE.match(s):
                    drop.add(k)
                    popped += 1
                    k -= 1
                else:
                    break
    return "\n".join(ln for idx, ln in enumerate(lines) if idx not in drop)


def dehyphenate(text: str) -> str:
    def repl(m):
        word, cont = m.group(1), m.group(2)
        if cont and cont[0].isupper():
            return f"{word}-{cont}"
        return f"{word}{cont}"
    return re.sub(r"(\w)- ([A-Za-z])", repl, text)


def clean_block(block: str) -> str:
    parts = []
    for raw in block.split("\n"):
        s = collapse(raw)
        if not s:
            continue
        if is_header_line(s) or PAGE_NUM.match(s):
            continue
        parts.append(s)
    if not parts:
        return ""
    text = TAG.sub("", dehyphenate(" ".join(parts)))
    return collapse(html.unescape(text))


def split_mid_block(text: str):
    """Split points (head starts) inside one block, in order."""
    points = []
    for m in re.finditer(r"\.\s+(?=[A-Z])", text):
        pos = m.end()
        mh = match_head(text[pos:])
        if mh is not None:
            term, _ = mh
            # Mid-block year-garble guard: a short single-token head
            # mid-sentence is an OCR year, not an article.
            if len(term.split()) == 1 and len(term) <= 4 and not text[pos:].lstrip().startswith(term + ". See"):
                if YEAR_GARBLE.match(term.upper().rstrip(".")):
                    continue
            points.append((pos, term))
    return points


def sortkey(term: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", term).lower()


def process_volume(vol: str):
    cfg = CFG[vol]
    path = RAWDIR / f"{cfg['identifier']}_djvu.txt"
    raw = path.read_text(encoding="utf-8", errors="replace")
    ms = re.search(cfg["start"], raw)
    me = re.search(cfg["end"], raw)
    if ms is None or me is None or me.start() <= ms.start():
        raise SystemExit(f"vol {vol}: region not found start={ms} end={me}")
    print(f"--- Vol {vol} ({cfg['identifier']}): region chars "
          f"{ms.start()}..{me.start()} ---")
    region = strip_page_markers(raw[ms.start():me.start()])
    blocks = re.split(r"\n\s*\n", region)

    articles = []  # (term, [paragraphs])
    cur_term = None
    cur_paras = []
    block_heads = 0
    mid_heads = 0

    def flush():
        nonlocal cur_term, cur_paras
        if cur_term is not None:
            articles.append((cur_term, cur_paras))
        cur_term = None
        cur_paras = []

    for block in blocks:
        text = clean_block(block)
        if not text:
            continue
        mh = match_head(text)
        if mh is not None:
            block_heads += 1
            flush()
            cur_term, cur_paras = mh[0], [text]
            continue
        points = split_mid_block(text)
        if points:
            # First chunk belongs to the current article; each point
            # starts a new article whose text runs to the next point.
            bounds = [0] + [p for p, _ in points] + [len(text)]
            chunks = [text[bounds[i]:bounds[i + 1]].strip()
                      for i in range(len(bounds) - 1)]
            if cur_term is not None and chunks[0]:
                cur_paras.append(chunks[0])
            for (_, term), chunk in zip(points, chunks[1:]):
                mid_heads += 1
                flush()
                cur_term, cur_paras = term, [chunk]
            continue
        if cur_term is not None:
            cur_paras.append(text)

    flush()
    cleaned = []
    dropped_fragments = 0
    for term, paras in articles:
        text = "\n\n".join(paras)
        if not text.strip():
            continue
        # Head-only fragment rows (a gutter fragment or guide word
        # that matched as a head, with no body of its own): drop, they
        # carry no article content. Genuine See-ref rows have a body
        # ("See X.") and are kept.
        if text.rstrip(".:").strip() == term:
            dropped_fragments += 1
            continue
        cleaned.append((term, text))

    # ---- QA ----
    n = len(cleaned)
    empty = sum(1 for _, x in cleaned if not x.strip())
    tiny = [(t, len(x)) for t, x in cleaned if 0 < len(x) < 80]
    tiny_see = sum(1 for t, x in cleaned
                   if 0 < len(x) < 80 and "See " in x[:120])
    huge = sorted([(len(x), t) for t, x in cleaned if len(x) > 20000],
                  reverse=True)
    counts = Counter(t for t, _ in cleaned)
    dups = {t: c for t, c in counts.items() if c > 1}
    alpha_viol = []
    prev = None
    for t, _ in cleaned:
        if prev is not None and sortkey(t) < sortkey(prev):
            alpha_viol.append((prev, t))
        prev = t
    leak = sum(1 for _, x in cleaned if re.search(r"<[A-Za-z/][^>]*>", x))
    print(f"dropped head-only fragment rows: {dropped_fragments}")
    print(f"articles: {n} (block heads: {block_heads}, mid-block heads: {mid_heads})")
    print(f"first article: {cleaned[0][0]!r}")
    print(f"last article: {cleaned[-1][0]!r}")
    print(f"empty texts: {empty}")
    print(f"tiny texts (<80 chars): {len(tiny)} (of which See-refs: {tiny_see})")
    print(f"tiny sample: {tiny[:20]}")
    print(f"huge texts (>20000 chars): {len(huge)}")
    for length, term in huge[:10]:
        print(f"  huge: {length} chars term={term!r}")
    print(f"duplicate terms: {len(dups)} {list(dups.items())[:20]}")
    for term in list(dups)[:10]:
        for t, x in cleaned:
            if t == term:
                print(f"  dup {term!r}: {x[:150]!r}")
    print(f"alphabetical-order violations: {len(alpha_viol)} sample: {alpha_viol[:12]}")
    print(f"markup-angle-bracket rows: {leak}")
    rng = random.Random(20261102)
    print("--- 10 random samples (first 200 chars) ---")
    for term, text in rng.sample(cleaned, min(10, n)):
        head_ok_flag = text.startswith(term.split(",")[0][:6]) or term.split()[0][:4] in text[:60]
        print(f"[{term}] head_in_text={head_ok_flag} {text[:200]!r}")
    print("--- end samples ---")

    out = OUTDIR / f"encyc_schaff_herzog_vol{vol}.db"
    OUTDIR.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.execute("CREATE TABLE rows(source_id TEXT NOT NULL, term TEXT NOT NULL, text TEXT NOT NULL)")
    con.executemany("INSERT INTO rows(source_id, term, text) VALUES (?,?,?)",
                    [(cfg["source_id"], t, x) for t, x in cleaned])
    con.commit()
    nrows = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    chk = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    print(f"staged={nrows} integrity={chk} -> {out}")
    assert chk == "ok" and nrows == n
    return cleaned


def main():
    vols = ["6", "7", "8"] if "--vol" not in sys.argv else [sys.argv[sys.argv.index("--vol") + 1]]
    if vols == ["all"]:
        vols = ["6", "7", "8"]
    for vol in vols:
        if vol not in CFG:
            raise SystemExit(f"unknown volume {vol!r}; use 6, 7, 8 or all")
        process_volume(vol)


if __name__ == "__main__":
    sys.exit(main())
