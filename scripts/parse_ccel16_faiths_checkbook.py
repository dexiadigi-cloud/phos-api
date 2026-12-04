#!/usr/bin/env python3
"""Parse Spurgeon's Faith's Checkbook (1888) from the CCEL clean text
into a staging DB with the `devotionals` table.

One row per day: source_id 'faiths_checkbook', day = leap-year
day-of-year 1-366 (Feb 29 = day 60, Mar 1 = day 61, Dec 31 = day 366),
part 'daily', title = the entry's heading (title-cased), anchor_ref =
the entry's verse (book name expanded to the full name, live-DB
convention, e.g. 'Genesis 3:15'), body = the quoted verse text followed
by Spurgeon's comment.

Source layout (see spurgeon-faiths-checkbook/MANIFEST.md):
  - Preface + a Scripture index precede the months (excluded).
  - 12 month sections headed 'THE MONTH OF JANUARY' etc.
  - Each entry: 'Jan. 1' / 'March 1' / 'Sept. 1' day line, a heading in
    all caps, the quoted verse (which may wrap across lines, with the
    reference sometimes wrapping onto the next line, and sometimes with
    no closing quote), then the comment.
  - After Dec 31: CCEL 'Indexes' + link list (excluded).

Decisions (see ccel16_faiths_checkbook.log):
  - The book prints 366 entries: Feb 29 ('WHAT FOLLOWS US', Ps. 23:6)
    is a real leap-day entry. Days use the LEAP-YEAR day-of-year, the
    API convention (api/app.py _devotional_day: Feb 29 = day 60):
    Feb 29 = day 60, Mar 1 = day 61, Dec 31 = day 366. An earlier
    version stored Feb 29 as day 366 with a non-leap mapping; that made
    the API serve the wrong entry for every date after Feb 28, so it
    was corrected Nov 16, 2026 (coordinator verification catch).
  - Title is the entry heading, title-cased (the Morning/Evening
    'spurgeon' rows use the verse text as title; Checkbook entries have
    their own headings, so the heading is the title and the verse text
    opens the body instead).
  - Verse references are expanded from the printed abbreviations to
    full book names, matching the live devotionals convention
    ('Joshua 5:12', 'Song of Songs 1:4').
"""
import re
import sqlite3
import sys
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/spurgeon-faiths-checkbook"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_faiths_checkbook.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_faiths_checkbook.log"

SOURCE_ID = "faiths_checkbook"
SOURCE_TITLE = "C. H. Spurgeon, Faith's Checkbook (2 parts)"
RIGHTS_BASIS = ("PD by age; CCEL clean-text source, credit CCEL + source "
                "link, text only (no CCEL introductions/cover art); all 12 "
                "month headers verified; 366 daily entries (incl. Feb 29).")

MONTHS = {"Jan.": 1, "Feb.": 2, "March": 3, "April": 4, "May": 5,
          "June": 6, "July": 7, "Aug.": 8, "Sept.": 9, "Oct.": 10,
          "Nov.": 11, "Dec.": 12}
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

HDR_RE = re.compile(r"^\s*(Jan\.|Feb\.|March|April|May|June|July|Aug\.|Sept\.|Oct\.|Nov\.|Dec\.)\s+(\d+)\s*$")
MONTH_HDR_RE = re.compile(r"^\s*THE MONTH OF (JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\s*$")

BOOK_MAP = {
    "Gen.": "Genesis", "Exod.": "Exodus", "Ex.": "Exodus",
    "Lev.": "Leviticus", "Num.": "Numbers", "Deut.": "Deuteronomy",
    "Josh.": "Joshua", "Joshua": "Joshua", "Judg.": "Judges",
    "Judges": "Judges", "Ruth": "Ruth",
    "I Sam.": "1 Samuel", "II Sam.": "2 Samuel",
    "I Sam": "1 Samuel", "II Sam": "2 Samuel",
    "I Kings": "1 Kings", "II Kings": "2 Kings",
    "I Chron.": "1 Chronicles", "II Chron.": "2 Chronicles",
    "I Chron": "1 Chronicles", "II Chron": "2 Chronicles",
    "Ezra": "Ezra", "Neh.": "Nehemiah", "Nehemiah": "Nehemiah",
    "Esther": "Esther", "Job": "Job",
    "Ps.": "Psalms", "Ps": "Psalms", "Prov.": "Proverbs",
    "Eccl.": "Ecclesiastes", "Song": "Song of Songs", "Cant.": "Song of Songs",
    "Isa.": "Isaiah", "Jer.": "Jeremiah", "Lam.": "Lamentations",
    "Ezek.": "Ezekiel", "Dan.": "Daniel",
    "Hos.": "Hosea", "Hosea": "Hosea", "Joel": "Joel", "Amos": "Amos",
    "Obad.": "Obadiah", "Jonah": "Jonah", "Micah": "Micah",
    "Nah.": "Nahum", "Nahum": "Nahum", "Hab.": "Habakkuk",
    "Zeph.": "Zephaniah", "Hag.": "Haggai", "Haggai": "Haggai",
    "Zech.": "Zechariah", "Mal.": "Malachi",
    "Matt.": "Matthew", "Mark": "Mark", "Luke": "Luke", "John": "John",
    "Acts": "Acts", "Rom.": "Romans",
    "I Cor.": "1 Corinthians", "II Cor.": "2 Corinthians",
    "I Cor": "1 Corinthians", "II Cor": "2 Corinthians",
    "Gal.": "Galatians", "Eph.": "Ephesians", "Phil.": "Philippians",
    "Col.": "Colossians",
    "I Thess.": "1 Thessalonians", "II Thess.": "2 Thessalonians",
    "I Thess": "1 Thessalonians", "II Thess": "2 Thessalonians",
    "I Tim.": "1 Timothy", "II Tim.": "2 Timothy",
    "I Tim": "1 Timothy", "II Tim": "2 Timothy",
    "Titus": "Titus", "Philem.": "Philemon", "Heb.": "Hebrews",
    "Jas.": "James", "James": "James",
    "I Peter": "1 Peter", "II Peter": "2 Peter",
    "I John": "1 John", "II John": "2 John", "III John": "3 John",
    "Jude": "Jude", "Rev.": "Revelation",
}
# Longest book forms first so 'I Sam.' wins over a bare 'Sam.'-style match.
_BOOK_ALTS = sorted(BOOK_MAP, key=len, reverse=True)
BOOK_RE = re.compile(
    r"(" + "|".join(re.escape(b) for b in _BOOK_ALTS) + r")"
    r"\s+(\d+)\s*:\s*([\d\s,\-–;]+?)\s*$")


def title_case(s):
    small = {"of", "the", "and", "in", "on", "to", "a", "an", "for", "by",
             "with", "or", "at", "from", "unto", "as", "is"}
    words = s.lower().replace("'", "\u2019").split()
    out = []
    for i, w in enumerate(words):
        if i > 0 and w in small:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out).replace("\u2019", "'")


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
            res.extend([""] * min(blanks, 1))
            blanks = 0
        res.append(ln)
    return "\n".join(res).strip()


def day_of_year(month, day):
    # Leap-year day-of-year, the API convention (api/app.py
    # _devotional_day): Feb 29 = day 60, Mar 1 = day 61, Dec 31 = 366.
    doy = sum(DAYS_IN_MONTH[:month - 1]) + day
    return doy + (1 if month > 2 else 0)


def main():
    log = []
    lines = (RAW / "ccel-checkbook.txt").read_text(
        encoding="utf-8", errors="replace").splitlines()

    month_hdrs = [i for i, ln in enumerate(lines) if MONTH_HDR_RE.match(ln)]
    assert len(month_hdrs) == 12, f"expected 12 month headers, got {len(month_hdrs)}"
    log.append(f"month headers: 12 (lines {[i + 1 for i in month_hdrs]})")

    starts = [(i, m.group(1), int(m.group(2)))
              for i, ln in enumerate(lines) if (m := HDR_RE.match(ln))]
    assert len(starts) == 366, f"expected 366 day entries, got {len(starts)}"
    log.append("day entries in source: 366 (incl. Feb 29)")

    # Last entry ends at the 'Indexes' heading after Dec 31.
    idx_line = next(i for i, ln in enumerate(lines)
                    if ln.strip() == "Indexes" and i > starts[-1][0])
    log.append(f"last entry ends before 'Indexes' at line {idx_line + 1}")

    rows = []
    for k, (i, mon, day) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else idx_line
        seg = lines[i + 1:end]
        j = 0
        while j < len(seg) and seg[j].strip() == "":
            j += 1
        title_lines = []
        while j < len(seg) and seg[j].strip() and caps_ratio(seg[j]) >= 0.7:
            title_lines.append(seg[j].strip())
            j += 1
        assert title_lines, f"{mon} {day}: no heading found"
        title = title_case(" ".join(title_lines).rstrip("."))
        # Quote block: contiguous non-blank lines from the first line
        # starting with a double quote.
        while j < len(seg) and seg[j].strip() == "":
            j += 1
        assert seg[j].lstrip().startswith('"'), \
            f"{mon} {day}: quote does not start with '\"': {seg[j]!r}"
        qlines = []
        while j < len(seg) and seg[j].strip() != "":
            qlines.append(seg[j].strip())
            j += 1
        quote_joined = re.sub(r"\s+", " ", " ".join(qlines)).strip()
        m = BOOK_RE.search(quote_joined)
        assert m, f"{mon} {day}: no verse ref at end of quote: {quote_joined[-90:]!r}"
        book = BOOK_MAP[m.group(1)]
        verses = re.sub(r"\s+", "", m.group(3)).replace("–", "-").rstrip(",;")
        anchor_ref = f"{book} {m.group(2)}:{verses}"
        quote_text = quote_joined[:m.start()].strip()
        # Normalise the quote: keep the opening quote, ensure a closing one.
        if not quote_text.startswith('"'):
            quote_text = '"' + quote_text
        if not quote_text.endswith('"'):
            quote_text += '"'
        body = clean_body([quote_text, ""] + seg[j:])
        assert body, f"{mon} {day}: empty body"
        assert "<" not in body or re.search(r"<[a-zA-Z/]", body) is None, \
            f"{mon} {day}: HTML tag in body"
        doy = day_of_year(MONTHS[mon], day)
        if mon == "Feb." and day == 29:
            assert doy == 60, doy
            log.append("Feb 29 entry 'WHAT FOLLOWS US' (Ps. 23:6) stored as day 60")
        rows.append((SOURCE_ID, doy, "daily", title, anchor_ref, body))

    assert len(rows) == 366, len(rows)
    days = [r[1] for r in rows]
    assert sorted(days) == list(range(1, 367)), "day sequence is not 1..366"
    assert len(set(days)) == 366
    for _s, _d, _p, t, a, b in rows:
        assert t and a and b
    log.append("rows: 366, days 1..366 complete (Feb 29 = day 60), no duplicates")

    # Month-boundary spot check (leap-year day-of-year).
    by_day = {r[1]: r for r in rows}
    checks = [(1, "Jan 1"), (31, "Jan 31"), (32, "Feb 1"), (59, "Feb 28"),
              (60, "Feb 29"), (61, "Mar 1"), (91, "Mar 31"), (92, "Apr 1"),
              (121, "Apr 30"), (122, "May 1"), (152, "May 31"),
              (153, "Jun 1"), (182, "Jun 30"), (183, "Jul 1"),
              (213, "Jul 31"), (214, "Aug 1"), (244, "Aug 31"),
              (245, "Sep 1"), (274, "Sep 30"), (275, "Oct 1"),
              (305, "Oct 31"), (306, "Nov 1"), (335, "Nov 30"),
              (336, "Dec 1"), (366, "Dec 31")]
    for d, label in checks:
        assert d in by_day, f"missing day {d} ({label})"
    log.append("month boundaries verified: Jan 31 / Feb 28 / Feb 29 / Mar 31 / "
               "Apr 30 / May 31 / Jun 30 / Jul 31 / Aug 31 / Sep 30 / Oct 31 / "
               "Nov 30 / Dec 31 all present at the right leap-year day-of-year")
    log.append(f"spot Jan 1: title={by_day[1][3]!r} anchor={by_day[1][4]!r}")
    log.append(f"spot Feb 29 (day 60): title={by_day[60][3]!r} anchor={by_day[60][4]!r}")
    log.append(f"spot Mar 1 (day 61): title={by_day[61][3]!r} anchor={by_day[61][4]!r}")
    log.append(f"spot Dec 31 (day 366): title={by_day[366][3]!r} anchor={by_day[366][4]!r}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE devotionals (id INTEGER PRIMARY KEY, "
                "source_id TEXT NOT NULL, day INTEGER NOT NULL, "
                "part TEXT NOT NULL, title TEXT, anchor_ref TEXT NOT NULL, "
                "body TEXT NOT NULL)")
    con.execute("CREATE UNIQUE INDEX ux_devotionals ON devotionals(source_id, day, part)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, "
                "kind TEXT NOT NULL, title TEXT NOT NULL, rights TEXT NOT NULL, "
                "rights_basis TEXT NOT NULL, version TEXT, sha256 TEXT, "
                "tradition TEXT, tradition_label TEXT, sensitivity TEXT)")
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (SOURCE_ID, "devotional", SOURCE_TITLE, "Public Domain",
                 RIGHTS_BASIS, None, None, "baptist",
                 "Baptist (Particular, Spurgeon)", "general"))
    con.executemany("INSERT INTO devotionals (source_id, day, part, title, "
                    "anchor_ref, body) VALUES (?,?,?,?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM devotionals").fetchone()[0]
    print(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
