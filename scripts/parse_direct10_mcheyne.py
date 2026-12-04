#!/usr/bin/env python3
"""Parse M'Cheyne, Sermons (Complete in One Volume, 1863) into the Phos
staging SQLite db data/staging/direct10_mcheyne.db.

One row per sermon (I-XC, 90 sermons), keyed to its text verse from the
body epigraph (authoritative; the printed contents has several wrong
chapter/verse refs, logged as warnings). Titles from the contents, with
the unnumbered "Address on the close of a Communion Sabbath" (Hosea
14:8, printed at the end of sermon XXVI, pp. 151-157) kept inside
sermon XXVI's text. Running headers and page numbers are stripped.
"Ye will not come to me" (John 5:40) is genuinely preached twice, as
LXVIII and as LXXXIX (different sermon texts).

Body headers are validated by the epigraph that follows them (a running
header never is), so garbled headers ("8ERM0N XXIV", "SERMON XL" for
XI, "SERMON VIII.*") and bare running-header repeats ("SERMON XXX.")
are handled. Stdlib only.
"""
import re
import sqlite3
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW = PROJ / "data" / "raw_direct_20261114" / "mcheyne-sermons" / "mcheyne-sermons-1863_djvu.txt"
STAGING_DB = PROJ / "data" / "staging" / "direct10_mcheyne.db"
SOURCE_ID = "mcheyne"

BOOK_ORDER = {
    "Genesis": 1, "Exodus": 2, "Leviticus": 3, "Numbers": 4, "Deuteronomy": 5,
    "Joshua": 6, "Judges": 7, "Ruth": 8, "1 Samuel": 9, "2 Samuel": 10,
    "1 Kings": 11, "2 Kings": 12, "1 Chronicles": 13, "2 Chronicles": 14,
    "Ezra": 15, "Nehemiah": 16, "Esther": 17, "Job": 18, "Psalms": 19,
    "Proverbs": 20, "Ecclesiastes": 21, "Song of Songs": 22, "Isaiah": 23,
    "Jeremiah": 24, "Lamentations": 25, "Ezekiel": 26, "Daniel": 27,
    "Hosea": 28, "Joel": 29, "Amos": 30, "Obadiah": 31, "Jonah": 32,
    "Micah": 33, "Nahum": 34, "Habakkuk": 35, "Zephaniah": 36, "Haggai": 37,
    "Zechariah": 38, "Malachi": 39, "Matthew": 40, "Mark": 41, "Luke": 42,
    "John": 43, "Acts": 44, "Romans": 45, "1 Corinthians": 46,
    "2 Corinthians": 47, "Galatians": 48, "Ephesians": 49, "Philippians": 50,
    "Colossians": 51, "1 Thessalonians": 52, "2 Thessalonians": 53,
    "1 Timothy": 54, "2 Timothy": 55, "Titus": 56, "Philemon": 57,
    "Hebrews": 58, "James": 59, "1 Peter": 60, "2 Peter": 61, "1 John": 62,
    "2 John": 63, "3 John": 64, "Jude": 65, "Revelation": 66,
}

# Max chapter per book (canonical 66). A body ref whose chapter exceeds
# this is an OCR misread ("lii" for "iii" in Heb 3:1) and loses to a
# valid contents ref.
CHAPTERS = {
    "Genesis": 50, "Exodus": 40, "Leviticus": 27, "Numbers": 36,
    "Deuteronomy": 34, "Joshua": 24, "Judges": 21, "Ruth": 4,
    "1 Samuel": 31, "2 Samuel": 24, "1 Kings": 22, "2 Kings": 25,
    "1 Chronicles": 29, "2 Chronicles": 36, "Ezra": 10, "Nehemiah": 13,
    "Esther": 10, "Job": 42, "Psalms": 150, "Proverbs": 31,
    "Ecclesiastes": 12, "Song of Songs": 8, "Isaiah": 66, "Jeremiah": 52,
    "Lamentations": 5, "Ezekiel": 48, "Daniel": 12, "Hosea": 14,
    "Joel": 3, "Amos": 9, "Obadiah": 1, "Jonah": 4, "Micah": 7,
    "Nahum": 3, "Habakkuk": 3, "Zephaniah": 3, "Haggai": 2,
    "Zechariah": 14, "Malachi": 4, "Matthew": 28, "Mark": 16,
    "Luke": 24, "John": 21, "Acts": 28, "Romans": 16,
    "1 Corinthians": 16, "2 Corinthians": 13, "Galatians": 6,
    "Ephesians": 6, "Philippians": 4, "Colossians": 4,
    "1 Thessalonians": 5, "2 Thessalonians": 3, "1 Timothy": 6,
    "2 Timothy": 4, "Titus": 3, "Philemon": 1, "Hebrews": 13,
    "James": 5, "1 Peter": 5, "2 Peter": 3, "1 John": 5, "2 John": 1,
    "3 John": 1, "Jude": 1, "Revelation": 22,
}


def ref_valid(ref):
    """A parsed ref is valid if its chapters exist and the range is sane
    (end_verse 0 means 'to the end of the chapter')."""
    book, sc, sv, ec, ev = ref
    maxch = CHAPTERS.get(book)
    if maxch is None or not (1 <= sc <= maxch) or not (1 <= ec <= maxch):
        return False
    if sc > ec:
        return False
    if sc == ec and ev != 0 and sv != 0 and sv > ev:
        return False
    return True


def book_numeral_differs_only(a, b):
    """True if two refs agree on chapter/verses and their books differ
    only in the leading numeral ('1 Peter' vs '2 Peter') — an OCR
    misread of the book numeral in the body epigraph."""
    if a[1:] != b[1:]:
        return False
    strip = lambda s: re.sub(r"^[123]\s+", "", s)
    return strip(a[0]) == strip(b[0]) and a[0] != b[0]


BOOK_TOKENS = {
    "gen": "Genesis", "genesis": "Genesis",
    "exod": "Exodus", "ex": "Exodus", "exodus": "Exodus",
    "lev": "Leviticus", "leviticus": "Leviticus",
    "num": "Numbers", "numb": "Numbers", "numbers": "Numbers",
    "deut": "Deuteronomy", "deuteronomy": "Deuteronomy",
    "josh": "Joshua", "joshua": "Joshua",
    "judg": "Judges", "jud": "Judges", "judges": "Judges",
    "ruth": "Ruth",
    "1 sam": "1 Samuel", "1 samuel": "1 Samuel",
    "2 sam": "2 Samuel", "2 samuel": "2 Samuel",
    "1 kin": "1 Kings", "1 kings": "1 Kings",
    "2 kin": "2 Kings", "2 kings": "2 Kings",
    "1 chron": "1 Chronicles", "1 chronicles": "1 Chronicles",
    "2 chron": "2 Chronicles", "2 chronicles": "2 Chronicles",
    "ezra": "Ezra", "neh": "Nehemiah", "nehemiah": "Nehemiah",
    "esth": "Esther", "est": "Esther", "esther": "Esther",
    "job": "Job", "ps": "Psalms", "psalm": "Psalms", "psalms": "Psalms",
    "prov": "Proverbs", "proverbs": "Proverbs",
    "eccles": "Ecclesiastes", "eccl": "Ecclesiastes",
    "ecclesiastes": "Ecclesiastes",
    "song": "Song of Songs", "cant": "Song of Songs",
    "song of solomon": "Song of Songs", "sol": "Song of Songs",
    "isa": "Isaiah", "isai": "Isaiah", "isaiah": "Isaiah",
    "jer": "Jeremiah", "jeremiah": "Jeremiah",
    "lam": "Lamentations", "lamentations": "Lamentations",
    "ezek": "Ezekiel", "ezekiel": "Ezekiel",
    "dan": "Daniel", "daniel": "Daniel",
    "hos": "Hosea", "hosea": "Hosea", "joel": "Joel",
    "amos": "Amos", "obad": "Obadiah", "obadiah": "Obadiah",
    "jonah": "Jonah", "jon": "Jonah", "mic": "Micah", "micah": "Micah",
    "nah": "Nahum", "nahum": "Nahum", "hab": "Habakkuk",
    "habakkuk": "Habakkuk", "zeph": "Zephaniah", "zephaniah": "Zephaniah",
    "hag": "Haggai", "haggai": "Haggai",
    "zech": "Zechariah", "zechariah": "Zechariah",
    "mal": "Malachi", "mai": "Malachi", "malachi": "Malachi",
    "matt": "Matthew", "mat": "Matthew", "matthew": "Matthew",
    "mark": "Mark", "luke": "Luke", "john": "John",
    "acts": "Acts", "rom": "Romans", "romans": "Romans",
    "1 cor": "1 Corinthians", "1 corinthians": "1 Corinthians",
    "2 cor": "2 Corinthians", "2 corinthians": "2 Corinthians",
    "gal": "Galatians", "galatians": "Galatians",
    "eph": "Ephesians", "ephesians": "Ephesians",
    "phil": "Philippians", "philippians": "Philippians",
    "col": "Colossians", "colossians": "Colossians",
    "1 thess": "1 Thessalonians", "1 thessalonians": "1 Thessalonians",
    "2 thess": "2 Thessalonians", "2 thessalonians": "2 Thessalonians",
    "1 tim": "1 Timothy", "1 timothy": "1 Timothy",
    "2 tim": "2 Timothy", "2 timothy": "2 Timothy",
    "tit": "Titus", "titus": "Titus",
    "philem": "Philemon", "philemon": "Philemon",
    "heb": "Hebrews", "hebrews": "Hebrews",
    "jam": "James", "james": "James",
    "1 pet": "1 Peter", "1 peter": "1 Peter",
    "2 pet": "2 Peter", "2 peter": "2 Peter",
    "1 john": "1 John", "2 john": "2 John", "3 john": "3 John",
    "jude": "Jude", "rev": "Revelation", "revelation": "Revelation",
}

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def roman_to_int(s):
    s = s.lower().replace("y", "v").replace("j", "i")
    if not s or any(c not in ROMAN for c in s):
        return None
    total, prev = 0, 0
    for ch in reversed(s):
        n = ROMAN[ch]
        total += -n if n < prev else n
        prev = max(prev, n)
    return total if 1 <= total <= 150 else None


def int_to_roman(n):
    table = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
             (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
             (5, "V"), (4, "IV"), (1, "I")]
    out = ""
    for v, sym in table:
        while n >= v:
            out += sym
            n -= v
    return out


def norm_book_token(tok):
    t = re.sub(r"[^a-z0-9 ]", "", tok.lower())
    t = re.sub(r"\s+", " ", t).strip()
    return BOOK_TOKENS.get(t)


# A reference tail: "— John xiv., 6.", "-Isa. Ix., 1-3", or a standalone
# "Song viii., 5, 6, 7." The verse part is deliberately permissive: OCR
# garbles verse digits ("fi 8" for 6-8, "<t" for 4, "2(5" for 26);
# parse_ref reports that as not-clean. The chapter separator may be
# missing in wrapped refs ("1 Cor. iy 2(5, 27."), and trailing OCR junk
# ("''^") may follow the ref.
REF_TAIL = re.compile(
    r"[-—–]\s*((?:[123]\s+)?[A-Za-z][A-Za-z\.' ]+?)\s*[,\.]?\s+"
    r"([ivxlcdmIVXLCDM]+)\s*[,\.]?\s*"
    r"([\d,\s\-–—<>a-zA-Z()]*?(?:to\s+(?:the\s+)?end)?)\.?\s*[^A-Za-z0-9]{0,8}$")
REF_ALONE = re.compile(
    r"^\s*((?:[123]\s+)?[A-Za-z][A-Za-z\.' ]+?)\s*[,\.]?\s+"
    r"([ivxlcdmIVXLCDM]+)\s*[,\.]?\s*"
    r"([\d,\s\-–—<>a-zA-Z()]*?(?:to\s+(?:the\s+)?end)?)\.?\s*[^A-Za-z0-9]{0,8}$")


def parse_ref(book_tok, chap_roman, verse_spec):
    """-> ((book, sc, sv, ec, ev), clean_bool) or None.

    clean is False when the chapter token needed OCR-guessing (letters
    outside ivxlcdm, e.g. 'iy' for ix) or the verse spec carries junk
    letters ('fi 8', '<t'), i.e. the body ref is not trustworthy and the
    contents ref should win if it parses cleanly.
    """
    book = norm_book_token(book_tok)
    if not book:
        return None
    chap_clean = bool(re.fullmatch(r"[ivxlcdm]+", chap_roman.lower()))
    chap = roman_to_int(chap_roman)
    if chap is None:
        return None
    spec = verse_spec.strip()
    spec_core = re.sub(r"to\s+(?:the\s+)?end", "", spec, flags=re.I)
    verse_clean = bool(re.fullmatch(r"[\d,\s\-–—]*", spec_core))
    nums = [int(x) for x in re.findall(r"\d+", spec)]
    clean = chap_clean and verse_clean and bool(nums)
    if re.search(r"to\s+(?:the\s+)?end", spec, re.I):
        if not nums:
            return ((book, chap, 0, chap, 0), False)
        return ((book, chap, nums[0], chap, 0), clean)
    if not nums:
        return ((book, chap, 0, chap, 0), False)
    return ((book, chap, nums[0], chap, nums[-1]), clean)


def find_epigraph(lines, hdr_idx, limit=35):
    """Find the epigraph ref within `limit` lines after a header.

    Returns (ref_tuple, clean_bool, epigraph_end_idx) or None. The ref
    may wrap across two lines ("— 1 Cor. iy" / "2(5, 27."), so each
    line is also tested joined with the next.
    """
    for j in range(hdr_idx + 1, min(hdr_idx + 1 + limit, len(lines))):
        for s in (lines[j].strip(),
                  (lines[j].strip() + " " + lines[j + 1].strip())
                  if j + 1 < len(lines) else None):
            if not s:
                continue
            m = REF_TAIL.search(s)
            if m:
                r = parse_ref(m.group(1), m.group(2), m.group(3))
                if r:
                    return (r[0], r[1], j)
            m = REF_ALONE.match(s)
            if m:
                r = parse_ref(m.group(1), m.group(2), m.group(3))
                if r:
                    return (r[0], r[1], j)
    return None


def is_caps_title(s):
    letters = [c for c in s if c.isalpha()]
    if not letters or len(s) < 4:
        return False
    return sum(c.isupper() for c in letters) / len(letters) > 0.85


# ---------------------------------------------------------------- contents

def clean_contents_line(s):
    s = s.strip()
    s = re.sub(r"\s+", " ", s)
    return s


def parse_contents(lines):
    """Return list of 90 (roman, title, ref_text) in order.

    The contents run lines ~61-429 in three sections. Section 2's OCR
    scrambles the two-column layout: numerals in one block, titles in
    another, so those are paired positionally, skipping the unnumbered
    Address entry.
    """
    # region: after PREFACE, before "SERMONS, &c" body start
    start = next(i for i, l in enumerate(lines) if l.strip() == "CONTENTS"
                 and i > 40)
    end = next(i for i, l in enumerate(lines) if l.strip().startswith("SERMONS,")
               and i > start)
    region = lines[start:end]
    # split into sections on bare "CONTENTS." lines
    sections = []
    cur = []
    for l in region:
        if l.strip() in ("CONTENTS.", "CONTENTS"):
            if cur:
                sections.append(cur)
            cur = []
        else:
            cur.append(l)
    if cur:
        sections.append(cur)
    entries = []  # (roman, title, ref)
    for si, sec in enumerate(sections):
        if si in (0, 2):
            entries.extend(parse_normal_section(sec))
        else:
            entries.extend(parse_scrambled_section(sec))
    return entries


def parse_normal_section(sec):
    entries = []
    cur_roman, cur_text = None, []
    for raw in sec:
        s = clean_contents_line(raw)
        if not s:
            continue
        if re.fullmatch(r"[\d\s\.\,·•\-]+", s):
            continue  # page-number column lines
        if s in ("SERMONS.", "FAOI", "VAOB", "PAGE", "vu", "sn", "n"):
            continue
        # entry start: numeral + "." OR numeral + 2+ spaces (the printer
        # sometimes drops the period, e.g. "XVI    The broken heart").
        # Test on the raw line: collapsing spaces first would destroy
        # the 2-space signal.
        raw_stripped = raw.strip()
        m = re.match(r"^([IVXLCDM]+)\.\s+(.*)$", raw_stripped) or \
            re.match(r"^([IVXLCDM]+)\s{2,}([A-Z\"'(].*)$", raw_stripped)
        if m:
            if cur_roman is not None:
                entries.append(finish_entry(cur_roman, cur_text))
            cur_roman, cur_text = m.group(1), [clean_contents_line(m.group(2))]
        elif cur_roman is not None:
            cur_text.append(s)
    if cur_roman is not None:
        entries.append(finish_entry(cur_roman, cur_text))
    return entries


def finish_entry(roman, parts):
    text = " ".join(parts)
    text = re.sub(r"\s+", " ", text)
    # drop trailing leader dots / page numbers
    text = re.sub(r"[\s\.\,·•\-]+$", "", text)
    if "—" in text:
        title, ref = text.split("—", 1)
    elif "--" in text:
        title, ref = text.split("--", 1)
    else:
        title, ref = text, ""
    title = re.sub(r"[\s\.]+$", "", title.strip())
    return (roman, title.strip(), ref.strip())


def _numeralish(s):
    """Roman numeral value if the line is a (OCR-junked) bare roman
    numeral, e.g. 'XXV', 'x:xviii.', '• XL.', '- LIV.' — the numerals
    block of section 2. None otherwise."""
    t = s.strip().strip("•-^■\"'“”*· ")
    t = t.rstrip(".")
    t = t.replace(":", "")
    if not t or any(c not in "IVXLCDMivxlcdm" for c in t):
        return None
    n = roman_to_int(t)
    return n if n is not None and 25 <= n <= 68 else None


def parse_scrambled_section(sec):
    """Section 2 (XXV-LXVIII): the OCR scrambles the two-column layout,
    numerals in one block, titles in another, and the title lines are
    mostly NOT blank-separated, so entries are split by their '— ref'
    pattern, not by blank lines. Pair positionally with the numerals,
    skipping the unnumbered Address entry."""
    numerals = []
    title_lines = []
    in_titles = False
    for raw in sec:
        s = clean_contents_line(raw)
        if not s:
            continue
        if re.fullmatch(r"[\d\s\.\,·•\-]+", s):
            continue  # page-number column lines
        if s in ("SERMONS.", "FAOI", "VAOB", "PAGE", "vu", "sn", "n"):
            continue
        n = _numeralish(s)
        if n is not None and not in_titles:
            numerals.append(n)
            continue
        in_titles = True
        title_lines.append(s)
    joined = re.sub(r"\s+", " ", " ".join(title_lines))
    # drop the unnumbered Address (it has no ref and would pollute the
    # following entry's title)
    joined = re.sub(
        r'Address\s+on\s+the\s+close\s+of\s+a\s+Communion\s+Sabbath\s*"?\s*'
        r'after\s+the\s+Communion\s*', '', joined, flags=re.I)
    entry_re = re.compile(
        r"(.+?)\s*[-—–]{1,2}\s*"
        r"((?:[123]\s+)?[A-Za-z][A-Za-z\.' ]+?\s*[,\.]?\s+"
        r"[ivxlcdmIVXLCDM]+\s*[,\.]?\s*[\d,\s\-–—]*(?:to\s+(?:the\s+)?end)?)"
        r"\.?\s*")
    titles = []
    for m in entry_re.finditer(joined):
        title = re.sub(r"^[\s\.\,·•\-]+", "", m.group(1).strip())
        title = re.sub(r"[\s\.]+$", "", title)
        # a wrapped two-part ref can leave its tail ("yiii., 1 .") at the
        # head of the next title; strip it
        title = re.sub(r"^[a-z]{1,6}\.,\s*\d+[\s\.\,]*", "", title)
        titles.append((title, m.group(2).strip()))
    paired = []
    for num, (title, ref) in zip(numerals, titles):
        paired.append((int_to_roman(num), title, ref))
    return paired


# ---------------------------------------------------------------- body

HEADER_RE = re.compile(
    r"^\s*([A-Za-z0-9\*]{3,10})\s+([IVXLCDMKU]{1,8})\.?\s*.{0,8}$")


def looks_like_sermon_token(tok):
    # strip a leading OCR-junk letter ("vSERMON") and stray stars
    t = re.sub(r"^[^A-Z0-9\*]+", "", tok).strip("*")
    t = t.replace("8", "S").replace("0", "O")
    if t == "SERMON":
        return True
    return len(t) == 6 and sum(1 for a, b in zip(t, "SERMON") if a == b) >= 5


def norm_ocr_numeral(roman):
    # OCR reads I as U ("LXIU" for LXIII) and X as K ("LXXKII" for LXXXII)
    return roman.replace("U", "I").replace("K", "X")


RUNNING = [
    re.compile(r"^\s*\d+\s+SERMON\b"),                    # "10  SERMON I."
    re.compile(r"^\s*SERMON\s+[IVXLCDM]+\.?\s+\d+\s*$"),  # "SERMON II. 15"
    re.compile(r"^\s*\d+-?\s+SERMON\s+[IVXLCDM]+\.?\s*$"),  # "188- SERMON XXXI."
    re.compile(r"^\s*\d+\s*$"),                            # bare page number
    re.compile(r"^\s*\[\s*\d+\s*\]\s*$"),
    re.compile(r"^\s*\d*\s*ADDRESS\.?\s*\d*\s*$"),         # "ADDRESS 151"
    re.compile(r"^\s*\d+\s+ADDRESS\.?\s*$"),
]
LIB_JUNK = re.compile(
    r"DATE\s+DUE|GAYLORD|PRINTED\s+IN\s+U\.?S\.?A\.?|PRINCETON|"
    r"^\s*1012\s+01231|FOR\s+USE\s+IN\s+LIBRARY|THEOLOGICAL\s+SEMINARY",
    re.I)


def _lcs_len(a, b):
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0] * (len(b) + 1)
        for j, cb in enumerate(b, 1):
            cur[j] = prev[j - 1] + 1 if ca == cb else max(prev[j], cur[j - 1])
        prev = cur
    return prev[-1]


def _sermon_like(tok):
    """True if a token is 'SERMON' under OCR damage: 8->S, 0->O, junk
    letters/symbols stripped, then >= 4 letters of SERMON in order.
    Catches ERMON, JERMON, &ERMON, SERMOxV, SEIOION, ST?:^.M0N,
    L^EKMON, SERMOiv, 8ERM0N, SERM, ■ERMON."""
    t = tok.replace("8", "S").replace("0", "O")
    t = re.sub(r"[^A-Za-z]", "", t).upper()
    return bool(t) and _lcs_len(t, "SERMON") >= 4


def _numish(tok):
    """True if a token looks like a (possibly garbled) roman numeral or
    a page number: all digits, or >= half its letters are roman."""
    t = re.sub(r"[^A-Za-z0-9]", "", tok)
    if not t or len(t) > 8:
        return False
    if t.isdigit():
        return True
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return False
    return (sum(1 for c in letters if c.upper() in "IVXLCDM")
            / len(letters)) >= 0.5


def _pageish(tok):
    return any(c.isdigit() for c in tok)


def is_running_sermon_header(s):
    """A page-top running header: <= 4 tokens, no lowercase prose
    word, a SERMON-like token, and a numeral-like or page-like token.
    Legitimate lines are protected: caps titles ('SECOND ADVENT.',
    'MOSES AND HOBAB.') have no numeral/page token; 'ORDINATION
    SERMON.' has none either; closing lines ('ACTION SERMON-- Oct
    25, 1840.') have 5+ tokens."""
    # drop pure-punctuation tokens (stray quotes from the OCR) before
    # counting: "84 , ' SERMON XIV.\"" is 3 real tokens, not 5
    toks = [t for t in s.split() if re.search(r"[A-Za-z0-9]", t)]
    if not toks or len(toks) > 4:
        return False
    if any(len(re.sub(r"[^A-Za-z0-9]", "", t)) > 8 for t in toks):
        return False
    for t in toks:
        letters = re.sub(r"[^A-Za-z]", "", t)
        if len(letters) >= 3 and letters.islower() and not _numish(t):
            return False
    if not any(_sermon_like(t) for t in toks):
        return False
    return any(_numish(t) or _pageish(t) for t in toks)


def is_trailing_junk(s):
    """Trailing file/library junk after a sermon's closing line."""
    if not s.strip():
        return True
    if LIB_JUNK.search(s):
        return True
    if s.strip().upper() in ("DATE", "DUE", "GAYLORD"):
        return True
    return (len(s) <= 25 and not re.search(r"[A-Za-z]{3,}", s)
            and not re.search(r"\d", s))


def clean_text(raw_lines):
    out = []
    for ln in raw_lines:
        s = ln.rstrip()
        if not s.strip():
            out.append("")
            continue
        if any(p.match(s) for p in RUNNING):
            continue
        if LIB_JUNK.search(s):
            continue
        if s.strip().upper() in ("DATE", "DUE", "GAYLORD"):
            continue
        # Address running headers ("ADDRESS 151", "152 ADDRESS.",
        # "ADDRESS. 15d", "ADDRESS, 157") - but keep the bare "ADDRESS"
        # title line of the Address itself (no number, no ./, after it)
        if len(s) <= 20 and "ADDRESS" in s.upper() and (
                re.search(r"\d", s) or re.search(r"ADDRESS[.,]", s.upper())):
            continue
        # page-top running-header repeats, incl. badly garbled ones
        if is_running_sermon_header(s.strip()):
            continue
        # bare running-header repeat of a sermon header (no epigraph near)
        if HEADER_RE.match(s.strip()) and looks_like_sermon_token(
                HEADER_RE.match(s.strip()).group(1)):
            continue
        out.append(s.strip())
    # trim trailing file/library junk (only the last sermon has any)
    while out and is_trailing_junk(out[-1]):
        out.pop()
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def parse_body(lines, warnings):
    body_start = next(i for i, l in enumerate(lines)
                      if l.strip() == "SERMON  I.")
    cands = []
    for i in range(body_start, len(lines)):
        s = lines[i].strip()
        m = HEADER_RE.match(s)
        if not m or not looks_like_sermon_token(m.group(1)):
            continue
        # a running header always carries its page number after the
        # numeral ("SERMON II. 15", "SERMON VIIL 49"); a true body
        # header never has a digit after the numeral.
        if re.search(r"\d", s[m.end(2):]):
            continue
        # a page-top running header is preceded by its bare page-number
        # line ("362" / "406"); a body header is preceded by the
        # previous sermon's closing line or by its running header.
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        if j >= 0 and re.fullmatch(r"\d+[-.]?", lines[j].strip()):
            warnings.append(f"candidate header at line {i+1} "
                            f"'{s}' skipped: preceded by page number")
            continue
        cands.append((i, norm_ocr_numeral(m.group(2))))
    # validate each candidate by its epigraph
    sermons = []  # (hdr_idx, epi_end_idx, ref, clean, ocr_roman)
    for idx, ocr_roman in cands:
        found = find_epigraph(lines, idx)
        if found:
            ref, clean, epi_end = found
            sermons.append((idx, epi_end, ref, clean, ocr_roman))
        else:
            warnings.append(f"candidate header at line {idx+1} "
                            f"'{lines[idx].strip()}' has no epigraph; treated as running header")
    sermons.sort()
    # dedupe: two headers can validate against the same epigraph (a
    # page-top running header above the body header); keep the one
    # closest to the epigraph, i.e. the body header.
    deduped = []
    by_epi = {}
    for s in sermons:
        by_epi.setdefault(s[1], []).append(s)
    for epi_end, group in by_epi.items():
        if len(group) > 1:
            warnings.append(
                f"duplicate headers for epigraph at line {epi_end+1}: "
                f"{[lines[g[0]].strip() for g in group]}; kept line "
                f"{max(group)[0]+1}")
        deduped.append(max(group))
    deduped.sort()
    sermons = deduped
    # sequence check: expect I..XC in order
    for k, (idx, epi_end, ref, clean, ocr_roman) in enumerate(sermons):
        expected = int_to_roman(k + 1)
        if ocr_roman != expected:
            warnings.append(
                f"sermon #{k+1}: header reads '{ocr_roman}' but sequence "
                f"expects '{expected}' (line {idx+1})")
    return sermons, body_start


def main():
    warnings = []
    lines = RAW.read_text(encoding="utf-8", errors="replace").splitlines()
    contents = parse_contents(lines)
    print(f"contents entries: {len(contents)}", flush=True)
    if len(contents) != 90:
        warnings.append(f"contents parsed {len(contents)} entries, expected 90")
    for k, (roman, title, ref) in enumerate(contents):
        if roman != int_to_roman(k + 1):
            warnings.append(f"contents #{k+1}: numeral '{roman}' != '{int_to_roman(k+1)}'")
    sermons, body_start = parse_body(lines, warnings)
    print(f"validated body sermons: {len(sermons)}", flush=True)
    if len(sermons) != 90:
        warnings.append(f"body has {len(sermons)} validated sermons, expected 90")

    STAGING_DB.parent.mkdir(parents=True, exist_ok=True)
    if STAGING_DB.exists():
        STAGING_DB.unlink()
    conn = sqlite3.connect(str(STAGING_DB))
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE sermons (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
        "book TEXT NOT NULL, book_order INTEGER NOT NULL, "
        "start_chapter INTEGER NOT NULL, start_verse INTEGER NOT NULL, "
        "end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL, "
        "title TEXT, text TEXT NOT NULL)")
    cur.execute(
        "CREATE INDEX idx_sermons_lookup ON sermons"
        "(source_id, book_order, start_chapter, start_verse)")
    cur.execute(
        "CREATE TABLE sermon_sources (source_id TEXT PRIMARY KEY, title TEXT, "
        "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    cur.execute(
        "INSERT INTO sermon_sources VALUES (?,?,?,?,?,?)",
        (SOURCE_ID,
         "Robert Murray M'Cheyne, Sermons (Complete in One Volume, 1863)",
         "Public Domain",
         "Robert Murray M'Cheyne, Sermons (Complete in One Volume), "
         "New York: Robert Carter & Brothers, 1863; author d. 1843; "
         "pre-1930 US publication. Digital edition: Internet Archive "
         "_djvu.txt OCR. Retrieved 2026-11-14.",
         "Robert Murray M'Cheyne",
         "2026-11-14"))

    rows = []
    for k, (idx, epi_end, ref, clean, ocr_roman) in enumerate(sermons):
        end = sermons[k + 1][0] if k + 1 < len(sermons) else len(lines)
        # text starts at the line after the header (title + epigraph + body)
        text = clean_text(lines[idx + 1:end])
        book, sc, sv, ec, ev = ref
        title = contents[k][1] if k < len(contents) else ""
        # Cross-check contents ref vs body ref. The body epigraph wins
        # when it parses cleanly and is valid; the contents wins when
        # the body ref is OCR-garbled (same book, clean contents ref),
        # when the body ref is invalid (chapter beyond the book, or a
        # reversed verse range), or when the two differ only in the
        # book's leading numeral ("1 Pet." for "2 Pet." — the quoted
        # text proves the contents right in the one case this occurs).
        if k < len(contents):
            cref = contents[k][2]
            if cref:
                cm = REF_TAIL.search("— " + cref) or REF_ALONE.match(cref)
                if cm:
                    cr = parse_ref(cm.group(1), cm.group(2), cm.group(3))
                    if cr:
                        cref_tuple, cref_clean = cr
                        if cref_tuple != ref:
                            bvalid = ref_valid(ref)
                            cvalid = cref_clean and ref_valid(cref_tuple)
                            if book_numeral_differs_only(ref, cref_tuple) \
                                    and cvalid:
                                warnings.append(
                                    f"sermon #{k+1} ({title[:40]}): body book "
                                    f"numeral misread, took contents ref "
                                    f"{cref_tuple} over body {ref}")
                                book, sc, sv, ec, ev = cref_tuple
                            elif not bvalid and cvalid:
                                warnings.append(
                                    f"sermon #{k+1} ({title[:40]}): body ref "
                                    f"invalid, took contents ref {cref_tuple} "
                                    f"over body {ref}")
                                book, sc, sv, ec, ev = cref_tuple
                            elif not clean and cref_clean \
                                    and cref_tuple[0] == ref[0]:
                                warnings.append(
                                    f"sermon #{k+1} ({title[:40]}): body ref "
                                    f"garbled, took contents ref {cref_tuple} "
                                    f"over body {ref}")
                                book, sc, sv, ec, ev = cref_tuple
                            else:
                                warnings.append(
                                    f"sermon #{k+1} ({title[:40]}): contents ref "
                                    f"{cref_tuple} != body epigraph ref {ref} "
                                    f"(kept body)")
        if not ref_valid((book, sc, sv, ec, ev)):
            warnings.append(
                f"sermon #{k+1} ({title[:40]}): FINAL ref {(book, sc, sv, ec, ev)} "
                f"fails validity check")
        rows.append((SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev,
                     title, text))
        if not text:
            warnings.append(f"sermon #{k+1} has empty text")
    cur.executemany(
        "INSERT INTO sermons (source_id, book, book_order, start_chapter, "
        "start_verse, end_chapter, end_verse, title, text) "
        "VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    cur.execute("PRAGMA integrity_check")
    print("integrity_check:", cur.fetchone()[0], flush=True)
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT book) FROM sermons")
    print("rows, distinct books:", cur.fetchone(), flush=True)
    conn.close()
    print(f"TOTAL: {len(rows)}", flush=True)
    if warnings:
        print(f"WARNINGS ({len(warnings)}):", flush=True)
        for w in warnings:
            print("  -", w, flush=True)


if __name__ == "__main__":
    main()
