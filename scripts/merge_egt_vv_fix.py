#!/usr/bin/env python3
"""Merge the EGT §4.4 "Vv. A-B" re-keying (Nov 18, 2026) into data/study.db.

Follows scripts/merge_egt_vol2.py (backup-before-merge, idempotency,
verify counts/integrity/spot lookups):
  - refuses unless the pre-merge backup data/study.db.bak-20261118-egt-vv-fix
    exists (made and sha256-verified before this script runs)
  - idempotency: refuses unless live egt is still 5,812 rows AND the
    (1 Corinthians, 13, 8) row still carries the "Vv. 4-7" section text
    (i.e. the re-keying has not been applied yet)
  - replaces ALL egt rows in the live DB with the fixed staging set
    (data/staging/egt_vv_fix/fixed.db): delete + insert, fresh ids
    (staging ids 1..5810 would collide with other sources' ids; ids
    are opaque -- the API contract is source/book/range/text, and no
    test pins egt row ids)
  - appends a §4.4 note to the egt rights_basis
  - verifies: egt 5,810 rows, per-book counts (only Luke changes,
    737 -> 735), sources still 94, integrity ok, spot lookups
    (1 Cor 13:4 returns the Vv. 4-7 text; 13:9 returns the Vv. 9 text;
    Matthew 5:10 returns the Vv. 10-12 row), and the live egt
    key/text set equals the staging set exactly

Staging input: data/staging/egt_vv_fix/fixed.db
  (scripts/reparse_egt_vv.py --src-dir scripts --tag fixed, after the
  cur_marker_verse fix to the same-verse continuation branch).

Expected outcome (verified in staging before this merge):
  egt 5,812 -> 5,810 rows; 377 rows moved start with byte-identical
  text; pre-dedupe entry text multiset identical (5,914 entries,
  11,431,006 chars); coverage +636 verses, 0 lost; overlaps 2 -> 9,
  all the same accepted shape as the 2 baseline overlaps (extended
  section row + verse-note row inside its range, both genuinely
  discussing the verse).

Excluded: any other §4 item, bundle swap, PHOS-USE-IN-PACKS steps,
Flockpath work, push/deploy.
"""
import hashlib
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "egt_vv_fix" / "fixed.db"
BACKUP = ROOT / "data" / "study.db.bak-20261118-egt-vv-fix"

EXPECTED_TOTAL = 5810
EXPECTED_PER_BOOK = {
    "1 Corinthians": 236, "1 John": 69, "1 Peter": 76,
    "1 Thessalonians": 68, "1 Timothy": 100, "2 Corinthians": 200,
    "2 John": 13, "2 Peter": 61, "2 Thessalonians": 36, "2 Timothy": 78,
    "3 John": 13, "Acts": 920, "Colossians": 92, "Ephesians": 122,
    "Galatians": 125, "Hebrews": 166, "James": 96, "John": 600,
    "Jude": 24, "Luke": 735, "Mark": 472, "Matthew": 785,
    "Philemon": 22, "Philippians": 97, "Revelation": 252,
    "Romans": 307, "Titus": 45,
}

NOTE = (" §4.4 re-keying 2026-11-18: a row carrying a pending 'Vv. A-B' "
        "section now starts at the section's start verse (was: at the "
        "first Ver. note's verse), when that does not overlap the "
        "previous row. 5,812 to 5,810 rows (Luke -2 on dedupe regrouping, "
        "all other books unchanged); +636 covered verses, 0 lost; no "
        "commentary text changed.")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    if sha256(BACKUP) != sha256(DB):
        raise SystemExit("Backup sha256 does not match live DB, refusing")
    if not STAGING.exists():
        raise SystemExit(f"Missing staging DB: {STAGING}")

    con = sqlite3.connect(DB)
    # Idempotency: live egt must still be the pre-fix set.
    live_n = con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='egt'"
    ).fetchone()[0]
    if live_n != 5812:
        raise SystemExit(f"Live egt is {live_n} rows, expected 5812 pre-fix, refusing")
    old_13_8 = con.execute(
        "SELECT text FROM commentaries WHERE source_id='egt' AND book='1 Corinthians'"
        " AND start_chapter=13 AND start_verse=8"
    ).fetchone()
    if not old_13_8 or not old_13_8[0].startswith("Vv. 4-7."):
        raise SystemExit("Live (1 Cor 13, 8) row does not carry the Vv. 4-7 text, refusing")

    stg = sqlite3.connect(f"file:{STAGING}?mode=ro", uri=True)
    stg_n = stg.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='egt'"
    ).fetchone()[0]
    assert stg_n == EXPECTED_TOTAL, (stg_n, EXPECTED_TOTAL)
    for book, n in EXPECTED_PER_BOOK.items():
        got = stg.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt' AND book=?",
            (book,),
        ).fetchone()[0]
        assert got == n, (book, got, n)
    print(f"staging verified: egt {stg_n} rows, per-book counts match")

    before_total = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    before_sources = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]

    con.execute("DELETE FROM commentaries WHERE source_id='egt'")
    rows = stg.execute(
        "SELECT book, book_order, start_chapter, start_verse, end_chapter,"
        " end_verse, text FROM commentaries WHERE source_id='egt'"
        " ORDER BY book_order, start_chapter, start_verse"
    ).fetchall()
    con.executemany(
        "INSERT INTO commentaries (source_id, book, book_order, start_chapter,"
        " start_verse, end_chapter, end_verse, text)"
        " VALUES ('egt', ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    con.execute(
        "UPDATE sources SET rights_basis = rights_basis || ? WHERE source_id='egt'",
        (NOTE,),
    )
    con.commit()

    # Verify.
    after_n = con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='egt'"
    ).fetchone()[0]
    assert after_n == EXPECTED_TOTAL, (after_n, EXPECTED_TOTAL)
    after_total = con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0]
    assert after_total == before_total - 5812 + EXPECTED_TOTAL, (after_total, before_total)
    after_sources = con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    assert after_sources == before_sources == 94, (after_sources, before_sources)
    for book, n in EXPECTED_PER_BOOK.items():
        got = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='egt' AND book=?",
            (book,),
        ).fetchone()[0]
        assert got == n, (book, got, n)
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    # Live egt key/text set must equal the staging set exactly.
    live_set = set(con.execute(
        "SELECT book, start_chapter, start_verse, end_chapter, end_verse, text"
        " FROM commentaries WHERE source_id='egt'"
    ).fetchall())
    stg_set = set(stg.execute(
        "SELECT book, start_chapter, start_verse, end_chapter, end_verse, text"
        " FROM commentaries WHERE source_id='egt'"
    ).fetchall())
    assert live_set == stg_set, (
        f"live/staging egt sets differ: {len(live_set - stg_set)} only live,"
        f" {len(stg_set - live_set)} only staging")
    # Spot lookups.
    t134 = con.execute(
        "SELECT text FROM commentaries WHERE source_id='egt' AND book='1 Corinthians'"
        " AND start_chapter=13 AND start_verse=4"
    ).fetchone()
    assert t134 and t134[0].startswith("Vv. 4-7."), "1 Cor 13:4 row missing/wrong"
    assert "Ver. 8" in t134[0], "1 Cor 13:4 row lacks the Ver. 8 note"
    t139 = con.execute(
        "SELECT text FROM commentaries WHERE source_id='egt' AND book='1 Corinthians'"
        " AND start_chapter=13 AND start_verse=9"
    ).fetchone()
    assert t139 and t139[0].startswith("Vv. 9,"), "1 Cor 13:9 row missing/wrong"
    tmt = con.execute(
        "SELECT text FROM commentaries WHERE source_id='egt' AND book='Matthew'"
        " AND start_chapter=5 AND start_verse=10"
    ).fetchone()
    assert tmt and tmt[0].startswith("Vv. 10-12."), "Matthew 5:10 row missing/wrong"
    print(f"MERGED: egt 5812 -> {after_n} rows; commentaries {before_total} -> {after_total};"
          f" sources {after_sources}; integrity ok; live == staging set")
    print("spot checks pass: 1 Cor 13:4 (Vv. 4-7), 1 Cor 13:9 (Vv. 9), Matthew 5:10 (Vv. 10-12)")


if __name__ == "__main__":
    main()
