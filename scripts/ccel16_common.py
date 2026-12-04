#!/usr/bin/env python3
"""Shared CCEL Fathers parser (ANF + NPNF) for Phos staging.

CCEL plain-text layout (verified against all 37 staged files):
  * Segments are separated by underscore-rule lines (``____...``).
  * Each segment is (usually) one section: a chapter, homily, letter,
    psalm, canon, numbered section, fragment, or a work/author title
    header, or a footnote block, or front/back matter.
  * Footnote blocks start with ``[<digits>]`` and belong to the
    immediately preceding content segment.
  * Headings look like ``Chapter 1.--Of ...``, ``Book I.``,
    ``Homily II.``, ``Letter I.``, ``Psalm XI.``, ``Chap. IX.--...``,
    ``Sec. I.--...``, ``Canon I.``, ``Epistle VIII.``, ``Hymn II.``,
    ``Sermon II.``, ``Preface.``, roman ``I. ...`` / ``XVIII.`` and
    arabic ``19. ...`` numbered sections. Case varies (Lactantius
    headings are lowercase); all heading patterns are case-insensitive.
  * A segment may carry a work title + a ``Book X.`` line + the first
    ``Chapter I.`` of that book; the LAST heading line in the segment
    starts the row, earlier ones set context.
  * Front matter (title pages, Contents lists, indexes, volume
    prefaces, ``Introductory Note`` / ``Introductory Essay`` /
    ``Prolegomena`` bodies, editor/translator prefaces, ``Elucidation``
    / ``General Note`` / ``Note.`` blocks, CCEL nav lines and footer)
    is dropped. In-work ``Preface.`` bodies by the Fathers themselves
    (e.g. Irenaeus, Origen, Cyprian, Chrysostom, Jerome) are kept.

Row design: one row per section; volume = e.g. ``ANF Vol. I`` or
``NPNF Series I, Vol. II``; title = work + book (when set) + section
heading (+ short subtitle paragraph when present).
"""
import re
import sqlite3
from pathlib import Path

RAW_ROOT = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114"
STAGING = Path.home() / "workspace/scripture-desk/data/staging"

RULE_RE = re.compile(r"^\s*_+\s*$")
DASH_RE = re.compile(r"^\s*-+\s*$")
FOOTNOTE_RE = re.compile(r"^\[\d+\]")
TRANSLATOR_RE = re.compile(r"^\[Translated by\b", re.IGNORECASE)
NAV_RE = re.compile(r"^[a-z][a-z_0-9]*\s+\S+\s+(anf|npnf)\d", re.IGNORECASE)

ROMAN = r"[IVXLCDM]+"
NUM = r"(?:[IVXLCDM]+|\d+)"

# Heading patterns tried against a single line (case-insensitive).
# Each returns (kind, num_or_None, rest). kind 'row' starts a row,
# kind 'context' only sets book/part context.
HEADING_RES = [
    ("chapter", re.compile(r"^(?:chapter|chap\.?)\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("book", re.compile(r"^book\s+(" + NUM + r")\.?\s*(?:\[\d+\])?\s*$", re.IGNORECASE)),
    # "First Book." / "From the Fifth Book." (word ordinal, not roman).
    ("bookword", re.compile(r"^(?:from the\s+)?(first|second|third|fourth|"
                            r"fifth|sixth|seventh|eighth|ninth|tenth|"
                            r"eleventh|twelfth|thirteenth|fourteenth|"
                            r"fifteenth|sixteenth|seventeenth|eighteenth|"
                            r"nineteenth|twentieth)\s+book\.?\s*$",
                            re.IGNORECASE)),
    ("homily", re.compile(r"^homily\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("letter", re.compile(r"^letter\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("epistle", re.compile(r"^epistle\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("hymn", re.compile(r"^hymn\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("psalm", re.compile(r"^psalm\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("sermon", re.compile(r"^sermon\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("discourse", re.compile(r"^discourse\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("oration", re.compile(r"^oration\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("canon", re.compile(r"^canon\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    ("caput", re.compile(r"^caput\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    # "Treatise" only when followed by "on ..." or a number: a body
    # sentence starting "treatise forming ..." is not a heading.
    ("treatise", re.compile(r"^(?:a\s+)?treatise\s+((?:on\b|[IVXLCDM0-9]+\b).*)$",
                            re.IGNORECASE)),
    ("sec", re.compile(r"^sec\.\s+(" + NUM + r")\b(.*)$", re.IGNORECASE)),
    # "§1. Introduction:--..." (Athanasius, NPNF II Vol. IV): the
    # section-sign heading. Displayed as "§ 1".
    ("sect", re.compile(r"^§\s*(" + NUM + r")\b(.*)$")),
    ("preface", re.compile(r"^preface\b(.*)$", re.IGNORECASE)),
    ("part", re.compile(r"^part\s+([IVXLCDM]+)\b(.*)$", re.IGNORECASE)),
    # Roman numeral + optional ".--" separator ("I.--From the Latin...",
    # "III. The Number of the Ecumenical Synods.").
    ("roman", re.compile(r"^(" + ROMAN + r")\.\s*(?:--\s*)?(.+)$")),
    ("roman_only", re.compile(r"^(" + ROMAN + r")\.\s*$")),
    ("arabic", re.compile(r"^(\d+)\.\s+(.+)$")),
]

CONTEXT_KINDS = {"book", "bookword", "part"}
DROP_PREFACE_RES = [
    re.compile(r"preface to the\b", re.IGNORECASE),
    re.compile(r"editor'?s preface", re.IGNORECASE),
    re.compile(r"translator'?s preface", re.IGNORECASE),
    re.compile(r"^preface to the american edition", re.IGNORECASE),
    re.compile(r"^preface to the oxford edition", re.IGNORECASE),
    # Rufinus's preface to De Principiis Book III is the translator's
    # preface, not Origen's text.
    re.compile(r"preface of rufinus", re.IGNORECASE),
]

# (filename, segment_index) whose mid-segment "Preface." body is a
# modern editor/translator introduction, not the Father's own text.
# npnf2-08 seg53: Blomfield Jackson's preface to De Spiritu Sancto.
# npnf2-12 seg367: translator's note on the title Liber Regulae Pastoralis.
EDITOR_PREFACE_SEGMENTS = {("npnf2-08.txt", 53), ("npnf2-12.txt", 367)}

INTRO_FIRST_RES = [
    re.compile(r"^introductory\b", re.IGNORECASE),
    re.compile(r"^prolegomena\b", re.IGNORECASE),
    re.compile(r"^advertisement\b", re.IGNORECASE),
]
EDITOR_NOTE_RES = [
    re.compile(r"^elucidations?\.?\s*$", re.IGNORECASE),
    re.compile(r"^general note\.?\s*$", re.IGNORECASE),
    re.compile(r"^note\.?\s*$", re.IGNORECASE),
    re.compile(r"^note by the\b", re.IGNORECASE),
]
CONTENTS_FIRST_RE = re.compile(
    r"^(contents|table of contents|index|general index|index of|elenchus|"
    r"synoptical table)\b",
    re.IGNORECASE)
INTRO_FIRST_RES = [
    re.compile(r"^introductory\b", re.IGNORECASE),
    re.compile(r"^introduction\b", re.IGNORECASE),
    re.compile(r"^prolegomena\b", re.IGNORECASE),
    re.compile(r"^advertisement\b", re.IGNORECASE),
]
EDITOR_NOTE_RES = [
    re.compile(r"^elucidations?\.?\s*$", re.IGNORECASE),
    re.compile(r"^general note\.?\s*$", re.IGNORECASE),
    re.compile(r"^note\.?\s*$", re.IGNORECASE),
    re.compile(r"^note by the\b", re.IGNORECASE),
    re.compile(r"\bnote\.?\s*$", re.IGNORECASE),
]
# Lines that split one segment into several sections (internal split):
# a Chapter heading, a "N.--Title" fragment heading, or a named
# section heading (Homily/Letter/...). The numeral must be followed by
# ".", "--", "[" or end-of-line, so "Chapter 12 of ..." (body text)
# does not qualify. Named and roman points must also be followed by a
# blank line: an intro essay can contain body sentences starting
# "Homily III. on Deut. xv. 9, ..." (npnf2-08 seg40), which are not
# section headings. Chapter points need only a preceding blank line
# (45% of real chapter headings are followed directly by body text).
SPLIT_RES = [
    re.compile(r"^(?:Chapter|Chap\.|Caput)\s+[IVXLCDM0-9]+(?:\s*[-–—.:]|\s+\[|\s*$)",
               re.IGNORECASE),
    re.compile(r"^[IVXLCDM]+\.--\s*\S"),
    re.compile(r"^(?:Homily|Letter|Epistle|Hymn|Psalm|Sermon|Canon|"
               r"Discourse|Oration|Treatise)\s+[IVXLCDM0-9]+\b", re.IGNORECASE),
]
SPLIT_FOLLOW_BLANK = (1, 2)  # indices into SPLIT_RES needing a blank after
# Eusebius footnote chunks: "On Bk. VI. chap. 2 (note 1, continued) ..."
ON_BK_RE = re.compile(r"^On Bk\.\s+[IVXLCDM]+\b", re.IGNORECASE)
# Translation markers ("Translated from Latin of Rufinus.", etc.)
TRANSLATION_RE = re.compile(
    r"^(Translated from|Translation from|From the (Latin|Greek))\b",
    re.IGNORECASE)
# Words before a period that do NOT end a sentence (abbreviations).
ABBREV = {"St", "Dr", "Mr", "Mrs", "Ms", "No", "Vol", "Vols", "Pp", "P",
          "Ed", "Chap", "Sec", "Fig", "Eq", "Vs", "Etc", "Al", "Jan",
          "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Sept", "Oct",
          "Nov", "Dec", "Lat", "Gr", "Heb", "i.e", "e.g"}
PUBLISHER_RES = [
    re.compile(r"publishing company", re.IGNORECASE),
    re.compile(r"eerdmans", re.IGNORECASE),
    re.compile(r"grand rapids", re.IGNORECASE),
    re.compile(r"t&t clark", re.IGNORECASE),
    re.compile(r"\bwm\.?\s+b\.?\b", re.IGNORECASE),
]
PROSE_MARKERS = [
    re.compile(r",\s+and the\b"), re.compile(r",\s+who\b"),
    re.compile(r",\s+which\b"), re.compile(r",\s+when\b"),
    re.compile(r",\s+for\b"), re.compile(r",\s+with\b"),
    re.compile(r"\.\s+[A-Z]"),  # sentence boundary mid-line
]
SUBTITLE_SKIP_RES = [
    re.compile(r"^\[Translated by\b", re.IGNORECASE),
    re.compile(r"^\[\d+\]\s*$"),
    re.compile(r"^-+\s*$"),
]


def drop_translator_lines(texts):
    """Drop '[Translated by ...]' lines and their continuations.

    A translator credit can wrap: '[Translated by the Rev. S.
    Thelwall, Late Scholar of Christ's College,' / 'Cantab.]'. The
    continuation line ends the bracket but does not itself match
    TRANSLATOR_RE, so it must be dropped by bracket tracking.
    """
    out = []
    in_trans = False
    for t in texts:
        if in_trans:
            if "]" in t:
                in_trans = False
            continue
        if TRANSLATOR_RE.match(t):
            if "]" not in t:
                in_trans = True
            continue
        out.append(t)
    return out


WORD_TO_ROMAN = {"first": "I", "second": "II", "third": "III",
                 "fourth": "IV", "fifth": "V", "sixth": "VI",
                 "seventh": "VII", "eighth": "VIII", "ninth": "IX",
                 "tenth": "X", "eleventh": "XI", "twelfth": "XII",
                 "thirteenth": "XIII", "fourteenth": "XIV",
                 "fifteenth": "XV", "sixteenth": "XVI",
                 "seventeenth": "XVII", "eighteenth": "XVIII",
                 "nineteenth": "XIX", "twentieth": "XX"}


def canon_translation(text):
    """Canonical translation qualifier.

    The raw text spells it several ways ("Translation from the
    Greek.", "Translated from the Greek.", "Translated from the Latin
    of Rufinus.", "From the Latin."); normalize to three forms so the
    two De Principiis translations stay distinct and consistent.
    """
    low = text.strip().rstrip(".").lower()
    if "greek" in low:
        return "Translated from the Greek"
    if "rufinus" in low:
        return "Translated from Latin of Rufinus"
    if "latin" in low:
        return "Translated from the Latin"
    return text.strip().rstrip(".")


def clean_heading_text(s):
    """De-hyphenate wraps, collapse space, strip footnote refs."""
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*\[(\d+)\]\s*", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s


def split_paragraphs(lines):
    """Group lines into paragraphs (blank-line separated)."""
    paras, cur = [], []
    for ln in lines:
        if ln.strip() == "":
            if cur:
                paras.append(cur)
                cur = []
        else:
            cur.append(ln)
    if cur:
        paras.append(cur)
    return paras


def is_title_like(line):
    """True if a single line looks like a title, not a sentence."""
    s = line.strip()
    if not s or len(s) > 110:
        return False
    if DASH_RE.match(s) or TRANSLATOR_RE.match(s):
        return True
    if s[0].islower() and not s.startswith(("a.d.", "A.D.")):
        # Lowercase title-page lines exist ("the divine institutes"),
        # but a lowercase line with sentence punctuation is prose.
        if any(c in s for c in ",;:"):
            return False
    for rx in PROSE_MARKERS:
        if rx.search(s):
            return False
    return True


def split_heading_line(line):
    """Split a heading line at its first real sentence boundary.

    E.g. 'Chap. i. 1 "In the third year of the reign of Jehoiakim."
    The Scripture narrates...' -> ('Chap. i. 1 "In the third year of
    the reign of Jehoiakim."', 'The Scripture narrates...').
    Abbreviations (St., Dr., Chap., i.e., ...) and single capitals do
    not end a sentence. Returns (line, None) when there is no split.
    """
    for m in re.finditer(r"\.\s*([\"\(\[])?\s+(?=[A-Z])", line):
        head = line[:m.start() + 1]
        w = re.search(r"(\S+)\.$", head)
        word = w.group(1) if w else ""
        if word in ABBREV or (len(word) == 1 and word.isupper()):
            continue
        if len(head) < 15 or len(head) > 160:
            continue
        return head, line[m.end():].strip()
    return line, None


def match_heading(line):
    s = line.strip()
    for kind, rx in HEADING_RES:
        m = rx.match(s)
        if m:
            groups = m.groups()
            num = groups[0] if groups else None
            rest = groups[1] if len(groups) > 1 else ""
            if kind == "bookword" and num:
                num = WORD_TO_ROMAN.get(num.lower(), num)
            return kind, num, (rest or "").strip()
    return None


def heading_display(kind, num, rest):
    base = {"chapter": "Chapter", "book": "Book", "bookword": "Book",
            "homily": "Homily",
            "letter": "Letter", "epistle": "Epistle", "hymn": "Hymn",
            "psalm": "Psalm", "sermon": "Sermon", "discourse": "Discourse",
            "oration": "Oration", "canon": "Canon", "caput": "Caput",
            "sec": "Sec.", "sect": "§", "part": "Part"}.get(kind)
    if kind == "preface":
        r = clean_heading_text(rest)
        r = re.sub(r"^[-–—.:]+\s*", "", r)
        if not r:
            return "Preface"
        if re.match(r"^(of|to|for)\b", r, re.IGNORECASE):
            return "Preface " + r
        return "Preface — " + r
    if kind == "treatise":
        return clean_heading_text("Treatise " + rest) if rest else "Treatise"
    if kind == "roman":
        return clean_heading_text((num or "") + ". " + rest)
    if kind == "roman_only":
        return (num or "").strip()
    if kind == "arabic":
        return "Section " + (num or "")
    if base:
        n = (num or "")
        if re.fullmatch(r"[ivxlcdm]+", n):
            n = n.upper()
        disp = base + " " + n
        if rest:
            r = clean_heading_text(rest)
            # "--" or "." separator between number and subtitle
            r = re.sub(r"^[-–—.]+\s*", "", r)
            if r:
                disp += " — " + r
        return disp.strip(" —")
    return clean_heading_text((num or "") + " " + rest)


class VolumeParser:
    def __init__(self, fname, volume_label, source_id):
        self.fname = fname
        self.volume = volume_label
        self.source_id = source_id
        self.rows = []          # (source_id, volume, title, text)
        self.log = []
        self.dropped = {}
        self.work = None
        self.prev_work = None  # work before the current one (fragment
        # escape: a "Book N." heading after a fragment restores it)
        self.book = None
        self.part = None
        self.subwork = None
        self.translation = None
        self.in_intro = False
        self.in_backmatter = False
        self.in_elucidation = False
        self.last_row = None
        self.prev_action = None  # 'row' | 'footnote' | 'drop' | 'header'
        self.work_rows = 0      # rows emitted for current work (salutation test)

    def _set_work(self, w):
        """Set the current work, remembering the previous one."""
        if w and w != self.work:
            self.prev_work = self.work
            self.work = w

    def _first_para_title(self, seg):
        """First-paragraph text if it is a title-like work title.

        Same test _emit_untitled uses for a title-like first paragraph:
        blank-separated from the body, at most 110 chars, uppercase
        start, no prose markers, not a numbered paragraph. Returns the
        cleaned text, or None.
        """
        paras = split_paragraphs(seg)
        paras = [p for p in paras if any(t.strip() for t in p)]
        if len(paras) < 2:
            return None
        first_text = clean_heading_text(
            " ".join(t.strip() for t in paras[0]))
        if len(first_text) <= 110 and first_text \
                and not re.match(r"^\d+\.\s", first_text) \
                and not any(rx.search(first_text) for rx in PROSE_MARKERS) \
                and first_text[0].isupper():
            return first_text
        return None

    def drop(self, reason, seg_idx, first):
        self.dropped[reason] = self.dropped.get(reason, 0) + 1
        self.prev_action = "drop"

    def parse_file(self, path):
        text = path.read_text(encoding="utf-8", errors="replace")
        assert "Rights: Public Domain" in text.splitlines()[5] or \
            "Rights: Public Domain" in "\n".join(text.splitlines()[:15]), \
            f"{self.fname}: no PD header"
        lines = text.splitlines()
        segments = []
        cur = []
        for ln in lines:
            if RULE_RE.match(ln):
                segments.append(cur)
                cur = []
            else:
                cur.append(ln)
        segments.append(cur)
        for idx, seg in enumerate(segments):
            self.parse_segment(idx, seg)
        return self.rows

    # -- segment handling -------------------------------------------------
    def parse_segment(self, idx, seg):
        nb = [(i, ln.strip()) for i, ln in enumerate(seg) if ln.strip()]
        if not nb:
            return  # empty segment: transparent
        first = nb[0][1]
        chars = sum(len(ln) for ln in seg)

        if self.in_backmatter:
            self.drop("backmatter", idx, first)
            return

        # CCEL header block / footer / nav lines
        if first.startswith("Title:"):
            self.drop("ccel-header", idx, first)
            return
        if first.startswith("This document is from the Christian Classics"):
            self.drop("ccel-footer", idx, first)
            return
        if "ccel.org" in first and first[0].islower():
            self.drop("ccel-nav", idx, first)
            return
        if NAV_RE.match(first):
            self.drop("ccel-nav", idx, first)
            return

        # Footnote block: belongs to the preceding content row.
        if FOOTNOTE_RE.match(first):
            if self.prev_action in ("row", "footnote") and self.last_row is not None:
                foot = self.clean_body(seg)
                if foot:
                    src, vol, title, txt = self.last_row
                    self.last_row = (src, vol, title, txt + "\n\n" + foot)
                    self.rows[-1] = self.last_row
                self.prev_action = "footnote"
            else:
                self.drop("footnote-orphan", idx, first)
            return

        # --- First-line classification BEFORE any heading search: a
        # segment that opens with an editor/intro/contents heading is
        # dropped whole; its inner "I." / "Chapter" lines are not rows.
        # Only prose "Contents." segments fall through to the heading
        # path. The intro/editor-note/preface/summary checks scan the
        # first 4 non-blank lines (title + "Introduction." segments,
        # anf09 seg6), unless the first line is itself a heading.
        contents_prose = False
        early = [t for _, t in nb[:4] if not DASH_RE.match(t)]
        if early and match_heading(early[0]):
            early = early[:1]
        if CONTENTS_FIRST_RE.match(first):
            if self._is_list_like(nb) or chars < 200:
                if re.match(r"^index", first, re.IGNORECASE):
                    self.in_backmatter = True
                self.drop("contents-index", idx, first)
                return
            contents_prose = True
        elif re.search(r"\bcaptions?\b", first, re.IGNORECASE) \
                and self._is_list_like(nb):
            # "The Captions of the Arabic Canons..." (npnf2-14 seg83):
            # a list of canon captions, not the canons themselves.
            self.drop("captions-list", idx, first)
            return
        elif any(rx.match(t) for t in early for rx in INTRO_FIRST_RES):
            self.in_intro = True
            self.drop("intro", idx, first)
            return
        elif any(rx.match(t) for t in early for rx in EDITOR_NOTE_RES):
            if any(re.match(r"^elucidations?\.?\s*$", t, re.IGNORECASE)
                   for t in early):
                # An Elucidations section has numbered sub-sections in
                # following segments; drop those too until the next work,
                # book, or chapter heading.
                self.in_elucidation = True
            self.drop("editor-note", idx, first)
            return
        elif any(rx.match(t) for t in early for rx in DROP_PREFACE_RES):
            self.drop("editor-preface", idx, first)
            return
        elif any(re.match(r"^summary\b", t, re.IGNORECASE) for t in early) \
                and len(re.findall(r"\bChapter\s+[IVXLCDM0-9]+\b",
                                   "\n".join(seg), re.IGNORECASE)) >= 2:
            # "Summary." listing the chapters (Great Catechism).
            self.drop("summary-contents", idx, first)
            return
        # Eusebius footnote continuation: "On Bk. VI. chap. 2 (note 1,
        # continued). ..." belongs to the preceding row.
        if ON_BK_RE.match(first):
            if self.prev_action in ("row", "footnote") and self.last_row is not None:
                foot = self.clean_body(seg)
                if foot:
                    src, vol, title, txt = self.last_row
                    self.last_row = (src, vol, title, txt + "\n\n" + foot)
                    self.rows[-1] = self.last_row
                self.prev_action = "footnote"
            else:
                self.drop("footnote-orphan", idx, first)
            return
        # A contents page at the very start of a volume (first line a
        # roman heading, e.g. npnf1-01 seg6 "I. Prolegomena: ...").
        if self.work is None and not self.rows:
            h0 = match_heading(first)
            if h0 and h0[0] in ("roman", "roman_only", "arabic") \
                    and self._is_list_like(nb):
                self.drop("frontmatter-roman", idx, first)
                return

        # Internal split: one segment holding several sections.
        if self._try_split(idx, seg, nb):
            return

        # Heading scan: only the header block at the segment start.
        heads = self._scan_heads(nb)
        if heads:
            self.parse_heading_segment(idx, seg, nb, heads)
            return

        # No heading line.
        if contents_prose:
            self._emit_untitled(idx, seg, nb, "Contents")
            return
        # Inside an Introductory Note / Essay / Prolegomena body: only a
        # work-title header or a real content heading can end it.
        if self.in_intro:
            if self._try_header(idx, seg, nb):
                return
            if self._looks_like_content(seg, nb):
                # The work's text following its introduction (Gospel of
                # Peter verses, Diatessaron "[Section I]").
                self.in_intro = False
            else:
                # A work title opening its text ("Life of Antony." +
                # prologue) after its introduction: the title-like first
                # paragraph is the new work, not intro prose. Set the
                # work (clearing the old work's book/part) and clear the
                # intro so the segment is emitted as the work's opening
                # row and its numbered sections follow.
                wt = self._first_para_title(seg)
                if wt and wt.rstrip(".").lower() != \
                        (self.work or "").rstrip(".").lower():
                    self._set_work(wt)
                    self.book = None
                    self.part = None
                    self.subwork = None
                    self.in_intro = False
                else:
                    self.drop("intro-body", idx, first)
                    return
        # All-caps table/front-matter segment.
        letters = [c for ln in seg for c in ln if c.isalpha()]
        if letters and sum(1 for c in letters if c.isupper()) / len(letters) >= 0.9 \
                and len(nb) > 3:
            self.drop("allcaps-frontmatter", idx, first)
            return
        # Gibberish / single-word fragments of title pages.
        words = first.split()
        if chars < 40 and (len(words) <= 1 or
                           sum(1 for w in words if len(w) == 1) * 2 >= len(words)):
            self.drop("tiny-fragment", idx, first)
            return

        # Header-only segment (work/author/book/part title, no body)?
        if self._try_header(idx, seg, nb):
            return

        # Default: a content row.
        self._emit_untitled(idx, seg, nb, None)

    def _looks_like_content(self, seg, nb):
        """True when an intro-flagged segment is actually a work's text:
        a Diatessaron '[Section I]' marker, or numbered verse lines
        ('1  But of the Jews...') as in the Gospel of Peter."""
        if any(re.match(r"^\[Section [IVXLCDM0-9]+\]$", t) for _, t in nb):
            return True
        verses = sum(1 for _, t in nb if re.match(r"^\d+\s{1,2}[A-Z]", t))
        return verses >= 3

    def _scan_heads(self, nb, first_row_only=False):
        """Header-block heading scan.

        Only the header block at the segment start is scanned: heading
        lines, dash lines, translator lines and title-like lines. The
        first body-like line ends the block. A numbered paragraph
        ("1. In the first place...") after a Chapter heading is body,
        not a row heading; a bare arabic/roman number is only a row
        heading when no title line precedes it in the block (a treatise
        title followed by "1." paragraphs is one row, not "Section 1").
        A titled roman section ("I.--The Testament of Reuben...") is a
        row heading even after a work-title line. Translation-marker
        lines ("From the Latin.") are qualifiers, not title lines.
        With first_row_only (split chunks), the chunk's first heading
        is its section by construction; a subordinate "Chap." line
        inside a fragment must not override it.
        """
        heads = []
        seen_row = False
        title_lines = 0
        context_seen = False
        in_trans = False
        for pos in range(min(12, len(nb))):
            line = nb[pos][1]
            if in_trans:
                if "]" in line:
                    in_trans = False
                continue
            if TRANSLATOR_RE.match(line):
                if "]" not in line:
                    in_trans = True
                continue
            if DASH_RE.match(line):
                continue
            if TRANSLATION_RE.match(line):
                continue
            h = match_heading(line)
            if h:
                kind, num, rest = h
                if kind in ("arabic", "roman_only"):
                    # A bare number after a title line or after a
                    # book/part heading ("Book II." + "1.") is a
                    # numbered paragraph of that book, not a section.
                    if seen_row or title_lines > 0 or context_seen:
                        break
                    heads.append((pos, kind, num, rest))
                    if first_row_only:
                        break
                    continue
                if kind == "roman":
                    # A titled roman section ("I.--The Testament of
                    # Reuben...") is a row heading even after a
                    # work-title line, and it is the row heading: a
                    # following arabic "1." is its body, not a
                    # competing heading.
                    if seen_row:
                        break
                    heads.append((pos, kind, num, rest))
                    seen_row = True
                    if first_row_only:
                        break
                    continue
                heads.append((pos, kind, num, rest))
                if kind in CONTEXT_KINDS:
                    context_seen = True
                if kind not in CONTEXT_KINDS:
                    seen_row = True
                    if first_row_only:
                        break
                continue
            if is_title_like(line):
                title_lines += 1
                continue
            break
        return heads

    def _split_points(self, seg, nb):
        """Split-point nb positions grouped by family.

        Precedence: roman (fragment collections) beats chapter (a
        fragment's internal "Chap. i. 3." references are not sections);
        chapter beats caput beats named. Named and roman points must
        also be followed by a blank line: an intro essay can contain
        body sentences starting "Homily III. on Deut. xv. 9, ..."
        (npnf2-08 seg40), which are not section headings. A single
        point beyond the first 12 non-blank lines also splits.
        """
        by_family = {"roman": [], "chapter": [], "caput": [], "named": []}
        for pos in range(len(nb)):
            fidx, line = nb[pos]
            if fidx != 0 and seg[fidx - 1].strip() != "":
                continue
            fam = None
            if SPLIT_RES[0].match(line):
                fam = "caput" if line.lower().startswith("caput") else "chapter"
            elif SPLIT_RES[1].match(line):
                fam = "roman"
            elif SPLIT_RES[2].match(line):
                fam = "named"
            if fam is None:
                continue
            if fam in ("roman", "named", "caput"):
                if fidx + 1 < len(seg) and seg[fidx + 1].strip() != "":
                    continue
            by_family[fam].append(pos)
        for fam in ("roman", "chapter", "caput", "named"):
            if len(by_family[fam]) >= 2:
                return fam, by_family[fam]
        for fam in ("roman", "chapter", "caput", "named"):
            if len(by_family[fam]) == 1 and by_family[fam][0] > 11:
                return fam, by_family[fam]
        return None, []

    def _try_split(self, idx, seg, nb):
        """Split one segment holding several sections into per-section
        chunks. Returns True when split. The text before the first
        split point becomes book/subwork context (a Vision title, a
        Letter heading, a bare roman Book number); if it is longer
        than 200 chars it is body prose, and the segment is left whole
        (unless it is a very long intro essay preceding many sections,
        in which case the pre-text is dropped and logged)."""
        fam, points = self._split_points(seg, nb)
        if not points:
            return False
        first_pos = points[0]
        pre_nb = [t for _, t in nb[:first_pos]]
        pre_nb = drop_translator_lines(pre_nb)
        pre_text = clean_heading_text(" ".join(
            t for t in pre_nb if not DASH_RE.match(t)))
        # A bare roman numeral is a Book marker only when no title
        # line follows it in the pre-text ("I." before "Apology." is
        # a Part marker, not a Book).
        pre_has_title = any(
            is_title_like(t) for t in pre_nb
            if not DASH_RE.match(t) and not match_heading(t)
            and not re.fullmatch(r"[IVXLCDM]+\.", t.strip()))
        saved = (self.book, self.part, self.subwork)
        sub_bits = []
        for t in pre_nb:
            if DASH_RE.match(t) or TRANSLATOR_RE.match(t):
                continue
            if re.fullmatch(r"[IVXLCDM]+\.", t.strip()):
                if fam in ("chapter", "caput") and not pre_has_title:
                    self.book = "Book " + t.strip().rstrip(".").upper()
                else:
                    sub_bits.append(t.strip())
                continue
            h = match_heading(t)
            if h:
                kind, num, rest = h
                if kind in ("book", "bookword"):
                    self.book = "Book " + num.upper()
                elif kind == "part":
                    self.part = "Part " + num.upper()
                else:
                    sub_bits.append(heading_display(kind, num, rest))
                continue
            sub_bits.append(t)
        subwork = clean_heading_text(" ".join(sub_bits)) if sub_bits else None
        if subwork and len(subwork) > 200:
            subwork = None
        if len(pre_text) > 200:
            # Long pre-text: body prose, not a container title. Leave
            # the segment whole, unless it is a long intro essay
            # preceding many sections (drop the essay, keep sections).
            self.book, self.part, self.subwork = saved
            if len(points) >= 5 and sum(len(x) for x in seg) > 20000 \
                    and pre_nb and match_heading(pre_nb[0]) \
                    and match_heading(pre_nb[0])[0] in ("roman", "roman_only"):
                self.log.append(f"  {self.fname} seg{idx}: dropped long "
                                f"intro pre-text ({len(pre_text)} chars) "
                                f"before {len(points)} {fam} sections")
            else:
                return False
            subwork = None
        if subwork:
            self.subwork = subwork
        bounds = [nb[p][0] for p in points] + [len(seg)]
        for c in range(len(points)):
            chunk = seg[bounds[c]:bounds[c + 1]]
            cnb = [(i, ln.strip()) for i, ln in enumerate(chunk) if ln.strip()]
            if not cnb:
                continue
            heads = self._scan_heads(cnb, first_row_only=True)
            if heads:
                self.parse_heading_segment(idx, chunk, cnb, heads)
            else:
                self._emit_untitled(idx, chunk, cnb, None)
        self.book, self.part, self.subwork = saved
        return True

    def _is_list_like(self, nb):
        lines = [t for _, t in nb]
        short = sum(1 for t in lines if len(t) < 70)
        return short * 2 >= len(lines)

    def _try_header(self, idx, seg, nb):
        """Header-only segment: set work/book/part context, emit no row."""
        lines = [t for _, t in nb if not DASH_RE.match(t)]
        lines = drop_translator_lines(lines)
        # Translation markers ("Translated from Latin of Rufinus.") set
        # the translation qualifier, not the work title.
        trans = [t for t in lines if TRANSLATION_RE.match(t)]
        new_translation = canon_translation(trans[-1]) if trans else None
        lines = [t for t in lines if not TRANSLATION_RE.match(t)]
        # Attribution block ("The Gospel of Peter." / "by" / "Professor
        # J. Armitage Robinson." / "Editor of the Cambridge Texts and
        # Studies" / ...; "Translated by Alexander Walker, Esq., ..."):
        # everything from the "by" / "Translated by" line on is
        # attribution, not the work title - but only when the lines
        # after it are credit-like (title-like or a wrapped
        # continuation). A fragment whose text follows its translator
        # credit ("Fragment from the First Book of the de Principiis."
        # / "Translated by Jerome..." / '"It is an evidence of great
        # negligence...') is NOT a header: its body is real content.
        for i, t in enumerate(lines):
            if re.match(r"^(by|translated by)\b", t, re.IGNORECASE):
                tail = lines[i:]
                # A credit block is short (the credit line plus at most
                # a few short continuations). A fragment whose text
                # follows its translator credit ("Fragment from the
                # First Book of the de Principiis." / "Translated by
                # Jerome..." / '"It is an evidence of great
                # negligence...') is NOT a header: its body is real
                # content, so the segment must fall through to the
                # untitled-row path instead of being swallowed here.
                # Credit continuations carry initials ("Professor J.
                # Armitage Robinson."), which is_title_like flags as
                # prose, so the test here is length + quote, not
                # title-likeness.
                cont = tail[1:]
                body_like = any(
                    x.startswith('"') or len(x) > 70 for x in cont)
                if not body_like and sum(len(x) for x in tail) <= 200:
                    lines = lines[:i]
                else:
                    return False
                break
        if not lines or len(lines) > 12:
            return False
        if sum(len(t) for t in lines) > 600:
            return False
        if not all(is_title_like(t) for t in lines):
            return False
        joined = clean_heading_text(" ".join(lines))
        if any(rx.search(joined) for rx in PUBLISHER_RES):
            # Printer's imprint, not a work title (vol. III title page).
            return False
        # A bare "Book First.--Visions." / "First Book." / "From the
        # Fifth Book." header is a book marker, not a work title.
        if re.fullmatch(r"Book\s+(First|Second|Third|Fourth|Fifth|Sixth|"
                        r"Seventh|Eighth|Ninth|Tenth|[IVXLCDM]+|\d+)"
                        r"\s*\.?\s*(?:--\s*.+)?", joined, re.IGNORECASE):
            self.book = joined
            self.prev_action = "header"
            return True
        _bw = re.fullmatch(r"(?:from the\s+)?(first|second|third|fourth|"
                           r"fifth|sixth|seventh|eighth|ninth|tenth|"
                           r"eleventh|twelfth|thirteenth|fourteenth|"
                           r"fifteenth|sixteenth|seventeenth|eighteenth|"
                           r"nineteenth|twentieth)\s+book\.?\s*",
                           joined, re.IGNORECASE)
        if _bw:
            self.book = "Book " + WORD_TO_ROMAN[_bw.group(1).lower()]
            self.prev_action = "header"
            return True
        if "index" in joined.lower():
            # Back-matter index heading (e.g. "Subject Indexes"): the
            # volume's content is over; drop this and everything after.
            self.in_backmatter = True
            self.drop("backmatter-index", idx, nb[0][1])
            return True
        # Book / Part markers inside the header.
        bm = re.search(r"\bBook\s+([IVXLCDM]+)\b", joined, re.IGNORECASE)
        pm = re.search(r"\bPart\s+([IVXLCDM]+)\b", joined, re.IGNORECASE)
        if bm:
            self.book = "Book " + bm.group(1).upper()
        if pm:
            self.part = "Part " + pm.group(1).upper()
        # A short single title sets the current work (and clears intro);
        # a long multi-work listing does neither.
        if len(joined) <= 250 and len(lines) <= 4:
            # Strip a trailing "Book X" / "Part X" from the work title.
            work = re.sub(r"\s*[:,]?\s*Book\s+[IVXLCDM]+\.?$",
                          "", joined, flags=re.IGNORECASE).strip()
            work = re.sub(r"\s*[:,]?\s*Part\s+[IVXLCDM]+.*$",
                          "", work, flags=re.IGNORECASE).strip()
            if len(work.split()) >= 2:
                cur = (self.work or "").rstrip(".")
                new = work.rstrip(".")
                if cur and cur.lower().startswith(new.lower()) \
                        and (len(cur) == len(new)
                             or cur[len(new)] in " .,:;"):
                    # Shorter repeat of the current work ("The Pastor"
                    # after "The Pastor of Hermas"): keep the fuller one.
                    pass
                elif work != self.work:
                    self._set_work(work)
                    self.book = self.book if bm else None
                    self.part = self.part if pm else None
                    self.translation = new_translation
                    self.work_rows = 0
                elif new_translation:
                    self.translation = new_translation
                self.in_intro = False
                self.in_elucidation = False
        self.in_elucidation = False
        self.prev_action = "header"
        return True

    # -- heading segments --------------------------------------------------
    def parse_heading_segment(self, idx, seg, nb, heads):
        # Earlier heading lines set context; the last one starts the row.
        row_pos, row_kind, row_num, row_rest = heads[-1]
        if self.in_elucidation:
            if row_kind in ("roman", "roman_only", "arabic"):
                self.drop("elucidation-section", idx, nb[row_pos][1])
                self.log.append(f"  {self.fname} seg{idx}: dropped elucidation "
                                f"subsection {nb[row_pos][1][:60]!r}")
                return
            self.in_elucidation = False
        head_positions = {pos for pos, _, _, _ in heads}
        # A "Book N." heading after a fragment restores the parent work
        # (De Principiis Books II-IV follow the "Fragment from the First
        # Book" and belong to Origen De Principiis). This fires whether
        # the book heading is the row heading or an earlier heading
        # ("Book II." + "Chapter I.--On the World.").
        if any(kind in ("book", "bookword") for _, kind, _, _ in heads) \
                and (self.work or "").lower().startswith("fragment") \
                and self.prev_work:
            self.work = self.prev_work
        for pos, kind, num, rest in heads[:-1]:
            if kind in ("book", "bookword"):
                self.book = "Book " + num.upper()
            elif kind == "part":
                self.part = "Part " + num.upper()
            elif kind in ("roman", "roman_only") and not rest \
                    and row_kind in ("chapter", "caput"):
                # A bare roman numeral before a chapter heading is a
                # Book marker (Hippolytus On Daniel, "III." + "Chap. i.")
                # -- unless title lines intervene (a bare "I." before
                # "Apology." + "Chapter I." is a Part marker, not a Book).
                between = [t for p, (_, t) in enumerate(nb)
                           if pos < p < row_pos
                           and p not in head_positions
                           and not DASH_RE.match(t)]
                between = drop_translator_lines(between)
                if not any(is_title_like(t) for t in between):
                    self.book = "Book " + num.upper()
        # Pre-heading lines: work title / dash lines only -- earlier
        # heading lines (Book/Part) are context, not work title.
        # Translator lines (and their wrapped continuations, "Cantab.]")
        # are dropped, not joined into the work title.
        pre_lines = [t for p, (_, t) in enumerate(nb[:row_pos])
                     if p not in head_positions and not DASH_RE.match(t)]
        pre_lines = drop_translator_lines(pre_lines)
        # Drop a repeated work name ("Apology." + "The Apology. [77]").
        deduped = []
        seen_norm = set()
        for t in pre_lines:
            norm = re.sub(r"\s*\[\d+\]\s*", " ", t.strip())
            norm = re.sub(r"^(the|a|an)\s+", "", norm.strip().lower())
            norm = norm.strip().rstrip(".;:")
            if norm and norm in seen_norm:
                continue
            seen_norm.add(norm)
            deduped.append(t)
        pre_lines = deduped
        trans_lines = [t for t in pre_lines if TRANSLATION_RE.match(t)]
        if trans_lines:
            # "Translated from Latin of Rufinus." qualifies the work
            # (disambiguates the two De Principiis translations).
            self.translation = canon_translation(trans_lines[-1])
        pre_lines = [t for t in pre_lines if not TRANSLATION_RE.match(t)]
        # An unbracketed translator credit ("Translated by Alexander
        # Walker, Esq., ...") is attribution, not a work title.
        for i, t in enumerate(pre_lines):
            if re.match(r"^(by|translated by)\b", t, re.IGNORECASE):
                pre_lines = pre_lines[:i]
                break
        pre_joined = clean_heading_text(" ".join(pre_lines)) if pre_lines else ""
        if pre_joined and len(pre_joined) <= 250 and row_kind not in ("book", "bookword"):
            # A work title precedes the row heading in this segment.
            if self.work != pre_joined and not any(
                    w in pre_joined.lower()
                    for w in ("contents", "elenchus")):
                self._set_work(pre_joined)
                if not trans_lines:
                    self.translation = None
                self.work_rows = 0
                self.in_intro = False
        if row_kind in ("book", "bookword"):
            self.book = "Book " + row_num.upper()
            if pre_joined:
                w = re.sub(r"\s*[:,]?\s*Book\s+[IVXLCDM]+\.?$",
                           "", pre_joined, flags=re.IGNORECASE).strip()
                if w and len(w.split()) >= 2:
                    if self.work != w:
                        self._set_work(w)
                        if not trans_lines:
                            self.translation = None
                        self.work_rows = 0
            self.in_intro = False
        if row_kind == "part":
            self.part = "Part " + row_num.upper()

        # Editor/translator prefaces are dropped, not ingested.
        disp = heading_display(row_kind, row_num, row_rest)
        if row_kind == "preface" and any(rx.search(disp) for rx in DROP_PREFACE_RES):
            self.in_intro = True
            self.drop("editor-preface", idx, nb[row_pos][1])
            return
        if (self.fname, idx) in EDITOR_PREFACE_SEGMENTS and row_kind == "preface":
            self.drop("editor-preface", idx, nb[row_pos][1])
            self.log.append(f"  {self.fname} seg{idx}: dropped editor preface "
                            f"under work title {pre_joined!r}")
            return
        if self.in_intro and row_kind in ("roman", "roman_only", "arabic"):
            # The work's own text starting under its title (the
            # Testaments: "The Testaments of the Twelve Patriarchs."
            # + "I.--The Testament of Reuben...") ends the intro.
            if pre_joined and pre_joined.rstrip(".").lower() == \
                    (self.work or "").rstrip(".").lower():
                self.in_intro = False
            else:
                self.drop("intro-section", idx, nb[row_pos][1])
                self.log.append(f"  {self.fname} seg{idx}: dropped intro "
                                f"subsection {nb[row_pos][1][:60]!r}")
                return
        if row_kind == "preface" and self.work is None and not pre_joined:
            self.drop("volume-preface", idx, nb[row_pos][1])
            return
        if row_kind == "roman" and ";" in row_rest \
                and re.search(r";\s*[IVXLCDM]+\.", row_rest):
            # Title-page listing ("I. Apologetic; II. Anti-Marcion;
            # III. Ethical"), not a section.
            self.drop("frontmatter-roman", idx, nb[row_pos][1])
            return

        # Heading text and body start.
        extra_body_line = None
        body_includes_head = False
        if row_kind in ("roman", "roman_only", "arabic"):
            # A numbered section: the text after the numeral is a real
            # title only when it ends with terminal punctuation and is
            # short; otherwise it is the body text itself (e.g. "I.
            # Those who bestow laudatory addresses on the rich...").
            rest = row_rest
            following = nb[row_pos + 1:]
            if not following:
                if not rest:
                    self.prev_action = "header"
                    return
                disp = (row_num or "") if row_kind != "arabic" \
                    else "Section " + (row_num or "")
                body = self._clean_text(rest)
                title = self._compose_title(disp, [])
                self._emit(title, body, idx)
                self.in_intro = False
                return
            if rest and (rest[-1] in ".!?" or rest.endswith("]")) \
                    and len(rest) <= 110:
                if row_kind == "arabic":
                    disp = "Section " + (row_num or "") + " — " + \
                        clean_heading_text(rest)
                else:
                    disp = clean_heading_text((row_num or "") + ". " + rest)
                body_start_idx = nb[row_pos][0] + 1
                body_lines = seg[body_start_idx:]
            else:
                disp = (row_num or "") if row_kind != "arabic" \
                    else "Section " + (row_num or "")
                body_start_idx = nb[row_pos][0]
                body_lines = seg[body_start_idx:]
                body_includes_head = True
            hlines = [nb[row_pos][1]]
        else:
            # Heading text: split a first line that runs into body text
            # ("Chap. i. 1 \"...\" The Scripture narrates..."), else
            # join wrapped lines until a line ends with ".".
            hlines = [nb[row_pos][1]]
            head0, remainder = split_heading_line(hlines[0])
            if remainder:
                hlines[0] = head0
                extra_body_line = remainder
            else:
                j = row_pos + 1
                while j < len(nb) and len(hlines) < 4:
                    prev = hlines[-1]
                    if prev.endswith((".", "!", "?", "]")) and row_kind != "chapter":
                        break
                    if prev.endswith((".", "!", "?")):
                        break
                    nxt = nb[j][1]
                    if DASH_RE.match(nxt) or TRANSLATOR_RE.match(nxt):
                        break
                    if re.match(r"^\d+\.\s", nxt) or nxt.startswith('"'):
                        break
                    hlines.append(nxt)
                    j += 1
            head_text = clean_heading_text(" ".join(hlines))
            # Re-derive display from the joined heading text for
            # chapters etc.
            if row_kind in ("chapter", "homily", "letter", "epistle", "hymn",
                            "psalm", "sermon", "discourse", "oration", "canon",
                            "caput", "sec", "sect", "treatise", "preface"):
                disp = self._display_from_text(row_kind, row_num, head_text)
            body_start_idx = nb[row_pos + len(hlines) - 1][0] + 1
            body_lines = seg[body_start_idx:]
        if extra_body_line:
            body_lines = [extra_body_line] + body_lines
        # Earlier row-type headings become title context (e.g. "Homily I"
        # before its "Preface.").
        earlier = [heading_display(k, n, r) for _, k, n, r in heads[:-1]
                   if k not in CONTEXT_KINDS and k != "preface"]
        if row_kind == "preface" and earlier:
            disp = " — ".join(earlier + [disp])

        # Body: lines after the heading lines, minus subtitle paragraphs.
        # The Contents/Wherein test uses the body BEFORE subtitle
        # extraction (the "Contents." paragraph used to be joined into
        # the title, so the test never fired).
        paras = split_paragraphs(body_lines)
        # First paragraph with real text (a dash rule can precede
        # "Contents." in the same paragraph or its own).
        raw_first = ""
        for _pp in paras:
            _txt = [t.strip() for t in _pp
                    if t.strip() and not DASH_RE.match(t.strip())]
            if _txt:
                raw_first = clean_heading_text(" ".join(_txt))
                break
        contents_flag = raw_first.lower().startswith("contents")
        argument_flag = raw_first.startswith("Wherein")
        title_extra = []
        if not body_includes_head and not contents_flag:
            while paras and len(title_extra) < 2:
                p = paras[0]
                ptext = clean_heading_text(" ".join(t.strip() for t in p))
                if len(ptext) > 140 or not ptext:
                    break
                if re.match(r"^\d+\.\s", ptext):
                    break
                if any(rx.match(ptext) for rx in SUBTITLE_SKIP_RES):
                    paras.pop(0)
                    continue
                title_extra.append(ptext)
                paras.pop(0)
        body = "\n\n".join("\n".join(t.rstrip() for t in p) for p in paras)
        body = self._clean_text(body)
        if not body:
            # Heading with no body: context only (e.g. bare "Book I.").
            if title_extra:
                # Subtitle paragraph was the whole body: restore it.
                body = title_extra.pop()
                title_extra = []
            if not body:
                if row_kind in CONTEXT_KINDS:
                    self.prev_action = "header"
                    self.in_intro = False
                    return
                # A heading with no body and no subtitle is still a row
                # only if it carried a subtitle; otherwise context only.
                self.prev_action = "header"
                return
        if contents_flag and row_kind == "book":
            disp = "Book " + row_num.upper() + " — Contents"
            title_extra = [e for e in title_extra
                           if e.rstrip(".").lower() != "contents"]
        elif argument_flag and row_kind == "book":
            disp = "Book " + row_num.upper() + " — Argument"
        if "contents" in disp.lower() or "summary" in disp.lower():
            # A real contents list (chapter entries), not author prose
            # ("The following are the contents of the first book...").
            _blines = [t.strip() for p in paras for t in p if t.strip()]
            _items = sum(
                1 for t in _blines
                if re.match(r"^(Chapter|Chap\.|Prologue|Section|Book|Part|"
                            r"Epistle|Letter|Homily|Psalm|Canon|Discourse|"
                            r"Oration|Treatise)\b", t, re.IGNORECASE)
                or re.match(r"^[IVXLCDM]+\.\s+\S", t)
                or re.match(r"^\d+\.\s+\S", t))
            if _blines and _items * 2 >= len(_blines):
                self.drop("contents-list", idx, nb[row_pos][1])
                return
        title = self._compose_title(disp, title_extra)
        self._emit(title, body, idx)
        self.in_intro = False

    def _display_from_text(self, kind, num, head_text):
        """Build 'Chapter 1 — Of ...' from joined heading lines."""
        if kind == "preface":
            m = re.match(r"^preface\s*[-–—.:]?\s*(.*)$", head_text, re.IGNORECASE)
            rest = clean_heading_text(m.group(1)) if m else ""
            rest = re.sub(r"^[-–—.:]+\s*", "", rest)
            if not rest:
                return "Preface"
            if re.match(r"^(of|to|for)\b", rest, re.IGNORECASE):
                return "Preface " + rest
            return "Preface — " + rest
        m = re.match(r"^(?:chapter|chap\.?|homily|letter|epistle|hymn|psalm|"
                     r"sermon|discourse|oration|canon|caput|sec\.?|treatise|§)\s*"
                     r"([IVXLCDM0-9]+)\s*[-–—.:]?\s*(.*)$",
                     head_text, re.IGNORECASE)
        label = {"chapter": "Chapter", "homily": "Homily", "letter": "Letter",
                 "epistle": "Epistle", "hymn": "Hymn", "psalm": "Psalm",
                 "sermon": "Sermon", "discourse": "Discourse",
                 "oration": "Oration", "canon": "Canon", "caput": "Caput",
                 "sec": "Sec.", "sect": "§",
                 "treatise": "Treatise"}.get(kind, kind.title())
        if m:
            rest = clean_heading_text(m.group(2))
            rest = re.sub(r"^[-–—.]+\s*", "", rest)
            n = m.group(1)
            if re.fullmatch(r"[ivxlcdm]+", n):
                n = n.upper()
            base = f"{label} {n}"
            return base + (" — " + rest if rest else "")
        return clean_heading_text(head_text)

    # -- untitled / default rows -------------------------------------------
    def _emit_untitled(self, idx, seg, nb, force_title):
        if self.in_elucidation:
            self.drop("elucidation-body", idx, nb[0][1])
            return
        if self.work is None and not self.rows:
            # Title-page / front-matter prose before any work header.
            self.drop("frontmatter", idx, nb[0][1])
            return
        # Diatessaron "[Section I]" marker after a title line: the
        # section number is the title, the text after it is the body.
        for p in range(min(4, len(nb))):
            m = re.match(r"^\[Section ([IVXLCDM0-9]+)\]$", nb[p][1])
            if m:
                if all(is_title_like(t) or DASH_RE.match(t)
                       for _, t in nb[:p]):
                    body = self._clean_text("\n".join(seg[nb[p][0] + 1:]))
                    if body:
                        self._emit(self._compose_title(
                            "Section " + m.group(1), []), body, idx)
                        self.in_intro = False
                        return
                break
        paras = split_paragraphs(seg)
        paras = [p for p in paras if any(t.strip() for t in p)]
        if not paras:
            return
        # A repeated work-title paragraph at the segment start is a
        # header repeat, not a title ("Excerpts of Theodotus;").
        ft0 = clean_heading_text(" ".join(t.strip() for t in paras[0]))
        wk0 = (self.work or "").rstrip(".;:").strip()
        if wk0 and ft0.rstrip(".;:").strip().lower() == wk0.lower():
            paras = paras[1:]
            if not paras:
                return
        first_para = paras[0]
        first_text = clean_heading_text(" ".join(t.strip() for t in first_para))
        body = self._clean_text("\n\n".join(
            "\n".join(t.rstrip() for t in p) for p in paras))
        if not body:
            self.drop("empty-body", idx, nb[0][1])
            return
        if force_title:
            title = self._compose_title(force_title, [])
            # Body keeps the "Contents." line out of the title.
            self._emit(title, body, idx)
            self.in_intro = False
            return
        # Title-like first paragraph, blank-separated from the body?
        if len(paras) > 1 and len(first_text) <= 110 and \
                first_text and not re.match(r"^\d+\.\s", first_text) and \
                not any(rx.search(first_text) for rx in PROSE_MARKERS) and \
                first_text[0].isupper():
            title = self._compose_title(first_text, [])
            body = self._clean_text("\n\n".join(
                "\n".join(t.rstrip() for t in p) for p in paras[1:]))
            if body:
                self._emit(title, body, idx)
                self.in_intro = False
                return
            body = self._clean_text("\n\n".join(
                "\n".join(t.rstrip() for t in p) for p in paras))
        # Body-only segment.
        if self.work_rows == 0 and self.work:
            title = self._compose_title("Opening", [])
        elif re.match(r"^from the \w+ chapter\.?$", first_text, re.IGNORECASE):
            title = self._compose_title(first_text.rstrip("."), [])
        elif len(first_text) <= 80 and first_text and first_text[0].isupper() \
                and not any(rx.search(first_text) for rx in PROSE_MARKERS):
            title = self._compose_title(first_text, [])
        else:
            snippet = clean_heading_text(body[:60])
            title = self._compose_title(snippet, [])
        self._emit(title, body, idx)
        self.in_intro = False

    # -- helpers ------------------------------------------------------------
    def _compose_title(self, disp, extra):
        parts = []
        if self.work:
            parts.append(self.work)
        if self.translation:
            parts[-1] = parts[-1] + " (" + self.translation + ")"
        # Do not repeat the book/part when it is already in the work
        # title or in the section heading itself.
        if self.book and self.book.lower() not in (self.work or "").lower() \
                and not disp.lower().startswith(self.book.lower()):
            parts.append(self.book)
        if self.part and self.part.lower() not in (self.work or "").lower() \
                and not disp.lower().startswith(self.part.lower()):
            parts.append(self.part)
        if self.subwork and self.subwork.lower() not in (self.work or "").lower() \
                and not disp.lower().startswith(self.subwork.lower()):
            parts.append(self.subwork)
        head = ", ".join(parts)
        title = (head + " — " if head else "") + disp
        for e in extra:
            title += " — " + e
        title = re.sub(r"\s+", " ", title).strip()
        return title[:400]

    def _clean_text(self, text):
        lines = []
        for ln in text.splitlines():
            if DASH_RE.match(ln):
                continue
            lines.append(ln.rstrip())
        # collapse 3+ blank runs to 2, strip leading/trailing blanks
        out, blanks = [], 0
        started = False
        for ln in lines:
            if ln == "":
                blanks += 1
                continue
            if not started:
                started = True
                blanks = 0
            if blanks:
                out.extend([""] * min(blanks, 2))
                blanks = 0
            out.append(ln)
        return "\n".join(out).strip()

    def clean_body(self, seg):
        return self._clean_text("\n".join(seg))

    def _emit(self, title, body, idx):
        assert title and title.strip(), f"{self.fname} seg{idx}: empty title"
        assert body and body.strip(), f"{self.fname} seg{idx}: empty body: {title!r}"
        if "This document is from the Christian Classics" in body:
            self.log.append(f"  WARN {self.fname} seg{idx}: CCEL footer in body "
                            f"of {title!r}")
        row = (self.source_id, self.volume, title, body)
        self.rows.append(row)
        self.last_row = row
        self.prev_action = "row"
        self.work_rows += 1


def write_db(out_path, source_id, source_title, rights_basis,
             tradition_label, rows, attribution="Christian Classics Ethereal Library (CCEL)"):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    con = sqlite3.connect(out_path)
    con.execute("CREATE TABLE fathers (id INTEGER PRIMARY KEY, "
                "source_id TEXT NOT NULL, volume TEXT, "
                "title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_fathers_lookup ON fathers(source_id, volume, title)")
    con.execute("CREATE TABLE fathers_sources (source_id TEXT PRIMARY KEY, "
                "title TEXT, rights TEXT, rights_basis TEXT, "
                "attribution TEXT, retrieved TEXT)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, "
                "kind TEXT NOT NULL, title TEXT NOT NULL, rights TEXT NOT NULL, "
                "rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT, "
                "tradition TEXT, tradition_label TEXT, sensitivity TEXT)")
    con.execute("INSERT INTO fathers_sources VALUES (?,?,?,?,?,?)",
                (source_id, source_title, "Public Domain", rights_basis,
                 attribution, "2026-11-14"))
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (source_id, "fathers", source_title, "Public Domain",
                 rights_basis, "CCEL plain text", None,
                 "non-denominational", tradition_label, "general"))
    con.executemany(
        "INSERT INTO fathers (source_id, volume, title, text) VALUES (?,?,?,?)",
        rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM fathers").fetchone()[0]
    assert n == len(rows), (n, len(rows))
    assert con.execute(
        "SELECT COUNT(*) FROM fathers WHERE text IS NULL OR TRIM(text)=''").fetchone()[0] == 0
    assert con.execute(
        "SELECT COUNT(*) FROM fathers WHERE title IS NULL OR TRIM(title)=''").fetchone()[0] == 0
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    con.close()
    return n
