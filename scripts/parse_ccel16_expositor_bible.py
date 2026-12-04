#!/usr/bin/env python3
"""Parse The Expositor's Bible, ed. W. Robertson Nicoll (49 vols., 1888-1910),
into a Phos staging DB (one row per discourse / commentary chapter).

Source: data/raw_direct_20261114/expositor-bible/ -- 49 CCEL plain-text
files (expositor*.txt, mark.txt) + one Gutenberg file
(twelve-prophets-2_gutenberg-50747.txt). Stdlib only. Never writes to
the live study.db.

GRANULARITY (decision, recorded): one row per DISCOURSE (the volume's own
chapter), keyed by the biblical passage that discourse expounds.
Verse-level start/end where the volume gives them (explicit ref line, or
the opening scripture quotation matched against the BSB text); otherwise
chapter-level (start_verse/end_verse 0), as in Poole (889 rows). The
volumes do NOT support uniform verse-level keying: 49 authors, at least
seven heading styles, and refs that range from exact verse spans
("Matt. iii. 1-12.", Mark's "CHAPTER 1:1-6") to bare chapter lists, to
no ref at all (opening quotation only, or prose only). A per-discourse
row preserves 100% of the text with an honest range; forcing one row per
biblical chapter would require splitting discourses mid-essay and
merging unrelated ones. Where a discourse's range cannot be read from
its ref or quotation, it is inferred by coverage-gap tiling between its
resolved neighbours (logged INFERRED) or, for whole-book topical essays,
given the whole-book span (logged TOPICAL-WHOLE-BOOK). Introductory
discourses with no passage (authorship, date, criticism, "The Book of
...") are EXCLUDED, as are volume conclusions; both are logged.

Heading styles (per file, see FILE_CONFIG): "CHAPTER <roman>.",
"Chapter <roman>. <title> [ref]", bare roman "I." / "I", "PSALM <roman>.",
"CHAPTER <arabic>:<verses>" (Mark), "DISCOURSE <roman>." (John
epistles). Contents lists repeat the headings early in the file; they
are dropped by run density (median gap < 80 lines) and by sequence
validation. Every CCEL file ends with an INDEX + CCEL footer + scripture
index links; rows stop at the first INDEX line after the last heading.
The Ecclesiastes volume is special: only its EXPOSITION part is
ingested (6 sections, ranges taken from the matching TRANSLATION
section refs); the Introduction and the Translation itself are excluded.

Range resolution, in order per discourse:
  1. explicit ref (heading line or next 4 nonblank lines) -- roman/arabic
     chapter + verse specs, multi-part refs kept as coverage intervals;
  2. opening scripture quotation matched against the BSB text
     (~/workspace/dexia-docs/bible/bsb.txt, used read-only as a verse
     index; word-overlap >= 0.42 on the quotation's opening ~220 chars,
     SequenceMatcher ratio >= 0.30, plus a content-word gate so a
     cross-reference quote that only shares function words with a verse
     cannot false-match), or the ref trailing that quotation
     ("..."--John i. 1--18.);
  3. prose ref in the first 1500 chars ("from the tenth verse of the
     first chapter to the end of the fourth chapter", "vv. 3-11" / "At
     ver. 27" with the chapter carried from the END chapter of the last
     trustworthy anchor -- an explicit ref or a from-to phrase, never a
     quote or a hint -- "chapter <roman>"). Parentheticals are stripped
     first, so "(ch. i. 25)" does not count as the discourse's chapter;
  4. coverage-gap tiling between resolved neighbours: a run of consecutive
     unresolved discourses splits the uncovered span between its neighbours
     evenly, in file order (logged INFERRED-SEQ); a lone discourse takes the
     whole gap (INFERRED-GAP). Where the neighbours abut or overlap, the
     run takes the chapter span from the previous neighbour's start chapter
     to the next neighbour's start chapter; a single trailing discourse
     takes the previous neighbour's end chapter. Runs bounded by
     out-of-order neighbours are not tiled. A trailing run is not tiled
     where an earlier discourse already reaches further than the previous
     neighbour (the volume jumped back and the span to the book end is
     unknowable);
  5. whole-book span for topical essays that begin after exposition
     has started.
A QUOTE/PROSE range that is only a start verse takes its end from the
immediately following discourse's start minus 1 (same book), and only
when that discourse is already resolved; otherwise a QUOTE start ends
at its chapter's last verse, never the book end. A chapter-level ref
covers its own chapter. Four Deuteronomy law-code essays (XX-XXIII)
carry manual ranges from the code's structure (Deut 19-26), logged
MANUAL.
"""
import difflib
import json
import re
import sqlite3
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "expositor-bible"
OUT_DB = PROJ / "data" / "staging" / "ccel16_expositor_bible.db"
LOG_PATH = PROJ / "data" / "staging" / "ccel16_expositor_bible.log"
ROWS_PATH = PROJ / "data" / "staging" / "ccel16_expositor_bible_rows.json"
BSB_TXT = Path.home() / "workspace" / "dexia-docs" / "bible" / "bsb.txt"

SOURCE_ID = "expositor_bible"
SOURCE_ROW = {
    "source_id": SOURCE_ID,
    "kind": "commentary",
    "title": "The Expositor's Bible, ed. W. Robertson Nicoll (49 vols., 1888-1910)",
    "rights": "Public Domain",
    "rights_basis": ("PD by age; CCEL plain-text source, credit CCEL + source link, "
                     "text only (no CCEL introductions/cover art); 49 physical volumes; "
                     "Mark from a newer CCEL path, Twelve Prophets Vol. II from "
                     "Gutenberg #50747."),
    "tradition": "evangelical",
    "tradition_label": "Interdenominational evangelical (Nicoll, ed.)",
    "sensitivity": "general",
}
ATTRIBUTION = ("Christian Classics Ethereal Library (CCEL), https://ccel.org/ ; "
               "Twelve Prophets Vol. II via Project Gutenberg, "
               "https://www.gutenberg.org/ebooks/50747")

BOOKS_66 = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua",
    "Judges", "Ruth", "1 Samuel", "2 Samuel", "1 Kings", "2 Kings",
    "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther", "Job",
    "Psalms", "Proverbs", "Ecclesiastes", "Song of Songs", "Isaiah",
    "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel",
    "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah",
    "Haggai", "Zechariah", "Malachi", "Matthew", "Mark", "Luke", "John",
    "Acts", "Romans", "1 Corinthians", "2 Corinthians", "Galatians",
    "Ephesians", "Philippians", "Colossians", "1 Thessalonians",
    "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus", "Philemon",
    "Hebrews", "James", "1 Peter", "2 Peter", "1 John", "2 John",
    "3 John", "Jude", "Revelation",
]
BOOK_ORDER = {name: i + 1 for i, name in enumerate(BOOKS_66)}

# ---------------------------------------------------------------- BSB index
# verse text + per-chapter verse counts, derived from the local BSB text
# (read-only). "Song of Solomon" in BSB is "Song of Songs" here.
class BSB:
    def __init__(self, path):
        self.verses = {}          # book -> list of (chapter, verse, norm_text)
        self.chapter_counts = {}  # book -> n chapters
        self.verse_counts = {}    # book -> {chapter: n verses}
        self.by_index = {}        # book -> list of (chapter, verse) in order
        cur_book = None
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = re.match(r"^(.+?) (\d+):(\d+)\t(.*)$", line)
            if not m:
                continue
            book, ch, vs, text = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            if book == "Song of Solomon":
                book = "Song of Songs"
            if book == "Psalm":
                book = "Psalms"
            if book not in self.verses:
                self.verses[book] = []
                self.verse_counts[book] = {}
            self.verses[book].append((ch, vs, _norm(text)))
            self.verse_counts[book][ch] = self.verse_counts[book].get(ch, 0) + 1
        for book in self.verses:
            self.chapter_counts[book] = max(c for c, _, _ in self.verses[book])
            self.by_index[book] = [(c, v) for c, v, _ in self.verses[book]]
        # inverted index per book: word -> set of verse positions
        self.inv = {}
        for book, vlist in self.verses.items():
            inv = {}
            for idx, (_, _, norm) in enumerate(vlist):
                for w in set(norm.split()):
                    if len(w) >= 3:
                        inv.setdefault(w, set()).add(idx)
            self.inv[book] = inv

    def verse_index(self, book, ch, vs):
        """0-based ordinal of (ch, vs) within the book, or None."""
        vlist = self.by_index.get(book)
        if not vlist:
            return None
        # binary search by (chapter, verse) order
        lo, hi = 0, len(vlist) - 1
        while lo <= hi:
            mid = (lo + hi) // 2
            if vlist[mid] == (ch, vs):
                return mid
            if vlist[mid] < (ch, vs):
                lo = mid + 1
            else:
                hi = mid - 1
        return None

    def index_to_cv(self, book, idx):
        vlist = self.by_index.get(book)
        if not vlist or idx < 0 or idx >= len(vlist):
            return None
        return vlist[idx]

    def last_verse(self, book, ch):
        return self.verse_counts[book][ch]

    # function words that carry no matching signal: a quotation that
    # matches a verse only on these (e.g. the Rev 1:8 quote "which is,
    # and which was..." matching Luke 4:29) is a false hit
    STOPWORDS = frozenset("""
the and of to in that it is was were be he she they his her their him them
a an for with by as at on from but not are hath doth unto thou thy ye saith
shall will when then now all this these those who whom whose what how where
there here have has had do did does can could would should may might must
am or if so no out up down over under into through after before between
among about against without within upon per via which that who
""".split())

    def match_quote(self, book, quote_norm, log, key):
        """Best BSB verse for a quotation.

        Returns (ch, vs, overlap, ratio) or None. The quotations are
        KJV/RV wording against the BSB text, so the gates are modest
        (overlap >= 0.42, ratio >= 0.30); the caller picks the best
        across candidate books. A candidate must also match on content
        words, not only function words: >= 3 matched content words,
        or >= 2 with content overlap >= 0.67 (a quote with fewer than
        3 content words is unmatchable and is rejected outright).
        """
        words = [w for w in set(quote_norm.split()) if len(w) >= 3]
        if len(words) < 3:
            return None
        content = {w for w in words if w not in self.STOPWORDS}
        if len(content) < 3:
            return None
        inv = self.inv[book]
        counts = {}
        for w in words:
            for idx in inv.get(w, ()):  # verses containing this word
                counts[idx] = counts.get(idx, 0) + 1
        if not counts:
            return None
        # deterministic order: highest count first, then earliest verse
        # (set iteration order is not stable across runs, and identical
        # verses such as Jer 1:4 / Jer 13:8 must always resolve the
        # same way -- the earliest occurrence wins the tie)
        cands = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:12]
        best = None
        for idx, cnt in cands:
            overlap = cnt / len(words)
            if cnt < 4 or overlap < 0.40:
                continue
            ch, vs, vnorm = self.verses[book][idx]
            vwords = set(vnorm.split())
            ccnt = len(content & vwords)
            coverlap = ccnt / len(content)
            if not (ccnt >= 3 or (ccnt >= 2 and coverlap >= 0.67)):
                continue
            ratio = difflib.SequenceMatcher(
                None, quote_norm[:160], vnorm[:160]).ratio()
            # content overlap ranks first: function words ("the", "and",
            # "that", "were") inflate total overlap and let a wrong
            # verse win (2 Chron 35:18 beat the true 2 Chron 11:13 for
            # "the priests and the Levites ... resorted to Rehoboam")
            score = (coverlap, overlap, ratio)
            if best is None or score > best[0]:
                best = (score, ch, vs, overlap, ratio)
        if best is None:
            return None
        (_, overlap, ratio), ch, vs, _, _ = (best[0], best[1], best[2],
                                              best[3], best[4])
        if overlap < 0.42 or ratio < 0.30:
            log.append(f"QUOTE-WEAK {key}: best {book} {ch}:{vs} "
                       f"overlap={overlap:.2f} ratio={ratio:.2f} -- rejected")
            return None
        return (ch, vs, overlap, ratio)


def _norm(s):
    s = s.lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------- roman numerals
ROMAN_VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
ROMAN_STRICT_RE = re.compile(
    r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")


def roman_value(s):
    s = s.upper()
    if not s or not ROMAN_STRICT_RE.match(s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        v = ROMAN_VALS[ch]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total if 1 <= total <= 200 else None


# ---------------------------------------------------------------- book abbreviations
def _abbr_map():
    m = {}
    full = {
        "genesis": "Genesis", "exodus": "Exodus", "leviticus": "Leviticus",
        "numbers": "Numbers", "deuteronomy": "Deuteronomy", "joshua": "Joshua",
        "judges": "Judges", "ruth": "Ruth", "1 samuel": "1 Samuel",
        "2 samuel": "2 Samuel", "1 kings": "1 Kings", "2 kings": "2 Kings",
        "1 chronicles": "1 Chronicles", "2 chronicles": "2 Chronicles",
        "ezra": "Ezra", "nehemiah": "Nehemiah", "esther": "Esther",
        "job": "Job", "psalms": "Psalms", "psalm": "Psalms",
        "proverbs": "Proverbs", "ecclesiastes": "Ecclesiastes",
        "song of solomon": "Song of Songs", "song of songs": "Song of Songs",
        "canticles": "Song of Songs", "isaiah": "Isaiah",
        "jeremiah": "Jeremiah", "lamentations": "Lamentations",
        "ezekiel": "Ezekiel", "daniel": "Daniel", "hosea": "Hosea",
        "joel": "Joel", "amos": "Amos", "obadiah": "Obadiah",
        "jonah": "Jonah", "micah": "Micah", "nahum": "Nahum",
        "habakkuk": "Habakkuk", "zephaniah": "Zephaniah", "haggai": "Haggai",
        "zechariah": "Zechariah", "malachi": "Malachi", "matthew": "Matthew",
        "mark": "Mark", "luke": "Luke", "john": "John", "acts": "Acts",
        "romans": "Romans", "1 corinthians": "1 Corinthians",
        "2 corinthians": "2 Corinthians", "galatians": "Galatians",
        "ephesians": "Ephesians", "philippians": "Philippians",
        "colossians": "Colossians", "1 thessalonians": "1 Thessalonians",
        "2 thessalonians": "2 Thessalonians", "1 timothy": "1 Timothy",
        "2 timothy": "2 Timothy", "titus": "Titus", "philemon": "Philemon",
        "hebrews": "Hebrews", "james": "James", "1 peter": "1 Peter",
        "2 peter": "2 Peter", "1 john": "1 John", "2 john": "2 John",
        "3 john": "3 John", "jude": "Jude", "revelation": "Revelation",
    }
    short = {
        "gen": "Genesis", "exod": "Exodus", "ex": "Exodus", "lev": "Leviticus",
        "num": "Numbers", "deut": "Deuteronomy", "josh": "Joshua",
        "judg": "Judges", "sam": "Samuel", "kings": "Kings",
        "chron": "Chronicles", "neh": "Nehemiah", "esth": "Esther",
        "ps": "Psalms", "prov": "Proverbs", "eccl": "Ecclesiastes",
        "song": "Song of Songs", "cant": "Song of Songs", "isa": "Isaiah",
        "jer": "Jeremiah", "lam": "Lamentations", "ezek": "Ezekiel",
        "dan": "Daniel", "hos": "Hosea", "obad": "Obadiah", "mic": "Micah",
        "nah": "Nahum", "hab": "Habakkuk", "zeph": "Zephaniah",
        "hag": "Haggai", "zech": "Zechariah", "mal": "Malachi",
        "matt": "Matthew", "luk": "Luke", "jn": "John", "rom": "Romans",
        "cor": "Corinthians", "gal": "Galatians", "eph": "Ephesians",
        "phil": "Philippians", "col": "Colossians", "thess": "Thessalonians",
        "tim": "Timothy", "tit": "Titus", "philem": "Philemon",
        "phlm": "Philemon", "heb": "Hebrews", "jas": "James",
        "pet": "Peter", "rev": "Revelation",
    }
    m.update(full)
    m.update(short)
    return m


ABBR = _abbr_map()
# longest-first alternation for the abbrev regex; (?<![A-Za-z]) (not \b)
# so a name preceded by "_" (e.g. "_ZECHARIAH_") still matches
_ABBR_KEYS = sorted(ABBR, key=len, reverse=True)
_ABBR_RE = re.compile(
    r"(?:(?<![A-Za-z])(1|2|3|I|II|III)\s+)?(?<![A-Za-z])(" + "|".join(re.escape(k) for k in _ABBR_KEYS) + r")(?![A-Za-z])\.?",
    re.I)
_CHAP_RE = re.compile(r"(?<![A-Za-z])(?:Chaps?\.|Chapters?)\s+([ivxlcdm]+|\d+)\b", re.I)
# bare roman + "." followed by digit / dash / comma (a ref, not a title numeral),
# or at the end of the window text (a chapter-only ref like "xlv.")
_BARE_ROMAN_RE = re.compile(r"(?<![A-Za-z])([ivxlcdm]{1,5})\.\s*(?=[\d\-,–—]|\s*$)", re.I)
_COLON_RE = re.compile(r"\b(\d+)\s*:\s*(\d+)\s*(?:[-–—]+\s*(\d+))?")


def _resolve_abbr(num_prefix, name):
    """Map a matched abbrev to a full book name (or None if ambiguous)."""
    name_l = name.lower()
    if num_prefix:
        n = {"1": 1, "2": 2, "3": 3, "I": 1, "II": 2, "III": 3}[num_prefix.upper()]
        cand = f"{n} {name_l}"
        if cand in ABBR:
            return ABBR[cand]
        # bare stems needing a numeral: sam/kings/chron/cor/thess/tim/pet/john
        stem = {"sam": "Samuel", "kings": "Kings", "chron": "Chronicles",
                "cor": "Corinthians", "thess": "Thessalonians",
                "tim": "Timothy", "pet": "Peter", "john": "John"}.get(name_l)
        if stem:
            return f"{n} {stem}"
        return None
    full = ABBR.get(name_l)
    if full in ("Samuel", "Kings", "Chronicles", "Corinthians",
                "Thessalonians", "Timothy", "Peter", "John"):
        return None  # needs a numeral prefix
    return full


# ---------------------------------------------------------------- ref parsing
# A ref substring parses into a list of segments; each segment is
# (start_ch, start_v, end_ch, end_v) with 0 = whole chapter. Segments are
# the comma/semicolon/"and"-separated parts; a dash joining two chapter
# specs makes one segment spanning them.
_TOKEN_RE = re.compile(
    r"(?P<roman>[ivxlcdm]{1,5})|(?P<num>\d+)|(?P<dash>--|[-–—])|"
    r"(?P<comma>,)|(?P<semi>;)|(?P<and>\band\b)|(?P<colon>:)|(?P<dot>\.)",
    re.I)


def _parse_ref_specs(text, default_book):
    """Parse a ref substring. Returns (book, segments) or (None, []).

    `text` starts at (or just before) the first ref marker. Book abbrevs
    after the first one cut the parse (cross-references are not the range).
    """
    # strip parentheticals (dates, "(R.V.)", "(Eng.; ... Heb.)") and page marks
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"\[\d+\]", " ", text)
    # find the first book abbrev (with numeral if needed); cut at the
    # second *different* book abbrev.
    book = default_book
    start = 0
    # The ref's book abbrev, if any, must come BEFORE the first chapter/
    # verse number: a book name later in the window ("of Ezekiel's state
    # of mind", "friends of Job sat") is prose, not the ref. A later
    # book name cuts the parse there (cross-reference).
    spec_pos = None
    for mm in _TOKEN_RE.finditer(text):
        if mm.lastgroup in ("roman", "num"):
            spec_pos = mm.start()
            break
    first = None
    for m in _ABBR_RE.finditer(text):
        b = _resolve_abbr(m.group(1), m.group(2))
        if b is None:
            continue
        if spec_pos is not None and m.start() > spec_pos:
            text = text[:m.start()]
            break
        first = (m, b)
        break
    if first is not None:
        m, b = first
        book = b
        start = m.end()
        # cut at a later abbrev naming a different book
        for m2 in _ABBR_RE.finditer(text, m.end()):
            b2 = _resolve_abbr(m2.group(1), m2.group(2))
            if b2 is not None and b2 != book:
                text = text[:m2.start()]
                break
    elif _CHAP_RE.search(text) or _BARE_ROMAN_RE.search(text):
        # "Chap. i. 1-5." / "ii. 1--10." / "Chapter i." -- current book
        pass
    else:
        return None, []
    # cut "cf." cross-reference tails ("xxvi.: cf. vii.-x.")
    mcf = re.search(r"\bcf\.", text[start:], re.I)
    if mcf:
        text = text[:start + mcf.start()]
    seg_text = text[start:]
    # cut at the end of the ref's sentence: prose after the ref (e.g.
    # "At the beginning of ch. iii." in a quote tail) must not be
    # tokenized as chapter specs (its "ch. iii" paired with the real
    # ref and zeroed the end verse of Gal 3:1-5). A period after a
    # verse number, followed by a capital that is not a roman numeral,
    # ends the ref.
    m_end = re.search(r"\d\.\s+(?![IVXLCDM]+\b)[A-Z]", seg_text)
    if m_end:
        seg_text = seg_text[:m_end.start() + 2]
    # Tokenize into specs. A spec begins at a roman numeral or a number
    # that follows the abbrev / a separator; verse numbers attach to the
    # current chapter. Roman tokens must be standalone words: the letter
    # "C" in "CHAPTER"/"CHARACTER" and the "c" in "etc." are not numerals.
    toks = [(m.lastgroup, m.group(0), m.start(), m.end())
            for m in _TOKEN_RE.finditer(seg_text)]
    specs = []  # each: [chapter, vmin, vmax] with vmin/vmax 0 = unspecified
    cur = None
    pending_dash = False  # a dash was seen since the last spec token
    i = 0
    n = len(toks)
    # first number handling: find index of first ROMAN or NUM
    first_num_idx = None
    for k, (kind, val, _s, _e) in enumerate(toks):
        if kind in ("roman", "num"):
            first_num_idx = k
            break
    while i < n:
        kind, val, ts, te = toks[i]
        if kind == "roman":
            if (ts > 0 and seg_text[ts - 1].isalpha()) or (
                    te < len(seg_text) and seg_text[te].isalpha()):
                i += 1  # letter inside a word, not a numeral
                continue
            if (ts > 0 and seg_text[ts - 1] == "."
                    and te < len(seg_text) and seg_text[te] == "."):
                i += 1  # initial in an abbreviation ("b.c.", "R.V.")
                continue
            v = roman_value(val)
            if v is None:
                i += 1
                continue
            cur = [v, 0, 0]
            specs.append(cur)
            pending_dash = False
            i += 1
            continue
        if kind == "num":
            num = int(val)
            # a number at the start of a line, followed by ". " and a
            # capital, is a prose list number ("1. The itinerary of
            # xxxiii. 1-49 ..."), not a verse (Numbers XXV)
            if (ts == 0 or seg_text[ts - 1] == "\n") and re.match(
                    r"\.\s+[A-Z]", seg_text[te:te + 3]):
                i += 1
                continue
            if cur is None:
                # first number: chapter (arabic) or verse (1-chapter book)
                if first_num_idx == i:
                    nch = BSB_CHAPTERS.get(book, 99)
                    nxt = toks[i + 1] if i + 1 < n else (None, None)
                    if nch == 1:
                        cur = [1, num, num]
                        specs.append(cur)
                    elif nxt[0] == "colon":
                        cur = [num, 0, 0]
                        specs.append(cur)
                    else:
                        cur = [num, 0, 0]
                        specs.append(cur)
                else:
                    # bare verse number belonging to current chapter
                    if cur is not None:
                        _add_verse(cur, num)
                i += 1
                continue
            # a number with a current chapter: verse, unless it starts a
            # new arabic chapter after a dash+colon-less context -- not
            # present in this corpus; treat as verse.
            if pending_dash and False:
                pass
            _add_verse(cur, num)
            pending_dash = False
            i += 1
            continue
        if kind == "dash":
            pending_dash = True
            i += 1
            continue
        if kind in ("comma", "semi", "and"):
            pending_dash = False
            i += 1
            continue
        # colon / dot: ignore
        i += 1
    if not specs:
        return book, []
    # A dash directly joining two chapter specs (e.g. "i.-iii.",
    # "ix. 36-x. 42"): the specs are already separate entries; grouping
    # into segments uses the dash positions. Recompute segments from the
    # token stream: split specs on separators that are NOT dashes.
    segments = _group_segments(seg_text, specs)
    # non-decreasing filter on (chapter, verse): drop specs that run
    # backwards (cross-references, e.g. "xxvi.: cf. vii.-x." remnants,
    # "xix. 1-4." after "xxii." in a list).
    filt = []
    for s in segments:
        if not filt or (s[0], s[1]) >= (filt[-1][2], filt[-1][3] if filt[-1][3] else 0):
            filt.append(s)
        elif (s[0], s[1]) >= (filt[-1][0], filt[-1][1]):
            # overlapping later segment (e.g. same-chapter second part)
            filt.append(s)
    # merge: row range is first start .. last end
    return book, filt


def _add_verse(cur, num):
    if cur[1] == 0:
        cur[1] = num
        cur[2] = num
    else:
        cur[1] = min(cur[1], num)
        cur[2] = max(cur[2], num)


def _group_segments(seg_text, specs):
    """Group specs into dash-joined segments.

    Specs were collected in order; a segment boundary sits where two
    consecutive specs are separated by something other than a dash (or a
    dash that follows a verse range -- e.g. "1-12; 26-31" is two segments
    of one chapter, while "i.-iii." is one segment). We approximate from
    the raw text: split the text on ';' ',' ' and ' first; each chunk is
    a segment, except a chunk containing a dash between two chapter
    numerals (e.g. "ix. 36-x. 42") which is still one segment, and a
    chunk with no chapter numeral (bare verse range) which extends the
    previous segment's chapter.
    """
    # Re-split the segment text into chunks on ; , and
    chunks = re.split(r"\s*(?:;|,|\band\b)\s*", seg_text)
    # Walk chunks, assigning specs in order.
    out = []
    si = 0  # index into specs
    cur_ch = None
    for ch in chunks:
        # specs belonging to this chunk: romans/numbers in it
        n_roman = len(re.findall(r"\b[ivxlcdm]{1,5}\b", ch, re.I))
        n_num = len(re.findall(r"\d+", ch))
        if n_roman == 0 and n_num == 0:
            continue
        if n_roman == 0 and cur_ch is not None and si > 0:
            # bare verse range: extends previous segment's chapter
            # (e.g. "; 26-31" after "xii. 1-12")
            nums = [int(x) for x in re.findall(r"\d+", ch)]
            if nums and out:
                prev = out[-1]
                # extend previous segment end verse if same chapter
                if prev[2] == cur_ch:
                    prev[3] = max(prev[3], max(nums))
            continue
        # this chunk starts new spec(s); take specs until chunk exhausted
        # A chunk holds 1 spec, except dash-joined pairs ("ix. 36-x. 42",
        # "i.-iii.") which hold 2 specs forming ONE segment.
        if si >= len(specs):
            break
        first = specs[si]
        si += 1
        if n_roman >= 2 and si < len(specs):
            second = specs[si]
            si += 1
            out.append([first[0], first[1], second[0], second[2]])
            cur_ch = second[0]
        else:
            out.append([first[0], first[1], first[0], first[2]])
            cur_ch = first[0]
    if not out and specs:
        # fallback: single segment first..last spec
        f, l = specs[0], specs[-1]
        out = [[f[0], f[1], l[0], l[2]]]
    return [tuple(s) for s in out]


# Filled in at runtime from the BSB index (chapter counts per book).
BSB_CHAPTERS = {}


def parse_ref_window(window_lines, default_book):
    """Parse the ref for one discourse from its heading + title lines.

    Returns (book, segments) where segments is a list of
    (sc, sv, ec, ev); or (None, []) if no ref found. The heading line
    itself is skipped (except CHAPM, whose ref is inline after the
    title): the heading's own discourse number ("CHAPTER II.") is not a
    ref, and its "C" must never be read as roman 100.
    """
    # Mark style is handled by the caller (colon form in the heading).
    if window_lines and re.match(
            r"^\s*Chapter\s+[IVXLCDM]+\.\s*(.*)$", window_lines[0]):
        m = re.match(r"^\s*Chapter\s+[IVXLCDM]+\.\s*(.*)$", window_lines[0])
        text = m.group(1)
        if len(window_lines) > 1:
            text = text + "\n" + "\n".join(window_lines[1:])
    elif len(window_lines) > 1:
        text = "\n".join(window_lines[1:])
    else:
        text = "\n".join(window_lines)
    # strip CCEL page artifacts: "[123]54" is a page marker + page
    # number, never a verse number (e.g. "BARUCH. xlv. [125]54").
    text = re.sub(r"\[\d+\]\d*", " ", text)
    # strip dates: "b.c. 701" and "b.c. 639-608" are years, not refs
    # (the "c" in "b.c." would otherwise read as roman 100).
    text = re.sub(r"\b(?:b\.?c\.?|a\.?d\.?)\s*\d+(?:\s*[-–—]\s*\d+)?",
                  " ", text, flags=re.I)
    # find first ref marker
    markers = []
    for mm in _ABBR_RE.finditer(text):
        if _resolve_abbr(mm.group(1), mm.group(2)) is not None:
            # require a standalone number/roman shortly after the abbrev
            # ON THE SAME LINE: a book name in the title ("QUEEN
            # ESTHER.") must not count via a number on the next line
            tail = text[mm.end():mm.end() + 12].split("\n")[0]
            if re.search(r"(?:\d|\b[ivxlcdm]{1,5}\b)", tail, re.I):
                markers.append(mm.start())
    for mm in _CHAP_RE.finditer(text):
        markers.append(mm.start())
    for mm in _BARE_ROMAN_RE.finditer(text):
        markers.append(mm.start())
    if not markers:
        return None, []
    start = min(markers)
    # cut at the first double-quote after the ref marker: the opening
    # scripture quotation (and its citation, e.g. "--1 Esdras i. 23")
    # is not part of the ref, and its roman/arabic numbers would
    # otherwise be read as extra specs ("xxiii. 1-25" + "i. 23" paired
    # into a bogus (23,1,1,23) segment -- 2 Kings XXXI)
    q = text.find('"', start)
    if q != -1:
        text = text[:q]
    # parse only the ref's own line(s): extend across line breaks while
    # the next line continues the ref (starts with a verse/chapter
    # number or a roman numeral, or the current line ends with a dash).
    # Prose on later lines ("In the first verse of chapter xvi.") must
    # not be tokenized as chapter specs (its "chapter xvi" paired with
    # the real ref and zeroed the end verse of Lev 16:1-34 and
    # Isa 42:13-17). A wrapped ref ("iv. 9, 10," / "18, 22, ...";
    # "xxix." / "17.") continues onto the next line.
    end = len(text)
    pos = start
    while True:
        nl = text.find("\n", pos)
        if nl == -1:
            break
        nxt = text[nl + 1:].lstrip()
        if text[pos:nl].rstrip().endswith(("-", "–", "—")):
            pos = nl + 1
            continue
        if re.match(r"^(?:\d|[ivxlcdm]{1,5}\b[.,](?:\s*\d|\s*$))", nxt, re.I):
            pos = nl + 1
            continue
        end = nl
        break
    book, segments = _parse_ref_specs(text[start:end], default_book)
    if not segments:
        # the marker may have been on the title line; fall back to the
        # full window text (the old behaviour)
        book, segments = _parse_ref_specs(text[start:], default_book)
    return book, segments


# ---------------------------------------------------------------- headings
PATTERNS = {
    "CHAP": re.compile(r"^\s*(?:\[\d+\])?CHAPTER\s+([IVXLCDM]+)\.?\s*$"),
    "CHAPM": re.compile(r"^\s*Chapter\s+([IVXLCDM]+)\.\s*(.*)$"),
    "PSALM": re.compile(r"^\s*PSALM\s+([IVXLCDM]+)\.?\s*$"),
    "PSALMS": re.compile(r"^\s*PSALMS\s+([IVXLCDM]+)\.?,\s*([IVXLCDM]+)\.?\s*$"),
    "ROMP": re.compile(r"^\s*([IVXLCDM]{1,6})\.\s*$"),
    "ROMB": re.compile(r"^\s*([IVXLCDM]{1,6})\s*$"),
    "MARK": re.compile(r"^\s*CHAPTER\s+(\d+):(.+?)\s*$"),
    "DISCOURSE": re.compile(r"^\s*DISCOURSE\s+([IVXLCDM]+)\.\s*$"),
}


def _is_rule_line(s):
    return s and set(s) <= {"_", " "}


def _title_like(lines, i):
    """Is one of the next 3 nonblank lines after i a discourse title?

    Titles are all-caps, or an opening scripture quotation, or a psalm
    verse line starting with a digit, or a ref line (bare roman + verse
    numbers). Rule lines are skipped.
    """
    seen = 0
    j = i + 1
    while j < len(lines) and seen < 3:
        s = lines[j].strip()
        j += 1
        if not s or _is_rule_line(s):
            continue
        seen += 1
        letters = [c for c in s if c.isalpha()]
        if letters and sum(1 for c in letters if c.isupper()) / len(letters) >= 0.5 and len(s) <= 90:
            return True
        if s.startswith('"') or s.startswith("'"):
            return True
        if re.match(r"^\d", s):
            return True
        if _BARE_ROMAN_RE.search(s) or _CHAP_RE.search(s):
            return True
    return False


def find_headings(lines, primary, log, fname):
    """Find body discourse headings.

    Returns a list of dicts: {line, num, pattern, segment}.
    Contents runs (median gap < 80 lines) are dropped per pattern; the
    primary pattern's sequence is walked (I, II, ... with restarts at I
    starting a new segment); gaps of one missing number are filled from
    other patterns' candidates between the surrounding headings.
    """
    # candidates per pattern: (line, value)
    cands = {}
    for name, rx in PATTERNS.items():
        hits = []
        for i, l in enumerate(lines):
            m = rx.match(l)
            if not m:
                continue
            if name == "PSALMS":
                v = roman_value(m.group(1))
                hits.append((i, v, m))
            elif name == "MARK":
                try:
                    v = int(m.group(1))
                except ValueError:
                    continue
                hits.append((i, v, m))
            else:
                v = roman_value(m.group(1))
                if v is None:
                    continue
                hits.append((i, v, m))
        cands[name] = hits
    # drop contents runs per pattern (sequential runs, median gap < 80);
    # singletons inside the overall dropped-contents span are stray
    # contents entries too (e.g. Jeremiah vol II "CHAPTER V" between two
    # contents runs) -- two passes so the span is complete first.
    kept = {}
    for name, hits in cands.items():
        if name == "MARK":
            kept[name] = hits
            continue
        runs = []
        cur = [hits[0]] if hits else []
        for h in hits[1:]:
            if h[1] == cur[-1][1] + 1:
                cur.append(h)
            else:
                runs.append(cur)
                cur = [h]
        if cur:
            runs.append(cur)
        good = []
        singles = []
        dropped = []  # (first line, last line) of dropped contents runs
        for r in runs:
            if len(r) == 1:
                singles.append(r[0])
                continue
            gaps = [r[k + 1][0] - r[k][0] for k in range(len(r) - 1)]
            med = sorted(gaps)[len(gaps) // 2]
            if med >= 80:
                good.extend(r)
            else:
                dropped.append((r[0][0], r[-1][0]))
                log.append(f"CONTENTS-DROPPED {fname} {name} run "
                           f"len={len(r)} lines {r[0][0]}-{r[-1][0]}")
        if dropped:
            lo = min(a for a, _ in dropped)
            hi = max(b for _, b in dropped)
            for s in singles:
                if lo <= s[0] <= hi:
                    log.append(f"CONTENTS-SINGLETON-DROPPED {fname} {name} "
                               f"line {s[0]} value {s[1]}")
                else:
                    good.append(s)
        else:
            good.extend(singles)  # singletons judged by the sequence walk
        kept[name] = good
    # Mark: every MARK hit is a body heading (contents uses another format)
    if primary == "MARK":
        out = []
        for i, v, m in sorted(kept["MARK"]):
            out.append({"line": i, "num": v, "pattern": "MARK", "segment": 0,
                        "mark_ref": m.group(2).strip()})
        return out
    prim = sorted(kept.get(primary, []))
    # sequence walk on the primary pattern
    seq = []  # (line, value, segment)
    seg = 0
    expected = 1
    for i, v, m in prim:
        if not seq:
            # first heading: accept any plausible discourse/psalm number
            # (Psalms vol II starts at 39, vol III at 73); a title-page
            # roman date (MCM = 1900) is far above any real number.
            if v <= 150:
                seq.append((i, v, seg))
                expected = v + 1
            else:
                log.append(f"SEQ-SKIP {fname} {primary}: line {i} value {v} "
                           f"(implausible first number)")
        elif v == expected:
            seq.append((i, v, seg))
            expected += 1
        elif v == 1 and expected > 1:
            seg += 1
            seq.append((i, v, seg))
            expected = 2
        elif v > expected:
            log.append(f"SEQ-GAP {fname} {primary}: missing "
                       f"{expected}-{v - 1} before line {i} (value {v})")
            seq.append((i, v, seg))
            expected = v + 1
        else:
            log.append(f"SEQ-SKIP {fname} {primary}: line {i} value {v} "
                       f"(expected {expected})")
    # title-like check (kills imprint dates "MCM", stray bare "I" lines).
    # PSALM/PSALMS headings are self-identifying (the heading IS the
    # range); some psalms open with prose (Ps 119) or verse text, so the
    # check is skipped for them.
    seq2 = []
    for i, v, s in seq:
        m = PATTERNS[primary].match(lines[i])
        inline_title = False
        if primary == "CHAPM" and m and m.group(2).strip():
            inline_title = True
        if primary in ("PSALM", "PSALMS") or inline_title or _title_like(lines, i):
            seq2.append((i, v, s))
        else:
            log.append(f"NO-TITLE {fname} {primary}: line {i} value {v} "
                       f"-- dropped (not followed by a title)")
    # gap-fill from other patterns: a missing number N between two
    # accepted headings is filled by a candidate of any other pattern
    # with value N lying between them.
    if seq2:
        filled = list(seq2)
        for k in range(len(seq2) - 1):
            (l1, v1, s1), (l2, v2, s2) = seq2[k], seq2[k + 1]
            if s1 != s2 or v2 <= v1 + 1:
                continue
            for missing in range(v1 + 1, v2):
                for name, hits in kept.items():
                    if name == primary:
                        continue
                    for (i, v, m) in hits:
                        if v == missing and l1 < i < l2 and _title_like(lines, i):
                            filled.append((i, v, s1))
                            log.append(f"GAP-FILLED {fname}: {missing} at "
                                       f"line {i} via {name}")
                            break
                    else:
                        continue
                    break
        filled.sort()
        seq = filled
    else:
        seq = seq2
    out = []
    for i, v, s in seq:
        pat = primary
        # record the actual pattern that produced the heading
        for name, hits in kept.items():
            if any(h[0] == i for h in hits):
                pat = name
                break
        out.append({"line": i, "num": v, "pattern": pat, "segment": s})
    return out


# ---------------------------------------------------------------- per-file config
# pattern: primary heading pattern. books: books in file order (segment
# mapping when restart_book, quote candidates otherwise). restart_book:
# a numbering restart starts a new book (vs a new part of the same book).
# exclude_segments: whole segments (parts) dropped as front matter.
# exclude_disc: {"seg:num"} discourses dropped (intro/conclusion essays).
# sequential_chapters: {segment: (book, first_chapter)} -- discourses in
# that segment map 1:1 to consecutive biblical chapters (Daniel).
FILE_CONFIG = {
    "expositor1.txt": {"pattern": "ROMP", "books": ["Genesis"]},
    "expositor2.txt": {"pattern": "CHAP", "books": ["Exodus"],
                       # "THE CONSECRATION SERVICES" is Ex 29 (the
                       # consecration of Aaron, ch 29); gap-tiling put
                       # it at 28:1-30:38 because the tabernacle
                       # discourses overlap and 0:26's wide range
                       # covers the whole gap
                       "manual_ranges": {"0:29": (29, 1, 29, 46)}},
    "expositor3.txt": {"pattern": "CHAP", "books": ["Leviticus"]},
    "expositornum.txt": {"pattern": "ROMB", "books": ["Numbers"],
                         "exclude_disc": {"0:1"},
                         # "THE WAY AND THE LOT" is Num 33-34 (the
                         # itinerary ch 33 and the boundaries ch 34);
                         # the ref line states "Numbers xxxiii., xxxiv"
                         # and the prose list number "1." after it is
                         # not a verse
                         "manual_ranges": {"0:25": (33, 0, 34, 0)}},
    "expositordeut.txt": {"pattern": "CHAP", "books": ["Deuteronomy"],
                          # topical law-code essays with no ref; ranges
                          # from the code's structure (Deut 19-26):
                          # XX economic life (19-20), XXI justice (21-22),
                          # XXII purity (23-24), XXIII kindness (25-26)
                          "manual_ranges": {"0:20": (19, 0, 20, 0),
                                            "0:21": (21, 0, 22, 0),
                                            "0:22": (23, 0, 24, 0),
                                            "0:23": (25, 0, 26, 0)}},
    "expositorjosh.txt": {"pattern": "CHAP", "books": ["Joshua"],
                          "exclude_disc": {"0:2", "0:33"}},
    "expositor7.txt": {"pattern": "ROMP", "books": ["Judges", "Ruth"],
                       "restart_book": True},
    "expositor8.txt": {"pattern": "CHAP", "books": ["1 Samuel"]},
    "expositor2sam.txt": {"pattern": "CHAP", "books": ["2 Samuel"],
                          "exclude_disc": {"0:33"}},
    "expositor1kings.txt": {"pattern": "CHAP", "books": ["1 Kings"],
                            "exclude_disc": {"0:1", "0:2", "0:3", "0:4",
                                             "0:5", "0:6", "0:48"}},
    "expositor2kings.txt": {"pattern": "CHAP", "books": ["2 Kings"]},
    "expositor10.txt": {"pattern": "CHAPM",
                        "books": ["1 Chronicles", "2 Chronicles"]},
    "expositoreznehes.txt": {"pattern": "CHAP",
                             "books": ["Ezra", "Nehemiah", "Esther"]},
    "expositorjob.txt": {"pattern": "ROMP", "books": ["Job"]},
    "expositorpsalms1.txt": {"pattern": "PSALM", "books": ["Psalms"]},
    "expositorpsalms2.txt": {"pattern": "PSALM", "books": ["Psalms"]},
    "expositorpsalms3.txt": {"pattern": "PSALM", "books": ["Psalms"]},
    "expositorprov.txt": {"pattern": "ROMP", "books": ["Proverbs"]},
    "expositoreccl.txt": {"pattern": "ECCL", "books": ["Ecclesiastes"]},
    "expositorsonglament.txt": {"pattern": "CHAP",
                                "books": ["Song of Songs", "Lamentations"],
                                "restart_book": True,
                                "exclude_disc": {"1:1", "1:2", "1:3"}},
    "expositorisa1.txt": {"pattern": "CHAP", "books": ["Isaiah"]},
    "expositorisa2.txt": {"pattern": "CHAP", "books": ["Isaiah"],
                          "exclude_disc": {"0:1", "0:2", "0:3", "0:4"}},
    "expositorjer1.txt": {"pattern": "ROMP", "books": ["Jeremiah"],
                          # "THE CALL AND CONSECRATION" is Jer 1:4-19
                          # (the call narrative); the opening quote
                          # "the word of the Lord came unto me" is worded
                          # identically at Jer 1:4 and Jer 13:8, and the
                          # quote match scores 13:8 a hair higher
                          "manual_ranges": {"0:1": (1, 4, 1, 19)}},
    "expositorjer2.txt": {"pattern": "CHAP", "books": ["Jeremiah"],
                          "exclude_disc": {"0:35"}},
    "expositorezek.txt": {"pattern": "CHAPM", "books": ["Ezekiel"],
                          "exclude_disc": {"0:1", "0:2"}},
    "expositordan.txt": {"pattern": "CHAP", "books": ["Daniel"],
                         "exclude_segments": [0],
                         "sequential_chapters": {1: ("Daniel", 1),
                                                 2: ("Daniel", 7)}},
    "expositorprophets1.txt": {"pattern": "CHAP",
                               "books": ["Amos", "Hosea", "Micah"],
                               # 0:12 "THE BOOK OF HOSEA" and 0:24 "THE
                               # BOOK OF MICAH" are per-book intro essays:
                               # they cite a whole book (or the wrong
                               # book) as a framing citation, but expound
                               # no passage
                               "exclude_disc": {"0:1", "0:2", "0:3", "0:4",
                                                "0:5", "0:6", "0:12",
                                                "0:24"}},
    "twelve-prophets-2_gutenberg-50747.txt": {
        "pattern": "CHAP",
        "books": ["Zephaniah", "Nahum", "Habakkuk", "Obadiah", "Haggai",
                  "Zechariah", "Malachi", "Joel", "Jonah"],
        # per-book intro essays ("THE BOOK OF ZEPHANIAH / NAHUM /
        # HABAKKUK / ZECHARIAH"): they cite a whole book (or the wrong
        # book) as a framing citation, but expound no passage
        "exclude_disc": {"0:1", "0:2", "0:6", "0:9", "0:15", "0:16",
                         "0:19", "0:25", "0:31"}},
    "expositormatt.txt": {"pattern": "ROMP", "books": ["Matthew"]},
    "mark.txt": {"pattern": "MARK", "books": ["Mark"]},
    "expositorluke.txt": {"pattern": "CHAP", "books": ["Luke"]},
    "expositorjohn1.txt": {"pattern": "ROMP", "books": ["John"]},
    "expositorjohn2.txt": {"pattern": "ROMP", "books": ["John"]},
    "expositorjohnepistles.txt": {"pattern": "DISCOURSE",
                                  "books": ["1 John", "2 John", "3 John"],
                                  "exclude_segments": [0]},
    "expositoracts1.txt": {"pattern": "CHAP", "books": ["Acts"]},
    "expositoracts2.txt": {"pattern": "CHAP", "books": ["Acts"]},
    "expositorromans.txt": {"pattern": "CHAP", "books": ["Romans"],
                            "exclude_disc": {"0:1"}},
    "expositor1cor.txt": {"pattern": "ROMP", "books": ["1 Corinthians"],
                          "exclude_disc": {"0:1", "0:2"}},
    "expositor2cor.txt": {"pattern": "ROMB", "books": ["2 Corinthians"]},
    "expositorgal.txt": {"pattern": "CHAP", "books": ["Galatians"]},
    "expositoreph.txt": {"pattern": "CHAP", "books": ["Ephesians"]},
    "expositorphil.txt": {"pattern": "CHAP", "books": ["Philippians"]},
    "expositorcolphm.txt": {"pattern": "ROMP",
                            "books": ["Colossians", "Philemon"],
                            "restart_book": True},
    "expositorthess.txt": {"pattern": "ROMP",
                           "books": ["1 Thessalonians", "2 Thessalonians"],
                           "restart_book": True},
    "expositorpastoral.txt": {"pattern": "CHAP",
                              "books": ["1 Timothy", "2 Timothy", "Titus"],
                              # 0:1 "THE CHARACTER AND THE GENUINENESS OF
                              # THE PASTORAL EPISTLES" is a critical
                              # introduction, not an exposition of 1 Tim 1
                              "exclude_disc": {"0:1"}},
    "expositorheb.txt": {"pattern": "CHAP", "books": ["Hebrews"]},
    "expositorjamesjude.txt": {"pattern": "CHAP", "books": ["James", "Jude"],
                               "exclude_disc": {"0:1", "0:2", "0:3", "0:4",
                                                "0:5", "0:6"}},
    "expositorpeter.txt": {"pattern": "ROMB",
                           "books": ["1 Peter", "2 Peter"],
                           "restart_book": True,
                           # numbering runs I-XXX with no restart: 1 Pet
                           # I-XVIII, 2 Pet XIX-XXX
                           "num_book_map": {19: "2 Peter"}},
    "expositorrev.txt": {"pattern": "CHAP", "books": ["Revelation"]},
}

INTRO_WORDS = [
    "INTRODUCTION", "INTRODUCTORY", "AUTHORSHIP", "CRITICISM", "HISTORIAN",
    "HISTORY", "SURVEY", "STRUCTURE OF THE BOOK", "THEOLOGY OF THE BOOK",
    "EVIDENCE", "GENUINENESS", "CANON", "DATE AND AUTHORSHIP",
    "SOURCES AND", "HISTORICAL SETTING", "HISTORIC SETTING", "THE BOOK OF",
    "THE BOOKS OF", "AUTHENTICITY", "THE CATHOLIC EPISTLES",
    "RELATION OF THIS EPISTLE", "PERSONS ADDRESSED",
    "THE AUTHOR OF THE EPISTLE", "IMPORTANCE OF",
    "CHARACTER AND THE GENUINENESS", "TIME, PLACE, AND OCCASION",
]
CONCLUSION_WORDS = ["CONCLUSION", "SUMMARY", "THE TWO BOOKS OF",
                     "RETROSPECTIVE", "WORK FOR ISRAEL"]
# per-book intro / volume conclusion titles: these are essays about a
# book, not expositions of a passage, wherever they sit in the volume
STRONG_INTRO_WORDS = [
    "THE BOOK OF", "THE BOOKS OF", "INTRODUCTION", "INTRODUCTORY",
    "AUTHORSHIP", "THE CATHOLIC EPISTLES", "RELATION OF THIS EPISTLE",
    "PERSONS ADDRESSED", "THE AUTHOR OF THE EPISTLE",
    "CHARACTER AND THE GENUINENESS", "TIME, PLACE, AND OCCASION",
]
ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "twenty-first": 21,
    "twenty-second": 22, "twenty-third": 23, "twenty-fourth": 24,
    "twenty-fifth": 25, "twenty-sixth": 26, "twenty-seventh": 27,
    "twenty-eighth": 28, "twenty-ninth": 29, "thirtieth": 30,
    "thirty-first": 31, "thirty-second": 32, "thirty-third": 33,
    "thirty-fourth": 34, "thirty-fifth": 35, "thirty-sixth": 36,
    "thirty-seventh": 37, "thirty-eighth": 38, "thirty-ninth": 39,
}
ORD_RE = "|".join(sorted(ORDINALS, key=len, reverse=True))


def _is_intro_title(title):
    t = title.upper()
    return any(w in t for w in INTRO_WORDS)


def _is_conclusion_title(title):
    t = title.upper()
    return any(w in t for w in CONCLUSION_WORDS)


# ---------------------------------------------------------------- text cleaning
def clean_text(chunks):
    paras = []
    cur = []
    for raw in chunks:
        s = raw.strip()
        if not s:
            if cur:
                paras.append(" ".join(cur))
                cur = []
            continue
        if _is_rule_line(s):
            continue
        if re.match(r"^\[Pg\s*\d+\]$", s) or re.match(r"^\[\d+\]$", s):
            continue
        cur.append(s)
    if cur:
        paras.append(" ".join(cur))
    text = "\n\n".join(paras)
    text = re.sub(r"-\n", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _window_lines(lines, start, count=4):
    """Heading line + next `count` nonblank lines (rule lines skipped)."""
    out = [lines[start]]
    j = start + 1
    while j < len(lines) and len(out) < count + 1:
        s = lines[j].strip()
        j += 1
        if not s or _is_rule_line(s):
            continue
        out.append(lines[j - 1])
    return out


def _body_start(lines, heading_line):
    """First body line after a heading: skip title/ref lines (nonblank)."""
    return heading_line + 1


def _first_quote(body_text):
    """First double-quoted string of length >= 25 in body_text.

    Returns (quote, end_pos) or (None, None). The quote may be a long
    scripture passage (John 1:1-18 runs ~1500 chars), so the cap is 3000.
    """
    for m in re.finditer(r'"([^"]{25,3000})"', body_text):
        q = m.group(1)
        if "--" in q:
            q = q.split("--")[0]
        return q.strip(), m.end()
    return None, None


def _prose_ref(body_text, bsb, book, log, key, default_chapter=1):
    """Prose chapter/verse mentions in the opening of a discourse.

    Returns ((sc, sv, ec, ev), trustworthy) or (None, False). In order:
      (a) a clear from-to ("from the tenth verse of the first chapter
          to the end of the fourth chapter") -- trustworthy, it states
          the passage;
      (b) a verse hint in the first 800 chars ("This is expressed
          vv. 3-11.", "At ver. 27 ...") -- the chapter is the END
          chapter of the last trustworthy anchor (default_chapter);
          NOT trustworthy, it may be a cross-reference, and its verses
          are validated against the chapter's verse count;
      (c) a single distinct chapter mentioned -- not trustworthy.
    Parentheticals are stripped first: a reference inside parens
    ("(ch. i. 25)") is a cross-reference, not the discourse's passage.
    "this chapter" without a number is NOT usable.
    """
    body_text = re.sub(r"\([^)]*\)", " ", body_text)
    head = body_text[:1500]
    m = re.search(
        r"from the (" + ORD_RE + r") verse of the (" + ORD_RE + r") chapter "
        r"to the end of the (" + ORD_RE + r") chapter", head, re.I)
    if m:
        v1, c1, c2 = ORDINALS[m.group(1).lower()], ORDINALS[m.group(2).lower()], ORDINALS[m.group(3).lower()]
        if 1 <= c1 <= bsb.chapter_counts[book] and 1 <= c2 <= bsb.chapter_counts[book]:
            log.append(f"PROSE-REF {key}: {m.group(0)[:80]!r} -> "
                       f"{book} {c1}:{v1}-{c2}:end")
            return (c1, v1, c2, bsb.last_verse(book, c2)), True
    head0 = body_text[:800]
    mv = re.search(r"\bvv\.\s*(\d+)\s*[-–—]+\s*(\d+)", head0)
    if mv:
        v1, v2 = int(mv.group(1)), int(mv.group(2))
        c = default_chapter
        if 1 <= c <= bsb.chapter_counts[book] and 1 <= v1 <= v2 <= bsb.last_verse(book, c):
            log.append(f"PROSE-REF {key}: vv. {v1}-{v2} -> "
                       f"{book} {c}:{v1}-{c}:{v2}")
            return (c, v1, c, v2), False
    mv = re.search(r"\b(?:ver\.|verse)\s+(\d+)", head0, re.I)
    if mv:
        v1 = int(mv.group(1))
        c = default_chapter
        if 1 <= c <= bsb.chapter_counts[book] and 1 <= v1 <= bsb.last_verse(book, c):
            log.append(f"PROSE-REF {key}: ver. {v1} -> {book} {c}:{v1}")
            return (c, v1, c, v1), False
    # single distinct chapter mentioned as "chapter <roman>" / "ch. <roman>"
    # / "<ordinal> chapter" in the first 1000 chars
    head1 = body_text[:1000]
    chs = set()
    for mm in re.finditer(r"\bchapter\s+([ivxlcdm]+)\b", head1, re.I):
        v = roman_value(mm.group(1))
        if v:
            chs.add(v)
    for mm in re.finditer(r"\bch\.\s*([ivxlcdm]+)\b", head1, re.I):
        v = roman_value(mm.group(1))
        if v:
            chs.add(v)
    for mm in re.finditer(r"\b(" + ORD_RE + r") chapter\b", head1, re.I):
        chs.add(ORDINALS[mm.group(1).lower()])
    chs = {c for c in chs if 1 <= c <= bsb.chapter_counts[book]}
    if len(chs) == 1:
        c = chs.pop()
        log.append(f"PROSE-REF {key}: single chapter {c} in opening prose")
        return (c, 0, c, 0), False
    return None, False


# ---------------------------------------------------------------- main parse
def _truncate(lines, fname, last_heading_line, log):
    """Cut CCEL index/footer tail: first INDEX line after the last heading."""
    for i in range(last_heading_line, len(lines)):
        if lines[i].strip() in ("INDEX.", "INDEX", "Indexes", "INDEXES."):
            log.append(f"TAIL-CUT {fname}: INDEX at line {i} "
                       f"({len(lines) - i} tail lines excluded)")
            return i
    if "gutenberg" in fname:
        for i in range(last_heading_line, len(lines)):
            if lines[i].startswith("End of the Project Gutenberg"):
                log.append(f"TAIL-CUT {fname}: Gutenberg end at line {i}")
                return i
    return len(lines)


def _segments_to_range(bsb, book, segments):
    """segments -> (sc, sv, ec, ev, coverage intervals as verse indices)."""
    if not segments:
        return None
    sc, sv = segments[0][0], segments[0][1]
    ec, ev = segments[-1][2], segments[-1][3]
    cov = []
    for (a, b, c, d) in segments:
        if not (1 <= a <= bsb.chapter_counts[book] and
                1 <= c <= bsb.chapter_counts[book]):
            return None
        s_idx = bsb.verse_index(book, a, b if b else 1)
        e_idx = bsb.verse_index(book, c, d if d else bsb.last_verse(book, c))
        if s_idx is None or e_idx is None or s_idx > e_idx:
            return None
        cov.append((s_idx, e_idx))
    return (sc, sv, ec, ev, cov)


def process_file(fname, cfg, bsb, log):
    path = RAW_DIR / fname
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    key0 = fname
    if cfg["pattern"] == "ECCL":
        return process_ecclesiastes(lines, bsb, log)
    headings = find_headings(lines, cfg["pattern"], log, fname)
    if not headings:
        log.append(f"NO-HEADINGS {fname}")
        return []
    end = _truncate(lines, fname, headings[-1]["line"], log)
    lines = lines[:end]
    # discourse records
    discs = []
    for h in headings:
        hline = h["line"]
        nxt = headings[headings.index(h) + 1]["line"] if headings.index(h) + 1 < len(headings) else len(lines)
        # title: first nonblank, non-rule line after the heading (CHAPM
        # titles are inline on the heading line)
        title = ""
        if h["pattern"] == "CHAPM":
            m = PATTERNS["CHAPM"].match(lines[hline])
            title = m.group(2).strip() if m else ""
        if not title:
            for j in range(hline + 1, min(hline + 6, len(lines))):
                s = lines[j].strip()
                if s and not _is_rule_line(s):
                    title = s
                    break
        discs.append({
            "key": f"{h['segment']}:{h['num']}",
            "fname": fname, "line": hline, "end_line": nxt,
            "num": h["num"], "segment": h["segment"],
            "pattern": h["pattern"], "title": title,
            "book": None, "range": None, "coverage": [],
            "how": None, "mark_ref": h.get("mark_ref"),
        })
    # ---- pass 1: explicit refs / Mark refs / sequential chapters ----
    cur_book = cfg["books"][0]
    for d in discs:
        seg_books = cfg["books"]
        if cfg.get("restart_book") and d["segment"] < len(seg_books):
            cur_book = seg_books[d["segment"]]
        d["book"] = cur_book
        for thresh, nb in sorted(cfg.get("num_book_map", {}).items()):
            if d["num"] >= thresh:
                d["book"] = nb
        if f"{d['segment']}:{d['num']}" in cfg.get("exclude_disc", set()):
            d["how"] = "EXCLUDED-MANUAL"
            continue
        if d["segment"] in cfg.get("exclude_segments", []):
            d["how"] = "EXCLUDED-SEGMENT"
            continue
        man = cfg.get("manual_ranges", {}).get(f"{d['segment']}:{d['num']}")
        if man:
            sc, sv, ec, ev = man
            d["range"] = (sc, sv, ec, ev)
            _refresh_coverage(bsb, d)
            d["how"] = "MANUAL"
            log.append(f"MANUAL {key0} {d['key']} {d['title'][:50]!r} -> "
                       f"{d['book']} {sc}:{sv}-{ec}:{ev}")
            continue
        seq = cfg.get("sequential_chapters", {}).get(d["segment"])
        if seq:
            book, first_ch = seq
            ch = first_ch + d["num"] - 1
            if 1 <= ch <= bsb.chapter_counts[book]:
                d["book"] = book
                d["range"] = (ch, 0, ch, 0)
                d["coverage"] = [(bsb.verse_index(book, ch, 1),
                                  bsb.verse_index(book, ch, bsb.last_verse(book, ch)))]
                d["how"] = "SEQUENTIAL"
            continue
        if d["pattern"] == "MARK" and d.get("mark_ref"):
            # heading "CHAPTER <ch>:<verses>"; d["num"] is the chapter,
            # mark_ref is the verse part ("1-6", "1,2, 10-13").
            ch = d["num"]
            ref = d["mark_ref"].strip()
            vparts = [int(x) for x in re.findall(r"\d+", ref)]
            if (vparts and ":" not in ref
                    and 1 <= ch <= bsb.chapter_counts["Mark"]):
                d["range"] = (ch, min(vparts), ch, max(vparts))
                s = bsb.verse_index("Mark", ch, min(vparts))
                e = bsb.verse_index("Mark", ch, max(vparts))
                d["coverage"] = [(s, e)] if s is not None and e is not None else []
                d["how"] = "REF-MARK"
                continue
        if d["pattern"] in ("PSALM", "PSALMS"):
            m = PATTERNS["PSALM"].match(lines[d["line"]])
            if m:
                n = roman_value(m.group(1))
                d["book"] = "Psalms"
                d["range"] = (n, 0, n, 0)
                s = bsb.verse_index("Psalms", n, 1)
                e = bsb.verse_index("Psalms", n, bsb.last_verse("Psalms", n))
                d["coverage"] = [(s, e)]
                d["how"] = "REF-PSALM"
                continue
            m2 = PATTERNS["PSALMS"].match(lines[d["line"]])
            if m2:
                n1, n2 = roman_value(m2.group(1)), roman_value(m2.group(2))
                d["book"] = "Psalms"
                d["range"] = (n1, 0, n2, 0)
                s = bsb.verse_index("Psalms", n1, 1)
                e = bsb.verse_index("Psalms", n2, bsb.last_verse("Psalms", n2))
                d["coverage"] = [(s, e)]
                d["how"] = "REF-PSALMS"
                continue
        win = _window_lines(lines, d["line"], 4)
        book, segments = parse_ref_window(win, d["book"])
        if book is not None and book not in cfg["books"]:
            # a ref naming a book outside this file is a cross-reference
            # in the title area, not the discourse's passage (it poisoned
            # cur_book for the rest of the file in the first run)
            log.append(f"REF-OTHER-BOOK {key0} {d['key']} {d['title'][:40]!r} "
                       f"-> {book} (ignored)")
            book, segments = None, []
        if book and segments:
            r = _segments_to_range(bsb, book, segments)
            if r:
                d["book"] = book
                d["range"] = r[:4]
                d["coverage"] = r[4]
                d["how"] = "REF"
                cur_book = book
                continue
            log.append(f"REF-OUT-OF-RANGE {key0} {d['key']} {d['title'][:40]!r} "
                       f"segments={segments}")
        elif book and not segments:
            log.append(f"REF-NO-SPECS {key0} {d['key']} {d['title'][:40]!r}")
    # ---- pass 2: quote-trailing ref, quote-match, prose-ref ----
    # prev_ch carries the END chapter of the nearest preceding
    # trustworthy anchor per book, for bare verse hints ("vv. 3-11",
    # "At ver. 27") in sequential volumes. Only explicit refs and
    # from-to prose are trustworthy: a QUOTE or hint-based PROSE range
    # can be a false match or a cross-reference, and carrying its
    # chapter forward poisons the next hint (1 Cor XIV "ver. 23" took
    # chapter 1 from a wrongly tiled neighbour). It is updated in-loop
    # as the walk passes each anchor, so it always reflects the nearest
    # preceding anchor in file order.
    prev_ch = {}
    for d in discs:
        if d["range"] is not None and d["book"]:
            prev_ch[d["book"]] = d["range"][2]
        if d["how"] is not None:
            continue
        body = "\n".join(lines[_body_start(lines, d["line"]):d["end_line"]])
        body_flat = re.sub(r"\s+", " ", body)
        q, qend = _first_quote(body_flat[:4000])
        quote_hit = None  # (ch, vs, book)
        if q:
            # (a) the ref often trails the opening quotation:
            #   "..."--John i. 1--18.  (John vol I/II, Jeremiah, ...)
            if qend is not None:
                tail = body_flat[qend:qend + 100].lstrip()
                if tail.startswith("--"):
                    book, segments = parse_ref_window([tail], d["book"])
                    if (book in cfg["books"] and segments
                            and _segments_to_range(bsb, book, segments)):
                        r = _segments_to_range(bsb, book, segments)
                        d["book"] = book
                        d["range"] = r[:4]
                        d["coverage"] = r[4]
                        d["how"] = "REF-TAIL"
                        prev_ch[d["book"]] = d["range"][2]
                        continue
            # (b) match the quotation's opening (first ~220 chars) against
            # the BSB text; a long quotation spans many verses, so the
            # full text would dilute the word overlap. Try every book in
            # the file and take the best hit (ties go to the assigned
            # book -- e.g. the identical 1 Thess 1:1 / 2 Thess 1:1).
            qn = _norm(q[:220])
            tried = list(dict.fromkeys(
                ([d["book"]] if d["book"] else []) + cfg["books"]))
            hits = []  # (overlap, ratio, assigned?, ch, vs, book)
            for b in tried:
                if b not in bsb.verses:
                    continue
                hit = bsb.match_quote(b, qn, log, f"{key0} {d['key']}")
                if hit:
                    ch, vs, ov, ratio = hit
                    hits.append((ov, ratio, 1 if b == d["book"] else 0,
                                ch, vs, b))
            if hits:
                # within a small margin of the best score, prefer the
                # discourse's own book: 1 Thess 1:1 and 2 Thess 1:1 are
                # nearly identical, and the assigned book is the right
                # one even when the other scores a hair higher
                max_ov = max(h[0] for h in hits)
                max_ratio = max(h[1] for h in hits)
                near = [h for h in hits
                        if h[0] >= max_ov - 0.02 and h[1] >= max_ratio - 0.05]
                near.sort(key=lambda h: (-h[2], -h[0], -h[1], h[3], h[4]))
                best = near[0]
                _ov, _ratio, _a, ch, vs, b = best
                quote_hit = (ch, vs, b)
        pr, pr_trust = _prose_ref(body_flat, bsb, d["book"], log,
                                  f"{key0} {d['key']}",
                                  default_chapter=prev_ch.get(d["book"], 1))
        # a prose VERSE RANGE is an explicit passage span: prefer it over
        # a quote start; otherwise the quote start wins; otherwise prose.
        if pr and pr[1] != 0 and (pr[0], pr[1]) != (pr[2], pr[3]):
            d["range"] = pr
            s = bsb.verse_index(d["book"], pr[0], pr[1])
            e = bsb.verse_index(d["book"], pr[2], pr[3])
            d["coverage"] = [(s, e)] if s is not None and e is not None else []
            d["how"] = "PROSE"
        elif quote_hit:
            ch, vs, b = quote_hit
            d["book"] = b
            d["range"] = (ch, vs, ch, vs)
            d["coverage"] = [(bsb.verse_index(b, ch, vs),
                              bsb.verse_index(b, ch, vs))]
            d["how"] = "QUOTE"
            log.append(f"QUOTE {key0} {d['key']}: {b} {ch}:{vs} "
                       f"overlap={_ov:.2f} ratio={_ratio:.2f}")
        elif pr:
            d["range"] = pr
            s = bsb.verse_index(d["book"], pr[0], pr[1] if pr[1] else 1)
            e = bsb.verse_index(d["book"], pr[2],
                                pr[3] if pr[3] else bsb.last_verse(d["book"], pr[2]))
            d["coverage"] = [(s, e)] if s is not None and e is not None else []
            d["how"] = "PROSE"
        else:
            continue
        # only a trustworthy resolution advances the carried chapter:
        # from-to prose states its passage; a quote start or a verse
        # hint may be a false match or a cross-reference
        if d["how"] == "PROSE" and pr_trust:
            prev_ch[d["book"]] = d["range"][2]
    # ---- pass 3: ends for start-only ranges, gap tiling, fallbacks ----
    # A QUOTE/PROSE range that is only a start verse takes its end from
    # the immediately following discourse's start minus 1 (same book),
    # and only when that discourse is already resolved; otherwise a
    # QUOTE start ends at its chapter's last verse (never the book end
    # -- the old book-end rule swallowed whole volumes when the next
    # resolved start lay earlier). A chapter-level ref covers its own
    # chapter.
    for idx, d in enumerate(discs):
        if d["range"] is None or d["how"] in ("EXCLUDED-MANUAL", "EXCLUDED-SEGMENT"):
            continue
        sc, sv, ec, ev = d["range"]
        if d["how"] in ("QUOTE", "PROSE") and sc == ec and sv == ev and sv != 0:
            nxt_d = discs[idx + 1] if idx + 1 < len(discs) else None
            done = False
            if (nxt_d is not None and nxt_d["range"] is not None
                    and nxt_d["book"] == d["book"]):
                ns = (nxt_d["range"][0],
                      nxt_d["range"][1] if nxt_d["range"][1] else 1)
                if ns > (sc, sv):
                    ec2, ev2 = _prev_cv(bsb, d["book"], ns)
                    d["range"] = (sc, sv, ec2, ev2)
                    _refresh_coverage(bsb, d)
                    done = True
            if not done and d["how"] == "QUOTE":
                d["range"] = (sc, sv, sc, bsb.last_verse(d["book"], sc))
                _refresh_coverage(bsb, d)
        elif sv == 0 and ev == 0 and sc == ec:
            d["range"] = (sc, 1, sc, bsb.last_verse(d["book"], sc))
            _refresh_coverage(bsb, d)
    # Per-book intro / volume conclusion essays are excluded wherever
    # they sit (not only before the first resolved discourse): a
    # discourse titled "THE BOOK OF HOSEA" expounds no passage.
    for d in discs:
        if d["range"] is not None or d["how"] is not None:
            continue
        t = d["title"].upper()
        if any(w in t for w in STRONG_INTRO_WORDS):
            d["how"] = "EXCLUDED-INTRO"
            log.append(f"EXCLUDED-INTRO {key0} {d['key']} {d['title'][:60]!r}")
        elif any(w in t for w in CONCLUSION_WORDS):
            d["how"] = "EXCLUDED-CONCLUSION"
            log.append(f"EXCLUDED-CONCLUSION {key0} {d['key']} {d['title'][:60]!r}")
    # Gap tiling for the still-unresolved, in runs of consecutive
    # unresolved discourses (same book). A run splits the uncovered span
    # between its resolved neighbours evenly (INFERRED-SEQ); a single
    # discourse takes the whole gap (INFERRED-GAP). If the neighbours
    # abut or overlap, the run takes the chapter span from the previous
    # neighbour's start chapter to the next neighbour's start chapter.
    # Runs before the first resolved discourse of their book, and runs
    # bounded by out-of-order neighbours, are left for the fallbacks
    # below (intro exclusion / topical whole-book).
    idx = 0
    while idx < len(discs):
        d = discs[idx]
        if d["range"] is not None or d["how"] is not None:
            idx += 1
            continue
        book = d["book"] or cfg["books"][0]
        run = [d]
        j = idx + 1
        while (j < len(discs) and discs[j]["range"] is None
               and discs[j]["how"] is None
               and (discs[j]["book"] or cfg["books"][0]) == book):
            run.append(discs[j])
            j += 1
        prev_res = next((x for x in reversed(discs[:idx])
                         if x["range"] is not None and x["book"] == book),
                        None)
        next_res = next((x for x in discs[j:]
                         if x["range"] is not None and x["book"] == book),
                        None)
        if prev_res is not None:
            _fill_run(bsb, discs, run, prev_res, next_res, log, key0)
        idx = j
    # Final fallbacks for the still-unresolved.
    for idx, d in enumerate(discs):
        if d["range"] is not None or d["how"] is not None:
            continue
        book = d["book"] or cfg["books"][0]
        d["book"] = book
        # before the first resolved discourse of this book?
        first_res = next((x for x in discs if x["range"] is not None
                          and x["book"] == book), None)
        last_res = None
        for x in reversed(discs):
            if x["range"] is not None and x["book"] == book:
                last_res = x
                break
        pos = discs.index(d)
        if first_res is not None and pos < discs.index(first_res):
            if _is_intro_title(d["title"]):
                d["how"] = "EXCLUDED-INTRO"
                log.append(f"EXCLUDED-INTRO {key0} {d['key']} {d['title'][:60]!r}")
                continue
            # tile from the book start to the first resolved start - 1
            fs = first_res["range"][:2]
            if fs > (1, 1):
                ev2 = _prev_cv(bsb, book, fs)
                d["range"] = (1, 1, ev2[0], ev2[1])
                _refresh_coverage(bsb, d)
                d["how"] = "INFERRED-LEAD"
                log.append(f"INFERRED-LEAD {key0} {d['key']} {d['title'][:50]!r} -> "
                           f"{book} 1:1-{ev2[0]}:{ev2[1]}")
                continue
            d["how"] = "EXCLUDED-INTRO"
            log.append(f"EXCLUDED-INTRO {key0} {d['key']} {d['title'][:60]!r} (no room)")
            continue
        if last_res is not None and pos > discs.index(last_res):
            if _is_conclusion_title(d["title"]):
                d["how"] = "EXCLUDED-CONCLUSION"
                log.append(f"EXCLUDED-CONCLUSION {key0} {d['key']} {d['title'][:60]!r}")
                continue
            d["range"] = (1, 0, bsb.chapter_counts[book], 0)
            _refresh_coverage(bsb, d)
            d["how"] = "TOPICAL-WHOLE-BOOK"
            log.append(f"TOPICAL-WHOLE-BOOK {key0} {d['key']} {d['title'][:50]!r} -> "
                       f"{book} whole book")
            continue
        # mid-volume topical essay with no resolvable range
        d["range"] = (1, 0, bsb.chapter_counts[book], 0)
        _refresh_coverage(bsb, d)
        d["how"] = "TOPICAL-WHOLE-BOOK"
        log.append(f"TOPICAL-WHOLE-BOOK {key0} {d['key']} {d['title'][:50]!r} -> "
                   f"{book} whole book (mid-volume)")
    # ---- build rows ----
    rows = []
    for d in discs:
        if d["range"] is None or d["how"] in (
                "EXCLUDED-MANUAL", "EXCLUDED-SEGMENT", "EXCLUDED-INTRO",
                "EXCLUDED-CONCLUSION"):
            continue
        sc, sv, ec, ev = d["range"]
        text = clean_text(lines[d["line"]:d["end_line"]])
        if not text:
            log.append(f"EMPTY-TEXT {key0} {d['key']} {d['title'][:50]!r}")
            continue
        rows.append({
            "book": d["book"], "book_order": BOOK_ORDER[d["book"]],
            "start_chapter": sc, "start_verse": sv,
            "end_chapter": ec, "end_verse": ev, "text": text,
            "how": d["how"], "key": d["key"], "fname": fname,
        })
    return rows


def _next_start(discs, idx, book):
    """Start (ch, vs) of the next resolved discourse in file order (same book)."""
    for x in discs[idx + 1:]:
        if x["range"] is not None and x["book"] == book:
            return (x["range"][0], x["range"][1] if x["range"][1] else 1)
    return None


def _prev_cv(bsb, book, cv):
    """(chapter, verse) just before cv within book (verse-level)."""
    idx = bsb.verse_index(book, cv[0], cv[1])
    if idx is None or idx == 0:
        return (cv[0], 1)
    return bsb.index_to_cv(book, idx - 1)


def _refresh_coverage(bsb, d):
    book = d["book"]
    sc, sv, ec, ev = d["range"]
    s = bsb.verse_index(book, sc, sv if sv else 1)
    e = bsb.verse_index(book, ec, ev if ev else bsb.last_verse(book, ec))
    d["coverage"] = [(s, e)] if s is not None and e is not None and s <= e else []


# hows whose ranges are trustworthy anchors for carrying a chapter
# forward (explicit refs, from-to prose, sequential fills, manual
# ranges, Ecclesiastes sections); QUOTE and hint-based PROSE can
# false-match, and INFERRED ranges are themselves guesses
TRUST_HOWS = {"REF", "REF-TAIL", "REF-PSALM", "REF-MARK", "REF-PSALMS",
              "SEQUENTIAL", "MANUAL", "ECCL-SECTION", "PROSE-TRUST"}

def _fill_run(bsb, discs, run, prev_res, next_res, log, key0):
    """Fill a run of consecutive unresolved discourses (same book).

    The run splits a verse span evenly, in file order. The span is, in
    order: (1) the uncovered verses between the resolved neighbours;
    (2) if the neighbours abut or overlap, the verses of the chapter
    span from the previous neighbour's start chapter to the next
    neighbour's start chapter; (3) for a single trailing discourse
    with no next neighbour, the previous neighbour's end chapter.
    Returns False (leaving the run for the topical fallback) when the
    neighbours are out of order, or, for a trailing run with no next
    neighbour, when an earlier discourse already reaches further than
    the previous neighbour (the volume jumped back and the span to the
    book end is unknowable). For a bounded run the immediate neighbours
    define the span, so no running-maximum guard applies; overlapping
    neighbour refs are normal in this corpus (Chronicles, Leviticus)
    and are handled by the uncovered-span / chapter-span logic, not
    by refusing the fill. Nothing is assigned on failure: an earlier
    version assigned the first discourse of a run and then failed,
    stranding the rest.
    """
    book = run[0]["book"]
    n = len(bsb.by_index[book])
    prev_start = bsb.verse_index(book, prev_res["range"][0],
                                 prev_res["range"][1]
                                 if prev_res["range"][1] else 1)
    next_start = None
    if next_res is not None:
        next_start = bsb.verse_index(book, next_res["range"][0],
                                     next_res["range"][1]
                                     if next_res["range"][1] else 1)
    if next_start is not None and prev_start is not None \
            and prev_start >= next_start:
        log.append(f"FILL-SKIP {key0} run {run[0]['key']}-{run[-1]['key']} "
                   f"{book}: prev start {prev_res['range'][:2]} >= next start "
                   f"{next_res['range'][:2]} (out of order)")
        return False  # out of order here; not a sequential run
    # running maximum, only for a trailing run (no next neighbour):
    # the span to the book end is unbounded, so a stale previous
    # neighbour (an earlier discourse already reaches further -- the
    # volume jumped back) must block the fill. For a bounded run the
    # immediate neighbours define the span and earlier anchors only
    # shrink it via the uncovered computation, so no guard is needed.
    if next_res is None:
        run_pos = discs.index(run[0])
        for x in discs[:run_pos]:
            if x["range"] is not None and x["book"] == book:
                xs = bsb.verse_index(book, x["range"][0],
                                     x["range"][1] if x["range"][1] else 1)
                if xs is not None and prev_start is not None and xs > prev_start:
                    log.append(f"FILL-SKIP {key0} run {run[0]['key']}-{run[-1]['key']} "
                               f"{book}: earlier anchor starts after prev "
                               f"(volume jumped back)")
                    return False
    lo = 0
    hi = n - 1
    if prev_res["coverage"]:
        lo = prev_res["coverage"][-1][1] + 1
    if next_res is not None and next_res["coverage"]:
        hi = next_res["coverage"][0][0] - 1
    covered = []
    for x in discs:
        if x["book"] == book and x["coverage"]:
            covered.extend(x["coverage"])
    span = []
    note = ""
    if lo <= hi:
        covered.sort()
        cur = lo
        for s, e in covered:
            if e < lo or s > hi:
                continue
            if s > cur:
                span.extend(range(cur, min(s, hi + 1)))
            cur = max(cur, e + 1)
            if cur > hi:
                break
        if cur <= hi:
            span.extend(range(cur, hi + 1))
    if not span and next_res is not None:
        # neighbours abut or overlap: chapter span prev_sc..next_sc
        sc0 = prev_res["range"][0]
        sc1 = next_res["range"][0]
        if sc1 >= sc0:
            for ch in range(sc0, sc1 + 1):
                s = bsb.verse_index(book, ch, 1)
                e = bsb.verse_index(book, ch, bsb.last_verse(book, ch))
                span.extend(range(s, e + 1))
            note = " (chapter span)"
    if not span and next_res is None and len(run) == 1:
        # single trailing discourse: previous neighbour's end chapter
        ec = prev_res["range"][2]
        s = bsb.verse_index(book, ec, 1)
        e = bsb.verse_index(book, ec, bsb.last_verse(book, ec))
        span.extend(range(s, e + 1))
        note = " (trailing chapter)"
    if not span:
        log.append(f"FILL-SKIP {key0} run {run[0]['key']}-{run[-1]['key']} "
                   f"{book}: no span to tile (neighbours abut and no "
                   f"chapter span, or no trailing chapter)")
        return False
    if len(span) < len(run):
        # fewer verses than discourses: give every discourse the full
        # span (overlapping chapter-level keying) rather than stranding
        chunks = [span] * len(run)
        note += " (shared span)"
    else:
        per, extra = divmod(len(span), len(run))
        chunks = []
        pos = 0
        for k in range(len(run)):
            take = per + (1 if k < extra else 0)
            chunks.append(span[pos:pos + take])
            pos += take
    for k, d in enumerate(run):
        chunk = chunks[k]
        d["range"] = _idx_range(bsb, book, chunk[0], chunk[-1])
        _refresh_coverage(bsb, d)
        d["how"] = "INFERRED-SEQ" if len(run) > 1 else "INFERRED-GAP"
        log.append(f"{d['how']} {key0} {d['key']} {d['title'][:50]!r} -> "
                   f"{book} {d['range'][0]}:{d['range'][1]}-"
                   f"{d['range'][2]}:{d['range'][3]}"
                   f"{f' (run of {len(run)}, {k + 1}/{len(run)})' if len(run) > 1 else ''}{note}")
    return True


def _idx_range(bsb, book, s_idx, e_idx):
    sc, sv = bsb.index_to_cv(book, s_idx)
    ec, ev = bsb.index_to_cv(book, e_idx)
    return (sc, sv, ec, ev)


def process_ecclesiastes(lines, bsb, log):
    """Only the EXPOSITION part (6 sections); ranges from the matching
    TRANSLATION section refs (verified 2026-11-16):
      Prologue 1:1-11; First 1:12-2:26; Second 3:1-5:20;
      Third 6:1-8:15; Fourth 8:16-12:7; Epilogue 12:8-14.
    The Introduction (ss 1-2) and the Translation are excluded."""
    # exposition section starts
    expo_idx = None
    for i, l in enumerate(lines):
        if l.strip() == "EXPOSITION.":
            expo_idx = i
            break
    if expo_idx is None:
        log.append("ECCL: EXPOSITION. not found")
        return []
    sections = []
    for i in range(expo_idx, len(lines)):
        s = lines[i].strip()
        if s in ("THE PROLOGUE.", "FIRST SECTION.", "SECOND SECTION.",
                 "THIRD SECTION.", "FOURTH SECTION.", "THE EPILOGUE."):
            sections.append((i, s))
    ranges = {
        "THE PROLOGUE.": (1, 1, 1, 11),
        "FIRST SECTION.": (1, 12, 2, 26),
        "SECOND SECTION.": (3, 1, 5, 20),
        "THIRD SECTION.": (6, 1, 8, 15),
        "FOURTH SECTION.": (8, 16, 12, 7),
        "THE EPILOGUE.": (12, 8, 12, 14),
    }
    end = _truncate(lines, "expositoreccl.txt",
                    sections[-1][0] if sections else expo_idx, log)
    rows = []
    for k, (line, name) in enumerate(sections):
        nxt = sections[k + 1][0] if k + 1 < len(sections) else end
        sc, sv, ec, ev = ranges[name]
        text = clean_text(lines[line:nxt])
        if not text:
            log.append(f"ECCL EMPTY-TEXT {name}")
            continue
        rows.append({
            "book": "Ecclesiastes", "book_order": BOOK_ORDER["Ecclesiastes"],
            "start_chapter": sc, "start_verse": sv,
            "end_chapter": ec, "end_verse": ev, "text": text,
            "how": "ECCL-SECTION", "key": f"eccl:{name}",
            "fname": "expositoreccl.txt",
        })
        log.append(f"ECCL {name} -> Eccl {sc}:{sv}-{ec}:{ev}")
    return rows


# ---------------------------------------------------------------- main / DB write
def main():
    import datetime
    log = []
    bsb = BSB(BSB_TXT)
    BSB_CHAPTERS.update(bsb.chapter_counts)
    log.append(f"BSB loaded: {sum(len(v) for v in bsb.verses.values())} verses, "
               f"{len(bsb.verses)} books")
    all_rows = []
    per_file = {}
    for fname in sorted(FILE_CONFIG):
        rows = process_file(fname, FILE_CONFIG[fname], bsb, log)
        per_file[fname] = len(rows)
        all_rows.extend(rows)
        log.append(f"FILE {fname}: {len(rows)} rows")
    # ---- verification before writing ----
    bad = []
    for r in all_rows:
        if not r["text"] or not r["text"].strip():
            bad.append(("empty-text", r["fname"], r["key"]))
        sc, sv, ec, ev = (r["start_chapter"], r["start_verse"],
                          r["end_chapter"], r["end_verse"])
        book = r["book"]
        s_idx = bsb.verse_index(book, sc, sv if sv else 1)
        e_idx = bsb.verse_index(book, ec, ev if ev else bsb.last_verse(book, ec))
        if s_idx is None or e_idx is None or s_idx > e_idx:
            bad.append(("bad-range", r["fname"], r["key"],
                        f"{book} {sc}:{sv}-{ec}:{ev}"))
    if bad:
        for b in bad:
            log.append(f"VERIFY-FAIL {b}")
    # ---- write staging DB ----
    OUT_DB.parent.mkdir(parents=True, exist_ok=True)
    if OUT_DB.exists():
        OUT_DB.unlink()
    db = sqlite3.connect(str(OUT_DB))
    db.execute(
        "CREATE TABLE commentaries (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
        "book TEXT NOT NULL, book_order INTEGER NOT NULL, start_chapter INTEGER NOT NULL, "
        "start_verse INTEGER NOT NULL, end_chapter INTEGER NOT NULL, end_verse INTEGER NOT NULL, "
        "text TEXT NOT NULL)")
    db.execute(
        "CREATE INDEX idx_commentaries_lookup ON commentaries"
        "(source_id, book_order, start_chapter, start_verse)")
    db.execute(
        "CREATE TABLE commentary_sources (source_id TEXT PRIMARY KEY, title TEXT, "
        "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    db.execute(
        "CREATE TABLE sources (source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
        "title TEXT NOT NULL, rights TEXT NOT NULL, rights_basis TEXT NOT NULL, "
        "version TEXT, sha256 TEXT, tradition TEXT, tradition_label TEXT, "
        "sensitivity TEXT)")
    retrieved = datetime.date.today().isoformat()
    db.execute(
        "INSERT INTO commentary_sources (source_id, title, rights, rights_basis, "
        "attribution, retrieved) VALUES (?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_ROW["title"], SOURCE_ROW["rights"],
         SOURCE_ROW["rights_basis"], ATTRIBUTION, retrieved))
    db.execute(
        "INSERT INTO sources (source_id, kind, title, rights, rights_basis, "
        "version, sha256, tradition, tradition_label, sensitivity) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (SOURCE_ID, SOURCE_ROW["kind"], SOURCE_ROW["title"],
         SOURCE_ROW["rights"], SOURCE_ROW["rights_basis"], None, None,
         SOURCE_ROW["tradition"], SOURCE_ROW["tradition_label"],
         SOURCE_ROW["sensitivity"]))
    for r in all_rows:
        db.execute(
            "INSERT INTO commentaries (source_id, book, book_order, start_chapter, "
            "start_verse, end_chapter, end_verse, text) VALUES (?,?,?,?,?,?,?,?)",
            (SOURCE_ID, r["book"], r["book_order"], r["start_chapter"],
             r["start_verse"], r["end_chapter"], r["end_verse"], r["text"]))
    db.commit()
    integ = db.execute("PRAGMA integrity_check").fetchone()[0]
    total = db.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    per_book = db.execute(
        "SELECT book, COUNT(*) FROM commentaries GROUP BY book "
        "ORDER BY MIN(book_order)").fetchall()
    nulls = db.execute(
        "SELECT COUNT(*) FROM commentaries WHERE text IS NULL OR text = ''"
        ).fetchone()[0]
    print("integrity:", integ)
    print("rows:", total)
    print("null/empty text:", nulls)
    print("verify failures:", len(bad))
    for book, n in per_book:
        print(f"  {book}: {n}")
    db.close()
    LOG_PATH.write_text("\n".join(log) + "\n", encoding="utf-8")
    ROWS_PATH.write_text(json.dumps(
        [{"book": r["book"], "start_chapter": r["start_chapter"],
          "start_verse": r["start_verse"], "end_chapter": r["end_chapter"],
          "end_verse": r["end_verse"], "how": r["how"], "key": r["key"],
          "fname": r["fname"], "chars": len(r["text"])}
         for r in all_rows], indent=1), encoding="utf-8")
    print(f"TOTAL: {len(all_rows)} rows")
    print(f"DB: {OUT_DB}")
    print(f"LOG: {LOG_PATH} ({len(log)} lines)")
    print(f"ROWS: {ROWS_PATH}")


if __name__ == "__main__":
    main()
