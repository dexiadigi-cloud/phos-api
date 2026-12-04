#!/usr/bin/env python3
"""Ingest Jewish Encyclopedia Vol I (1901-1906) into a staging DB.

Scope (Nov 2026): Volume I only, range AACH to APOCALYPTIC LITERATURE.
Source: Internet Archive item jewishencycloped01newy (Open Library
edition OL14298082M), file je01newy_djvu.txt, 5.5 MB OCR. The work was
first published 1901-1906 (Funk & Wagnalls), so it is public domain in
the US by age. No Catholic Encyclopedia content is involved.

Article split (verified against this scan): the OCR is walked line by
line. An article starts at a head line in one of three forms:
  * "HEAD :"            e.g. "AACH : A small town ..."
  * "HEAD.— SECTION:"   e.g. "AARON.— Biblical Data : ..."
  * "HEAD. See ..."     cross-reference articles, e.g. "AACHEN. See ..."
Heads may carry a parenthetical (often OCR-garbled Hebrew), e.g.
"ABBA (K3N ; 'A^/3a).— In Theology:", and may wrap across two lines
when the headword itself is hyphenated, e.g. "APOCALYPTIC LITERATURE,
NEO- / HEBRAIC :". A head is accepted only if its first token is all
caps, it has at least two fully-caps tokens (or is mostly caps), and
it is not initials-only: article-end signatures such as "M. K." or
"J. L. S.— K." look like heads and are filtered by that rule. Heads
are detected anywhere in a block, not only at block starts, because a
signature line and the next article's head sometimes share one block.
A block consisting solely of an all-caps phrase (a head wrapped across
a page break, e.g. "ALTENKUNSTADT, JACOB (KOPPEL)") is held and
prepended to the next detected head instead of being treated as text.
All other lines (body paragraphs, bibliographies, page headers) are
appended to the current article.

Cleaning: double spaces collapsed, line-end hyphens dehyphenated
(lowercase continuation drops the hyphen, uppercase continuation keeps
it, so "NEO-HEBRAIC" survives while "Joche-bed" becomes "Jochebed"),
page-header lines ("29 THE JEWISH ENCYCLOPEDIA") and lone numbers
dropped, all tags stripped (none expected in plain OCR), entities
decoded. Paragraph breaks between blocks are kept as blank lines.

Output: data/staging/encyc_jewish_encyclopedia.db
        (table rows(source_id, term, text))
Prints a QA report (counts, suspicious cases, 10 random samples).
This script writes STAGING ONLY; it never touches data/study.db.
"""
import argparse
import html
import random
import re
import sqlite3
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
# Defaults overridden by CLI; see main().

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
                  "VAN", "VON", "AL", "EL", "HA", "THE", "AND", "ST"}
PARTICLE_WRAPS = [0]
# Section labels, never orphan-head splits.
ORPHAN_STOPLIST = {"CONTENTS", "INDEX", "PREFACE", "APPENDIX", "ADDENDA",
                    "ERRATA", "CORRIGENDA", "LIST OF ARTICLES",
                    "LIST OF ILLUSTRATIONS"}
CAPS_FRAGMENT = re.compile(r"^[A-Z][A-Z ,.'()\-/&?]{2,70}$")
HEAD_PATTERNS = (r"^(.{2,80}?)\.?\s*—\s*(?=[A-Z(])",
                 r"^(.{2,80}?)\s*:\s+[A-Z(]",
                 r"^(.{2,80}?)\.\s+See\b")
# Semicolon heads (biographical entries, e.g. "PHILIPSON, DAVID ;
# American rabbi ...") are a genuine 4th form in the Vol VII-X scans;
# tried LAST so a colon/dash head containing ";" in a parenthesis
# (e.g. "LEVI B. SISI (SISYI; SUSYI) : ...") still matches its colon.
SEMI_PATTERN = r"^(.{2,80}?)\s*;\s+([A-Za-z].*)"
USE_SEMICOLON = [True]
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


def head_ok(head: str) -> bool:
    if not head or len(head) > 80:
        return False
    if re.sub(r"[^A-Za-z]", "", head).upper() in HEAD_STOPLIST:
        return False
    toks = head.split()
    if not toks:
        return False
    first = toks[0].strip(".,;:()\"'").strip()
    if len(first) < 2 or not first.isupper() or not any(c.isalpha() for c in first):
        return False
    # Roman-numeral section/signature lines ("VII.— 42", "VIL— 3",
    # "IV. (1288-92) ...", "XXV. 22", "II., Elisabeth, ...") are not
    # article heads: reject a bare roman term, or a head whose first
    # token is a roman numeral with a period or comma. No JE article
    # head starts that way.
    first_clean = toks[0].strip(".,;:()\"'")
    if re.fullmatch(r"[IVXLCDM]+", first_clean) and (
            len(toks) == 1 or toks[0].endswith(".") or toks[0].endswith(",")):
        return False
    # Bibliography subheads, however OCR-garbled (BIBLIOGRAPHY,
    # BIBLIOGRAPRY, BIBLLOGRAPHY, BIRLIOGRAPHY), are never articles.
    alpha = re.sub(r"[^A-Za-z]", "", head).upper()
    if alpha.startswith("BIBLIO"):
        return False
    if len(toks) == 1 and re.match(r"^B[IA][RB]L", alpha) and (
            "GRAPH" in alpha or "GRAP" in alpha):
        return False
    # A bare "THE JEWISH" is a split running head, never an article.
    if alpha == "THEJEWISH":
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
    for pat in HEAD_PATTERNS:
        m = re.match(pat, text)
        if m and head_ok(m.group(1)):
            return collapse(m.group(1))
    if USE_SEMICOLON[0]:
        m = re.match(SEMI_PATTERN, text)
        if m and head_ok(m.group(1)):
            # Bibliography lines ("BIBLIOGRAPHY: Zunz, Z.G. p. 209;
            # ...") are never heads: reject any semicolon candidate
            # whose pre-semicolon part contains a colon or starts with
            # BIBLIO (covers OCR variants BIBLIOGRAPRY/BIBLLOGRAPHY).
            g1 = m.group(1)
            if ":" in g1 or g1.strip().upper().startswith("BIBLIO"):
                return None
            # Reject single all-caps tokens after ";" ("TALLIT.",
            # "TOMB."): those are cross-reference list items, not heads.
            rest = m.group(2).strip()
            if not (len(rest.split()) == 1 and rest.strip(".").isupper()):
                return collapse(m.group(1))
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
    if j + 1 < len(lines):
        last = first.rsplit(" ", 1)[-1].strip(".,")
        if last.upper() in WRAP_PARTICLES:
            second = collapse(lines[j + 1])
            if second:
                term = match_head(first + " " + second)
                if term is not None:
                    PARTICLE_WRAPS[0] += 1
                    return term, 2
    # Comma-wrapped head: an all-caps line ending in a comma whose next
    # line is a head ("JACKSON," + "HARRY : ..." -> "JACKSON, HARRY").
    if first.endswith(",") and CAPS_FRAGMENT.match(first) and j + 1 < len(lines):
        second = collapse(lines[j + 1])
        if second:
            term2 = match_head(second)
            if term2 is not None:
                return f"{first} {term2}", 2
    # Wrapped heads in the Vol XI reprint scan:
    #  * bare caps phrase + "See ..." on the next line
    #    ("SAMSON AND THE SAMSON SCHOOL." + "See WOLFENBUTTEL.")
    #  * caps name line + parenthetical colon line
    #    ("SAMSON BEN ABRAHAM OF SENS" + "(RaSHBa ...) : French ...")
    if j + 1 < len(lines) and CAPS_FRAGMENT.match(first):
        second = collapse(lines[j + 1])
        if second:
            if second.startswith("See ") and head_ok(first.rstrip(".")):
                return first.rstrip("."), 2
            m2 = re.match(r"^(.{2,80}?)\s*:\s+[A-Z(]", second)
            if m2 and m2.group(1).startswith("("):
                return f"{first} {collapse(m2.group(1))}", 2
    return None


def clean_line(line: str):
    """Cleaned line, or None if the line is junk to drop."""
    s = collapse(line)
    if not s:
        return None
    if PAGE_HEAD.match(s) or PAGE_HEAD_BARE.match(s) or LONE_NUM.match(s) or PURE_JUNK.match(s):
        return None
    # In the b-series scans each page-header line is its own block:
    # "THE" and "Jewish Encyclopedia" standing alone are headers, not text.
    if s.upper() in ("THE", "JEWISH ENCYCLOPEDIA", "THE JEWISH ENCYCLOPEDIA"):
        return None
    # A running head split across lines leaves a lone "THE JEWISH".
    if s.upper() == "THE JEWISH":
        return None
    # OCR-garbled running heads ("THE JEWISH ENCYCT.OPEDIA",
    # "THE JEWISH ENCYCLOPEDLV", "THE JEIVISH EXCYCLDPEDIA") are
    # short lines, never body text.
    if len(s) < 40 and ("ENCYC" in s.upper() or "CYCL" in s.upper()):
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--source-id", required=True)
    ap.add_argument("--start-prefix", required=True,
                    help="collapsed first line prefix of the first article block")
    ap.add_argument("--no-semicolon", action="store_true")
    args = ap.parse_args()
    if args.no_semicolon:
        USE_SEMICOLON[0] = False
    RAW = Path(args.raw)
    OUT = Path(args.out)
    SOURCE_ID = args.source_id
    raw = RAW.read_text(encoding="utf-8", errors="replace")
    # End marker is unique and sits at the very tail of every volume
    # (OCR-garbled roman numerals in VII/VIII, "THE END" in XII):
    # truncate the raw text there so trailing library stamps never enter.
    m_end = re.search(r"END\s+OF\s+VOL|THE\s+END", raw)
    if m_end:
        raw = raw[:m_end.start()]
        print(f"end marker at raw offset {m_end.start()}: {raw[m_end.start()-40:m_end.start()+40]!r}")
    blocks = re.split(r"\n\s*\n", raw)
    start = None
    for i, b in enumerate(blocks):
        fl = collapse(b.strip().split("\n")[0]) if b.strip() else ""
        if fl.startswith(args.start_prefix):
            start = i
            break
    if start is None:
        raise SystemExit(f"start prefix not found: {args.start_prefix!r}")
    end = len(blocks)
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
                    and "CLOPEDIA" not in p
                    and "OPEDIA" not in p
                    and "ENCYC" not in p
                    and "CYCL" not in p
                    and not p.rstrip().endswith(",")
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
