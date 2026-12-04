#!/usr/bin/env python3
"""Ingest McClintock and Strong Cyclopaedia, Vol VI (ME-NE range), into a
staging DB.

Scope (Nov 2026): this file only, i.e. the volume covering MEADOW to
NEVIS plus front matter and a closing list of articles. Source:
Internet Archive item cyclopaediabibl09mcclgoog (Open Library edition
OL20504120M), file mccl09_djvu.txt, 9.2 MB Google OCR. The work was
first published 1867-1887 (Harper & Brothers); this volume is an 1890
Harper reprint, so it is public domain in the US by age. No Catholic
Encyclopedia content is involved.

Why the splitter works this way (verified against this scan):
McClintock articles do NOT reliably start at the all-caps lines. Those
lines are page/column headers: they repeat (MISSIONS 74 times,
MORMONS 47 times) whenever a long article spans pages, they appear
before their article's body with another column's head in between
(MEADOW head, MEAL-TIME head, then MEADE continuation, then MEADOW
body), and some articles have no caps head at all (the MEAD articles,
MEANS OF GRACE). The reliable boundary is the title-case body start:
"Mead, Matthew, an English divine ...", "Meadow, a term used ...",
"Meal-tub Plot is the name of ...", "Means of Grace, a convenient ...".
So this splitter splits ONLY at title-case body-start lines that follow
a blank line, a caps header, or the region start, and confirms the
split by one of: the previous article ending with an author signature
"(J. H. W.)" or a "See ..." ending, alphabetical progression of the
term, or a match with the most recent caps header. Caps header lines
themselves are skipped (never appended to article text); unconfirmed
body-start candidates are treated as continuations and counted.

Cleaning: double spaces collapsed, line-end hyphens dehyphenated
(lowercase continuation drops the hyphen, uppercase continuation keeps
it), paragraph breaks kept, all tags stripped (none expected in plain
OCR), entities decoded.

Output: data/staging/encyc_mcclintock.db
        (table rows(source_id, term, text))
Prints a QA report (counts, suspicious cases, 10 random samples).
This script writes STAGING ONLY; it never touches data/study.db.
"""
import html
import random
import re
import sqlite3
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--raw", required=True)
_ap.add_argument("--out", required=True)
_ap.add_argument("--source-id", required=True)
_ap.add_argument("--start", required=False, default=None, help="exact collapsed line marking article-region start")
_ap.add_argument("--start-line", required=False, type=int, default=None, help="0-based line index marking article-region start")
_ap.add_argument("--end-line", required=False, type=int, default=None, help="0-based line index marking article-region end (exclusive)")
_ap.add_argument("--end-pattern", default=r"LIST OF ARTICLES IN VOL")
_args = _ap.parse_args()
RAW = Path(_args.raw)
OUT = Path(_args.out)
SOURCE_ID = _args.source_id
REGION_START = _args.start
END_PATTERN = _args.end_pattern

WS = re.compile(r"\s+")
TAG = re.compile(r"<[^>]+>")
CAPS_LINE = re.compile(r"^[A-Z][A-Z ,.'\-/&;()]{1,70}$")
FIGURE_LABEL = re.compile(r"^[A-Z]{1,3}\d{1,4}$")
PLATE_LABEL = re.compile(r"^[A-Z]{1,2}-[A-Z]$")
SIG_END = re.compile(r"\([A-Z](\.\s*[A-Z]\.?)+[\)>]\s*\.?\s*$")
SEE_END = re.compile(r"See\s+[A-Z][^.]{1,60}\.\s*$")
STOP_STARTS = ("The ", "In ", "For ", "And ", "But ", "When ", "While ",
               "This ", "These ", "Those ", "Besides ", "Indeed ",
               "However ", "During ", "Under ", "After ", "Before ",
               "There ", "It ", "Such ", "He ", "She ", "They ", "We ",
               "You ", "His ", "Her ", "Their ", "Its ", "That ", "One ",
               "Also ", "Thus ", "Hence ", "Moreover ", "Nevertheless ",
               "Accordingly ", "Meanwhile ", "At ", "On ", "By ",
               "From ", "With ", "Without ", "Within ", "Into ",
               "Among ", "Between ", "Against ", "Through ", "Upon ",
               "Over ", "If ", "Though ", "Although ", "Because ",
               "Since ", "Where ", "Who ", "Whom ", "Which ", "What ",
               "How ", "All ", "Some ", "Many ", "Most ", "No ", "Not ",
               "Only ", "Even ", "Still ", "Yet ", "So ", "Then ",
               "Now ", "Here ", "To ", "Provided ", "Supposing ",
               "Considering ", "Respecting ", "Concerning ",
               "Regarding ", "Next ", "Last ", "Each ", "Every ",
               "Either ", "Neither ", "Both ", "Few ", "Several ",
               "Another ", "Same ")
# First-word form of the same stoplist: catches "Thus," / "While."
# comma and period forms that the trailing-space tuple misses.
STOP_WORDS = {w.strip().lower() for w in STOP_STARTS} | {
    "why", "soon", "probably", "of", "see", "two", "turning",
    "reverting",
    # Vol7 ABBYY guards (2026-11-02): "Whether such a result was ..."
    # and "Having despatched this Epistle, ..." are section/sentence
    # starts inside the Paul article, not heads; "Tlie" is the OCR
    # form of "The" in this scan ("Tlie early tiovernment of Peru
    # was ..." is a Peru section head).
    "whether", "having", "tlie"}
# Particles allowed as the word after a caps-head prefix ("Means of
# Grace" under head MEANS); anything else after the prefix (notably a
# possessive like "Nebuchadnezzar's") is not a head continuation.
HEAD_PARTICLES = {"of", "de", "van", "von", "der", "den", "ten", "ter",
                  "le", "la", "ben", "ibn", "bin", "al", "el", "st",
                  "the"}
# Words that mark a clause, never a headword segment. A first segment
# containing one is a body sentence ("Sir Gardner Wilkinson observes",
# "Monkey-god is a divinity of the Hindus"), not an article head.
CLAUSE_VERBS = {"is", "was", "were", "had", "has", "have", "been",
                "observes", "says", "states", "remarks", "notes",
                "relates", "records", "went", "came", "died", "born",
                "lived", "flourished", "wrote", "became", "began",
                "took", "gave", "made", "found", "appears", "seems",
                "must", "possess", "waxed"}


def collapse(s: str) -> str:
    return WS.sub(" ", s).strip()


def norm_key(term: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", term).lower()


def is_caps_header(line: str) -> bool:
    if not CAPS_LINE.match(line):
        return False
    letters = [c for c in line if c.isalpha()]
    if not letters:
        return False
    caps = sum(1 for c in letters if c.isupper())
    if caps / len(letters) < 0.9:
        return False
    # A line of nothing but initials ("H. W.)", the second half of a
    # signature split across lines) is not a header.
    toks = [t.strip(".,;:()\"'") for t in line.split()]
    return any(len(t) >= 2 for t in toks)


def extract_term(line: str):
    """(term, form, extra) for a title-case article-start line, or
    (None, None, None). Forms: "paren" (extra = paren content),
    "comma" (extra = (nparts, rest_next_word)), "iswas"."""
    first_word = re.match(r"[A-Za-z]+", line)
    if first_word and first_word.group(0).lower() in STOP_WORDS:
        return None, None, None
    # Parenthetical form: "Me&'ni (Miavi ...), ..." or "Meal (Hrp, ..."
    # Closed paren first; then unclosed (paren content runs past the
    # line end, as in "Meal (Hrp, ke'mach, ...").
    m = re.match(r"^([A-Z][^,(]{1,40}?) \(([^)]{1,60})\)", line)
    if not m:
        m = re.match(r"^([A-Z][^,(]{1,40}?) \((.{1,60})$", line)
        if m:
            term = collapse(m.group(1))
            if 2 <= len(term) <= 50 and ". " not in term \
                    and len(term.split()) <= 5:
                # Unclosed paren: the "gloss" is just the line
                # remainder, so a section head like "Pretended
                # Establishment of the Hierarchy (..." can masquerade
                # as a gloss head. Flagged separately for gating.
                return term, "paren_open", m.group(2)
            return None, None, None
    if m:
        term = collapse(m.group(1))
        if 2 <= len(term) <= 50 and ". " not in term \
                and len(term.split()) <= 5:
            return term, "paren", m.group(2)
    # See form: "Mornay, Philip Duplkssis de. See Du Plessis." or
    # "Nelson, Thomas, See Nelson, Matthew." The head is the name
    # before the See pointer; the pointer itself is body text.
    m = re.match(r"^([A-Z][^,]{1,40}?, [A-Z][^.]{1,40}?)\. See\s", line)
    if not m:
        m = re.match(r"^([A-Z][^,]{1,40}?, [A-Z][^,]{1,40}?), See\s",
                     line)
    if m:
        term = collapse(m.group(1))
        if 2 <= len(term) <= 50 and len(term.split()) <= 5:
            return term, "see", ""
    # Comma-sentence-head form: "Music, Christian. Music (from
    # povoa, a must)" - a two-part head followed by a period and a
    # body sentence. Tried before the comma form, which would
    # otherwise swallow "Christian. Music (from povoa" as a name
    # segment. Confirmed on signature or running-head match only
    # (see main loop), never on alphabetical progression alone.
    m = re.match(r"^([A-Z][A-Za-z'’\-]+, [A-Z][A-Za-z'’\- ]{1,40}?)"
                 r"\. ([A-Z])", line)
    if m and term_is_headlike(m.group(1)):
        return collapse(m.group(1)), "csent", ""
    # Comma-segment form: name segments, then a definition opener.
    # The first segment must look like a name/term, not a clause.
    # A "(" in the first segment means the paren form owns this line.
    segs = line.split(", ")
    if len(segs) >= 2 and "(" not in segs[0]:
        first = segs[0]
        first_words = re.findall(r"[A-Za-z]+", first.lower())
        if len(first.split()) <= 5 and ". " not in first \
                and not (set(first_words) & CLAUSE_VERBS):
            parts = []
            for seg in segs:
                if re.match(r"^(a|an|the|is|was)\b", seg):
                    break
                if len(seg) > 50 or not seg or not seg[0].isupper():
                    break
                if ". " in seg:
                    # A later segment containing a sentence boundary
                    # ("Christian. Music (from povoa") is body prose
                    # after a period head, not a name segment.
                    break
                if "(" in seg and ")" not in seg:
                    # Unclosed paren fragment ("Bible o(") is OCR
                    # noise, not a name segment.
                    break
                parts.append(seg)
                if len(parts) >= 3:
                    break
            if parts:
                rest = line[len(", ".join(parts)):]
                if rest.startswith(", ") or rest.startswith(" ("):
                    term = ", ".join(parts)
                    if 2 <= len(term) <= 50:
                        rest_words = re.findall(
                            r"[A-Za-z]+", rest.strip(", ("))
                        return term, "comma", (
                            len(parts),
                            rest_words[0].lower() if rest_words else "",
                            rest_words[1].lower()
                            if len(rest_words) > 1 else "",
                            len(parts) >= 2 and "(" in parts[1])
    # "X is ..." / "X was ..." form: "Meal-tub Plot is the name of ..."
    # The term must not contain a sentence boundary (kills "Naboth. As
    # he" from "...Naboth. As he was doing so..."), and the verb must
    # not be negated ("Media was not yet a kingdom" is body prose,
    # not a head).
    m = re.match(r"^(.{2,50}?)\s+(is|was)\s+([A-Za-z]+)", line)
    if m and m.group(1)[0].isupper() and "." not in m.group(1) \
            and len(m.group(1).split()) <= 5 \
            and m.group(3).lower() not in ("not", "never", "no",
                                           "neither", "nor"):
        return collapse(m.group(1)), "iswas", ""
    # Sentence-head form: "Missions. True Christianity is ..." or a
    # bare "Missions." line. The head is a single word; the body is
    # the sentence that follows. Confirmed on signature only (see
    # main loop): a matching running head is not enough, since body
    # paragraphs ("Moses. He was ...") share the running head.
    # All-caps words are Roman-numeral section labels ("II.", "III."),
    # never heads.
    m = re.match(r"^([A-Z][A-Za-z'’\-]{1,40})\. ([A-Z])", line)
    if m and m.group(1).lower() not in STOP_WORDS \
            and not m.group(1).isupper() and len(m.group(1)) >= 2:
        return m.group(1), "sent", ""
    m = re.match(r"^([A-Z][A-Za-z'’\-]{1,40})\.$", line)
    if m and m.group(1).lower() not in STOP_WORDS \
            and not m.group(1).isupper() and len(m.group(1)) >= 2:
        return m.group(1), "sent", ""
    return None, None, None


def term_is_headlike(term: str) -> bool:
    """Reject section labels: a first token of one letter ("Y.",
    "L") is a section marker, never an article head; a head never
    ends with a dangling article ("Methodist Episcopal Church,
    The" is a section label, not an article); a head never ends
    with a sentence period ("Nephltes waxed strong." is a list
    item, not a head) unless the last token is a degree-style
    abbreviation ("D.D.", "K.")."""
    if not term.split():
        return False
    first = term.split()[0].strip(".,;:()\"'")
    if len(first) < 2:
        return False
    if re.search(r",\s*(the|a|an)$", term, re.IGNORECASE):
        return False
    if term.endswith(".") and not re.match(
            r"^([A-Z]\.)+$", term.split()[-1]) \
            and not re.match(r"^[A-Z][A-Za-z]{0,2}\.$",
                             term.split()[-1]):
        return False
    return True


def levenshtein(a: str, b: str) -> int:
    """Edit distance for short normalized headwords."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return 2
    prev = list(range(lb + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[lb]


def caps_match(term: str, head: str) -> bool:
    """Does term match a pending caps header? Word-by-word on
    normalized words, so a possessive ("Nebuchadnezzar's name ...")
    does NOT match head NEBUCHADNEZZAR, while "Means of Grace"
    matches MEANS (particle continuation) and "Mead, Richard"
    matches MEAD (capitalized continuation)."""
    tw = [norm_key(w) for w in term.split()]
    hw = [norm_key(w) for w in head.split()]
    tw = [w for w in tw if w]
    hw = [w for w in hw if w]
    if not tw or not hw:
        return False
    if "".join(tw) == "".join(hw):
        return True
    if len(tw) > len(hw) and tw[:len(hw)] == hw:
        nxt = term.split()[len(hw)]
        if nxt and nxt[0].isupper():
            return True
        if nxt.lower().strip(",.") in HEAD_PARTICLES:
            return True
    return False


def main():
    lines = RAW.read_text(encoding="utf-8", errors="replace").split("\n")
    # Region: from the "ME," section marker to the closing article list.
    start = None
    end = None
    if _args.start_line is not None:
        start = _args.start_line
    else:
        for i, l in enumerate(lines):
            if start is None and collapse(l) == REGION_START:
                start = i
    if _args.end_line is not None:
        end = _args.end_line
    else:
        for i, l in enumerate(lines):
            if start is not None and i > start and re.search(END_PATTERN, collapse(l)):
                end = i
                break
    if start is None or end is None:
        raise SystemExit(f"region not found: start={start} end={end}")
    print(f"article region: lines {start}..{end} (of {len(lines)})")

    articles = []  # (term, text)
    cur_term = None
    cur_chunks = []  # (text, paragraph_break_before)
    caps_total = 0
    caps_heads = []
    unconfirmed = 0
    pending_head = None
    # Last running head seen, never reset on flush: a two-part
    # period head ("Music, Christian.") may follow an intervening
    # false split that cleared pending_head, while the page's
    # running head (MUSIC) still names it. Only the csent form
    # consults this; other forms keep the stricter pending_head.
    last_caps_head = None
    prev_blank_or_header = True

    def flush():
        nonlocal cur_term, cur_chunks
        if cur_term is None:
            return
        text = ""
        for chunk, brk in cur_chunks:
            if text:
                text += "\n\n" if brk else " "
            text += chunk
        text = TAG.sub("", text)
        text = html.unescape(text)
        articles.append((cur_term, collapse_paras(text)))
        cur_term = None
        cur_chunks = []

    def collapse_paras(text):
        paras = []
        for para in text.split("\n\n"):
            p = collapse(para)
            if p:
                paras.append(p)
        return "\n\n".join(paras)

    for idx in range(start, end):
        raw = lines[idx]
        s = collapse(raw)
        if not s:
            prev_blank_or_header = True
            continue
        # Junk lines: no letters (short), figure/plate labels.
        if not re.search(r"[A-Za-z]", s):
            if len(s) <= 12:
                prev_blank_or_header = True
                continue
        if FIGURE_LABEL.match(s) or PLATE_LABEL.match(s):
            prev_blank_or_header = True
            continue
        # Caps header: record, skip, and mark boundary for the next line.
        if is_caps_header(s):
            caps_total += 1
            caps_heads.append(s.strip(",."))
            pending_head = s.strip(",.")
            last_caps_head = s.strip(",.")
            prev_blank_or_header = True
            continue
        # Dehyphenation is applied when joining: handle here by keeping
        # the raw line and merging at append time (see below).
        term = None
        form = None
        extra = None
        if prev_blank_or_header:
            term, form, extra = extract_term(s)
            if term is not None:
                # OCR often spaces a hyphen ("Mission -Priests");
                # heads never contain a spaced hyphen.
                term = re.sub(r"\s*-\s*", "-", term)
            if term is not None and not term_is_headlike(term):
                term = None
            if term is not None and cur_term is not None \
                    and norm_key(term) == norm_key(cur_term):
                # Same-term restatement inside the current article
                # ("Miracles, then, were ...", "Mennonites, the
                # Anabaptists ..."): never a new article.
                term = None
            if term is not None and form == "paren":
                # Citation paragraph, not a head: "Engel (Music of
                # the most Ancient Nations ...) observes that ..."
                # quotes an authority inside the current article.
                # A genuine head paren is a gloss ("Meal (Hrp,
                # ke'mach ..."), never followed by a reporting verb
                # after its closing paren. The verb may be split
                # across lines by hyphenation (") ob-" + "serves"),
                # so join three lines and dehyphenate before matching.
                para_lines = [s]
                for k in (idx + 1, idx + 2):
                    if k < end and lines[k].strip():
                        para_lines.append(collapse(lines[k]))
                para_head = re.sub(r"(\w)- (\w)", r"\1\2",
                                   " ".join(para_lines))
                if re.search(r"\)\s+(observes|says|states|remarks|"
                             r"notes|relates|records|adds|writes|"
                             r"continues)\b", para_head):
                    term = None
        if term is not None and cur_term is None:
            confirmed = True
        elif term is not None:
            # Confirmation lattice (alphabetical progression ALONE no
            # longer confirms: inside long articles any later-alphabet
            # sentence start would pass it, which produced the 220k
            # "While" monster). A split needs a signature/See ending
            # on the previous article, a caps-header match, or a
            # strong form (multi-segment name, definition opener, or
            # etymology paren) that also sorts after the current term.
            # Alpha compares first segments ("Meade" > "Mead"), since
            # full-term comparison interleaves first names ("Meade,
            # William" < "Mead, Zecharlah" is wrong: Mead < Meade).
            cur_text = " ".join(c for c, _ in cur_chunks)
            sig_end = bool(SIG_END.search(cur_text[-120:])
                           or SEE_END.search(cur_text[-120:]))
            fs_t = norm_key(term.split(",")[0])
            fs_c = norm_key(cur_term.split(",")[0])
            alpha = fs_t > fs_c or (
                fs_t == fs_c and norm_key(term) > norm_key(cur_term))
            form_strong = False
            # A predecessor ending mid-citation ("...1459);") means
            # the candidate line is bibliography continuation, not a
            # new article (kills the "Schmidt" fragment inside
            # Medicine's bibliography). Sig/caps legs still apply.
            # Exception (supp1 tail, 2026-11-02): a scan can DROP the
            # continuation line, leaving a genuine predecessor bio
            # ending in "," ("...p. 145,") before a real head
            # ("Cnopf, ..."). A bibliography fragment is a short
            # line; a real article's opening paragraph chunk is long,
            # so a >=250-char opening chunk overrides bib_tail.
            bib_tail = cur_text.rstrip().endswith((";", ","))
            if bib_tail:
                _plen = 0
                _j = idx
                while _j < end and lines[_j].strip():
                    _plen += len(collapse(lines[_j]))
                    _j += 1
                if _plen >= 250:
                    bib_tail = False
            # A paragraph run that is a rapid-fire topic list
            # ("Gazelem, a stone (secret)." / "Liahona, or compass."
            # / "Alma to Shiblon." / ...) is a table inside the
            # current article, not a run of new articles. Peek past
            # the candidate's own paragraph at the next 4 paragraphs:
            # if 3+ are short fragments, form_strong legs are
            # suppressed (sig/caps legs still apply).
            list_like_next = False
            if form in ("comma", "paren", "iswas"):
                paras = []
                j = idx + 1
                # Skip the candidate's own paragraph.
                while j < end and lines[j].strip():
                    j += 1
                while j < end and len(paras) < 4:
                    while j < end and not lines[j].strip():
                        j += 1
                    buf = []
                    while j < end and lines[j].strip():
                        buf.append(collapse(lines[j]))
                        j += 1
                    if buf:
                        paras.append(" ".join(buf))
                frags = 0
                for p in paras:
                    if len(p) < 150 and (
                            ", " in p[:40]
                            or (p.endswith(".") and len(p.split()) <= 6)):
                        frags += 1
                list_like_next = frags >= 3
            if form == "comma" and not bib_tail and not list_like_next:
                nparts, rest_next, rest_second = extra[:3]
                has_gloss = extra[3] if len(extra) > 3 else False
                also_called = (rest_next == "also"
                               and rest_second in ("called", "surnamed"))
                if (rest_next in ("a", "an", "called", "surnamed")
                        or also_called) and (
                        alpha or (len(cur_text) < 3000
                                  and not list_like_next)):
                    # Definition opener ("Meadow, a term ...",
                    # "Mohammedanism, called by its professors ...");
                    # the short-current leg covers predecessors whose
                    # endings carry no signature and whose headword
                    # is OCR-mangled past naive sorting ("Me&'ni").
                    # "the" is deliberately NOT an alpha-leg opener:
                    # narrative continuations ("Wesley, the widow
                    # of...") start that way, and that false split
                    # swallowed 227k chars of the Methodism article.
                    form_strong = True
                elif rest_next == "the" and len(cur_text) < 3000:
                    form_strong = True
                elif rest_next == "the" and has_gloss and alpha:
                    # "New Testament, The (Greek...), the general
                    # title ..." is a head, not a narrative
                    # continuation: the parenthetical gloss after
                    # "The" marks it. (Plain "Name, First, the ..."
                    # stays blocked: that was vol6's "Wesley, the
                    # widow" false split.)
                    form_strong = True
                elif nparts >= 2 and (alpha or len(cur_text) < 3000) and (
                        rest_next in ("a", "an", "called", "surnamed")
                        or also_called
                        or rest_next in ("ll", "lld", "dd", "md", "ma",
                                          "ba", "ph", "d", "m", "st",
                                          "jr", "sr", "esq")):
                    # Multi-segment name with a definition opener or
                    # credential after it. A bare "and" rest ("Zenos,
                    # Neum, and Zenock"; "North America, Western
                    # Africa, India, and China") is a list fragment,
                    # not a head, and must not confirm. The
                    # short-current alternative covers same-surname
                    # successors ("Messer, Leon" after "Messer, Asa")
                    # whose running head is a facing-column header.
                    form_strong = True
            elif form == "paren" and (alpha or len(cur_text) < 3000) \
                    and not bib_tail and not list_like_next:
                paren_words = re.findall(r"[A-Za-z]+", extra)
                if len(paren_words) >= 2 or "." in extra:
                    form_strong = True
            elif form == "paren_open" and (alpha or len(cur_text) < 3000) \
                    and not bib_tail and not list_like_next \
                    and "," in extra:
                # Genuine unclosed glosses ("Meal (Hrp, ke'mach, ...")
                # carry commas; a bare section head remainder does not.
                form_strong = True
            elif form == "iswas" and alpha and not bib_tail \
                    and not list_like_next:
                # Section paragraphs inside long articles ("Shalmanu-
                # bar was the founder ..." inside Nineveh; "The early
                # government of Peru was ..." inside Peru) masquerade
                # as iswas heads. A genuine iswas head is short and
                # names something not just discussed in the current
                # article; sig/caps legs still apply regardless.
                mentioned = norm_key(term) in re.sub(
                    r"[^A-Za-z0-9]", "",
                    cur_text[-20000:]).lower()
                if len(term.split()) <= 3 and not mentioned:
                    form_strong = True
            elif form == "see" and alpha:
                form_strong = True
            elif form == "sent":
                # Sentence heads confirm on signature only (a
                # matching running head is NOT enough: body
                # paragraphs share the running head).
                form_strong = False
            if form == "sent":
                confirmed = sig_end
            elif form == "csent":
                # Two-part period head: signature or running-head
                # match only, never alphabetical progression alone
                # (a body mention "Smith, John. He was ..." would
                # otherwise confirm by sorting after its article).
                # Uses last_caps_head, not pending_head: an
                # intervening split clears pending_head, but the
                # page's running head still names this article.
                confirmed = sig_end or (
                    last_caps_head is not None
                    and caps_match(term, last_caps_head))
            else:
                # Fuzzy caps leg: the headword is OCR-mangled by one
                # character from the running head ("Mormona" under
                # MORMONS) and carries a definition opener. The
                # opener requirement keeps body mentions ("Mormon,
                # Mormon, chap, iv ...") from confirming.
                fuzzy = False
                if (pending_head is not None and form == "comma"
                        and extra[1] in ("a", "an", "the", "called",
                                         "surnamed")
                        and len(norm_key(term)) >= 5
                        and levenshtein(norm_key(term),
                                        norm_key(pending_head)) <= 1):
                    fuzzy = True
                confirmed = sig_end or (
                    pending_head is not None
                    and caps_match(term, pending_head)) or form_strong \
                    or fuzzy
        else:
            confirmed = False
        if term is not None and confirmed:
            flush()
            cur_term = term
            pending_head = None
            cur_chunks = [(s, False)]
        elif term is not None:
            unconfirmed += 1
            if cur_term is not None:
                cur_chunks.append((s, prev_blank_or_header))
        else:
            if cur_term is not None:
                cur_chunks.append((s, prev_blank_or_header))
        prev_blank_or_header = False
    flush()

    # Dehyphenate across joined lines: operate on each article's text.
    def dehyphenate(text: str) -> str:
        def repl(m):
            word, cont = m.group(1), m.group(2)
            if cont and cont[0].isupper():
                return f"{word}-{cont}"
            return f"{word}{cont}"
        return re.sub(r"(\w)- ([A-Za-z])", repl, text)

    cleaned = [(t, dehyphenate(x)) for t, x in articles]

    # ---- QA ----
    def sortkey(term):
        return norm_key(term)
    n = len(cleaned)
    empty = sum(1 for _, x in cleaned if not x.strip())
    tiny = sum(1 for _, x in cleaned if 0 < len(x) < 80)
    huge = [(t, len(x)) for t, x in cleaned if len(x) > 20000]
    dup_terms = {}
    for t, _ in cleaned:
        dup_terms[t] = dup_terms.get(t, 0) + 1
    dups = {t: c for t, c in dup_terms.items() if c > 1}
    alpha_viol = 0
    prev = None
    for t, _ in cleaned:
        if prev is not None and sortkey(t) < sortkey(prev):
            alpha_viol += 1
        prev = t
    caps_set = {norm_key(c) for c in caps_heads}
    matched_caps = sum(1 for c in caps_set
                       if any(norm_key(t) == c or norm_key(t).startswith(c)
                              for t, _ in cleaned))
    terms_without_caps = sum(1 for t, _ in cleaned
                             if norm_key(t) not in caps_set
                             and not any(norm_key(t).startswith(c) for c in caps_set))
    print(f"articles: {n}")
    print(f"caps header lines in region: {caps_total} (distinct: {len(caps_set)})")
    print(f"distinct caps heads matched by an article term: {matched_caps}")
    print(f"articles with no matching caps head: {terms_without_caps}")
    print(f"unconfirmed body-start candidates (kept as continuations): {unconfirmed}")
    print(f"empty texts: {empty}")
    print(f"tiny texts (<80 chars): {tiny}")
    print(f"huge texts (>20000 chars): {len(huge)} {huge[:10]}")
    print(f"duplicate terms: {len(dups)} {list(dups.items())[:10]}")
    print(f"alphabetical-order violations: {alpha_viol}")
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
