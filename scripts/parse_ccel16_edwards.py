#!/usr/bin/env python3
"""Parse Jonathan Edwards' three treatises into a staging DB with the
`theology` table. One row per treatise section/chapter.

  Religious Affections (1746), CCEL clean text: Introduction, Part I
    sections I-II, Part II signs I-XII, Part III signs I-XII  = 27 rows.
  History of the Work of Redemption (1782), IA _djvu.txt OCR: General
    Introduction, Period I parts I-VI + Improvement, Period II parts
    I-II (Part II split into Sections I-II) + Improvement sections I-II,
    Period III Introduction + parts I-II (Part II split into Sections
    I-II), Improvement of the Whole  = 18 rows.
  Charity and Its Fruits (1852), IA _djvu.txt OCR: Lectures I-XVI
    = 16 rows.
Total 61 rows. The CCEL Works vols. 1-2 files in the same folder are
NOT read (task scope is the three named treatises only).

Decisions (see ccel16_edwards.log):
  - Affections Part I has no printed 'Section I' heading; the two
    sections are the 'two things proposed' (lines '1. Show what is
    intended by the affections.' / '2. Observe some things...'), and
    section II opens with the explicit 'II. The second thing proposed'
    line. Section I therefore runs from the Part I heading through the
    line before it, including the 1 Peter 1:8 exposition.
  - The Part II / Part III preambles (the 'First... / I. ... II. ...'
    framing and the three preliminary observations) are kept at the
    head of each part's Sign I row, not dropped.
  - Sign titles are each sign's opening sentence (the heading sentence
    is its own paragraph in the CCEL text). False-positive numeral
    lines inside signs (e.g. 'I. p. 139.' and 'VII. Quest. 7.') are
    avoided by matching the exact known opening phrases.
  - History is 18th-century OCR (long-s, broken words). Text is kept
    as printed (no OCR repair); only running-header fragments at slice
    tails are stripped. Part VI's heading line itself is garbled
    ('P  A  R,  T' with no readable numeral) and is anchored by
    position/subtitle; Period II Part I has no subtitle line in the
    OCR, so its title comes from the Contents.
  - Charity's editor introduction (Tryon Edwards, 1852) and contents
    are front matter, not Edwards' lectures, and are excluded. Lecture
    titles are the body headings (not the Contents summaries, which
    differ, e.g. Lecture IV). Lecture IV/VIII headings are OCR-garbled
    ('LECTUEE ly.' / 'LECTUEE YIII.') and are anchored by position.
  - History ends at 'FINIS.'; the ERRATA list and the publisher's
    advertisement about Edwards' unpublished remains are back matter
    and excluded. Charity ends at 'THE END.'; the publisher's catalogue
    after it is excluded.
"""
import difflib
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/edwards-treatises"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_edwards.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_edwards.log"

SOURCE_ID = "edwards"
SOURCE_TITLE = ("Jonathan Edwards, Religious Affections (1746), History of "
                "the Work of Redemption (1782), Charity and Its Fruits (1852)")
RIGHTS_BASIS = ("PD by age; Religious Affections from CCEL, credit CCEL + "
                "source link, text only; History of the Work of Redemption "
                "and Charity and Its Fruits from Internet Archive scans "
                "(Charity and Its Fruits is not in CCEL Works vol. 2 as a "
                "titled treatise).")


def title_case(s):
    small = {"of", "the", "and", "in", "on", "to", "a", "an", "for", "by",
             "with", "or", "at", "from", "unto", "as", "is", "that"}
    words = s.lower().split()
    out = []
    for i, w in enumerate(words):
        if i > 0 and w in small:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def caps_ratio(line):
    letters = [c for c in line if c.isalpha()]
    if len(letters) < 3:
        return 0.0
    return sum(1 for c in letters if c.isupper()) / len(letters)


def clean_body(raw_lines):
    out = []
    for ln in raw_lines:
        out.append(re.sub(r"\s+", " ", ln).strip())
    res, blanks, started = [], 0, False
    for ln in out:
        if ln == "":
            blanks += 1
            continue
        if not started:
            started = True
            blanks = 0
        if blanks:
            res.extend([""] * min(blanks, 2))
            blanks = 0
        res.append(ln)
    return "\n".join(res).strip()


def first_sentence(paragraph):
    """First sentence of a paragraph, skipping abbreviation periods."""
    abbrev = {"viz", "e.g", "i.e", "etc", "dr", "mr", "st", "chap", "p",
              "pp", "vol", "no", "fig", "rev", "hon", "esq"}
    text = re.sub(r"\s+", " ", paragraph).strip()
    for m in re.finditer(r"\.\s+", text):
        prev = text[:m.start()].rsplit(" ", 1)[-1].lower().rstrip(".")
        if prev in abbrev:
            continue
        nxt = text[m.end():m.end() + 1]
        if nxt and nxt.isupper():
            return text[:m.start() + 1].strip()
    return text


def find_one(lines, pattern, start=0, end=None, name=""):
    rx = re.compile(pattern)
    hits = [i for i in range(start, len(lines) if end is None else end)
            if rx.search(lines[i])]
    assert len(hits) == 1, f"{name}: {len(hits)} hits for {pattern!r} (want 1)"
    return hits[0]


def find_next(lines, pattern, start, name, max_dist=6000):
    """First hit at or after `start`; assert it is reasonably close, so a
    mistyped pattern cannot silently jump to a far-away same-named heading
    (e.g. 'PART II.' occurs in both Period I and Period II)."""
    rx = re.compile(pattern)
    for i in range(start, len(lines)):
        if rx.search(lines[i]):
            assert i - start <= max_dist, \
                f"{name}: first hit {i - start} lines after start (want <={max_dist})"
            return i
    raise AssertionError(f"{name}: no hit for {pattern!r} after line {start + 1}")


# ---------------------------------------------------------------- Affections
AFF_VOL = "Religious Affections (1746)"

PART2_SIGNS = [
    "It is no sign one way or the other, that religious affections are",
    "It is no sign that affections have the nature of true religion, or",
    "It is no sign that affections are truly gracious affections, or",
    "It is no sign that affections are gracious, or that they are",
    "It is no sign that religious affections are truly holy and",
    "It is no evidence that religious affections are saving, or that",
    "Persons having religious affections of many kinds, accompanying",
    "Nothing can certainly be determined concerning the nature of the",
    "It is no certain sign that the religious affections which persons",
    "Nothing can be certainly known of the nature of religious affections",
    "It is no sign that affections are right, or that they are wrong,",
    "Nothing can be certainly concluded concerning the nature of",
]
PART3_SIGNS = [
    "Affections that are truly spiritual and gracious, do arise from",
    "The first objective ground of gracious affections, is the",
    "Those affections that are truly holy, are primarily founded on the",
    "Gracious affections do arise from the mind's being enlightened,",
    "Truly gracious affections are attended with a reasonable and",
    "Gracious affections are attended with evangelical humiliation.",
    "Another thing, wherein gracious affections are distinguished from",
    "Truly gracious affections differ from those affections that are",
    "Gracious affections soften the heart, and are attended and followed",
    "Another thing wherein those affections that are truly gracious and",
    "Another great and very distinguishing difference between gracious",
    "Gracious and holy affections have their exercise and fruit in",
]
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII"]


def parse_affections(log):
    lines = (RAW / "ccel-affections.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    # Body ends at the CCEL footer before the link index.
    foot = find_one(lines, r"This document is from the Christian Classics",
                    name="affections footer")
    body_end = foot
    log.append(f"affections: body ends line {body_end + 1} (CCEL footer)")

    intro_at = find_one(lines, r"^\s*INTRODUCTION\.\s*$", name="INTRODUCTION")
    p1_at = find_one(lines, r"^\s*PART 1\.\s*$", name="PART 1")
    p2_at = find_one(lines, r"^\s*PART II\.\s*$", name="PART II")
    p3_at = find_one(lines, r"^\s*PART III\.\s*$", name="PART III")
    p1_s2_at = find_one(lines,
                         r"^\s*II\. The second thing proposed",
                         start=p1_at, end=p2_at, name="Part I section II")
    assert intro_at < p1_at < p1_s2_at < p2_at < p3_at < body_end

    def strip_tail(seg):
        seg = list(seg)
        while seg and (seg[-1].strip() == ""
                       or set(seg[-1].strip()) == {"_"}
                       or seg[-1].strip() == "RELIGIOUS AFFECTIONS."):
            seg.pop()
        return seg

    rows = []
    intro = clean_body(strip_tail(lines[intro_at:p1_at]))
    rows.append((AFF_VOL, "Introduction", intro))
    s1 = clean_body(strip_tail(lines[p1_at:p1_s2_at]))
    rows.append((AFF_VOL,
                 "Part I, Section I: What Is Intended by the Affections", s1))
    s2 = clean_body(strip_tail(lines[p1_s2_at:p2_at]))
    rows.append((AFF_VOL,
                 "Part I, Section II: True Religion, in Great Part, "
                 "Consists in the Affections", s2))

    def parse_signs(part_at, next_at, openings, part_label):
        starts = []
        for k, opening in enumerate(openings):
            pat = (r"^\s*" + ROMAN[k] + r"\. " +
                   re.escape(opening[:40]))
            at = find_one(lines, pat, start=part_at, end=next_at,
                          name=f"{part_label} sign {ROMAN[k]}")
            starts.append(at)
        assert starts == sorted(starts), f"{part_label} signs out of order"
        out = []
        for k, at in enumerate(starts):
            end = starts[k + 1] if k + 1 < len(starts) else next_at
            seg = lines[at:end]
            # First paragraph = heading sentence paragraph.
            para = []
            for ln in seg:
                if ln.strip() == "":
                    if para:
                        break
                    continue
                para.append(ln)
            first_para = " ".join(re.sub(r"\s+", " ", p).strip() for p in para)
            first_para = re.sub(r"^\s*" + ROMAN[k] + r"\.\s*", "", first_para)
            title = first_sentence(first_para)
            text = clean_body(strip_tail(seg))
            out.append((f"{part_label}, Sign {ROMAN[k]}: {title}", text))
        # The part preamble (framing paragraphs before Sign I) is kept
        # at the head of the Sign I row, not dropped.
        preamble = clean_body(strip_tail(lines[part_at:starts[0]]))
        out[0] = (out[0][0], preamble + "\n\n" + out[0][1])
        return out

    p2_rows = parse_signs(p2_at, p3_at, PART2_SIGNS, "Part II")
    p3_rows = parse_signs(p3_at, body_end, PART3_SIGNS, "Part III")
    rows.extend([(AFF_VOL, t, tx) for t, tx in p2_rows])
    rows.extend([(AFF_VOL, t, tx) for t, tx in p3_rows])
    log.append(f"affections: 27 rows (Intro 1, Part I 2, Part II 12, Part III 12)")
    for vol, t, tx in rows:
        assert t and tx, f"affections empty row: {t!r}"
    return rows


# ------------------------------------------------------------------- History
HIST_VOL = "History of the Work of Redemption (1782)"


def parse_history(log):
    lines = (RAW / "ia-historyofworkofr00edwa_0_djvu.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    # Ordered (pattern, title, start-of-slice offset handling).
    # Each pattern is searched after the previous anchor.
    anchors = [
        (r"^\s*H\s+I\s+S\s+T\s+O\s+R\s*$",
         "General Introduction: The Work of Redemption Is a Work That God "
         "Carries On from the Fall of Man to the End of the World"),
        (r"^PERIOD\s+I\.\s*$",
         "Period I: From the Fall to the Incarnation"),
        (r"^\s*part\s+I\*",
         "Period I, Part I: From the Fall to the Flood"),
        (r"^\s*PART\s+II\.\s*$",
         "Period I, Part II: From the Flood to the Calling of Abraham"),
        (r"^\s*PART\s+Ilia\s*$",
         "Period I, Part III: From the Calling of Abraham to Moses"),
        (r"P\s*A\s*R\s*T\s+IV\.",
         "Period I, Part IV: From Moses to David"),
        (r"^\s*PART\s+V\.\s*$",
         "Period I, Part V: From David to the Babylonish Captivity"),
        (r"^P\s+A\s+R,\s+T\s*$",
         "Period I, Part VI: From the Babylonish Captivity to the Coming "
         "of Christ"),
        (r"^IMPROVEMENT\.\s*$",
         "Period I, Improvement: Inspiration, Excellency, and Usefulness "
         "of the Old Testament"),
        (r"^PERIOD\s+II\.\s*$",
         "Period II: The Time of Christ's Humiliation"),
        (r"^\s*PART\s+I\s*$",
         "Period II, Part I: Of Christ's Becoming Incarnate to Capacitate "
         "Himself for the Purchase of Redemption"),
        (r"^\s*PART\s+II\.\s*$",
         "Period II, Part II: Of the Purchase Itself"),
        (r"^Sect\.\s+I\.\s*$",
         "Period II, Part II, Section I: What Is Intended by Christ's "
         "Purchasing Redemption"),
        (r"^Sect\.\s+II\.\s*$",
         "Period II, Part II, Section II: General Observations Concerning "
         "Those Things by Which the Purchase Was Made"),
        (r"^improvement\.\s*$",
         "Period II, Improvement, Section I: Reproof of Unbelief, "
         "Self-Righteousness, and Earthliness in Seeking Salvation"),
        (r"^Sect\.\s+IL\s*$",
         "Period II, Improvement, Section II: Encouragement to Burdened "
         "Souls to Put Their Trust in Christ for Salvation"),
        (r"^PERIOD\s+III\.\s*$",
         "Period III: From Christ's Resurrection to the End of the World"),
        (r"^INTRODUCTION\.\s*$",
         "Period III, Introduction: General Observations Concerning This "
         "Period"),
        (r"^\s*PART\s+I\.\s*$",
         "Period III, Part I: Of Those Things Whereby Christ Was Put into "
         "an Immediate Capacity for Accomplishing the Ends of His Purchase"),
        (r"^\s*PART\s+If\.\s*$",
         "Period III, Part II: How Christ Accomplished This Success"),
        (r"^S\s*e\s*c\s*t,\s*I;",
         "Period III, Part II, Section I: How This Success Is Accomplished "
         "by God's Grace Here"),
        (r"^Sect\.\s+II\.\s*$",
         "Period III, Part II, Section II: How the Success of Redemption "
         "Shall Be Accomplished in Glory"),
        (r"improvemen.*OF\s+the\s+whole",
         "Improvement of the Whole"),
    ]
    # The Period I / II / III headings and the Part II heading are framing
    # rows only in the sense that their text runs to the next anchor; the
    # Period II 'Part II' heading row is folded into its Section I (the
    # heading's own text is the 3-point outline, kept in Section I).
    starts = []
    pos = 0
    for pat, _title in anchors:
        at = find_next(lines, pat, pos, name=f"history anchor {pat!r}")
        starts.append(at)
        pos = at + 1
    finis = find_next(lines, r"I\s+N\s*I\s*\$", pos, name="FINIS")
    log.append(f"history: FINIS at line {finis + 1}; ERRATA + publisher ad "
               "after it excluded as back matter")

    # Rows: drop the pure framing headings (Period I/II/III headings and
    # the Period II Part II heading) as separate rows by merging their
    # short spans into the following row: their text is the proposition
    # statement / outline that introduces the next section.
    #   Period I heading (1246-1326): proposition + 'MY first task...' ->
    #     prepend to Part I.
    #   Period II heading (8306-8358): proposition -> prepend to Part I.
    #   Period II Part II heading (8765-8789): 3-point outline -> prepend
    #     to Section I.
    #   Period III heading (10526-10624): proposition -> prepend to
    #     Introduction.
    #   Period III Part II heading (11331-11342): 'I Now proceed...' +
    #     two-kinds outline -> prepend to Section I.
    merge_into_next = {1, 9, 11, 16, 19}
    rows = []
    pending = []
    for k, (pat, title) in enumerate(anchors):
        start = starts[k]
        end = starts[k + 1] if k + 1 < len(starts) else finis
        seg = lines[start:end]
        text = clean_body(strip_hist_tail(seg))
        if k in merge_into_next:
            pending.append(text)
            log.append(f"history: heading row folded into next: {title[:60]!r}")
            continue
        if pending:
            text = "\n\n".join(pending + [text])
            pending = []
        # Drop a leading subtitle line that only repeats the row title's
        # subtitle (e.g. 'From the flood to the calling of Abraham.').
        if ": " in title:
            sub = title.rsplit(": ", 1)[1]
            first = text.split("\n", 1)[0]
            norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
            if difflib.SequenceMatcher(None, norm(first),
                                       norm(sub)).ratio() >= 0.8:
                text = text.split("\n", 1)[1].lstrip("\n")
        rows.append((HIST_VOL, title, text))
    assert not pending
    assert len(rows) == 18, f"history rows: {len(rows)}"
    for vol, t, tx in rows:
        assert t and tx, f"history empty row: {t!r}"
    log.append("history: 18 rows")
    return rows


JUNK_TAIL_RES = [
    re.compile(r"^\s*$"),
    re.compile(r"^[\d\s\*\.]+$"),
    re.compile(r"^[A-Za-z]\s*$"),
    re.compile(r"^(A\s+)?HISTOR\s*Y?\s+of\s*$", re.IGNORECASE),
    re.compile(r"^the\s+Work\s+of\s+REDEMPTION\.?\s*$", re.IGNORECASE),
    re.compile(r"^Work\s+of\s+REDEMPTION\.?\s*$", re.IGNORECASE),
    re.compile(r"^H\s+I\s+S\s+T\s+O\s+R\s*Y?\s*$", re.IGNORECASE),
    re.compile(r"^the\s+Work\s+o[fl]\s+REDEMPTION\.?\s*$", re.IGNORECASE),
]


def strip_hist_tail(seg):
    """Drop trailing running-header / page-number fragments of an OCR slice.
    Only the tail is touched; mid-text headers are left as printed."""
    # Backslash-only scan-noise lines (e.g. a lone '\\' between pages).
    seg = [ln for ln in seg if not re.match(r"^\s*[\\|/]{1,3}\s*$", ln)]
    seg = list(seg)
    while seg:
        s = seg[-1].strip()
        if any(r.match(s) for r in JUNK_TAIL_RES):
            seg.pop()
            continue
        break
    # Drop leading heading/subtitle lines: blanks and short lines (<40
    # chars) at the head; the first long prose line starts the body.
    i = 0
    while i < len(seg):
        s = seg[i].strip()
        if s == "" or len(s) < 40:
            i += 1
            continue
        break
    return seg[i:]


# ------------------------------------------------------------------- Charity
CHAR_VOL = "Charity and Its Fruits (1852)"
CHAR_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
              "XI", "XII", "XIII", "XIV", "XV", "XVI"]


def parse_charity(log):
    lines = (RAW / "ia-charityitsfruits00edwa_djvu.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()
    # Body lectures start after the Contents (line 288, 1-based).
    heads = []
    for i in range(287, len(lines)):
        s = lines[i].strip()
        if re.match(r"^LECTURE\s+\S+\.?$", s) or re.match(r"^LECTUEE\s+\S+\.?$", s):
            heads.append(i)
    assert len(heads) == 16, f"charity lecture headings: {len(heads)}"
    assert heads[0] == 287, f"first lecture heading at line {heads[0] + 1}"
    the_end = find_one(lines, r"^THE\s+END\.\s*$", start=heads[-1],
                       name="charity THE END")
    log.append(f"charity: THE END at line {the_end + 1}; publisher catalogue "
               "after it excluded")
    rows = []
    for k, at in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else the_end
        seg = lines[at:end]
        # Title: consecutive mostly-caps lines after the heading.
        j = 1
        while j < len(seg) and seg[j].strip() == "":
            j += 1
        title_lines = []
        while j < len(seg) and seg[j].strip() and caps_ratio(seg[j]) >= 0.7:
            title_lines.append(seg[j].strip())
            j += 1
        assert title_lines, f"charity lecture {k + 1}: no title"
        raw_title = " ".join(title_lines).rstrip(".").strip()
        raw_title = re.sub(r"\s+", " ", raw_title)
        if "COMJIUNICATED" in raw_title:
            # OCR misread of 'COMMUNICATED' in the Lecture XV body
            # heading (the Contents spells it COMMUNICATED).
            raw_title = raw_title.replace("COMJIUNICATED", "COMMUNICATED")
            log.append("charity lecture XV: fixed OCR 'COMJIUNICATED' -> "
                       "'COMMUNICATED' in the title (body text unchanged)")
        title = f"Lecture {CHAR_ROMAN[k]}: {title_case(raw_title)}"
        text = clean_body(seg)
        assert text, f"charity lecture {k + 1} empty"
        rows.append((CHAR_VOL, title, text))
        log.append(f"charity lecture {CHAR_ROMAN[k]}: {title}")
    assert len(rows) == 16
    return rows


def main():
    log = []
    rows = []
    rows += [(SOURCE_ID, v, t, tx) for v, t, tx in parse_affections(log)]
    rows += [(SOURCE_ID, v, t, tx) for v, t, tx in parse_history(log)]
    rows += [(SOURCE_ID, v, t, tx) for v, t, tx in parse_charity(log)]
    assert len(rows) == 61, len(rows)
    for _s, v, t, tx in rows:
        assert t and tx
        if v != HIST_VOL:
            # History is raw IA OCR: its long-s is misread as '<' in ~90
            # lines (e.g. 'Go<i' for 'God'), so no HTML check applies there.
            assert not re.search(r"<[a-zA-Z/][^>]*>", tx), f"HTML tag in {t!r}"
    log.append("history OCR note: 90 lines contain '<' from long-s misreads "
               "(e.g. 'Go<i' for 'God'); not markup, text kept as printed")
    log.append("TOTAL edwards rows: 61 (affections 27, history 18, charity 16)")
    for _s, v, t, tx in rows:
        log.append(f"  [{v}] {t} :: {tx[:100]!r} ({len(tx)} chars)")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE theology (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
                "volume TEXT, title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_theology_lookup ON theology(source_id, volume, title)")
    con.execute("CREATE TABLE theology_sources (source_id TEXT PRIMARY KEY, title TEXT, "
                "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, "
                "kind TEXT NOT NULL, title TEXT NOT NULL, rights TEXT NOT NULL, "
                "rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT, "
                "tradition TEXT, tradition_label TEXT, sensitivity TEXT)")
    con.execute("INSERT INTO theology_sources VALUES (?,?,?,?,?,?)",
                (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 "Jonathan Edwards", "2026-11-14"))
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (SOURCE_ID, "theology", SOURCE_TITLE, "Public Domain",
                 RIGHTS_BASIS, None, None, "congregational",
                 "Congregational (New England)", "general"))
    con.executemany("INSERT INTO theology (source_id, volume, title, text) VALUES (?,?,?,?)",
                    rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM theology").fetchone()[0]
    print(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
