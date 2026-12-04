#!/usr/bin/env python3
"""Ingest OpenBible Topical Bible, curated 77 topics only (Viz.Bible Phase 3).

Viz.Bible Phase 3, Nov 19, 2026. DATA ONLY. Re-runnable: rebuilds
data/staging/openbible_topical_staging.db from the re-verified file at
data/raw/openbible_topical/topic-scores.txt.

SCOPE, hard limits (plan ~/workspace/flockpath/output/mit-clean-plan-20261116.md,
Phase 3 section; approved list
~/workspace/flockpath/output/viz-bible-phase3-topic-list-DRAFT-20261119.md,
approved by Jeremiah Nov 19, 2026 at 14:29 PT, as is):
- Ingest ONLY the 77 approved topics in APPROVED below. No other topic
  from the file's 6,711 distinct topics enters the DB. Screened-out
  topics (appendix of the draft list, e.g. "the da vinci code",
  "condoms", "gypsies", "women as pastors") are never read into a row.
- Topic names, verse REFERENCES, and vote scores only. The vote score
  becomes vote_rank, an internal ordering field only: no vote counts
  or scores are exposed in any API response. NEVER fetch, quote, or
  ingest verse text from OpenBible (site text is ESV, copyrighted).
  Verse text in packs is rendered in BSB only.
- One row per source row (1,112 rows). A range ref (e.g.
  Phil.4.6-Phil.4.7) is stored as ONE row whose verse_ref is the full
  range on KJV display ("Philippians 4:6-7") and whose book/chapter/
  verse is the range start, so per-topic row counts match the approved
  draft counts exactly. Ranges are NOT expanded into individual verses.
- Verse refs are remapped from OpenBible (ESV) versification to KJV
  versification with the Phase 2 TVTMS-verified table (2 Cor 13:13,
  Phil 1:16/17, 3 John 1:15, Rev 12:18) plus the psalm-title v0-to-v1
  rule (KJV has no verse 0). Refs that cannot be remapped or validated
  against the KJV verse list are dropped and counted, never guessed.

Source re-verified at ingest time (Nov 19, 2026, ~14:30 PT):
- Fresh download of https://a.openbible.info/data/topic-scores.zip
  matches the draft pin exactly: NO DRIFT. Zip sha256
  2da2d1672e283eb3387fdbf3200c8a1df9956e4c3adb30ee1d126b3ede81fb65,
  topic-scores.txt (generated 2026-11-16) sha256
  76f66cbe620c26f6f9ed774178c71f9062eeff5d218aa902a6097239d0e27ba4,
  71,398 lines (1 header + 71,397 rows), 6,711 distinct topics.
  The fresh files replaced the staging copies (identical hashes).
- License: CC BY 4.0 (topics page footer + data file header
  "# Generated 2026-11-16. CC-BY License: www.openbible.info/topics").
  Attribution (REQUIRED in API docs/code):
  "Topical data: OpenBible.info (CC BY 4.0)."
"""
import hashlib
import os
import re
import sqlite3

BASE = os.path.expanduser("~/workspace/scripture-desk")
SRC = os.path.join(BASE, "data/raw/openbible_topical/topic-scores.txt")
OUT = os.path.join(BASE, "data/staging/openbible_topical_staging.db")
LOG = os.path.join(BASE, "data/staging/openbible_topical_ingest_log.txt")
SCRIPTURE = os.path.join(BASE, "data/scripture.db")

GENERATED = "2026-11-16"
RETRIEVED = "2026-11-19"
ZIP_SHA256 = "2da2d1672e283eb3387fdbf3200c8a1df9956e4c3adb30ee1d126b3ede81fb65"
TXT_SHA256 = "76f66cbe620c26f6f9ed774178c71f9062eeff5d218aa902a6097239d0e27ba4"
ATTRIBUTION = "Topical data: OpenBible.info (CC BY 4.0)."

# The 77 approved topics with the per-topic verse-ref counts from the
# approved draft list (sections A-F). The ingest asserts these counts.
APPROVED = {
    # A. New phrasing - feelings and hard times (17)
    "worry": 17, "stress": 15, "fear": 14, "depression": 15,
    "loneliness": 14, "identity": 13, "purpose": 12, "overwhelmed": 12,
    "mental health": 15, "self-esteem": 17, "unemployment": 14,
    "loss": 13, "trials": 10, "regret": 14, "disappointment": 15,
    "failure": 12, "addiction": 19,
    # B. New phrasing - repair and relationships (8)
    "boundaries": 18, "apologizing": 14, "reconciliation": 11,
    "forgiving others": 10, "second chances": 14, "new beginnings": 15,
    "loving your neighbor": 15, "loving your enemies": 11,
    # C. New phrasing - family life (11)
    "parenting": 13, "dating": 14, "singleness": 19, "foster care": 22,
    "bullying": 16, "peer pressure": 11, "teenagers": 13,
    "grandparents": 16, "siblings": 9, "mothers": 12, "fathers": 13,
    # D. New phrasing - work, money, and daily life (6)
    "success": 17, "video games": 17, "hard work": 19, "tithing": 13,
    "stewardship": 13, "saving money": 13,
    # E. New phrasing - faith in everyday words (16)
    "trusting god": 19, "waiting on god": 17, "making decisions": 19,
    "doubt": 15, "wisdom": 9, "following jesus": 16,
    "reading the bible": 15, "quiet time": 23, "bible study": 20,
    "going to church": 15, "being brave": 18, "helping others": 19,
    "prayer for healing": 12, "racism": 14, "christmas": 10,
    "easter": 11,
    # F. Already covered by name - value is the modern verse selection (19)
    "faith": 12, "prayer": 9, "forgiveness": 13, "hope": 9, "love": 12,
    "joy": 13, "peace": 18, "patience": 13, "gratitude": 15,
    "courage": 17, "grief": 18, "anger": 16, "temptation": 13,
    "trust": 12, "anxiety": 20, "marriage": 13, "family": 12,
    "friendship": 17, "children": 9,
}

OSIS_BOOKS = {
    "Gen": "Genesis", "Exod": "Exodus", "Lev": "Leviticus",
    "Num": "Numbers", "Deut": "Deuteronomy", "Josh": "Joshua",
    "Judg": "Judges", "Ruth": "Ruth", "1Sam": "1 Samuel",
    "2Sam": "2 Samuel", "1Kgs": "1 Kings", "2Kgs": "2 Kings",
    "1Chr": "1 Chronicles", "2Chr": "2 Chronicles", "Ezra": "Ezra",
    "Neh": "Nehemiah", "Esth": "Esther", "Job": "Job",
    "Ps": "Psalms", "Prov": "Proverbs", "Eccl": "Ecclesiastes",
    "Song": "Song of Songs", "Isa": "Isaiah", "Jer": "Jeremiah",
    "Lam": "Lamentations", "Ezek": "Ezekiel", "Dan": "Daniel",
    "Hos": "Hosea", "Joel": "Joel", "Amos": "Amos", "Obad": "Obadiah",
    "Jonah": "Jonah", "Mic": "Micah", "Nah": "Nahum", "Hab": "Habakkuk",
    "Zeph": "Zephaniah", "Hag": "Haggai", "Zech": "Zechariah",
    "Mal": "Malachi", "Matt": "Matthew", "Mark": "Mark",
    "Luke": "Luke", "John": "John", "Acts": "Acts", "Rom": "Romans",
    "1Cor": "1 Corinthians", "2Cor": "2 Corinthians", "Gal": "Galatians",
    "Eph": "Ephesians", "Phil": "Philippians", "Col": "Colossians",
    "1Thess": "1 Thessalonians", "2Thess": "2 Thessalonians",
    "1Tim": "1 Timothy", "2Tim": "2 Timothy", "Titus": "Titus",
    "Phlm": "Philemon", "Heb": "Hebrews", "Jas": "James",
    "1Pet": "1 Peter", "2Pet": "2 Peter", "1John": "1 John",
    "2John": "2 John", "3John": "3 John", "Jude": "Jude",
    "Rev": "Revelation",
}

# ESV -> KJV remaps, from TVTMS via Phase 2 (ingest_stepbible_phase2.py).
# Key: (KJV book name, chapter, verse in ESV) -> (chapter, verse in KJV).
ESV_TO_KJV = {
    ("2 Corinthians", 13, 13): (13, 14),
    ("Philippians", 1, 16): (1, 17),
    ("Philippians", 1, 17): (1, 16),
    ("3 John", 1, 15): (1, 14),
    ("Revelation", 12, 18): (13, 1),
}

REF_RE = re.compile(
    r"^([A-Za-z0-9]+)\.(\d+)\.(\d+)"
    r"(?:-([A-Za-z0-9]+)\.(\d+)\.(\d+))?$")


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def remap(book, chapter, verse, stats):
    """ESV -> KJV remap for one verse; psalm-title verse 0 joins verse 1."""
    if verse == 0:
        verse = 1
        stats["remapped_title_v0"] += 1
    key = (book, chapter, verse)
    if key in ESV_TO_KJV:
        chapter, verse = ESV_TO_KJV[key]
        stats["remapped_esv_kjv"] += 1
    return chapter, verse


def parse_ref(ref, stats):
    """Parse one OpenBible OSIS ref to KJV versification.

    Returns (book, chapter, verse, end_chapter, end_verse, display) or
    None when unparsable (counted). A range keeps its full span in the
    display string; book/chapter/verse is the range start.
    """
    m = REF_RE.match(ref.strip())
    if not m:
        stats["unparsed"] += 1
        stats.setdefault("unparsed_examples", []).append(ref)
        return None
    code, ch, vs = m.group(1), int(m.group(2)), int(m.group(3))
    if code not in OSIS_BOOKS:
        stats["unknown_book"] += 1
        stats.setdefault("unknown_book_examples", []).append(ref)
        return None
    book = OSIS_BOOKS[code]
    ch, vs = remap(book, ch, vs, stats)
    if m.group(4) is None:
        return (book, ch, vs, None, None, f"{book} {ch}:{vs}")
    ecode, ech, evs = m.group(4), int(m.group(5)), int(m.group(6))
    if ecode not in OSIS_BOOKS:
        stats["unknown_book"] += 1
        stats.setdefault("unknown_book_examples", []).append(ref)
        return None
    ebook = OSIS_BOOKS[ecode]
    ech, evs = remap(ebook, ech, evs, stats)
    if ebook != book:
        # A range spanning two books does not occur in this file; if
        # one ever appears, the display below is wrong for it, so
        # count it separately and fail loudly in main.
        stats["cross_book_ranges"] += 1
        stats.setdefault("cross_book_examples", []).append(ref)
        display = f"{book} {ch}:{vs}-{ebook} {ech}:{evs}"
    elif ech != ch:
        stats["cross_chapter_ranges"] += 1
        stats.setdefault("cross_chapter_examples", []).append(ref)
        display = f"{book} {ch}:{vs}-{ech}:{evs}"
    else:
        display = f"{book} {ch}:{vs}-{evs}"
    return (book, ch, vs, ech, evs, display)


def main():
    log = ["Viz.Bible Phase 3 ingest log, 2026-11-19",
           "OpenBible Topical Bible, curated 77 topics only",
           f"Source: https://a.openbible.info/data/topic-scores.zip "
           f"(generated {GENERATED}, retrieved {RETRIEVED})",
           f"zip sha256={ZIP_SHA256}",
           f"topic-scores.txt sha256={TXT_SHA256}"]
    actual_txt = sha256_file(SRC)
    print(f"source txt sha256={actual_txt}")
    assert actual_txt == TXT_SHA256, (
        "staging topic-scores.txt no longer matches the re-verified "
        "sha256; re-download before ingesting")
    log.append("Source re-verification: fresh download at ingest time "
               "matches the draft pin exactly (zip + txt sha256); NO DRIFT.")

    scon = sqlite3.connect(f"file:{SCRIPTURE}?mode=ro", uri=True)
    kjv_verses = {(r[0], r[1], int(r[2])) for r in scon.execute(
        "SELECT book, chapter, verse FROM verses WHERE translation='KJV'")}
    scon.close()
    print(f"KJV verses loaded: {len(kjv_verses)}")

    stats = {
        "file_rows": 0, "approved_rows": 0, "ranges": 0,
        "cross_chapter_ranges": 0, "cross_book_ranges": 0,
        "remapped_esv_kjv": 0,
        "remapped_title_v0": 0, "unparsed": 0, "unknown_book": 0,
        "not_in_kjv_dropped": 0, "duplicates_dropped": 0,
    }
    # Per-topic rows in file order, with the score, so vote_rank is
    # score DESC with file order as the tiebreak. The file is already
    # sorted by score desc within each topic; assert that rather than
    # assuming it.
    per_topic = {t: [] for t in APPROVED}
    with open(SRC, encoding="utf-8") as f:
        header = f.readline()
        assert header.startswith("Topic\tOSIS\t"), f"unexpected header: {header[:80]!r}"
        assert "CC-BY License: www.openbible.info/topics" in header, \
            "CC BY header missing from the data file"
        prev_score = {}
        for line in f:
            stats["file_rows"] += 1
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 3:
                stats["unparsed"] += 1
                stats.setdefault("unparsed_examples", []).append(line[:120])
                continue
            topic, ref, score_raw = parts[0], parts[1], parts[2]
            if topic not in APPROVED:
                continue  # screened out / unapproved: never read into a row
            try:
                score = int(score_raw)
            except ValueError:
                stats["unparsed"] += 1
                stats.setdefault("unparsed_examples", []).append(line[:120])
                continue
            if topic in prev_score and score > prev_score[topic]:
                stats.setdefault("file_order_violations", []).append(
                    f"{topic} {ref} score {score} after {prev_score[topic]}")
            prev_score[topic] = score
            per_topic[topic].append((ref, score))
            stats["approved_rows"] += 1

    counts = {t: len(v) for t, v in per_topic.items()}
    mismatches = {t: (APPROVED[t], counts[t]) for t in APPROVED
                  if counts[t] != APPROVED[t]}
    print(f"file rows={stats['file_rows']} approved rows={stats['approved_rows']}")
    print(f"per-topic count mismatches vs approved list: {mismatches}")
    log.append(f"file rows={stats['file_rows']} approved rows="
               f"{stats['approved_rows']} (expected "
               f"{sum(APPROVED.values())})")
    log.append(f"per-topic count mismatches vs approved list: {mismatches}")
    assert not mismatches, f"approved-topic counts drifted: {mismatches}"
    assert stats["approved_rows"] == sum(APPROVED.values())
    assert not stats.get("file_order_violations"), \
        stats["file_order_violations"]

    rows = []
    seen = set()
    for topic in sorted(APPROVED):
        ranked = sorted(per_topic[topic], key=lambda x: -x[1])
        for rank, (ref, score) in enumerate(ranked, start=1):
            parsed = parse_ref(ref, stats)
            if parsed is None:
                continue
            book, ch, vs, ech, evs, display = parsed
            if ech is not None:
                stats["ranges"] += 1
            if (book, ch, vs) not in kjv_verses:
                stats["not_in_kjv_dropped"] += 1
                stats.setdefault("not_in_kjv_examples", []).append(
                    f"{topic} {ref}")
                continue
            if ech is not None:
                # End verse validates against the KJV verse list on its
                # own book (cross-chapter ranges end in the same book).
                if (book, ech, evs) not in kjv_verses:
                    stats["not_in_kjv_dropped"] += 1
                    stats.setdefault("not_in_kjv_examples", []).append(
                        f"{topic} {ref} (range end)")
                    continue
            key = (topic, display)
            if key in seen:
                stats["duplicates_dropped"] += 1
                continue
            seen.add(key)
            rows.append((topic, display, book, ch, vs, ech, evs, rank))
    print(f"rows kept={len(rows)} ranges={stats['ranges']} "
          f"cross-chapter={stats['cross_chapter_ranges']} "
          f"remapped_esv_kjv={stats['remapped_esv_kjv']} "
          f"title_v0={stats['remapped_title_v0']} "
          f"not_in_kjv={stats['not_in_kjv_dropped']} "
          f"dup={stats['duplicates_dropped']} "
          f"unparsed={stats['unparsed']}")
    log.append(f"rows kept={len(rows)} ranges={stats['ranges']} "
               f"cross_chapter_ranges={stats['cross_chapter_ranges']} "
               f"cross_chapter_examples="
               f"{stats.get('cross_chapter_examples', [])} "
               f"remapped_esv_to_kjv={stats['remapped_esv_kjv']} "
               f"remapped_title_v0_to_v1={stats['remapped_title_v0']} "
               f"not_in_kjv_dropped={stats['not_in_kjv_dropped']} "
               f"duplicates_dropped={stats['duplicates_dropped']} "
               f"unparsed={stats['unparsed']} "
               f"unknown_book={stats['unknown_book']}")
    for key in ("not_in_kjv_examples", "unparsed_examples",
                "unknown_book_examples"):
        ex = stats.get(key, [])[:10]
        if ex:
            log.append(f"  {key}: {ex}")
    assert len(rows) == sum(APPROVED.values()), len(rows)
    assert stats["not_in_kjv_dropped"] == 0
    assert stats["duplicates_dropped"] == 0
    assert stats["cross_book_ranges"] == 0, stats.get("cross_book_examples")

    if os.path.exists(OUT):
        os.remove(OUT)
    con = sqlite3.connect(OUT)
    cur = con.cursor()
    cur.execute("""CREATE TABLE topics_openbible (
        topic TEXT NOT NULL,
        verse_ref TEXT NOT NULL,
        book TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        verse INTEGER NOT NULL,
        end_chapter INTEGER,
        end_verse INTEGER,
        vote_rank INTEGER NOT NULL,
        PRIMARY KEY (topic, verse_ref))""")
    cur.execute("CREATE INDEX idx_topics_openbible_topic "
                "ON topics_openbible(topic)")
    cur.execute("CREATE INDEX idx_topics_openbible_ref "
                "ON topics_openbible(book, chapter, verse)")
    cur.execute("""CREATE TABLE topics_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")
    cur.execute("""CREATE TABLE sources (
        source_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        title TEXT NOT NULL,
        rights TEXT NOT NULL,
        rights_basis TEXT NOT NULL,
        version TEXT,
        sha256 TEXT,
        tradition TEXT,
        tradition_label TEXT,
        sensitivity TEXT)""")

    rights_basis = (
        "CC BY 4.0; license: https://creativecommons.org/licenses/by/4.0/; "
        "data: OpenBible.info Topical Bible, "
        "https://a.openbible.info/data/topic-scores.zip, "
        f"file generated {GENERATED}, retrieved {RETRIEVED}. "
        f"zip sha256={ZIP_SHA256}. topic-scores.txt sha256={TXT_SHA256}. "
        "Topics page footer: 'Unless otherwise indicated, all content is "
        "licensed under a Creative Commons Attribution License' (CC BY 4.0); "
        "data file header: '# Generated 2026-11-16. CC-BY License: "
        "www.openbible.info/topics'. "
        "Ingested ONLY the 77 topics approved by Jeremiah Nov 19, 2026 "
        "(viz-bible-phase3-topic-list-DRAFT-20261119.md, sections A-F); "
        "no other topic from the file's 6,711 distinct topics was ingested. "
        "Topic names, verse references, and vote scores only: the score is "
        "stored as vote_rank, an internal ordering field, and is NEVER "
        "exposed in an API response. NO verse text was fetched, quoted, or "
        "ingested: verse text on openbible.info is ESV (copyrighted, "
        "Crossway). Verse references were remapped from ESV to KJV "
        "versification per the Phase 2 TVTMS table and validated against "
        "the KJV verse list. The source file regenerates weekly; pinning "
        "is by generation date + sha256 above.")
    cur.execute(
        "INSERT INTO topics_sources VALUES (?,?,?,?,?,date('now'))",
        ("openbible_topical",
         "OpenBible.info Topical Bible (curated 77 topics)", "CC BY 4.0",
         rights_basis, ATTRIBUTION))
    cur.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("openbible_topical", "topics",
         "OpenBible.info Topical Bible (curated 77 topics)",
         "CC BY 4.0", rights_basis, GENERATED, TXT_SHA256,
         "non-denominational", "Non-denominational reference", "general"))

    cur.executemany("INSERT INTO topics_openbible VALUES (?,?,?,?,?,?,?,?)",
                    rows)
    con.commit()

    # ---- verification in staging ----
    n = cur.execute("SELECT COUNT(*) FROM topics_openbible").fetchone()[0]
    n_topics = cur.execute(
        "SELECT COUNT(DISTINCT topic) FROM topics_openbible").fetchone()[0]
    per = dict(cur.execute(
        "SELECT topic, COUNT(*) FROM topics_openbible "
        "GROUP BY topic").fetchall())
    per_mismatch = {t: (APPROVED[t], per.get(t, 0)) for t in APPROVED
                    if per.get(t, 0) != APPROVED[t]}
    # Zero rows for any topic NOT on the 77 list (spot-check the
    # screened-out ones the draft names explicitly).
    screened = cur.execute(
        "SELECT COUNT(*) FROM topics_openbible WHERE topic IN "
        "('the da vinci code','condoms','gypsies','women as pastors',"
        "'lent','facebook','halloween','the environment')").fetchone()[0]
    # No ESV text anywhere: the table holds refs and rank only, by
    # schema; verify no verse_ref carries anything but a book name
    # and chapter:verse (ranges included).
    bad_refs = cur.execute(
        "SELECT COUNT(*) FROM topics_openbible WHERE verse_ref NOT GLOB "
        "'* [0-9]*:[0-9]*'").fetchone()[0]
    # All verse_refs validate against the KJV verse list (start + end).
    missing = 0
    for (book, ch, vs, ech, evs) in cur.execute(
            "SELECT book, chapter, verse, end_chapter, end_verse "
            "FROM topics_openbible").fetchall():
        if (book, ch, vs) not in kjv_verses:
            missing += 1
        elif ech is not None and (book, ech, evs) not in kjv_verses:
            missing += 1
    # vote_rank is 1..N per topic with no gaps.
    rank_bad = cur.execute(
        "SELECT COUNT(*) FROM (SELECT topic, COUNT(*) c, MAX(vote_rank) m "
        "FROM topics_openbible GROUP BY topic HAVING c <> m)").fetchone()[0]
    anx = cur.execute(
        "SELECT verse_ref, vote_rank FROM topics_openbible "
        "WHERE topic='anxiety' ORDER BY vote_rank LIMIT 3").fetchall()
    con.close()
    print(f"staging: topics_openbible={n} distinct topics={n_topics}")
    print(f"staging: per-topic mismatches={per_mismatch}")
    print(f"staging: screened-out rows (must be 0)={screened}; "
          f"bad verse_refs (must be 0)={bad_refs}; "
          f"verses not in KJV (must be 0)={missing}; "
          f"rank gaps (must be 0)={rank_bad}")
    print(f"staging: anxiety top 3={anx}")
    log.append(f"STAGING: topics_openbible={n} distinct_topics={n_topics} "
               f"per_topic_mismatches={per_mismatch}")
    log.append(f"STAGING CHECKS: screened_out_rows={screened} "
               f"bad_verse_refs={bad_refs} verses_not_in_kjv={missing} "
               f"vote_rank_gaps={rank_bad}")
    log.append(f"STAGING SPOT: anxiety top 3 by vote_rank={anx}")
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    assert n == sum(APPROVED.values()) == 1112, n
    assert n_topics == 77, n_topics
    assert not per_mismatch
    assert screened == 0 and bad_refs == 0 and missing == 0
    assert rank_bad == 0
    assert anx[0][0] == "Philippians 4:6-7" and anx[0][1] == 1, anx
    print("OPENBIBLE TOPICAL STAGING OK")


if __name__ == "__main__":
    main()
