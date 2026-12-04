#!/usr/bin/env python3
"""Merge the EGT Vol. II ingest (Nov 14, 2026) into data/study.db (Phos).

Follows scripts/merge_direct10.py (commit-before-detach):
  - refuses if the egt source already holds Acts, Romans, or
    1 Corinthians rows (idempotency: Vol. II must be merged once)
  - requires the pre-merge backup data/study.db.bak-20261114-vol2
    (made and verified before this script runs: sha256 identical to
    live, 802,652,160 bytes)
  - inserts the 1,463 Vol. II rows into the EXISTING egt source
    (no new source row; sources stays at 76)
  - updates the egt rights_basis to record the Vol. II addition
    (1897 Princeton scan)
  - verifies counts, integrity, and spot lookups

Staging input: data/staging/egt_vol2.db (scripts/parse_egt_vol2.py).
Source file: data/raw_direct_20261114/expositor-greek-testament/
expositorsgreekt02nico_djvu.txt (TRUE Vol. II; the '02' file in the
same folder is a duplicate scan of Vol. IV and is NOT ingested).

Excluded from this round (do NOT add here): the 16 CCEL-sourced works,
hymnals, MacLaren, Owen, Abbott-Smith, Princeton, Baptist; no bundle
swap, no Flockpath v2 work, no Dec 1 items, no push/deploy.
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "egt_vol2.db"
BACKUP = ROOT / "data" / "study.db.bak-20261114-vol2"

EXPECTED = {"Acts": 920, "Romans": 307, "1 Corinthians": 236}
EXPECTED_TOTAL = 1463

OLD_NOTE = ("NOTE: the staged set holds 4 distinct volumes (I, III, IV, V); "
            "Vol. II (Acts, Romans, 1 Corinthians) is missing — the '02' file "
            "is a second scan of Vol. IV. No Acts/Romans/1 Corinthians rows.")
NEW_NOTE = ("Vol. II (Acts, Romans, 1 Corinthians) added 2026-11-14 from the "
            "1897 Princeton Theological Seminary Library scan (IA item "
            "expositorsgreekt02nico_djvu.txt, 974 images; the '02' file in "
            "the same folder is a second scan of Vol. IV and was NOT "
            "ingested): 1,463 rows (Acts 920, Romans 307, 1 Corinthians 236). "
            "The set now holds all 5 volumes.")


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    if not STAGING.exists():
        raise SystemExit(f"Missing staging DB: {STAGING}")
    con = sqlite3.connect(DB)
    # Idempotency: Vol. II books must be absent from egt.
    clash = con.execute(
        "SELECT book, COUNT(*) FROM commentaries WHERE source_id='egt' AND "
        "book IN ('Acts', 'Romans', '1 Corinthians') GROUP BY book"
    ).fetchall()
    if clash:
        raise SystemExit(f"Vol. II already present in egt, refusing: {clash}")
    before = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "commentaries": con.execute(
            "SELECT COUNT(*) FROM commentaries").fetchone()[0],
        "egt": con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt'"
        ).fetchone()[0],
    }
    print(f"before: sources={before['sources']} "
          f"commentaries={before['commentaries']} egt={before['egt']}")
    print(f"backup present: {BACKUP} ({BACKUP.stat().st_size} bytes)")

    # Staging counts must match the verified parse.
    for book, n in EXPECTED.items():
        got = sqlite3.connect(STAGING).execute(
            "SELECT COUNT(*) FROM commentaries WHERE book=?", (book,)
        ).fetchone()[0]
        assert got == n, (book, got, n)
    print(f"staging verified: {EXPECTED} (total {EXPECTED_TOTAL})")

    con.execute(f"ATTACH DATABASE '{STAGING}' AS stg")
    n = con.execute(
        "INSERT INTO commentaries (source_id, book, book_order, "
        "start_chapter, start_verse, end_chapter, end_verse, text) "
        "SELECT source_id, book, book_order, start_chapter, start_verse, "
        "end_chapter, end_verse, text FROM stg.commentaries").rowcount
    assert n == EXPECTED_TOTAL, (n, EXPECTED_TOTAL)
    print(f"  egt vol2: {n} rows into commentaries")
    # Commit before DETACH: the INSERT...SELECT still holds a read lock
    # on the attached DB, and DETACH fails while it is locked.
    con.commit()
    con.execute("DETACH DATABASE stg")

    # Record the 1897 printing in the egt source row.
    rb = con.execute(
        "SELECT rights_basis FROM sources WHERE source_id='egt'"
    ).fetchone()[0]
    assert OLD_NOTE in rb, "egt rights_basis no longer carries the Vol. II note"
    con.execute(
        "UPDATE sources SET rights_basis=? WHERE source_id='egt'",
        (rb.replace(OLD_NOTE, NEW_NOTE),),
    )
    con.commit()

    # Verify.
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    after = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "commentaries": con.execute(
            "SELECT COUNT(*) FROM commentaries").fetchone()[0],
        "egt": con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt'"
        ).fetchone()[0],
    }
    assert after["sources"] == before["sources"], after
    assert after["commentaries"] == before["commentaries"] + EXPECTED_TOTAL, after
    assert after["egt"] == before["egt"] + EXPECTED_TOTAL, after
    assert con.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL").fetchone()[0] == 0
    for book, n in EXPECTED.items():
        got = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt' AND book=?",
            (book,)).fetchone()[0]
        assert got == n, (book, got, n)
        print(f"  live egt {book}: {got} rows")
    # Spot lookups: each Vol. II book must return its anchor row.
    checks = [
        ("Acts", 2, 38), ("Acts", 1, 8), ("Romans", 3, 23),
        ("Romans", 8, 29), ("1 Corinthians", 13, 13),
        ("1 Corinthians", 15, 3), ("1 Corinthians", 15, 5),
        ("1 Corinthians", 15, 11), ("1 Corinthians", 16, 2),
        ("1 Corinthians", 16, 21),
    ]
    for book, ch, v in checks:
        rows = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt' AND book=? AND "
            "start_chapter<=? AND end_chapter>=? AND "
            "(start_chapter<? OR (start_chapter=? AND start_verse<=?)) AND "
            "(end_chapter>? OR (end_chapter=? AND (end_verse=0 OR end_verse>=?)))",
            (book, ch, ch, ch, ch, v, ch, ch, v)).fetchone()[0]
        assert rows >= 1, (book, ch, v)
        print(f"  spot ok: egt {book} {ch}:{v} ({rows} covering rows)")
    print(f"after: {after}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
