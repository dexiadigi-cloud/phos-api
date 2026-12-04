#!/usr/bin/env python3
"""Merge the Owen Hebrews gap-fill (Williams 1790 vols. III-IV) into
data/study.db (Phos). Follows scripts/merge_round4.py, with one
difference: the source `owen_hebrews` ALREADY exists, so this script
APPENDS rows to it and UPDATES its title / rights_basis / version to
record the edition mix — it does not insert a new source row.

Jeremiah decided Nov 16, 2026: fill Heb 6:1-7:28 and 11:1-13:25 from
the 1790/1811 pre-Goold editions (not the 1980 Baker reprint).
The gap-fill uses ONE edition: Williams 1790 (London: T. Pitcher, ed.
Edward Williams, "REVISED AND ABRIDGED"), vols. III (Heb 5-9) and IV
(Heb 10-13); only the gap chapters (6, 7, 11, 12, 13) are merged.
The 1811 New York reprint was downloaded but NOT used.

Staging input: data/staging/round4b_owen_gapfill.db (88 rows, parser
scripts/parse_round4b_owen_gapfill.py). Live DB is never touched
except by this script, after the pre-merge backup.
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "round4b_owen_gapfill.db"
BACKUP = ROOT / "data" / "study.db.bak-20261117-owen-gapfill"

SID = "owen_hebrews"
EXPECTED_ROWS = 88
GAP_CHAPTERS = (6, 7, 11, 12, 13)
CHAPTER_VERSES = {6: 20, 7: 28, 11: 40, 12: 29, 13: 25}

NEW_TITLE = (
    "John Owen, An Exposition of the Epistle to the Hebrews "
    "(Goold edition, Works vols. XVIII, XIX, XX, XXI, XXIII; "
    "Williams 1790 vols. III-IV for Heb 6-7, 11-13)"
)
NEW_VERSION = "Goold ed. + Williams 1790 gap-fill (IA _djvu.txt)"
NEW_RIGHTS_BASIS = (
    "Public Domain by age; John Owen d. 1683. Goold edition 1850-1855 "
    "(editor William H. Goold d. 1897), Internet Archive _djvu.txt, "
    "Works vols. XVIII, XIX, XX, XXI, XXIII (Hebrews exercitations and "
    "ch. 1-5, 8-10). EDITION MIX, recorded: Hebrews 6:1-7:28 and "
    "11:1-13:25 come from the Williams 1790 edition (London: T. Pitcher, "
    "ed. Edward Williams, 'REVISED AND ABRIDGED', vols. III-IV, Internet "
    "Archive _djvu.txt) - an abridgment, so those chapters are condensed "
    "Owen, not the full Goold text. The 1980 Baker reprint was NOT used. "
    "The 'A Day of Sacred Rest' treatise (vol. XIX tail, own "
    "Exercitations I-VI on the Sabbath) is EXCLUDED - not Hebrews "
    "exposition. Verse-level gaps in the Goold vols. (no separate 'Ver.' "
    "section; exposition embedded in a neighbouring section): Heb 1:10-12 "
    "(inside Ver. 8-9), Heb 4:14 (inside the Ver. 13/15 span), Heb 8:7-8, "
    "10-11, 13 (inside Ver. 6/9/12), Heb 10:3-4 (inside Ver. 2), Heb "
    "10:32 (inside Ver. 30-31/33). Williams gap-fill chapters have full "
    "verse coverage (88 rows; every verse of Heb 6, 7, 11, 12, 13 has an "
    "own row)."
)

COLS = ("source_id, book, book_order, start_chapter, start_verse, "
        "end_chapter, end_verse, text")


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    if not STAGING.exists():
        raise SystemExit(f"Missing staging DB: {STAGING}")
    con = sqlite3.connect(DB)
    before_sources = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    before_comm = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    before_owen = con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id=?", (SID,)).fetchone()[0]
    print(f"before: sources {before_sources}, commentaries {before_comm}, "
          f"owen_hebrews {before_owen}")
    print(f"backup present: {BACKUP} ({BACKUP.stat().st_size} bytes)")

    # The gap must still hold in live: no owen rows for ch. 6, 7, 11, 12, 13.
    for ch in GAP_CHAPTERS:
        n = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id=? "
            "AND start_chapter=?", (SID, ch)).fetchone()[0]
        assert n == 0, ("gap already filled?", ch, n)
    print("gap holds in live: 0 rows for Hebrews 6, 7, 11, 12, 13")

    # Schema check.
    con.execute(f"ATTACH DATABASE '{STAGING}' AS stg")
    live_cols = [r[1] for r in con.execute("PRAGMA table_info(commentaries)")]
    stg_cols = [r[1] for r in con.execute("PRAGMA stg.table_info(commentaries)")]
    assert live_cols == stg_cols, (live_cols, stg_cols)
    # Staging content checks.
    stg = con.execute(
        "SELECT COUNT(*) FROM stg.commentaries WHERE source_id=? "
        "AND book='Hebrews' AND book_order=58", (SID,)).fetchone()[0]
    assert stg == EXPECTED_ROWS, (stg, EXPECTED_ROWS)
    assert con.execute(
        "SELECT COUNT(*) FROM stg.commentaries WHERE start_chapter "
        "NOT IN (6,7,11,12,13)").fetchone()[0] == 0
    assert con.execute(
        "SELECT COUNT(*) FROM stg.commentaries WHERE text IS NULL OR "
        "text=''").fetchone()[0] == 0
    # Per-chapter full coverage in staging.
    for ch, nverses in CHAPTER_VERSES.items():
        cov = set()
        for v1, v2 in con.execute(
                "SELECT start_verse, end_verse FROM stg.commentaries "
                "WHERE start_chapter=?", (ch,)):
            cov.update(range(v1, v2 + 1))
        assert cov == set(range(1, nverses + 1)), (ch, sorted(set(range(1, nverses + 1)) - cov))
        print(f"  staging coverage Heb {ch}: 1-{nverses} full")
    print("schema + staging checks ok")

    # Append the 88 rows.
    n = con.execute(
        f"INSERT INTO commentaries ({COLS}) SELECT {COLS} "
        f"FROM stg.commentaries").rowcount
    assert n == EXPECTED_ROWS, (n, EXPECTED_ROWS)
    print(f"  {SID}: {n} gap-fill rows into commentaries")
    con.commit()  # commit before DETACH (read lock on attached DB)
    con.execute("DETACH DATABASE stg")

    # Update the source row to record the edition mix.
    cur = con.execute(
        "UPDATE sources SET title=?, version=?, rights_basis=? "
        "WHERE source_id=?", (NEW_TITLE, NEW_VERSION, NEW_RIGHTS_BASIS, SID))
    assert cur.rowcount == 1, cur.rowcount
    print("  source row updated: title + version + rights_basis (edition mix)")
    con.commit()

    # Verify.
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    after_sources = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    after_comm = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    after_owen = con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id=?", (SID,)).fetchone()[0]
    assert after_sources == before_sources, after_sources
    assert after_comm == before_comm + EXPECTED_ROWS, after_comm
    assert after_owen == before_owen + EXPECTED_ROWS, after_owen
    assert con.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL").fetchone()[0] == 0
    assert con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE text IS NULL OR text=''").fetchone()[0] == 0
    # Overlap chapters unchanged (no duplication of Heb 5, 8, 9, 10):
    # verified after the merge against the pre-merge counts printed
    # before the run (see the report note).
    # Spot lookups: each gap chapter must return its anchor row.
    checks = [
        ("Hebrews", 6, 4), ("Hebrews", 7, 1), ("Hebrews", 11, 1),
        ("Hebrews", 12, 1), ("Hebrews", 13, 22),
        ("Hebrews", 1, 3), ("Hebrews", 10, 39),  # pre-existing Goold rows
    ]
    for book, ch, v in checks:
        rows = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id=? AND book=? AND "
            "start_chapter<=? AND end_chapter>=? AND "
            "(start_chapter<? OR (start_chapter=? AND start_verse<=?)) AND "
            "(end_chapter>? OR (end_chapter=? AND (end_verse=0 OR end_verse>=?)))",
            (SID, book, ch, ch, ch, ch, v, ch, ch, v)).fetchone()[0]
        assert rows >= 1, (book, ch, v)
        print(f"  spot ok: {SID} {book} {ch}:{v} ({rows} covering rows)")
    # Full Hebrews coverage in live: every verse of every chapter has a row.
    for ch in range(1, 14):
        nverses = {1: 14, 2: 18, 3: 19, 4: 16, 5: 14, 6: 20, 7: 28, 8: 13,
                   9: 28, 10: 39, 11: 40, 12: 29, 13: 25}[ch]
        cov = set()
        for v1, v2 in con.execute(
                "SELECT start_verse, end_verse FROM commentaries "
                "WHERE source_id=? AND start_chapter=?", (SID, ch)):
            cov.update(range(v1, v2 + 1))
        # Exercitation rows cover 1:1-13:25; verse rows cover per chapter.
        # For ch. 1-5, 8-10 the Goold verse rows may leave embedded-only
        # verses (documented in rights_basis); assert at least the gap
        # chapters are fully covered by verse rows.
        if ch in GAP_CHAPTERS:
            assert cov == set(range(1, nverses + 1)), (ch, sorted(set(range(1, nverses + 1)) - cov))
    print("  live coverage: Heb 6, 7, 11, 12, 13 fully covered")
    print(f"after: sources {after_sources}, commentaries {after_comm}, "
          f"owen_hebrews {after_owen}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
