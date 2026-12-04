#!/usr/bin/env python3
"""Parse Charles Simeon, Horae Homileticae (21 vols.) into the Phos
staging SQLite db data/staging/direct10_simeon.db.

One row per discourse (outline), keyed to its text verse. The 21 IA
_djvu.txt files hold the discourses numbered 1-2536, with two real
coverage gaps (655-752 and 1222-1415: those volumes were not acquired)
and an overlap: numbers 797-896 exist in BOTH editions with different
texts (first-edition vols. 8-9 = NT John-Acts; second-edition vol. 7 =
OT Proverbs-Isaiah). The schema has no edition column; the overlap is
flagged in the report.

EDITION NOTE (verified from the files, contradicts the task's wording):
vol. 7 carries the library stamp "BS 491.5.S5 1832 v.7" and the imprint
"MDCCC XXXII", so vols. 1-6 and 8-11 are the 1819-1820 first edition
and vols. 7 and 12-21 are the 1832-1833 second edition. The
sermon_sources rights_basis states the true per-volume split; the
task's "vols. 1-11 first edition" wording is inaccurate for vol. 7.

Each discourse: a bare roman-numeral line (the GLOBAL number, additive
forms like CCCCXLI for 441 and MMCCCCLXXVI for 2476), an outline title
line (any case, may wrap 2 lines), then a text line (abbreviated book +
roman chapter + verse spec + the quoted text). The triple anchor
(numeral + title + text line) validates a discourse; gaps are filled by
searching the span between neighbours, anchored on the running-header
bracket [N. and cross-checked against its ref. Stdlib only.
"""
import re
import sqlite3
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "simeon-horae-homileticae"
STAGING_DB = PROJ / "data" / "staging" / "direct10_simeon.db"
SOURCE_ID = "simeon"

# Expected discourse range per volume, from the running-header bracket
# numbers (corroborated by volume-to-volume continuity; the two real
# coverage gaps 655-752 and 1222-1415 are the volumes not acquired).
EXPECTED = {
    1: (1, 98), 2: (99, 220), 3: (221, 330), 4: (331, 440), 5: (441, 546),
    6: (547, 654), 7: (753, 896), 8: (797, 901), 9: (902, 1015),
    10: (1016, 1135), 11: (1136, 1221), 12: (1416, 1550), 13: (1551, 1677),
    14: (1678, 1818), 15: (1819, 1928), 16: (1929, 2047), 17: (2048, 2134),
    18: (2135, 2239), 19: (2240, 2351), 20: (2352, 2474), 21: (2475, 2536),
}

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
    "canticles": "Song of Songs", "song of solomon": "Song of Songs",
    "sol": "Song of Songs",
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

# Standalone book-name section headers ("MARK.", "PROVERBS.") mapped to
# the canonical book; used to track the current book while scanning.
SECTION_BOOKS = {k.upper(): v for k, v in {
    "GENESIS": "Genesis", "EXODUS": "Exodus", "LEVITICUS": "Leviticus",
    "NUMBERS": "Numbers", "DEUTERONOMY": "Deuteronomy", "JOSHUA": "Joshua",
    "JUDGES": "Judges", "RUTH": "Ruth", "1 SAMUEL": "1 Samuel",
    "2 SAMUEL": "2 Samuel", "1 KINGS": "1 Kings", "2 KINGS": "2 Kings",
    "1 CHRONICLES": "1 Chronicles", "2 CHRONICLES": "2 Chronicles",
    "EZRA": "Ezra", "NEHEMIAH": "Nehemiah", "ESTHER": "Esther",
    "JOB": "Job", "PSALMS": "Psalms", "PSALM": "Psalms",
    "PROVERBS": "Proverbs", "ECCLESIASTES": "Ecclesiastes",
    "SONG OF SOLOMON": "Song of Songs", "CANTICLES": "Song of Songs",
    "ISAIAH": "Isaiah", "JEREMIAH": "Jeremiah",
    "LAMENTATIONS": "Lamentations", "EZEKIEL": "Ezekiel",
    "DANIEL": "Daniel", "HOSEA": "Hosea", "JOEL": "Joel", "AMOS": "Amos",
    "OBADIAH": "Obadiah", "JONAH": "Jonah", "MICAH": "Micah",
    "NAHUM": "Nahum", "HABAKKUK": "Habakkuk", "ZEPHANIAH": "Zephaniah",
    "HAGGAI": "Haggai", "ZECHARIAH": "Zechariah", "MALACHI": "Malachi",
    "MATTHEW": "Matthew", "MARK": "Mark", "LUKE": "Luke", "JOHN": "John",
    "ACTS": "Acts", "ROMANS": "Romans", "1 CORINTHIANS": "1 Corinthians",
    "2 CORINTHIANS": "2 Corinthians", "GALATIANS": "Galatians",
    "EPHESIANS": "Ephesians", "PHILIPPIANS": "Philippians",
    "COLOSSIANS": "Colossians", "1 THESSALONIANS": "1 Thessalonians",
    "2 THESSALONIANS": "2 Thessalonians", "1 TIMOTHY": "1 Timothy",
    "2 TIMOTHY": "2 Timothy", "TITUS": "Titus", "PHILEMON": "Philemon",
    "HEBREWS": "Hebrews", "JAMES": "James", "1 PETER": "1 Peter",
    "2 PETER": "2 Peter", "1 JOHN": "1 John", "2 JOHN": "2 John",
    "3 JOHN": "3 John", "JUDE": "Jude", "REVELATION": "Revelation",
}.items()}

ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}

# Tokens repaired by the 'l'->'i' rule (an 'i' misread as 'l' is the
# commonest OCR fault in roman tokens: "il" for "ii", "CXXXVL" for
# "CXXXVI", "MMCCCCXCVIL" for 2497). Reported by main().
ROMAN_REPAIRS = []


def _roman_strict(s):
    """Value of a clean roman token, or None if the value sequence is
    invalid (a rise is only allowed across a subtractive pair)."""
    if not s or any(c not in ROMAN for c in s):
        return None
    vals = [ROMAN[c] for c in s]
    for a, b in zip(vals, vals[1:]):
        if b > a and (a, b) not in ((1, 5), (1, 10), (10, 50),
                                   (10, 100), (100, 500), (100, 1000)):
            return None
    total, prev = 0, 0
    for n in reversed(vals):
        total += -n if n < prev else n
        prev = max(prev, n)
    return total if 1 <= total <= 2600 else None


def roman_to_int(s):
    # OCR confusions in roman numerals: y->v, j->i, t->i, u->i, r->i;
    # stray apostrophes inside the token ("xv'i" for xvi)
    s = s.lower().replace("y", "v").replace("j", "i").replace("t", "i")
    s = s.replace("u", "i").replace("r", "i").replace("'", "")
    v = _roman_strict(s)
    if v is not None:
        return v
    # Repair: an 'i' misread as 'l' ("il" for "ii", "CXXXVL" for
    # "CXXXVI", "MMCCCCXCVIL" for 2497, "MMDXXXIL" for 2532).
    # Replacement first (the stroke is there, just misread); deletion
    # of a single 'l' second (a stray mark). Sequence context confirms
    # replacement in every verified case (2497/2498, 2532/2533,
    # CXXXVI=136 between 135 and 140).
    if "l" in s:
        v2 = _roman_strict(s.replace("l", "i"))
        if v2 is not None:
            ROMAN_REPAIRS.append((s, v2, "l->i"))
            return v2
        for k, ch in enumerate(s):
            if ch == "l":
                v3 = _roman_strict(s[:k] + s[k + 1:])
                if v3 is not None:
                    ROMAN_REPAIRS.append((s, v3, "drop-l"))
                    return v3
    return None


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


def levenshtein(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (0 if ca == cb else 1))
        prev = cur
    return prev[-1]


def resolve_book(tok, section_book, warnings, vol, num):
    """Resolve a text-line book token to a canonical book name.

    Exact map hit first; then OCR-normalized (y->v, j->i, 0->o); then
    edit distance <= 2; then the current section book (the printer's
    book header just before the discourse, reliable for garbled tokens
    like "iviark" for Mark). Returns (book, method) or (None, None)."""
    t = re.sub(r"[^a-z0-9 ]", "", tok.lower())
    t = re.sub(r"\s+", " ", t).strip()
    book = BOOK_TOKENS.get(t)
    if book:
        return book, "exact"
    t2 = t.replace("y", "v").replace("j", "i").replace("0", "o")
    book = BOOK_TOKENS.get(t2)
    if book:
        warnings.append(f"vol {vol} disc {num}: book token '{tok}' "
                        f"resolved by OCR-normalization to {book}")
        return book, "normalized"
    best, bestd = None, 99
    tied = []
    for key, val in BOOK_TOKENS.items():
        d = levenshtein(t, key)
        if d < bestd:
            best, bestd, tied = val, d, [val]
        elif d == bestd and val not in tied:
            tied.append(val)
    if bestd <= 2 and best is not None:
        # A short token fuzzy-matches too easily ("Sam" is distance 1
        # from "Lam" for Lamentations, but the discourse is 2 Samuel),
        # and a tie is a coin flip ("Zeeh" is distance 1 from both
        # "Zech" and "Zeph"): in those cases the printer's section book
        # is more reliable than the edit distance. A strong fuzzy match
        # (distance 1, longer token, no tie) still wins.
        tok_len = len(t.replace(" ", ""))
        weak = bestd == 2 or tok_len <= 3 or len(tied) > 1
        if section_book is not None and weak:
            if section_book != best:
                warnings.append(f"vol {vol} disc {num}: book token "
                                f"'{tok}' fuzzy-matched {best} (distance "
                                f"{bestd}) but section book is "
                                f"{section_book}; using section book")
            return section_book, "section"
        warnings.append(f"vol {vol} disc {num}: book token '{tok}' "
                        f"fuzzy-matched to {best} (distance {bestd})")
        return best, "fuzzy"
    if section_book is not None:
        warnings.append(f"vol {vol} disc {num}: book token '{tok}' "
                        f"unresolved; using section book {section_book}")
        return section_book, "section"
    return None, None


def ref_valid(ref):
    book, sc, sv, ec, ev = ref
    maxch = CHAPTERS.get(book)
    if maxch is None or not (1 <= sc <= maxch) or not (1 <= ec <= maxch):
        return False
    if sc > ec:
        return False
    if sc == ec and ev != 0 and sv != 0 and sv > ev:
        return False
    return True


def numeral_candidates(s):
    """(strict_value, {plausible values}) for a numeral-like line.

    A token that is a valid roman numeral in its own right may still be
    a misread of a smaller one ("XL" is 40, but in sequence it is often
    "XI" = 11 with an 'i' misread as 'l'; "MCCCCXLL" is 1490 strictly,
    but 1441 with the last 'l' read as 'i'). The set holds the strict
    value plus every repair that validates: replace-all 'l'->'i', and
    each single 'l'->'i' replacement. The caller picks by sequence
    context (the value equalling the next expected number wins)."""
    t = s.strip().strip(" \t\"'“”‘’*·•■<>").rstrip(".")
    if not t or len(t) > 16 or " " in t or any(c.isdigit() for c in t):
        return (None, set())
    if any(c not in "IVXLCDMivxlcdmyYjJtTuUrR" for c in t):
        return (None, set())
    norm = t.lower().replace("y", "v").replace("j", "i").replace("t", "i")
    norm = norm.replace("u", "i").replace("r", "i").replace("'", "")
    vals = set()
    strict = _roman_strict(norm)
    if strict is not None:
        vals.add(strict)
    if "l" in norm:
        v2 = _roman_strict(norm.replace("l", "i"))
        if v2 is not None:
            vals.add(v2)
        for k, ch in enumerate(norm):
            if ch == "l":
                v3 = _roman_strict(norm[:k] + "i" + norm[k + 1:])
                if v3 is not None:
                    vals.add(v3)
                # an X misread as L ("CCCLXX" for 370 read as "CCCLL")
                v4 = _roman_strict(norm[:k] + "x" + norm[k + 1:])
                if v4 is not None:
                    vals.add(v4)
                # two X's merged into one L ("CCCLXX" -> "CCCLL")
                v5 = _roman_strict(norm[:k] + "xx" + norm[k + 1:])
                if v5 is not None:
                    vals.add(v5)
    return (strict, vals)


def numeral_value(s):
    """Value of a bare numeral line, or None. Prefers the strict value;
    uses an 'l'->'i' repair only when the strict parse fails."""
    strict, vals = numeral_candidates(s)
    if strict is not None:
        return strict
    return min(vals) if vals else None


# A text line: book token + roman chapter + verse spec + quote.
# The book group is GREEDY (longest token first): a lazy group lets the
# chapter group eat the book word's last letter, e.g. "1 Sam. ii. I-10."
# as book "1 Sa" + chapter "m" (1000) + verse "ii" (11), and "Exod.
# iii, 14." as book "Exo" + chapter "d" (500) + verse "iii" (111).
# The verse spec may start with an OCR'd 1 ("I — 4" = 1-4, "l6" = 16,
# "II, 12" = 11, 12, "xii. I." = verse 1); the I-run must be followed
# by a digit/comma/space/dash/period so prose ("It was...") can't match.
TEXTLINE = re.compile(
    r"""^\s*[\.\,\*\^"'\(\[\]]*\s*((?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,12})\s*[,.;]?\s*
        ([ivxlcdmIVXLCDMyYjJtTuUrR0-9']+)\s*[,.;]?\s*
        ((?:\d|[Iil\|]+(?=[\d,\s\-–—.]))[\d,\s\-–—Iil\|]*)""", re.X)

# Loose text-line shape, used only to LOCATE a discourse start near a
# bracket when the ref itself is too garbled to parse ("Ps. H. 5." for
# Ps. li. 5, "Lev. xxiv. J) - 9." for Lev. 24:5-9). The ref for such a
# row comes from the bracket, never from this pattern.
LOOSE_TEXTLINE = re.compile(
    r"""^\s*[\.\,\*\^"'\(\[\]]*\s*(?:[123]\s+)?[A-Za-z][A-Za-z\.']{1,12}\s*[,.;]?\s*
        [A-Za-z0-9'H]{1,6}\s*[,.;]?\s*[\d,\s\-–—Iil\|HQqJj!\)]{1,12}""", re.X)

# A second chapter after the verse spec: "Col. iii. 18. — iv. 1."
MULTI_CHAP = re.compile(
    r"^\s*[-–—]\s*([ivxlcdmIVXLCDMyYjJtTuUrR']+)\s*\.?\s*(\d+)")


def parse_verse_spec(spec):
    """Parse a verse spec into a list of verse numbers.

    Digits split by a space with no comma or dash between them are ONE
    number ("3 1" = 31, "20, 2 1" = 20 and 21); a comma or dash separates
    numbers. Verse numbers OCR'd with 1 as I/i/l are converted (an I-run
    bounded by non-letters is that many 1s: "I — 4" = 1-4, "II, 12" =
    11, 12). A trailing "L" after a digit is a misread 1 ("2L" = 21)."""
    spec = spec.replace("\\", "")
    spec = re.sub(r"(?<![A-Za-z])[Iil\|]+(?![A-Za-z])",
                  lambda m: "1" * len(m.group(0)), spec)
    spec = re.sub(r"(?<=\d)[Ll](?![A-Za-z])", "1", spec)
    nums = []
    for chunk in re.split(r"[,–—-]+", spec):
        digits = "".join(re.findall(r"\d", chunk))
        if digits:
            nums.append(int(digits))
    return nums


def _split_merged_book(tok):
    """A book+chapter token with no space ("Johnxiv.", "Lukevii.",
    "Ps.cxxxvi.", "Cokiii.", "IJohniii."): split off a trailing
    roman-numeral chapter, resolving the prefix as the book.
    Returns (book, chapter, suffix_string) or None. Two passes:
    exact/normalized prefix first (so "Ps"+"cxxxvi"=136 wins over a
    fuzzy "Psc"), then fuzzy (distance <= 1) for a garbled prefix
    ("Cok"->"Col")."""
    t = re.sub(r"[^A-Za-z]", "", tok)
    if len(t) < 4:
        return None

    def _prefix_book(p):
        book = norm_book_token(p)
        if book is not None:
            return book
        low = p.lower()
        for rn, dig in (("iii", "3"), ("ii", "2"), ("i", "1")):
            if low.startswith(rn):
                book = norm_book_token(dig + " " + low[len(rn):])
                if book is not None:
                    return book
        return None

    def _suffix_val(s):
        n = (s.lower().replace("y", "v").replace("j", "i")
             .replace("t", "i").replace("u", "i").replace("r", "i"))
        return _roman_strict(n)

    for fuzzy in (False, True):
        for k in range(len(t) - 1, 1, -1):
            prefix, suffix = t[:k], t[k:]
            if len(suffix) > 7:
                continue
            ch = _suffix_val(suffix)
            if ch is None:
                continue
            book = _prefix_book(prefix)
            if book is None and fuzzy and len(prefix) >= 3:
                low = prefix.lower()
                best, bestd = None, 99
                for key, val in BOOK_TOKENS.items():
                    d = levenshtein(low, key)
                    if d < bestd:
                        best, bestd = val, d
                if bestd <= 1:
                    book = best
            if book is not None and ch <= CHAPTERS[book]:
                return book, ch, suffix
    return None


def _merged_rewrite(s):
    """If the line starts with a merged book+chapter token
    ("Johnxiv. 21.", "IJohniii. 3.", "Ps.cxxxvi. 26."), rewrite it
    with a space ("John xiv. 21.") so the normal text-line regex
    parses the book, chapter and verses correctly. Returns the
    rewritten line, or None. (Splitting the token after the regex has
    run does not work: the regex backtracks and splits the verse
    number itself, "38" becoming chapter "3" + verse "8".)"""
    m = re.match(r"^\s*[\.,\*\^\"'\(\[\]]*\s*([A-Za-z][A-Za-z\.']+)\s+(.*)$",
                 s)
    if not m:
        return None
    tok, rest = m.group(1), m.group(2)
    if not re.match(r"[\dIil\|]", rest):
        return None
    sp = _split_merged_book(tok)
    if sp is None:
        return None
    book, _ch, suffix = sp
    return f"{book} {suffix}. {rest}"


def textline_ref(s, _rewritten=False):
    """-> (book_token, chapter, start_verse, end_verse, end_chapter,
    verse_has_digits) or None.

    end_chapter == chapter unless a second chapter follows the verse
    spec ("Col. iii. 18. — iv. 1."). verse_has_digits tells whether the
    verse numbers came from real digits (a bare I-run like the quote's
    opening "I have no greater joy" is not a verse number)."""
    s = s.replace("\\", "")
    # A merged book+chapter token at the head of the line: rewrite it
    # with a space first, then parse normally. One rewrite only
    # (_rewritten): the rewritten line is a normal line and must not
    # be rewritten again.
    if not _rewritten:
        rw = _merged_rewrite(s)
        if rw is not None:
            r = textline_ref(rw, _rewritten=True)
            if r is not None:
                return r
    m = TEXTLINE.match(s)
    if not m:
        return None
    chap_tok = m.group(2)
    if chap_tok.isdigit():
        ch = int(chap_tok)
    else:
        ch = roman_to_int(chap_tok)
    if ch is None:
        return None
    has_digits = bool(re.search(r"\d", m.group(3)))
    # Guard against prose false matches: a line like "wept till they
    # could weep no more" parses as book "wept" + chapter "til" + verse
    # "l". Accept only if the book token resolves exactly/normalized
    # (a real text line) or the verse spec has real digits (a real ref
    # with a garbled book). A bare I-run verse ("3 John, 4. I have...")
    # is accepted on the exact book.
    if not has_digits and norm_book_token(m.group(1)) is None:
        return None
    nums = parse_verse_spec(m.group(3))
    if not nums:
        return None
    # A verse range split by OCR junk ("Ezek. xviii. 2.\") - 30."):
    # the verse group stops at the first ".", losing the end verse.
    # If the remainder starts with junk then a dash and a number,
    # take it as the end verse.
    if len(nums) == 1:
        rest = s[m.end():]
        mm = re.match(r"^[\s\.,;\)\"'\*]*[—\-–]\s*(\d+)", rest)
        if mm and int(mm.group(1)) > nums[0]:
            nums = [nums[0], int(mm.group(1))]
    end_ch = ch
    rest = s[m.end():]
    mm = MULTI_CHAP.match(rest)
    if mm:
        ch2 = roman_to_int(mm.group(1))
        if ch2 is not None:
            end_ch = ch2
            return (m.group(1), ch, nums[0], int(mm.group(2)), end_ch,
                    has_digits)
    return (m.group(1), ch, nums[0], nums[-1], end_ch, has_digits)


RUN_HDR = re.compile(
    r"^\s*\d+\s+[A-Z].*\[\d+\.?\s*$|^\s*\d+\.?\]\s+.*$|"
    r"^\s*VOL\.\s+[IVXLCDM]+\.?\s*[A-Z]?\s*$|^\s*\d+\s*$")


def looks_like_title(s):
    t = s.strip()
    if not t or len(t) > 80:
        return False
    if not re.search(r"[A-Za-z]", t):
        return False
    if RUN_HDR.match(t):
        return False
    if t[0] in "*^":
        return False
    # an outline sub-point ("I. The reason of its appointment -",
    # "1. His own glory -") is not a discourse title
    if re.match(r"^(\d+|[IVXLCDMivxlcdm]+)\.\s+\S", t):
        return False
    # a footnote ref line ("* Gen. viii. 20 - 22.") is not a title
    if re.match(r"^[\*\^\"']?\s*(?:[123]\s+)?[A-Za-z]{2,}\.?\s+[ivxlcdm]+\.?\s+\d",
                t, re.I):
        return False
    return True


def _is_caps_title(s):
    """A (garbled) all-caps outline title line, e.g. 'EQUIT7 OF GOD IX
    HIS JUDGMENTS.': mostly uppercase letters, several words, ends
    with a period. Keeps such a line from being taken as the
    discourse's text line in the primary scan (it parses as book
    "EQUI", chapter "T", verse "7")."""
    t = s.strip()
    words = t.split()
    if len(words) < 4 or not t.endswith("."):
        return False
    letters = [c for c in t if c.isalpha()]
    if not letters:
        return False
    up = sum(1 for c in letters if c.isupper())
    return up >= 0.8 * len(letters)


def next_nonblank(lines, i):
    while i < len(lines) and not lines[i].strip():
        i += 1
    return i


SMALL_WORDS = {"a", "an", "the", "and", "or", "of", "to", "in", "on", "for",
               "by", "with", "from", "at", "as", "but", "nor"}


def norm_title(raw):
    """Collapse whitespace, strip trailing period, title-case."""
    t = re.sub(r"\s+", " ", raw).strip().rstrip(".").strip()
    t = re.sub(r"[\s\*\"'·•]+$", "", t)
    words = t.split(" ")
    out = []
    for k, w in enumerate(words):
        if not w:
            continue
        # hyphenated words: title-case each part
        parts = w.split("-")
        done = []
        for p in parts:
            low = p.lower()
            if k not in (0, len(words) - 1) and low in SMALL_WORDS and "'" not in p:
                done.append(low)
            else:
                done.append(p[:1].upper() + p[1:].lower() if p else p)
        out.append("-".join(done))
    title = " ".join(out)
    return title


# ---------------------------------------------------------------- clean text

RUNNING = [
    re.compile(r"^\s*\d+\s+.*\[\d+\.?\s*$"),        # right-page header
    re.compile(r"^\s*\d+\.?\]\s+.*$"),              # left-page header
    re.compile(r"^\s*\d+\.\d+\s+[A-Z][A-Z\s,.'\-]{2,}\.?\s+\d+\s*$"),
    re.compile(r"^\s*VOL\.\s+[IVXLCDM]+\.?\s*[A-Z]?\s*$"),  # "VOL. I. B"
    re.compile(r"^\s*\d+\s*$"),                    # bare page number
]
LIB_JUNK = re.compile(
    r"DATE\s+DUE|GAYLORD|PRINTED\s+IN\s+U\.?S\.?A\.?|PRINCETON|"
    r"^\s*1012\s+01231|FOR\s+USE\s+IN\s+LIBRARY|THEOLOGICAL\s+SEMINARY|"
    r"^\s*012\s+01231",
    re.I)


def is_section_header(s):
    t = s.strip().rstrip(".").strip()
    return t.upper() in SECTION_BOOKS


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
        if is_section_header(s):
            continue
        # Angle brackets are OCR artifacts in this corpus (footnote
        # italic markers "<i", "<j>", garbled Greek), never meaningful
        # text; strip them so no tag-like fragment survives.
        s = s.replace("<", "").replace(">", "")
        out.append(s.strip())
    while out and (not out[-1].strip() or LIB_JUNK.search(out[-1])
                   or out[-1].strip().upper() in ("DATE", "DUE", "GAYLORD")):
        out.pop()
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


# ---------------------------------------------------------------- volume parse

def section_book_at(lines, idx):
    """The current section book just before line idx (scan backwards for
    the nearest standalone book-name header)."""
    for j in range(idx - 1, max(-1, idx - 400), -1):
        if is_section_header(lines[j]):
            return SECTION_BOOKS[lines[j].strip().rstrip(".").strip().upper()]
    return None


def parse_volume(vol, warnings):
    fn = (f"horaehomileticae{vol:02d}sime_djvu.txt" if vol != 14
          else "horaehomiletica14sime_djvu.txt")
    lines = (RAW_DIR / fn).read_text(encoding="utf-8", errors="replace").splitlines()
    F, L = EXPECTED[vol]
    found = {}  # num -> dict(numeral_line, title_line, text_line, title, ref, method)
    # Sequential scan: the discourses are numbered consecutively and
    # their numeral lines appear in increasing line order. A numeral
    # token that is a valid roman numeral in its own right may still be
    # a misread of a smaller one ("XL" for "XI" = 11, "LX" for "IX" =
    # 9): the value that fits the sequence wins. A numeral line whose
    # value is behind the sequence (a contents entry, an outline point,
    # a misread) is skipped, never allowed to hijack a later discourse
    # number and create a negative text span.
    last_found = F - 1
    for i, l in enumerate(lines):
        strict, vals = numeral_candidates(l)
        if not vals:
            continue
        expected = last_found + 1
        v = None
        if expected in vals:
            v = expected
        elif strict is not None and last_found < strict <= L:
            v = strict
        else:
            ahead = [x for x in vals if last_found < x <= L]
            if ahead:
                v = min(ahead)
        if v is None or v in found:
            continue
        j = next_nonblank(lines, i + 1)
        if j >= len(lines):
            continue
        ref = textline_ref(lines[j])
        if ref is not None and not (norm_book_token(ref[0]) is None
                                    and _is_caps_title(lines[j])):
            found[v] = {"num_line": i, "title_line": None, "text_line": j,
                        "title": "", "ref": ref, "method": "primary-notitle"}
            last_found = v
            continue
        if not looks_like_title(lines[j]):
            continue
        title = re.sub(r"\s+", " ", lines[j].strip())
        k = next_nonblank(lines, j + 1)
        if k < len(lines):
            ref = textline_ref(lines[k])
            if ref is not None:
                found[v] = {"num_line": i, "title_line": j, "text_line": k,
                            "title": title, "ref": ref, "method": "primary"}
                last_found = v
                continue
            if looks_like_title(lines[k]):
                title2 = re.sub(r"\s+", " ", lines[k].strip())
                k2 = next_nonblank(lines, k + 1)
                if k2 < len(lines):
                    ref = textline_ref(lines[k2])
                    if ref is not None:
                        found[v] = {"num_line": i, "title_line": j,
                                    "text_line": k2,
                                    "title": title + " " + title2,
                                    "ref": ref, "method": "primary-wrapped"}
                        last_found = v
    return lines, found


BRACKET_RE = re.compile(
    r"^\s*\d+\s+((?:[123]\s+)?[A-Za-z][A-Za-z\.']*?)\s*,\s*"
    r"([ivxlcdmIVXLCDMyYjJtTuUrR0-9']+)\s*\.?\s*([\d,\s\-–—Iil\|QqOoSsBbGgZzJj!\)]*)")
LEFT_HDR_RE = re.compile(r"^\s*(\d+)\.?\]\s+(.+?)\s+\d+\s*$")

# Single-letter digit misreads in verse specs (only used when the spec
# has no digits at all: "Q" for 9, "J" for 5, "!" for 9, "O" for 9).
VERSE_LETTER_DIGITS = {"Q": 9, "q": 9, "O": 9, "o": 9, "J": 5, "j": 5,
                       "S": 5, "s": 5, "B": 8, "b": 8, "G": 6, "g": 6,
                       "Z": 2, "z": 2, "!": 9}


def bracket_ref(line):
    """Parse a right-page running header '88 GENESIS, XII. 1-4. [14.'
    -> (book, chapter, first_verse, last_verse, verse_has_digits) with
    the book already canonical (None if unresolvable) and the chapter
    repaired: a chapter token whose strict value exceeds the book's max
    chapter is a misread, e.g. 'XL' (40) for 'XI' (11) in Luke (max 24)
    and John (max 21). Verses are None when the OCR garbles them beyond
    repair ('ig' for 19); a single garbled letter is mapped (Q->9,
    J->5). verse_has_digits tells whether the verses came from real
    digits (a bare I-run like the 'I' of a garbled '16' is not)."""
    m = BRACKET_RE.match(line.replace("\\", ""))
    if not m:
        return None
    book = norm_book_token(m.group(1))
    if book is None:
        return None
    # chapter: an all-'1' token is roman I's read as digits ("11" for
    # "II" = 2, as in "ACTS, 11.36." for Acts 2:36); otherwise an Arabic
    # token is used as-is. A roman token uses the strict value if it
    # fits the book, else the largest repair candidate that does ("XL"
    # 40 -> "XI" 11 in Luke/John).
    chap_tok = m.group(2)
    if chap_tok.isdigit():
        if set(chap_tok) == {"1"}:
            ch = len(chap_tok)
        else:
            ch = int(chap_tok)
    else:
        _s, vals = numeral_candidates(chap_tok)
        maxch = CHAPTERS[book]
        ch = None
        if _s is not None and _s <= maxch:
            ch = _s
        else:
            fitting = [x for x in vals if x <= maxch]
            if fitting:
                ch = max(fitting)
    if ch is None:
        return None
    spec = re.sub(r"(?<![A-Za-z])[Iil\|]+(?![A-Za-z])",
                  lambda mm: "1" * len(mm.group(0)), m.group(3))
    has_digits = bool(re.search(r"\d", m.group(3)))
    nums = [int(x) for x in re.findall(r"\d+", spec)]
    if not nums:
        # a single garbled letter as the verse ("Q" for 9, "J" for 5)
        letters = [c for c in m.group(3) if c in VERSE_LETTER_DIGITS]
        if letters:
            nums = [VERSE_LETTER_DIGITS[letters[0]]]
    bv1 = nums[0] if nums else None
    bv2 = nums[-1] if nums else None
    # A single-chapter book prints the verse where the chapter would
    # go ("PHILEMON, 7." is Philemon verse 7, not chapter 7): the
    # "chapter" is the first verse, the verse spec (if any) the last.
    if CHAPTERS[book] == 1 and ch > 1:
        bv1, bv2 = ch, bv2 if bv2 is not None else ch
        ch = 1
    return (book, ch, bv1, bv2, has_digits)


def gap_fill(vol, lines, found, warnings):
    """Fill missing discourse numbers in [F, L] by searching the span
    between neighbouring found discourses, anchored on the running-header
    bracket [N. and cross-checked against its ref."""
    F, L = EXPECTED[vol]
    # Working set: primary discourses plus each gap as it is filled, so
    # consecutive gaps search the span after the just-filled discourse
    # instead of all re-finding the same first pair in one shared span.
    work = dict(found)
    work_nums = sorted(work)
    filled = {}
    for g in range(F, L + 1):
        if g in work:
            continue
        prev = max([n for n in work_nums if n < g], default=None)
        nxt = min([n for n in work_nums if n > g], default=None)
        a = work[prev]["num_line"] if prev is not None else 0
        b = work[nxt]["num_line"] if nxt is not None else len(lines)
        # the search starts AFTER the previous discourse's text line:
        # starting at its numeral line re-finds the previous discourse
        # itself (its title + text line are the first pair in the span)
        a2 = work[prev]["text_line"] + 1 if prev is not None else a
        # first bracket [g. in the span (right-page header)
        br_idx, br_ref = None, None
        for i in range(a2, b):
            if re.search(rf"\[{g}\.", lines[i]):
                br_idx = i
                br_ref = bracket_ref(lines[i])
                break
        # The bracket sits at the top of the page; the discourse start
        # (numeral, title, text line) is right around it, usually just
        # after it. Search [br-15, br+60]; the widened fallback is the
        # whole span after the previous discourse's text line.
        if br_idx is not None:
            lo = max(a2, br_idx - 15)
            hi = min(b, br_idx + 60)
        else:
            lo, hi = a2, b
        br_book = None
        if br_ref is not None:
            br_book = br_ref[0]
        # A candidate must (1) resolve to a book, (2) have a chapter
        # within that book, and (3) agree with the bracket's book and
        # chapter when the bracket parses. A footnote ref inside the
        # previous discourse's body fails (1) or (2) or (3) and is
        # skipped; the search continues for the real discourse start.
        def acceptable(i, ref):
            section = section_book_at(lines, i)
            book, _m = resolve_book(ref[0], section, [], vol, g)
            if book is None:
                return None
            if ref[1] > CHAPTERS[book] or ref[4] > CHAPTERS[book]:
                return None
            if br_book is not None and book != br_book:
                return None
            if br_ref is not None and br_ref[1] is not None \
                    and ref[1] != br_ref[1]:
                return None
            return book
        cand = None
        for i in range(lo, hi):
            ref = textline_ref(lines[i])
            if ref is None:
                continue
            j = i - 1
            while j >= lo and not lines[j].strip():
                j -= 1
            if j < lo:
                continue
            if not looks_like_title(lines[j]):
                continue
            if acceptable(i, ref) is None:
                continue
            cand = (i, j, ref)
            break
        if cand is None:
            # widen: whole span after the previous discourse's text line,
            # first acceptable (title, text-line) pair
            for i in range(a2, b):
                ref = textline_ref(lines[i])
                if ref is None:
                    continue
                j = i - 1
                while j >= a2 and not lines[j].strip():
                    j -= 1
                if j < a2 or not looks_like_title(lines[j]):
                    continue
                if acceptable(i, ref) is None:
                    continue
                cand = (i, j, ref)
                break
        if cand is None and br_ref is not None and br_idx is not None:
            # Bracket fallback: the text line itself is too garbled to
            # parse ("Ps. H. 5." for Ps. li. 5, "Lev. xxiv. J) - 9." for
            # Lev. 24:5-9, "Hos. xiv. !)." for Hos. 14:9), but the
            # running-header bracket gives the ref. Find the start
            # (numeral line, or a title + loose text line) near it.
            blo, bhi = max(a2, br_idx - 160), min(b, br_idx + 10)
            bbook, bch, bv1, bv2, _hd = br_ref
            fb = None
            for i in range(blo, bhi):
                _s, _vals = numeral_candidates(lines[i])
                if g in _vals:
                    j = next_nonblank(lines, i + 1)
                    title = ""
                    tstart = i
                    if j < len(lines) and looks_like_title(lines[j]):
                        title = re.sub(r"\s+", " ", lines[j].strip())
                        tstart = j
                    fb = (i, tstart, title)
                    break
            if fb is None:
                for i in range(blo, bhi):
                    if not LOOSE_TEXTLINE.match(lines[i]):
                        continue
                    j = i - 1
                    while j >= blo and not lines[j].strip():
                        j -= 1
                    if j < blo or not looks_like_title(lines[j]):
                        continue
                    fb = (None, j, re.sub(r"\s+", " ",
                                           lines[j].strip()))
                    break
            if fb is not None:
                num_line, tstart, title = fb
                if bv1 is None:
                    k = next_nonblank(lines, tstart + 1)
                    r2 = textline_ref(lines[k]) if k < len(lines) else None
                    if r2 is not None:
                        bv1, bv2 = r2[2], r2[3]
                if bv1 is None:
                    warnings.append(f"vol {vol} disc {g}: bracket "
                                    f"fallback used but verses unreadable; "
                                    f"keyed to whole chapter {bbook} {bch}")
                    bv1, bv2 = 0, 0
                filled[g] = {"num_line": (num_line if num_line is not None
                                          else tstart),
                             "title_line": tstart, "text_line": tstart,
                             "title": title,
                             "ref": (bbook, bch, bv1, bv2, bch, True),
                             "method": "gapfill-bracket-ref",
                             "book_canonical": True}
                work[g] = filled[g]
                work_nums.append(g)
                work_nums.sort()
                warnings.append(f"vol {vol} disc {g}: gap-filled via "
                                f"bracket ref {bbook} {bch}:{bv1}-{bv2} "
                                f"(start line {tstart+1})")
                continue
        if cand is None:
            warnings.append(f"vol {vol} disc {g}: UNRECOVERED - no "
                            f"acceptable (title, text-line) pair in span "
                            f"lines {a2+1}-{b}")
            continue
        i, j, ref = cand
        title = re.sub(r"\s+", " ", lines[j].strip())
        method = "gapfill-bracket" if br_ref is not None else "gapfill"
        # the numeral line may be present but garbled; record the line
        # just above the title as the start if it looks like a numeral
        num_line = None
        k = j - 1
        while k >= a2 and not lines[k].strip():
            k -= 1
        if k >= a2:
            _s, _vals = numeral_candidates(lines[k])
            if g in _vals:
                num_line = k
        filled[g] = {"num_line": num_line if num_line is not None else j,
                     "title_line": j, "text_line": i,
                     "title": title, "ref": ref, "method": method}
        work[g] = filled[g]
        work_nums.append(g)
        work_nums.sort()
        warnings.append(f"vol {vol} disc {g}: gap-filled via {method} "
                        f"(title line {j+1}, text line {i+1})")
    return filled


END_MARKERS = [
    re.compile(r"END\s+OF\s+VOL", re.I),
    re.compile(r"CLAUDE", re.I),
    re.compile(r"GENERAL\s+INDEX", re.I),
    re.compile(r"LITURGICAL\s+INDEX", re.I),
    re.compile(r"ANALYTICAL\s+INDEX", re.I),
    re.compile(r"INDEX\s+TO\s+SERMONS", re.I),
]


def body_end(lines, last_num_line):
    """First end-marker line after the last discourse's numeral, or EOF."""
    for i in range(last_num_line, len(lines)):
        s = lines[i]
        if any(p.search(s) for p in END_MARKERS):
            return i
    return len(lines)


def main():
    warnings = []
    all_rows = []  # (vol, num, book, sc, sv, ec, ev, title, text)
    per_vol = {}
    for vol in range(1, 22):
        lines, found = parse_volume(vol, warnings)
        filled = gap_fill(vol, lines, found, warnings)
        found.update(filled)
        F, L = EXPECTED[vol]
        missing = [n for n in range(F, L + 1) if n not in found]
        per_vol[vol] = (len(found), F, L, missing)
        print(f"vol {vol}: {len(found)}/{L-F+1} "
              f"missing={missing}", flush=True)
        nums = sorted(found)
        if not nums:
            warnings.append(f"vol {vol}: no discourses found at all")
            continue
        end = body_end(lines, found[nums[-1]]["num_line"])
        for k, n in enumerate(nums):
            d = found[n]
            start_line = (d["title_line"] if d["title_line"] is not None
                          else d["text_line"])
            next_line = (found[nums[k + 1]]["num_line"]
                         if k + 1 < len(nums) else end)
            # the next discourse's numeral line may be garbled; if the
            # next found discourse has no numeral line, its title line
            # bounds this one
            if k + 1 < len(nums):
                nxt = found[nums[k + 1]]
                next_line = (nxt["num_line"] if nxt["num_line"] is not None
                             else nxt["title_line"])
            book_tok, ch, sv, ev, ech, has_digits = d["ref"]
            if d.get("book_canonical"):
                # bracket fallback: the book is already canonical
                book, method = book_tok, "bracket"
            else:
                section = section_book_at(lines, d["text_line"])
                book, method = resolve_book(book_tok, section, warnings,
                                            vol, n)
            if book is None:
                warnings.append(f"vol {vol} disc {n}: book token "
                                f"'{book_tok}' unresolvable; SKIPPED")
                continue
            # Single-chapter books (Obadiah, Philemon, Jude, 2/3 John)
            # print the verse where the chapter would go: "Jude 24, 25."
            # is chapter 1, verses 24-25. A bare I-run is the quote's
            # opening word, not a verse ("3 John, 4. I have no greater
            # joy" is verse 4, not verses 4 and 1). The chapter value
            # must be a plausible verse number (no chapter has more
            # than 176 verses): a backtrack artifact like "Philem. 7."
            # parsed as book "Phile" + chapter "m" (1000) must NOT be
            # read as verse 1000; it falls through to the bracket
            # fallback below, which gives the true Philemon 1:7.
            if CHAPTERS[book] == 1 and 1 < ch <= 176:
                ev = ev if has_digits else ch
                sv, ch, ech = ch, 1, 1
                warnings.append(f"vol {vol} disc {n}: single-chapter "
                                f"book {book}: ref read as ch 1, "
                                f"verses {sv}-{ev}")
            # A verse list that runs backwards is an OCR misread of the
            # last number ("Gen. xxiii. 17, 13." for 17-19, "Gen. xlv.
            # 27, 2S." for 27-28): collapse to the lead verse.
            if ch == ech and ev != 0 and sv > ev:
                warnings.append(f"vol {vol} disc {n}: reversed verse "
                                f"range {sv}-{ev} in {book} {ch}; "
                                f"collapsed to verse {sv}")
                ev = sv
            ref = (book, ch, sv, ech, ev)
            if not ref_valid(ref) and (ch > CHAPTERS[book]
                                       or ech > CHAPTERS[book]):
                # The text-line chapter is a misread ("li" for "ii" = 2
                # reads as 51, "xlv" for "xiv" = 14 reads as 45, "Johnx"
                # for John x = 10 reads as chapter 27): the running
                # header bracket in this discourse's span gives the true
                # ref, so use it.
                # The bracket sits at the top of the page that holds the
                # discourse start, so it can be a few dozen lines before
                # the title line; search from 60 lines above the start.
                br = None
                for i in range(max(0, start_line - 60), next_line):
                    if re.search(rf"\[{n}\.", lines[i]):
                        br = bracket_ref(lines[i])
                        if br is not None:
                            break
                if br is not None:
                    bbook, bch, bv1, bv2, bhd = br
                    # Verses: the bracket's when they came from real
                    # digits; else the text line's when sane (the
                    # bracket's "I(i" for John 17:16 parses to verse 1,
                    # while the text line has the true 16).
                    if not bhd or bv1 is None:
                        if sv >= 1 and ev != 0 and sv <= ev:
                            bv1, bv2 = sv, ev
                        elif bv1 is None:
                            bv1, bv2 = 0, 0
                    bref = (bbook, bch, bv1, bch, bv2)
                    if ref_valid(bref):
                        warnings.append(f"vol {vol} disc {n}: text-line "
                                        f"ref {ref} invalid; replaced by "
                                        f"bracket ref {bref}")
                        book, ch, sv, ech, ev = (bbook, bch,
                                                  bref[2], bch, bref[4])
                        ref = (book, ch, sv, ech, ev)
            if not ref_valid(ref):
                warnings.append(f"vol {vol} disc {n}: ref {ref} fails "
                                f"validity (book {book_tok}, ch {ch}, "
                                f"verses {sv}-{ev}); kept anyway")
            title = norm_title(d["title"]) if d["title"] else ""
            text = clean_text(lines[start_line:next_line])
            if not text:
                warnings.append(f"vol {vol} disc {n}: empty text")
            if not title:
                # A "primary-notitle" row has no title line between the
                # numeral and the text line, but the outline title may
                # still sit inside the text (e.g. "* THE CHRISTIAN
                # WALKING BY FAITH."): take the first title-like line
                # from the cleaned text.
                for ln in text.splitlines()[:8]:
                    t = ln.strip().lstrip("*^ ")
                    # skip a bare numeral line ("MMXVIII.") left at the
                    # head of the text; the real title follows it
                    if re.fullmatch(r"[IVXLCDMivxlcdm' ]+\.?", t):
                        continue
                    if (len(t) >= 8 and len(t) <= 80 and t.endswith(".")
                            and sum(c.isupper() for c in t) >= 0.6 * max(1, sum(c.isalpha() for c in t))
                            and not is_section_header(t)
                            and not any(p.match(t) for p in RUNNING)):
                        title = norm_title(t)
                        warnings.append(f"vol {vol} disc {n}: title "
                                        f"taken from text line: {title!r}")
                        break
            if not title:
                # The title line itself is missing from the OCR, but the
                # left-page running header carries it ("557.] A PATTERN
                # FOR NATIONAL HUMILIATION. 51"): recover it from the raw
                # span.
                for ln in lines[start_line:next_line]:
                    m = re.match(rf"^\s*\W*{n}\.\]\s+(.+?)\s+\d+\s*$",
                                 ln)
                    if m:
                        t = m.group(1).strip()
                        if len(t) >= 8 and len(t) <= 80:
                            title = norm_title(t)
                            warnings.append(f"vol {vol} disc {n}: title "
                                            f"recovered from running "
                                            f"header: {title!r}")
                        break
            all_rows.append((vol, n, book, ch, sv, ech, ev, title, text,
                             d["method"], d["text_line"]))
    print(f"TOTAL rows: {len(all_rows)}", flush=True)
    if ROMAN_REPAIRS:
        from collections import Counter
        rc = Counter(ROMAN_REPAIRS)
        print(f"roman-numeral repairs used ({len(ROMAN_REPAIRS)} total, "
              f"{len(rc)} distinct):", flush=True)
        for (tok, val, how), n in sorted(rc.items()):
            print(f"  - {tok!r} -> {val} ({how}) x{n}", flush=True)
    # debug dump: vol, num, method, text_line (1-based), book, sc, sv, ec,
    # ev, title - lets bad rows be traced back to the raw line
    with open(PROJ / "data" / "staging" / "direct10_simeon_debug.tsv",
              "w", encoding="utf-8") as fh:
        for (v, n, book, sc, sv, ec, ev, title, _t, method, tl) in all_rows:
            fh.write(f"{v}\t{n}\t{method}\t{tl+1}\t{book}\t{sc}\t{sv}\t"
                     f"{ec}\t{ev}\t{title}\n")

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
         "Charles Simeon, Horae Homileticae (21 vols., 1819-1833)",
         "Public Domain",
         "Charles Simeon, Horae Homileticae, 21 vols.; vols. 1-6 and 8-11 "
         "are the 1819-1820 first edition, vols. 7 and 12-21 the 1832-1833 "
         "second edition; pre-1930 US publication. Digital edition: "
         "Internet Archive _djvu.txt OCR. Retrieved 2026-11-14. "
         "(Edition split verified from the files: vol. 7 carries the "
         "library stamp 'BS 491.5.S5 1832 v.7' and the imprint "
         "'MDCCC XXXII'.)",
         "Charles Simeon",
         "2026-11-14"))
    rows = [(SOURCE_ID, book, BOOK_ORDER[book], sc, sv, ec, ev, title, text)
            for (_v, _n, book, sc, sv, ec, ev, title, text, _m, _tl)
            in all_rows]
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
    if warnings:
        print(f"WARNINGS ({len(warnings)}):", flush=True)
        for w in warnings:
            print("  -", w, flush=True)


if __name__ == "__main__":
    main()
