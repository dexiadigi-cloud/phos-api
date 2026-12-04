#!/usr/bin/env python3
"""Ingest New Schaff-Herzog Encyclopedia Vols III, IV, V (1909 Funk &
Wagnalls original edition) from Internet Archive djvu.txt scans into
per-volume staging DBs. STAGING ONLY; never touches data/study.db.

Sources (IA metadata verified 2026-11-02 before download; md5 of each
download matches the IA metadata record):
  Vol III: the-new-schaff-herzog-encylopedia-volume-3 (1909, Funk &
           Wagnalls; title page "Published May, 1909", "VOLUME III")
  Vol IV:  newschaffherzogo0004samu (1909, Funk and Wagnalls; IA
           metadata publisher "funk and wagnallls company", volume 4,
           "Published August, 1909")
  Vol V:   newschaffherzoge0005samu (1909, Funk and Wagnalls; IA
           metadata volume 5, year 1909, "Published November, 1909")

Headword format (verified against the scans themselves; it does NOT
match CCEL ThML or the JE/McClintock patterns):
  * Short articles: "HEAD: body..." where HEAD is an all-caps surname
    plus optional lowercase pronunciation plus all-caps given names,
    e.g. "CHAMIER, shai''mye', DANIEL: French preacher (Reformed); ..."
    Heads may wrap across two lines ("DRAESEKE, dre-si'/ke,
    JOHANN HEINRICH / BERNHARD: ...").
  * Cross-references: "HEAD. See TARGET." e.g. "CHARIOT. See War."
    (OCR sometimes gives "Sce" for "See").
  * Long articles: "HEAD." as its own paragraph followed by a section
    outline and body, e.g. "CHARLEMAGNE." / "CHURCH HISTORY.", or
    "HEAD. <outline...>" on one paragraph, e.g. "DRESS AND ORNAMENT,
    HEBREW. The Apron or Girdle (§ 1). ..."
  Front matter to exclude: a supplementary bibliography for earlier
  volumes (same HEAD: format, e.g. "ALFRED THE GREAT: Asser's Life
  ...") printed before the main text. The article region therefore
  starts at the section title "THE NEW SCHAFF-HERZOG / ENCYCLOPEDIA
  OF RELIGIOUS KNOWLEDGE" that follows the pronunciation key (anchor:
  the key's last line "...sound of u in dune"), and ends at the
  "END OF VOL." marker. Running heads ("THE NEW SCHAFF-HERZOG <n>",
  "RELIGIOUS ENCYCLOPEDIA"), lone page numbers, and page-top running
  titles are dropped. Page-break fragments that land as lone caps
  paragraphs (e.g. "SALEM, SYNOD OF." = tail of a bibliography line
  "...under JeRruSALEM, SYNOD OF.", or "ALCUIN." before the real
  head "CHARLES V.") are folded back into the previous article when
  they carry no body of their own, and a bare full-name signature
  followed by a bibliography paragraph (e.g. "HERMANN FRANKFURTH.")
  is likewise not a head.
  Known unfixable OCR-order defect (vol V): the "HEROD AND HIS
  FAMILY" head is split by column interleaving ("HEROD AND" para,
  HERMON body, "HIS FAMILY." para), so HEROD's body lands under a
  "HIS FAMILY" row and HERMON's row carries HEROD's outline. It is
  reported in QA, not silently repaired.

Cleaning: plain text only, tags stripped, entities decoded, line-end
hyphens dehyphenated (lowercase continuation drops the hyphen,
uppercase continuation keeps it), whitespace normalized, paragraph
breaks kept as blank lines.

Output (one DB per volume, table rows(source_id, term, text)):
  data/staging/encyc_schaff_herzog_vol3.db  (schaff_herzog_vol3)
  data/staging/encyc_schaff_herzog_vol4.db  (schaff_herzog_vol4)
  data/staging/encyc_schaff_herzog_vol5.db  (schaff_herzog_vol5)
Prints a per-volume QA report (counts, tiny/huge, duplicates,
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
RAWDIR = DESK / "data" / "raw_v2" / "schaff_herzog_scan"
OUTDIR = DESK / "data" / "staging"

VOLUMES = {
    "3": ("the-new-schaff-herzog-encylopedia-volume-3_djvu.txt",
          "encyc_schaff_herzog_vol3.db", "schaff_herzog_vol3"),
    "4": ("newschaffherzogo0004samu_djvu.txt",
          "encyc_schaff_herzog_vol4.db", "schaff_herzog_vol4"),
    "5": ("newschaffherzoge0005samu_djvu.txt",
          "encyc_schaff_herzog_vol5.db", "schaff_herzog_vol5"),
}

WS = re.compile(r"\s+")
TAG = re.compile(r"<[^>]+>")
LONE_NUM = re.compile(r"^\d{1,4}$")


def collapse(s: str) -> str:
    return WS.sub(" ", s).strip()


def dehyphenate(text: str) -> str:
    def repl(m):
        word, cont = m.group(1), m.group(2)
        if cont and cont[0].isupper():
            return f"{word}-{cont}"
        return f"{word}{cont}"
    return re.sub(r"(\w)- ([A-Za-z])", repl, text)


def deparen(seg: str) -> str:
    return re.sub(r"\([^)]*\)", " ", seg)


def is_initials_only(seg: str) -> bool:
    toks = [re.sub(r"[^A-Za-z]", "", t) for t in seg.split()]
    toks = [t for t in toks if t]
    return bool(toks) and all(len(t) <= 2 for t in toks)


def head_ok(seg: str) -> bool:
    """True if seg looks like a Schaff-Herzog headword.

    Validation runs on the de-parenthesized segment, so heads carrying
    a parenthetical ("DRANE, AUGUSTA THEODOSIA (Sister Francis
    Raphael)") still validate on "DRANE, AUGUSTA THEODOSIA".
    """
    if not seg or len(seg) > 95:
        return False
    if "LIOGRAPHY" in seg.upper() or "SCHAFF" in seg.upper():
        return False
    plain = collapse(deparen(seg))
    toks = plain.split()
    if not toks:
        return False
    # A token with both upper- and lowercase letters outside
    # parentheses (e.g. "eS" in the INDIA census-table garbage
    # "CLEETR CURRAN eS SEY RR: ...") is OCR debris, never a
    # headword: real heads are all-caps plus lowercase-only
    # pronunciation tokens.
    for t in toks:
        core = t.strip(",.()'’")
        if (any(c.islower() for c in core)
                and any(c.isupper() for c in core)):
            return False
    first = toks[0].strip(",.()'’")
    if len(first) < 2 or not first.isupper():
        return False
    if is_initials_only(plain):
        return False
    caps = sum(1 for t in toks
               if t.strip(",.()'’").isupper()
               and any(c.isalpha() for c in t))
    last = toks[-1].strip(",.()'’")
    if caps >= 2 and last.isupper():
        return True
    if len(toks) == 1 and caps == 1:
        return True
    return False


def head_sane(seg: str) -> bool:
    """Reject head segments that are really bibliography/table debris:
    pipes (table rules), "vols." (bibliography entries, e.g. "III.,
    6 vols., Paris, 1902-07; W"), or a 4-digit number outside
    parentheses (e.g. "VIL-VIII 4222 | 3033 3322 IX.-X"). Real heads
    carry years only inside parentheses ("GANGRA, SYNOD OF (circa
    340)"), and never contain pipes or "vols."."""
    if "|" in seg:
        return False
    if "vols" in seg.lower():
        return False
    # Bibliography markers never occur in headwords (a bibliography
    # line such as "ZWT, xviii (1875), 465 sqq.; idem, in JPT, i
    # (1886), 228 sqq.; J. G. Droysen ..." otherwise passes the
    # period-head test with last token "J").
    low = seg.lower()
    if "sqq" in low or "idem" in low or "ibid" in low:
        return False
    stripped = deparen(seg)
    if re.search(r"\b\d{4}\b", stripped):
        return False
    return True


def person_pron_shape(seg: str) -> bool:
    """Surname, lowercase pronunciation, given names: e.g.
    "DROSTE-VISCHERING, droes' te-fish'er-ing" (period-head form)."""
    plain = collapse(seg)
    toks = plain.split()
    if len(toks) < 3 or "," not in toks[0]:
        return False
    first = toks[0].strip(",.()'’")
    if len(first) < 2 or not first.isupper():
        return False
    has_lower = any(any(c.islower() for c in t) for t in toks[1:])
    has_caps = any(t.strip(",.()'’").isupper() and len(t.strip(",.()'’")) >= 2
                   for t in toks[1:])
    return has_lower and has_caps


def is_biblio_para(text: str) -> bool:
    """True if the paragraph starts with a (possibly badly OCR-garbled)
    "Bibliography:" label. Garbles seen: Brsuiocrapny, Bretiocrapay,
    BrBLrocRAPHY, ratiograpny, BisurocraPpHy. The first token alone
    is often unrecognizable ("ratiograpny" has lost the B and L), so
    the first three tokens are all checked with a similarity ratio."""
    toks = text.split(" ")[:3]
    for tok in toks:
        letters = re.sub(r"[^A-Za-z]", "", tok).upper()
        if not letters:
            continue
        # "Biblical" is not a bibliography label: difflib scores it
        # ~0.6 against BIBLIOGRAPHY, which otherwise folds genuine
        # scholar articles ("English Biblical critic; ...") into the
        # previous row. Exclude BIBLIC* tokens outright.
        if letters.startswith("BIBLIC"):
            continue
        if ("LIOGRAPH" in letters or "IOGRAPH" in letters
                or letters.startswith("BIBLIO")):
            return True
        if len(letters) >= 6 and difflib.SequenceMatcher(
                None, letters, "BIBLIOGRAPHY").ratio() >= 0.55:
            return True
    return False


ROMAN_ONLY = re.compile(r"^[IVXLCDM]+([.\-–]+[IVXLCDM]+)*$")


def is_biblio_list_para(text: str) -> bool:
    """A bibliography paragraph, not just a bibliography-like word:
    difflib alone cannot separate "Biblical" from garbled
    "Bibliography" (both ~0.6), so a real bibliography list must also
    carry a year, "ib.", "vols." or "pp."."""
    if not is_biblio_para(text):
        return False
    return bool(re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b|ib\.|vols\.|\bpp\.",
                          text))


# Single-token section labels that are not articles (e.g. "MSS. Lat.
# 513, ..." = a manuscripts list inside CONCORDANCES, not an article
# headed MSS).
SECTION_LABEL_TOKENS = {"MSS", "MS", "FIG", "FIGS", "PL", "PLATE"}


def is_roman_section(seg: str) -> bool:
    """Section numbers printed as lone paragraphs ("III.", "VIII.",
    "II.-III", OCR "VIL" for VII) inside long articles: never heads."""
    plain = collapse(deparen(seg)).strip().strip(".")
    return bool(plain) and bool(ROMAN_ONLY.match(plain))


def is_running_head(text: str) -> bool:
    if len(text) < 90 and "SCHAFF" in text.upper() and "HERZOG" in text.upper():
        return True
    if text.upper() in ("RELIGIOUS ENCYCLOPEDIA", "ENCYCLOPEDIA",
                        "THE NEW SCHAFF-HERZOG"):
        return True
    if re.match(r"^RELIGIOUS ENCYCLOPEDIA\.?$", text.upper()):
        return True
    return False


def sortkey(term):
    """Alphabetical key: parentheticals and lowercase pronunciation
    tokens dropped (the book orders by the headword itself, so
    "CHRIST, crist, PAUL" sorts under CHRIST PAUL, and "CHURCH
    COUNCIL (concilium ...)" under CHURCH COUNCIL)."""
    plain = collapse(deparen(term))
    toks = [t for t in plain.split()
            if not any(c.islower() for c in t.strip(",.()'’"))]
    return re.sub(r"[^A-Za-z0-9]", "", " ".join(toks)).lower()


def dedup_near_identical(cleaned):
    """Drop later near-identical copies of the same term (the vol III
    scan repeats a ~67k-char stretch: CONSCIENCE, CONRAD OF
    GELNHAUSEN, CONRAD OF MARBURG, CONRING, CONSALVI each appear
    twice as OCR variants of one article). Distinct articles sharing
    a headword (e.g. CLEMENT the popes vs CLEMENT the Celtic bishop)
    have dissimilar texts and are kept. Returns (kept, dropped)."""
    by_term = {}
    for t, x in cleaned:
        by_term.setdefault(t, []).append(x)
    drop_idx = set()
    dropped = []
    for t, texts in by_term.items():
        if len(texts) < 2:
            continue
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                a, b = texts[i], texts[j]
                if abs(len(a) - len(b)) / max(len(a), len(b)) > 0.25:
                    continue
                ratio = difflib.SequenceMatcher(
                    None, collapse(a)[:4000], collapse(b)[:4000]).ratio()
                if ratio > 0.8:
                    # Drop the shorter copy (second occurrence wins
                    # only on length; record both lengths).
                    keep, drop = (i, j) if len(a) >= len(b) else (j, i)
                    drop_idx.add((t, drop))
                    dropped.append((t, len(a), len(b), round(ratio, 3)))
    if not drop_idx:
        return cleaned, dropped
    kept = []
    seen_drop = {}
    for t, x in cleaned:
        k = seen_drop.get(t, 0)
        seen_drop[t] = k + 1
        if (t, k) in drop_idx:
            continue
        kept.append((t, x))
    return kept, dropped


def clean_para_lines(lines):
    """Cleaned paragraph text from raw lines, or ''."""
    out = []
    for raw in lines:
        s = collapse(raw)
        if s:
            out.append(s)
    if not out:
        return ""
    text = TAG.sub("", dehyphenate(" ".join(out)))
    return collapse(html.unescape(text))


def classify_para(lines):
    """(kind, term, body_lines) for a paragraph, or None.

    kind: 'colon' (body starts after the colon on the head lines),
          'see'   (whole paragraph is the cross-reference),
          'period' (head + remainder of paragraph is body/outline),
          'standalone' (whole paragraph is just the head).
    body_lines is only used for 'colon': the lines after the head
    lines, used to keep the head-line remainder attached.
    """
    if not lines:
        return None
    joined = collapse(dehyphenate(" ".join(lines)))
    # Colon heads, head on line 1 or lines 1-2.
    for k in (1, 2):
        if len(lines) >= k:
            cand = collapse(dehyphenate(" ".join(lines[:k])))
            m = re.match(r"^(.{2,95}?):\s+\S", cand)
            if m and head_ok(m.group(1)) and head_sane(m.group(1)):
                rest = cand[m.end(1) + 1:].strip()
                return ("colon", collapse(m.group(1)), rest, lines[k:])
            m = re.match(r"^(.{2,95}?):$", cand)
            if m and head_ok(m.group(1)) and head_sane(m.group(1)):
                return ("colon", collapse(m.group(1)), "", lines[k:])
    # See heads (OCR "Sce" variant included), head on line 1 or 1-2.
    for k in (1, 2):
        if len(lines) >= k:
            cand = collapse(dehyphenate(" ".join(lines[:k])))
            m = re.match(r"^(.{2,95}?)\.\s+S[ce]e\b", cand)
            if m and head_ok(m.group(1)) and head_sane(m.group(1)):
                return ("see", collapse(m.group(1)), "", [])
    # Period heads: "HEAD. <rest...>" on one paragraph.
    m = re.match(r"^(.{2,95}?)\.\s+\S", joined)
    if m and not is_roman_section(m.group(1)) and head_sane(m.group(1)) and (
            head_ok(m.group(1)) or person_pron_shape(m.group(1))):
        seg = m.group(1)
        if (len(collapse(deparen(seg)).split()) == 1
                and collapse(deparen(seg)).strip(".,").upper()
                in SECTION_LABEL_TOKENS):
            pass  # section label, not a head: fall through to None
        else:
            # Guard: a body sentence starting with 2 caps words is
            # not a head unless the segment is head-shaped; head_ok
            # already requires >=2 caps tokens ending in a caps token
            # (or the person-pronunciation shape), which body
            # sentences lack.
            return ("period", collapse(seg),
                    joined[m.end(1) + 1:].strip(), [])
    # Standalone heads: whole paragraph is just "HEAD."
    m = re.match(r"^(.{2,95}?)\.$", joined)
    if m and not is_roman_section(m.group(1)) and head_sane(m.group(1)) and head_ok(m.group(1)) \
            and not (len(collapse(deparen(m.group(1))).split()) == 1
                     and collapse(deparen(m.group(1))).strip(".,").upper()
                     in SECTION_LABEL_TOKENS):
        seg = m.group(1)
        letters = [c for c in seg if c.isalpha()]
        capratio = (sum(1 for c in letters if c.isupper()) / len(letters)
                    if letters else 0)
        if capratio >= 0.85:
            return ("standalone", collapse(seg), "", [])
    return None


def mid_para_head(lines):
    """Colon head starting mid-paragraph (a blank line lost in OCR),
    e.g. the INNOCENT head on the line after the INNERE MISSION
    bibliography's last line ("...organizations," / "INNOCENT: The
    name of thirteen popes ..."). Only the colon form is attempted:
    body wrap lines essentially never match "CAPS HEAD:" while
    period-form matches would false-fire on ordinary sentences."""
    for j in range(1, len(lines)):
        prev = lines[j - 1].strip()
        if not prev or prev[-1] not in ".,;:":
            continue
        for k in (1, 2):
            if len(lines) >= j + k:
                cand = collapse(dehyphenate(" ".join(lines[j:j + k])))
                m = re.match(r"^(.{2,95}?):\s+\S", cand)
                if m and head_ok(m.group(1)) and head_sane(m.group(1)):
                    rest = cand[m.end(1) + 1:].strip()
                    return (j, collapse(m.group(1)), rest,
                            lines[j + k:])
    return None


def split_volume(raw_path):
    raw = raw_path.read_text(encoding="utf-8", errors="replace")
    dune = raw.find("in dune")
    assert dune >= 0, "pronunciation-key anchor 'in dune' not found"
    start = raw.find("THE NEW SCHAFF-HERZOG", dune)
    assert start >= 0, "section title after pronunciation key not found"
    end = raw.find("END OF VOL", start)
    assert end >= 0, "END OF VOL marker not found"
    region = raw[start:end]
    paras = re.split(r"\n\s*\n", region)

    articles = []  # (term, [paragraph texts])
    cur_term = None
    cur_paras = []

    def flush():
        nonlocal cur_term, cur_paras
        if cur_term is not None:
            if cur_paras:
                articles.append((cur_term, cur_paras))
            elif articles:
                # Head with no body before the next head: a page-break
                # fragment (e.g. "SALEM, SYNOD OF.", "ALCUIN.") or a
                # bare signature; fold it back into the previous
                # article's text instead of creating a bogus row.
                articles[-1][1].append(cur_term + ".")
            # A leading empty article (no previous article) is dropped.
        cur_term = None
        cur_paras = []

    def strip_running_lines(lines):
        """Drop page furniture lines even when they share a paragraph
        with a head or body line (e.g. "49 RELIGIOUS ENCYCLOPEDIA
        Chritolosy" on the same paragraph as the CHRISTOLOGY head,
        which otherwise masks the head entirely)."""
        kept = []
        for ln in lines:
            s = ln.strip()
            if not s:
                continue
            if LONE_NUM.match(s):
                continue
            if len(s) < 100 and re.search(r"SCHAFF[- ]HERZOG", s, re.I):
                continue
            if re.match(r"^\d*\s*RELIGIOUS ENCYCLOPEDIA", s, re.I):
                continue
            if s.upper() in ("ENCYCLOPEDIA", "THE NEW SCHAFF-HERZOG"):
                continue
            kept.append(ln)
        return kept

    for p in paras:
        lines = [l for l in p.split("\n")]
        lines = strip_running_lines(lines)
        if not lines:
            continue
        text = clean_para_lines(lines)
        if not text:
            continue
        if is_running_head(text) or LONE_NUM.match(text):
            continue
        if text.upper().startswith("RELIGIOUS ENCYCLOPEDIA"):
            continue
        cls = classify_para(lines)
        if cls is not None:
            kind, term, rest, rest_lines = cls
            flush()
            cur_term = term
            cur_paras = []
            if kind == "colon":
                if rest:
                    cur_paras.append(rest)
                # Body continuation lines of the same paragraph.
                tail = clean_para_lines(rest_lines)
                if tail:
                    cur_paras.append(tail)
            elif kind == "period" and rest:
                cur_paras.append(rest)
            elif kind == "see":
                cur_paras.append(text)
            continue
        # Mid-paragraph colon head: split the paragraph here.
        if cur_term is not None:
            mid = mid_para_head(lines)
            if mid is not None:
                j, mterm, mrest, mlines = mid
                pre = clean_para_lines(lines[:j])
                if pre:
                    cur_paras.append(pre)
                flush()
                cur_term = mterm
                cur_paras = []
                if mrest:
                    cur_paras.append(mrest)
                tail = clean_para_lines(mlines)
                if tail:
                    cur_paras.append(tail)
                continue
        # Not a head: body paragraph for the current article. A
        # standalone-head candidate that turns out to be a bare
        # signature is caught here: if the current article has no
        # body yet and this paragraph is a bibliography, the head
        # was a signature (e.g. "HERMANN FRANKFURTH."), so fold the
        # signature back into the previous article.
        if (cur_term is not None and not cur_paras
                and is_biblio_list_para(text) and articles):
            articles[-1][1].append(cur_term + ".")
            cur_term = None
            cur_paras = []
            # This bibliography paragraph belongs to the previous
            # article too.
            articles[-1][1].append(text)
            continue
        if cur_term is not None:
            cur_paras.append(text)
    flush()

    # Post-pass: drop running-title paragraphs that merely repeat the
    # article's own term, and drop empty paragraphs. Then fold any
    # article whose first paragraph is a bibliography paragraph back
    # into the previous article: it is a bare-signature remnant
    # ("WILHELM GOETZ.", "ALBERT H." + "EWMAN. BisurocraPpHy: ...")
    # whose signature and bibliography landed in one paragraph, so
    # the in-loop guard never saw an empty body.
    cleaned = []
    for term, plist in articles:
        kept = []
        for para in plist:
            if sortkey(para.rstrip(".")) == sortkey(term):
                continue
            if para.strip():
                kept.append(para)
        text = "\n\n".join(kept)
        if text.strip():
            cleaned.append((term, text))
    folded = []
    final = []
    for term, text in cleaned:
        paras_text = text.split("\n\n") if text else []
        first_para = paras_text[0] if paras_text else ""
        # Bibliography lists wrap across paragraphs: the year / "ib."
        # evidence may sit in the second or third paragraph (ALBERT H
        # case: "NEWMAN. BisurocraPpHy: Records ... and" /
        # "Providence Plantations ..., vol. i., Provi-" / "dence,
        # 1856; ...").
        context = " ".join(paras_text[:3])
        if final and is_biblio_para(first_para) and bool(
                re.search(r"\b(1[0-9]{3}|20[0-9]{2})\b|ib\.|vols?\.|\bpp\.",
                          context)):
            prev_term, prev_text = final[-1]
            final[-1] = (prev_term, prev_text + "\n\n" + term + ".\n\n" + text)
            folded.append(term)
        else:
            final.append((term, text))
    if folded:
        print(f"signature/bibliography remnants folded back: {folded}")
    cleaned = final
    cleaned, dropped = dedup_near_identical(cleaned)
    return cleaned, dropped


def qa_report(vol, source_id, cleaned):
    n = len(cleaned)
    empty = sum(1 for _, x in cleaned if not x.strip())
    tiny = [(t, len(x)) for t, x in cleaned if 0 < len(x) < 80]
    tiny_see = sum(1 for t, x in cleaned
                   if 0 < len(x) < 80 and ("See " in x[:80] or "Sce " in x[:80]))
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
    markup = sum(1 for _, x in cleaned
                 if re.search(r"<[A-Za-z/][^>]{0,40}>", x))
    print(f"=== VOL {vol} ({source_id}) ===")
    print(f"articles: {n}")
    print(f"empty texts: {empty}")
    print(f"tiny texts (<80 chars): {len(tiny)} (of which See-refs: {tiny_see})")
    for t, ln in tiny[:40]:
        print(f"  TINY [{t}] len={ln}")
    print(f"huge texts (>20000 chars): {len(huge)}")
    for t, ln in huge[:12]:
        print(f"  HUGE [{t}] len={ln}")
    print(f"duplicate terms: {len(dups)} {list(dups.items())[:20]}")
    print(f"alphabetical-order violations: {len(alpha_viol)}")
    for a, b in alpha_viol[:30]:
        print(f"  ALPHA-VIOL {a!r} -> {b!r}")
    print(f"markup-leak rows (tag-like <...> in text; bare OCR < > "
          f"strays are not tags): {markup}")
    print(f"first article: {cleaned[0][0]!r}")
    print(f"last article: {cleaned[-1][0]!r}")
    rng = random.Random(20261102)
    print("--- 10 random samples (first 200 chars) ---")
    for term, text in rng.sample(cleaned, min(10, n)):
        print(f"[{term}] {text[:200]}")
    print("--- end samples ---")
    return {"n": n, "empty": empty, "tiny": len(tiny), "huge": len(huge),
            "dups": len(dups), "alpha_viol": len(alpha_viol),
            "markup": markup}


def main():
    only = sys.argv[1:] or list(VOLUMES)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    for vol in only:
        fname, outname, source_id = VOLUMES[vol]
        cleaned, dropped = split_volume(RAWDIR / fname)
        print(f"near-identical duplicate copies dropped: {len(dropped)}")
        for d in dropped:
            print(f"  DEDUP {d}")
        stats = qa_report(vol, source_id, cleaned)
        out = OUTDIR / outname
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
        assert chk == "ok" and nrows == stats["n"]
    print("STAGING ONLY: nothing merged into data/study.db")


if __name__ == "__main__":
    sys.exit(main())
