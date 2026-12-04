#!/usr/bin/env python3
"""Merge the MacLaren tail ingest (Nov 16, 2026) into data/study.db (Phos).

Appends the 133 staging rows (data/staging/maclaren_tail.db) to the
EXISTING `maclaren` source -- no new source row (unlike merge_round4.py,
which refuses if the source exists). The staging DB was built by
scripts/parse_maclaren_tail.py from the IA Scranton 1900 scans
(expositionsofhol151macl v.15, expositionsofhol171macl v.17).

Steps:
  - back up the live DB to data/study.db.bak-20261116-maclaren-tail
    (created here if absent; if present, its sha256 must match the
    live DB or the script refuses -- the live DB must not have
    changed since the backup)
  - assert the live `maclaren` source row still carries its Round-4
    title/rights_basis/version (fail loudly if it moved underneath us)
  - assert ZERO collisions between the 133 tail rows and the 1,426
    existing maclaren rows: no identical (book, start, end) keys and
    no range overlaps. (Overlaps WITHIN the tail are legitimate and
    NOT checked: MacLaren preached several expositions on one verse,
    e.g. Hebrews 12:1 has RACE + WEIGHTS, Titus 2:14 has CHRIST'S
    GIFT + ZEALOUS, and the NEW JERUSALEM 21:1-27 overview overlaps
    NO MORE SEA 21:1. The live DB has no unique constraint on the
    range, and lookups return all covering rows.)
  - insert the 133 rows, update the live `maclaren` source row
    (title: 15 Gutenberg + 2 Scranton 1900 vols.; rights_basis:
    Scranton edition, tail coverage, remaining gaps; version: notes
    the IA Scranton scans), all in one transaction
  - verify: integrity_check, counts (sources still 93, maclaren
    1,426 + 133 = 1,559 rows, 61 books), spot lookups, gaps hold
    (Song of Songs still 0 rows)

Expected after: maclaren 1,559 rows, 61 books; commentaries
100,961 + 133 = 101,094 (live total before this merge, verified
2026-11-16; the Round-4 brief's 100,873 predates 88 owen_hebrews
rows that landed separately).
"""
import hashlib
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "maclaren_tail.db"
BACKUP = ROOT / "data" / "study.db.bak-20261116-maclaren-tail"

SOURCE_ID = "maclaren"
EXPECTED_ROWS = 133
EXPECTED_BEFORE = {"sources": 93, "maclaren_rows": 1426, "maclaren_books": 52}

NEW_TITLE = ("Alexander MacLaren, Expositions of Holy Scripture "
             "(15 Gutenberg volumes + 2 Scranton 1900 volumes)")
NEW_VERSION = "Project Gutenberg ebooks + Scranton 1900 edition (IA scans)"

# The stale sentence in the Round-4 rights_basis (replaced verbatim;
# the script refuses if it is not found exactly as written).
STALE_TAIL_SENTENCE = (
    "IA Scranton 1900 items expositionsofhol151macl (v.15, 2 Tim-James) "
    "and expositionsofhol171macl (v.17, John V-Revelation) cover 8 of "
    "the 9 in inventory only (not pulled); Song of Solomon has no IA "
    "coverage.")
NEW_TAIL_SENTENCE = (
    "TAIL INGEST 2026-11-16: IA Scranton 1900 vols. v.15 "
    "(expositionsofhol151macl) and v.17 (expositionsofhol171macl) added "
    "133 expositions, closing the gap for 2 Timothy (14), Titus (7), "
    "Philemon (1), Hebrews (57), James (10), 1 John ch. 5 (5), 2 John "
    "(1), 3 John (4), Jude (3), Revelation (31); MacLaren now covers "
    "61 books. Remaining gaps, verified: Song of Solomon has no IA "
    "MacLaren coverage (IA search returned 0 hits); Joel, Obadiah, "
    "Nahum, Lamentations have no MacLaren expositions in these volumes "
    "or in the 15 Gutenberg volumes.")

SPOT_CHECKS = [
    ("Revelation", 22, 1), ("James", 1, 4), ("1 John", 5, 4),
    ("Hebrews", 7, 2), ("2 Timothy", 1, 1), ("Titus", 2, 10),
    ("Philemon", 1, 19), ("Jude", 1, 8), ("2 John", 1, 3),
    ("3 John", 1, 2),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def ranges_overlap(a, b):
    """a, b are (ch1, v1, ch2, v2) in the same book."""
    return (a[0], a[1]) <= (b[2], b[3]) and (b[0], b[1]) <= (a[2], a[3])


def main():
    if not STAGING.exists():
        raise SystemExit(f"Missing staging DB: {STAGING}")
    if not DB.exists():
        raise SystemExit(f"Missing live DB: {DB}")

    # Back up first (or verify the existing backup is current).
    if BACKUP.exists():
        live_hash = sha256(DB)
        bak_hash = sha256(BACKUP)
        assert live_hash == bak_hash, (
            "live DB changed since backup was made:\n"
            f"  live   {live_hash}\n  backup {bak_hash}\n"
            "Re-backup before merging (delete the stale backup file).")
        print(f"backup present and current: {BACKUP}")
        print(f"  sha256 {bak_hash}")
    else:
        shutil.copyfile(DB, BACKUP)
        live_hash = sha256(DB)
        bak_hash = sha256(BACKUP)
        assert live_hash == bak_hash, "backup copy mismatch"
        print(f"backup made: {BACKUP} ({BACKUP.stat().st_size} bytes)")
        print(f"  sha256 {bak_hash}")

    con = sqlite3.connect(DB)
    before = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "maclaren_rows": con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren'"
        ).fetchone()[0],
        "maclaren_books": con.execute(
            "SELECT COUNT(DISTINCT book) FROM commentaries "
            "WHERE source_id='maclaren'").fetchone()[0],
        "commentaries": con.execute(
            "SELECT COUNT(*) FROM commentaries").fetchone()[0],
    }
    print(f"before: {before}")
    assert before["sources"] == EXPECTED_BEFORE["sources"], before
    assert before["maclaren_rows"] == EXPECTED_BEFORE["maclaren_rows"], before
    assert before["maclaren_books"] == EXPECTED_BEFORE["maclaren_books"], before

    # The live source row must still be the Round-4 record.
    row = con.execute(
        "SELECT title, rights_basis, version, kind, rights, tradition, "
        "tradition_label, sensitivity FROM sources WHERE source_id=?",
        (SOURCE_ID,)).fetchone()
    assert row is not None, "maclaren source row missing"
    title, rights_basis, version, kind, rights, trad, trad_label, sens = row
    assert title == ("Alexander MacLaren, Expositions of Holy Scripture "
                     "(15 Gutenberg volumes)"), title
    assert version == "Project Gutenberg ebooks", version
    assert (kind, rights, trad, trad_label, sens) == (
        "commentary", "Public Domain", "baptist",
        "Baptist (MacLaren)", "general"), row
    assert STALE_TAIL_SENTENCE in rights_basis, (
        "stale tail sentence not found verbatim in rights_basis; "
        "the live source row moved -- inspect before merging")
    print("live source row is the Round-4 record; stale sentence found")

    # Load staging rows and check collisions against existing maclaren.
    stg = sqlite3.connect(STAGING)
    tail = stg.execute(
        "SELECT book, book_order, start_chapter, start_verse, "
        "end_chapter, end_verse, text FROM commentaries "
        "ORDER BY book_order, start_chapter, start_verse").fetchall()
    stg.close()
    assert len(tail) == EXPECTED_ROWS, (len(tail), EXPECTED_ROWS)
    assert all(t[6] and t[6].strip() for t in tail), "empty tail text"
    existing = con.execute(
        "SELECT book, start_chapter, start_verse, end_chapter, end_verse "
        "FROM commentaries WHERE source_id='maclaren'").fetchall()
    by_book = {}
    for (b, c1, v1, c2, v2) in existing:
        by_book.setdefault(b, []).append((c1, v1, c2, v2))
    clashes = []
    for (b, _bo, c1, v1, c2, v2, _t) in tail:
        for old in by_book.get(b, []):
            if (c1, v1, c2, v2) == old or ranges_overlap((c1, v1, c2, v2), old):
                clashes.append(((b, c1, v1, c2, v2), old))
    assert not clashes, f"collisions with existing maclaren rows: {clashes}"
    print(f"collision check ok: 0 of {len(tail)} tail rows collide with "
          f"the {len(existing)} existing maclaren rows")

    # Merge in one transaction.
    new_rights_basis = rights_basis.replace(
        STALE_TAIL_SENTENCE, NEW_TAIL_SENTENCE)
    assert new_rights_basis != rights_basis
    con.executemany(
        "INSERT INTO commentaries (source_id, book, book_order, "
        "start_chapter, start_verse, end_chapter, end_verse, text) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(SOURCE_ID, b, bo, c1, v1, c2, v2, t) for (b, bo, c1, v1, c2, v2, t) in tail])
    con.execute(
        "UPDATE sources SET title=?, rights_basis=?, version=? "
        "WHERE source_id=?",
        (NEW_TITLE, new_rights_basis, NEW_VERSION, SOURCE_ID))
    con.commit()

    # Verify.
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    after = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "maclaren_rows": con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren'"
        ).fetchone()[0],
        "maclaren_books": con.execute(
            "SELECT COUNT(DISTINCT book) FROM commentaries "
            "WHERE source_id='maclaren'").fetchone()[0],
        "commentaries": con.execute(
            "SELECT COUNT(*) FROM commentaries").fetchone()[0],
    }
    assert after["sources"] == before["sources"], after
    assert after["maclaren_rows"] == before["maclaren_rows"] + EXPECTED_ROWS, after
    assert after["maclaren_books"] == 61, after
    assert after["commentaries"] == before["commentaries"] + EXPECTED_ROWS, after
    assert con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren' "
        "AND (text IS NULL OR text='')").fetchone()[0] == 0
    for book, ch, v in SPOT_CHECKS:
        n = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id=? AND book=? "
            "AND start_chapter<=? AND end_chapter>=? AND "
            "(start_chapter<? OR (start_chapter=? AND start_verse<=?)) AND "
            "(end_chapter>? OR (end_chapter=? AND (end_verse=0 OR end_verse>=?)))",
            (SOURCE_ID, book, ch, ch, ch, ch, v, ch, ch, v)).fetchone()[0]
        assert n >= 1, (book, ch, v)
        print(f"  spot ok: maclaren {book} {ch}:{v} ({n} covering rows)")
    # Gaps hold: Song of Solomon still has no maclaren rows.
    n = con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren' "
        "AND book='Song of Songs'").fetchone()[0]
    assert n == 0, ("Song of Songs gap closed unexpectedly", n)
    print("  gap holds: maclaren Song of Songs 0 rows")
    for book in ("Joel", "Obadiah", "Nahum", "Lamentations"):
        n = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren' "
            "AND book=?", (book,)).fetchone()[0]
        assert n == 0, (book, n)
    print("  gaps hold: Joel, Obadiah, Nahum, Lamentations 0 rows each")
    print(f"after: {after}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
