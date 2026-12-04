#!/usr/bin/env python3
"""Split New Schaff-Herzog Encyclopedia Vols X, XI, XII (Google scans,
Internet Archive djvu.txt) into per-volume staging DBs.

Scope (Nov 2026): article volumes only. Vol XIII (index) is excluded.
No CCEL "Images Only" stubs are used; no BibleSupport/e-Sword material;
nothing here touches data/study.db or the existing schaff_herzog rows.

Sources (Funk & Wagnalls original edition, NOT_IN_COPYRIGHT per IA
metadata; djvu.txt md5 verified against IA metadata on download):
  Vol X:  newschaffherzog15haucgoog (date 1908; IA year field 1911)
  Vol XI: newschaffherzog06haucgoog (date 1908; IA year field 1911)
  Vol XII: newschaffherzog00jackgoog (date 1908; IA year field 1912)
Vol XII title page: "VOLUME XII / TRENCH - ZWINGLI / APPENDIX".
Vol X range: REUSCH - SON OF GOD. Vol XI range: SON OF MAN -
TREMELLIUS. Vol XII main run: TRENCH - ZWINGLI, followed by an
APPENDIX of supplementary articles (first appendix article WALDENSIAN
AID SOCIETY, last appendix article VOS, GEERHARDUS), then a conspectus
of contributors (excluded: it is a contributor/article index, not
articles). Appendix articles ARE staged (they are articles in the
volume); the QA report separates main-run from appendix counts.

Headword format (verified against the scans, NOT assumed from CCEL
ThML or the JE/McClintock patterns): headwords are set in small caps
and OCR as mostly-uppercase phrases, in these forms:
  * Topic: "SON OF MAN:" / "RITUAL:" / "SONG OF SOLOMON" (standalone,
    sometimes with a parenthetical second line, e.g. "(SONG OF SONGS,
    CANTICLES).")
  * Person: "REUSS, reis, EDUARD GUILLAUME EUGENE;" (surname in caps,
    lowercase pronunciation, given names in caps, terminator : or ;)
  * Cross-reference: "RHODES. See Asia Minor, V." / "SONG OF SONGS.
    See Song of Solomon."
  * Long heads wrap across two lines, e.g. "SPAIN, SIXTEENTH-CENTURY
    REFORMATION" + "MOVEMENTS IN:", or hyphen-wrapped, e.g.
    "SPANGENBERG, ..., AUGUST GOTT-" + "LIEB:".
  * Long articles carry numbered section lists after the head, e.g.
    "ZWINGLI, HULDREICH." followed by section titles; the head itself
    is a standalone caps line ending with a period.
Articles are separated by blank lines in the OCR; heads are detected
only at paragraph starts (a "See ..." target list inside an article
contains semicolons and caps names mid-paragraph and must NOT split).

Page furniture dropped before splitting: running heads ("THE NEW
SCHAFF-HERZOG", "ENCYCLOPEDIA OF RELIGIOUS KNOWLEDGE" and OCR
variants), page numbers, volume-page markers ("XI.- 1"), guide words
(short mixed-case lines standing alone next to a running head, e.g.
"Reuter" / "Revelation", "Zwinffli, Huldreioh"), and junk lines that
are mostly symbols (plate/illustration OCR debris).

Bibliography-label guard: the in-article label "Bibliography:" OCRs
into caps-looking garbles ("BiBLiooBAFHT", "BnuoGBAPBT", ...) that
pass a naive caps test. Candidates are rejected when their
letters-only form is fuzzy-close to BIBLIOGRAPHY (difflib ratio >=
0.50), and single-token candidates additionally need a caps ratio >=
0.85 (clean single-word heads are 100% caps; garbled labels are not).

Known damage kept visible, not silently repaired: Vol X page 1 has a
gutter-cropped left column (the REUSCH head OCRs as "<< reish, FRANZ
HEINRICH" and its first lines lose leading characters). The first
term is corrected to "REUSCH, FRANZ HEINRICH" because the article
body itself repeatedly names Reusch and gives his Brilon/Bonn dates;
the cropped body lines are kept as OCR'd. Vol XII appendix page heads
are similarly left-cropped in places (e.g. a head reading "...ERMAN
NORTON"); those terms are kept as OCR'd and flagged in QA.

Output (STAGING ONLY; never touches data/study.db):
  data/staging/encyc_schaff_herzog_vol10.db (source_id schaff_herzog_vol10)
  data/staging/encyc_schaff_herzog_vol11.db (source_id schaff_herzog_vol11)
  data/staging/encyc_schaff_herzog_vol12.db (source_id schaff_herzog_vol12)
  table rows(source_id, term, text); text is clean plain text only
  (tags stripped, entities decoded, whitespace normalized, line-end
  hyphens dehyphenated: lowercase continuation drops the hyphen,
  uppercase continuation keeps it).
Prints a QA report per volume (counts, empty/tiny/huge, duplicates,
alphabetical-order violations, 10 random samples with seed 20261102).
"""
import difflib
import html
import random
import re
import sqlite3
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
RAW = DESK / "data" / "raw_v2" / "schaff_herzog_scan"
OUTDIR = DESK / "data" / "staging"

VOLUMES = {
    # vol: (IA identifier, source_id, output filename)
    10: ("newschaffherzog15haucgoog", "schaff_herzog_vol10",
         "encyc_schaff_herzog_vol10.db"),
    11: ("newschaffherzog06haucgoog", "schaff_herzog_vol11",
         "encyc_schaff_herzog_vol11.db"),
    12: ("newschaffherzog00jackgoog", "schaff_herzog_vol12",
         "encyc_schaff_herzog_vol12.db"),
}

WS = re.compile(r"\s+")
TAG = re.compile(r"<[^>]+>")
RUNHEAD = re.compile(
    r"SCHAFF|SCSAFF|SGHA|HERZOG|HERZO|ENCYCLOP|LOPEDIA|RELIGIOUS\s+KNOWLEDGE")
PAGENUM = re.compile(r"^[\d\s\^\*\.\-—]+$")
VOLPAGE = re.compile(r"^[IVX]+\.?\s*[.\-—]\s*\d+\.?$")
HEAD_INLINE = re.compile(r"^(.{2,80}?)[;:]\s+(.*)$")
HEAD_INLINE_RPAREN = re.compile(r"^(.{2,80}?)\)\s+([A-Z].*)$")
HEAD_SEE = re.compile(r"^(.{2,80}?)\.\s+See\b(.*)$")
HEAD_SEE_BARE = re.compile(r"^(.{2,80}?)\.\s+(See|Sec|Bee)$")
HEAD_STANDALONE = re.compile(r"^(.{2,80}?)\.?$")
CAPS_FRAGMENT = re.compile(r"^[A-Z][A-Z ,.'()\-/&]{2,80}$")
ROMAN_ONLY = re.compile(r"^[IVXLCDM]+$")
SIG_LINE = re.compile(r"^\([A-Z][A-Za-z .]*\.\)$")


def collapse(s: str) -> str:
    return WS.sub(" ", s).strip()


def caps_ratio(s: str) -> float:
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)


def first_token_ratio(s: str) -> float:
    toks = s.replace(",", " ").split()
    if not toks:
        return 0.0
    return caps_ratio(toks[0].strip(".,;:()\"'"))


def is_initials_only(head: str) -> bool:
    toks = [re.sub(r"[^A-Za-z]", "", t) for t in head.split()]
    toks = [t for t in toks if t]
    return bool(toks) and all(len(t) <= 2 for t in toks)


def biblio_like(head: str) -> bool:
    letters = re.sub(r"[^A-Za-z]", "", head).upper()
    if not letters:
        return False
    return difflib.SequenceMatcher(None, letters, "BIBLIOGRAPHY").ratio() >= 0.50


def head_ok(head: str) -> bool:
    """True if a candidate phrase (before its terminator) is a headword."""
    head = head.strip()
    if not head or len(head) > 80:
        return False
    letters = re.sub(r"[^A-Za-z]", "", head)
    if len(letters) < 3:
        return False
    if re.search(r"\d", head):
        # Citations ("DCO, ii. 582-584; ...") mimic heads; real
        # headwords in this work never carry arabic digits.
        return False
    toks = head.split()
    if toks and re.match(r"^[A-Z]\.$", toks[0]):
        # Signatures ("W. G. T. Shedd.") and signature + bibliography
        # label lines never start an article head.
        return False
    if ")" in head and "(" not in head \
            and " " not in head and "," not in head:
        # Single-token cross-reference tails ("SCHOOLS)", "SAUR)")
        # are not heads. (Multi-token phrases ending in ")" keep
        # passing: OCR noise like "ZEISBERGER, DAVH)" is stripped
        # from the term in clean_term instead.)
        return False
    first_letters = re.sub(r"[^A-Za-z]", "", toks[0]) if toks else ""
    if 9 <= len(first_letters) <= 14 and biblio_like(first_letters):
        # Bibliography label as a head's first token ("BlBUOGKAPHTi
        # J. F. ..."): the whole-phrase fuzzy test misses it because
        # the author names dilute the ratio.
        return False
    if ROMAN_ONLY.match(letters.upper()):
        return False
    if is_initials_only(head):
        return False
    if biblio_like(head):
        return False
    if " " not in head and "," not in head:
        # Single-token head: must be nearly all caps (clean heads are).
        if caps_ratio(head) < 0.85:
            return False
    else:
        # Pronunciation guides are all-lowercase comma segments
        # ("SEBASTIAN, se-bas'ti-on or bast'yan"); drop those segments
        # before the ratio test, or long pronunciations sink real heads.
        segments = [s for s in head.split(",")
                    if any(c.isupper() for c in s)]
        ratio = caps_ratio(" ".join(segments)) if segments \
            else caps_ratio(head)
        if ratio < 0.60:
            return False
        if first_token_ratio(head) < 0.40:
            return False
    return True


RUNHEAD_PREFIX = re.compile(
    r"^(?:TEE|THE|THB)\s+NEW\s+\S+\s+\S*HERZO\w*\s+(.+)$")


def clean_term(term: str) -> str:
    """Strip a runhead garble merged onto a head line, e.g. "TEE NEW
    SCSAFF'HERZOQ SPELLHEYER, HEHRY" -> "SPELLHEYER, HEHRY", and a
    stray trailing paren with no matching open paren ("ZEISBERGER,
    DAVH)" -> "ZEISBERGER, DAVH")."""
    m = RUNHEAD_PREFIX.match(term)
    if m:
        term = collapse(m.group(1))
    if term.endswith(")") and "(" not in term:
        term = term[:-1].strip()
    return term


SIG_PREFIX = re.compile(r"^\([^)]{1,25}\)\s*")


def match_head_line(line: str):
    """(term, rest) for one line, or None. rest is '' for head-only.

    A leading parenthesized signature ("(E. Kautzsch.) ...") means the
    OCR merged the previous article's signature line with the next
    head; only the remainder after the signature is tested, never the
    combined line (otherwise signature + bibliography label lines
    pass as bogus heads).
    """
    if SIG_PREFIX.match(line):
        line = SIG_PREFIX.sub("", line)
    m = HEAD_SEE.match(line)
    if m and head_ok(m.group(1)):
        return collapse(m.group(1)), ("See" + m.group(2)).strip()
    m = HEAD_SEE_BARE.match(line)
    if m and head_ok(m.group(1)):
        # Wrapped See head: the target continues on following lines.
        return collapse(m.group(1)), ""
    # OCR variants of "See" ("Sec", "Bee"); the remainder must start
    # with a capital (a real target), not a section number.
    m = re.match(r"^(.{2,80}?)\.\s+(Sec|Bee)\s+([A-Z].*)$", line)
    if m and head_ok(m.group(1)):
        return collapse(m.group(1)), (m.group(2) + " " + m.group(3)).strip()
    m = HEAD_INLINE.match(line)
    if m and head_ok(m.group(1)):
        return collapse(m.group(1)), m.group(2).strip()
    # Colon OCR'd as a closing paren ("ZEISBERGER, DAVH): Moravian
    # missionary ..."): same shape, terminator is ")".
    m = HEAD_INLINE_RPAREN.match(line)
    if m and head_ok(m.group(1)):
        return collapse(m.group(1)), m.group(2).strip()
    return None


def is_signature_line(line: str) -> bool:
    """True for author-signature lines ("WlUJAM L. WORCESTEB."):
    three or more tokens with a single-letter initial in the middle.
    Such lines end long articles and must never start a new one."""
    toks = line.rstrip(".").split()
    return len(toks) >= 3 and any(
        re.fullmatch(r"[A-Z]\.", t) for t in toks[1:-1])


def join_head_lines(first: str, second: str) -> str:
    """Join a wrapped head's two lines (drop wrap hyphen)."""
    if first.endswith("-"):
        return first[:-1] + second
    return first + " " + second


def dehyphenate(text: str) -> str:
    def repl(m):
        word, cont = m.group(1), m.group(2)
        if cont and cont[0].isupper():
            return f"{word}-{cont}"
        return f"{word}{cont}"
    return re.sub(r"(\w)- ([A-Za-z])", repl, text)


def clean_paragraph(lines):
    text = " ".join(lines)
    text = TAG.sub("", text)
    text = html.unescape(text)
    return collapse(dehyphenate(text))


def line_is_junk(s: str) -> bool:
    if not s:
        return False
    letters = [c for c in s if c.isalpha()]
    if len(letters) < 2:
        return True
    nonspace = [c for c in s if not c.isspace()]
    return len(letters) / max(1, len(nonspace)) < 0.40


def filter_lines(raw_lines):
    """Drop page furniture; return list of lines ('' = blank separator)."""
    collapsed = [collapse(l) for l in raw_lines]
    kept = []
    for s in collapsed:
        if not s:
            kept.append("")
            continue
        words = s.split()
        if len(words) <= 8 and RUNHEAD.search(s.upper()):
            kept.append("")
            continue
        if PAGENUM.match(s) or VOLPAGE.match(s):
            kept.append("")
            continue
        if line_is_junk(s):
            kept.append("")
            continue
        kept.append(s)
    # Guide words: single-line paragraphs, <=5 words, no terminal
    # punctuation, not all-caps, not a parenthesized signature. These
    # sit at page tops (e.g. "Reuter" / "Revelation"); genuine body
    # paragraphs are long wrapped lines, and genuine short paragraphs
    # end with a period.
    paras = []
    cur = []
    for s in kept:
        if s == "":
            if cur:
                paras.append(cur)
                cur = []
        else:
            cur.append(s)
    if cur:
        paras.append(cur)
    out = []
    for p in paras:
        if (len(p) == 1 and len(p[0].split()) <= 5
                and p[0][-1] not in ".!?:;"
                and caps_ratio(p[0]) < 0.85
                and not p[0].startswith("(")):
            continue
        out.append(p)
    return out


def split_articles(paras, start_idx):
    """Split filtered paragraphs into (term, [paragraph texts]).

    start_idx: index of the first paragraph of the article region.
    Returns (articles, stats dict).
    At start_idx only, a damaged first head line (Vol X p. 1 gutter
    crop: "<< reish, FRANZ HEINRICH: ...") may use the fallback term
    extraction below; everywhere else heads must pass head_ok().
    """
    stats = {"wrap_joins": 0, "fragment_merges": 0, "paren_joins": 0,
             "standalone_heads": 0, "see_heads": 0,
             "first_head_fallback": 0}
    articles = []
    cur_term = None
    cur_paras = []
    pending_fragment = None

    def flush():
        nonlocal cur_term, cur_paras
        if cur_term is not None:
            articles.append((cur_term, cur_paras))
        cur_term = None
        cur_paras = []

    i = start_idx
    while i < len(paras):
        p = paras[i]
        first = p[0]
        term = None
        rest = None
        consumed_lines = 1
        # 1. Inline / See head on the first line.
        found = match_head_line(first)
        if found is not None:
            term, rest = found
            if rest.startswith("See"):
                stats["see_heads"] += 1
        # 2. Head wrapped across the first two lines of the paragraph.
        if term is None and len(p) >= 2:
            joined = join_head_lines(first, p[1])
            found = match_head_line(joined)
            if found is not None:
                term, rest = found
                consumed_lines = 2
                stats["wrap_joins"] += 1
        # 3. Standalone head line: caps phrase alone, or caps phrase +
        #    parenthetical second line, e.g. SONG OF SOLOMON.
        if term is None and len(p) <= 3:
            if (len(p) >= 2 and p[1].startswith("(")
                    and caps_ratio(first) >= 0.75
                    and head_ok(first)):
                term = collapse(first + " " + p[1].rstrip("."))
                rest = ""
                consumed_lines = 2
                stats["paren_joins"] += 1
            elif (len(p) == 1 and first.endswith(".")
                    and not first.endswith(").")
                    and not is_signature_line(first)
                    and head_ok(first.rstrip("."))):
                term = collapse(first.rstrip("."))
                rest = ""
                stats["standalone_heads"] += 1
        # 3b. Bare caps first line of a multi-line paragraph (head
        #     followed by its section list / body in the same
        #     paragraph); wrap joins above already handled true wraps.
        if term is None and len(p) >= 2 and not first.endswith(")") \
                and not is_signature_line(first) \
                and caps_ratio(first) >= 0.75 and head_ok(first):
            term = collapse(first.rstrip("."))
            rest = ""
            consumed_lines = 1
            stats["standalone_heads"] += 1
        # First-article fallback (start paragraph only): a damaged
        # head line whose phrase still carries its terminator (the
        # body may start on the following line, as with a head-only
        # first line, so the rest may be empty).
        if term is None and i == start_idx:
            stripped = re.sub(r"^[^A-Za-z]+", "", first)
            m = re.match(r"^(.{3,80}?)[;:]\s*(.*)$", stripped)
            if m:
                term, rest = collapse(m.group(1)), m.group(2).strip()
                stats["first_head_fallback"] += 1
        if term is not None:
            term = clean_term(term)
            if pending_fragment is not None:
                term = f"{pending_fragment} {term}"
                stats["fragment_merges"] += 1
                pending_fragment = None
            flush()
            cur_term = term
            cur_paras = []
            body_lines = []
            if rest:
                body_lines.append(rest)
            body_lines.extend(p[consumed_lines:])
            if body_lines:
                text = clean_paragraph(body_lines)
                if text:
                    cur_paras.append(text)
            i += 1
            continue
        # No head: a lone caps fragment may be a head wrapped across a
        # paragraph (page) break; hold it for the next head. A line
        # ending in ")" is a cross-reference tail ("SCHOOLS)."), not
        # a fragment, and must stay with the current article.
        if (len(p) == 1 and not p[0].endswith(")")
                and not is_signature_line(p[0])
                and CAPS_FRAGMENT.match(p[0])
                and head_ok(p[0]) and pending_fragment is None):
            pending_fragment = collapse(p[0])
            i += 1
            continue
        # Ordinary paragraph: belongs to the current article.
        if pending_fragment is not None:
            if cur_term is not None:
                cur_paras.append(pending_fragment)
            pending_fragment = None
        if cur_term is not None:
            text = clean_paragraph(p)
            if text:
                cur_paras.append(text)
        i += 1
    flush()
    if pending_fragment is not None and articles:
        t, ps = articles[-1]
        ps.append(pending_fragment)
        articles[-1] = (t, ps)
    return articles, stats


def sortkey(term):
    return re.sub(r"[^A-Za-z0-9]", "", term).lower()


def run_volume(vol):
    ident, source_id, outfile = VOLUMES[vol]
    raw_path = RAW / f"{ident}_djvu.txt"
    raw = raw_path.read_text(encoding="utf-8", errors="replace")
    raw_lines = raw.split("\n")
    # Region boundaries, found from the text itself (never hardcoded
    # line numbers): articles begin after the KEY TO PRONUNCIATION
    # front matter; they end at END OF VOLUME (X), at end of file
    # (XI: only junk lines follow the last article), or at the
    # CONSPECTUS (XII: conspectus of contributors is back matter).
    key_idx = None
    for j, l in enumerate(raw_lines):
        if "KEY TO PRONUNCIATION" in collapse(l):
            key_idx = j
    if key_idx is None:
        raise SystemExit(f"vol {vol}: KEY TO PRONUNCIATION not found")
    end_idx = len(raw_lines)
    appendix_idx = None
    for j in range(key_idx, len(raw_lines)):
        s = collapse(raw_lines[j])
        if "END OF VOLUME" in s or "END OF VOL." in s:
            end_idx = j
            break
        if "CONSPECT" in s:
            # Conspectus of contributors is back matter (Vol XII);
            # the OCR spells it CONSPECTDS, so match the stem.
            end_idx = j
            break
    for j in range(key_idx, end_idx):
        if collapse(raw_lines[j]) == "APPENDIX":
            appendix_idx = j
            break
    # Vol XII only: the APPENDIX is a distinct section of
    # supplementary articles. Splitting it separately (with the
    # first-article fallback enabled at its start) keeps its
    # left-cropped first head from merging into ZWINGLI's tail.
    n_appendix = 0
    if appendix_idx is not None:
        main_paras = filter_lines(raw_lines[key_idx:appendix_idx])
        app_paras = [p for p in filter_lines(
            raw_lines[appendix_idx:end_idx]) if p != ["APPENDIX"]]
        main_start = None
        for j, p in enumerate(main_paras):
            if match_head_line(p[0]) is not None:
                main_start = j
                break
            if len(p) >= 2 and match_head_line(
                    join_head_lines(p[0], p[1])) is not None:
                main_start = j
                break
            if len(p) == 1 and p[0].endswith(".") \
                    and head_ok(p[0].rstrip(".")):
                main_start = j
                break
            if "FRANZ HEINRICH" in p[0]:
                main_start = j
                break
        if main_start is None:
            raise SystemExit(f"vol {vol}: first article paragraph "
                             "not found")
        articles, stats = split_articles(main_paras, main_start)
        app_articles, app_stats = split_articles(app_paras, 0)
        for k in stats:
            stats[k] += app_stats[k]
        articles = articles + app_articles
        n_appendix = len(app_articles)
    else:
        region = raw_lines[key_idx:end_idx]
        paras = filter_lines(region)
        # First article paragraph: the first paragraph whose first
        # line (or first two lines, for wrapped heads) yields a head,
        # or -- for Vol X only -- the paragraph carrying the
        # gutter-cropped first head ("FRANZ HEINRICH"). Everything
        # before it is pronunciation-key residue and is dropped with
        # no article open.
        start_idx = None
        for j, p in enumerate(paras):
            if match_head_line(p[0]) is not None:
                start_idx = j
                break
            if len(p) >= 2 and match_head_line(
                    join_head_lines(p[0], p[1])) is not None:
                start_idx = j
                break
            if len(p) == 1 and p[0].endswith(".") \
                    and head_ok(p[0].rstrip(".")):
                start_idx = j
                break
            if "FRANZ HEINRICH" in p[0]:
                start_idx = j
                break
        if start_idx is None:
            raise SystemExit(f"vol {vol}: first article paragraph "
                             "not found")
        articles, stats = split_articles(paras, start_idx)
    if not articles:
        raise SystemExit(f"vol {vol}: no articles split")
    # Vol X first-head repair (documented in the module docstring).
    if vol == 10 and "FRANZ HEINRICH" in articles[0][0].upper():
        articles[0] = ("REUSCH, FRANZ HEINRICH", articles[0][1])
        print("NOTE vol10: first head repaired from gutter-cropped "
              "OCR ('reish, FRANZ HEINRICH') to REUSCH, FRANZ "
              "HEINRICH (body names Reusch throughout)")
    cleaned = []
    for term, plist in articles:
        text = "\n\n".join(x for x in plist if x.strip())
        # Texts under 5 chars are punctuation debris, not articles.
        if len(text.strip()) >= 5:
            cleaned.append((term, text))
    # ---- QA ----
    n = len(cleaned)
    empty = sum(1 for _, x in cleaned if not x.strip())
    tiny = [(t, len(x)) for t, x in cleaned if 0 < len(x) < 80]
    tiny_see = sum(1 for t, x in cleaned
                   if 0 < len(x) < 80 and re.match(r"(See|Sec|Bee)\s", x))
    huge = sorted(((t, len(x)) for t, x in cleaned if len(x) > 20000),
                  key=lambda z: -z[1])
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
    leak = sum(1 for _, x in cleaned
               if re.search(r"<(term|def|glossary|/?[a-zA-Z][a-zA-Z0-9]{0,10})>", x))
    bare_angle = sum(1 for _, x in cleaned if "<" in x or ">" in x)
    print(f"=== VOL {vol} ({ident}) source_id={source_id} ===")
    print(f"split stats: {stats}")
    print(f"articles: {n} (main-run {n - n_appendix}, appendix "
          f"{n_appendix})" if n_appendix else f"articles: {n}")
    print(f"empty texts: {empty}")
    print(f"tiny texts (<80): {len(tiny)} (of which See-refs: "
          f"{tiny_see})")
    by_term = {}
    for t, x in cleaned:
        by_term.setdefault(t, x)
    print(f"tiny non-See sample: "
          f"{[(t, ln) for t, ln in tiny if not re.match(r'(See|Sec|Bee)\s', by_term[t])][:15]}")
    print(f"huge texts (>20000): {len(huge)}")
    for t, ln in huge[:8]:
        txt = by_term[t]
        print(f"  HUGE {ln} [{t}] :: {txt[:280]}")
    print(f"duplicate terms: {len(dups)} {list(dups.items())[:20]}")
    print(f"alphabetical-order violations: {len(alpha_viol)} "
          f"sample: {alpha_viol[:15]}")
    print(f"markup-leak rows (tag-like): {leak}")
    print(f"bare angle-bracket rows (OCR debris, not markup): "
          f"{bare_angle}")
    print(f"first article: {cleaned[0][0]!r}")
    print(f"last article: {cleaned[-1][0]!r}")
    rng = random.Random(20261102)
    print("--- 10 random samples (first 200 chars) ---")
    for term, text in rng.sample(cleaned, min(10, n)):
        print(f"[{term}] {text[:200]}")
    print("--- end samples ---")
    out = OUTDIR / outfile
    OUTDIR.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.execute("CREATE TABLE rows(source_id TEXT NOT NULL, "
                "term TEXT NOT NULL, text TEXT NOT NULL)")
    con.executemany(
        "INSERT INTO rows(source_id, term, text) VALUES (?,?,?)",
        [(source_id, t, x) for t, x in cleaned])
    con.commit()
    nrows = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    chk = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    print(f"staged={nrows} integrity={chk} -> {out}")
    assert chk == "ok" and nrows == n and leak == 0
    return {"vol": vol, "ident": ident, "source_id": source_id,
            "out": str(out), "n": n, "n_appendix": n_appendix,
            "empty": empty, "tiny": tiny, "tiny_see": tiny_see,
            "huge": huge, "dups": dups, "alpha_viol": alpha_viol,
            "first": cleaned[0][0], "last": cleaned[-1][0],
            "cleaned": cleaned}


def main():
    vols = [int(a) for a in sys.argv[1:]] or [10, 11, 12]
    for v in vols:
        run_volume(v)


if __name__ == "__main__":
    main()
