#!/usr/bin/env python3
"""Merge the Round-4 ingest (Nov 16, 2026) into data/study.db (Phos).

Follows scripts/merge_ccel16.py:
  - refuses if any target source_id already exists in the live DB
  - requires the pre-merge backup data/study.db.bak-20261116-round4
    (made and verified before this script runs: sha256 identical to
    live; the live DB passed PRAGMA integrity_check in the CCEL-16
    round and this backup is byte-identical to it)
  - no new tables: commentaries, creeds, dictionaries all exist in live
  - copies the 4 sources rows from staging (asserting kind / tradition /
    tradition_label against the mandated map), the *_sources rows for
    creeds and dictionaries, then the entries
  - verifies counts, integrity, and spot lookups

Staging inputs: data/staging/round4_<work>.db (one per work).
Sources: 2 commentaries (maclaren, owen_hebrews), 1 creeds
(baptist_catechisms), 1 dictionary (abbott_smith).

Excluded from this round (do NOT add here): the 3 hymnals (Watts,
Wesley Poetical Works, Winkworth/Neale), Princeton journals,
MacLaren/Scranton gap-fill items (inventory only). No
commentary_sources rows are merged: the live DB has no
commentary_sources table (same as the direct-10 and CCEL-16 rounds);
the staging copies remain the record.
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging"
BACKUP = ROOT / "data" / "study.db.bak-20261116-round4"

# source_id -> (kind, tradition, tradition_label)
MANDATED = {
    "maclaren": ("commentary", "baptist", "Baptist (MacLaren)"),
    "owen_hebrews": ("commentary", "congregational",
                     "Congregational (Puritan, Owen)"),
    "baptist_catechisms": ("creeds", "baptist",
                           "Baptist (Collins/Keach catechisms)"),
    "abbott_smith": ("dictionary", "non-denominational",
                     "Linguistic tool (author: Abbott-Smith)"),
}

# source_id -> (staging file, content table, category-sources table or None,
#               expected rows merged)
WORK = {
    "maclaren": ("round4_maclaren.db", "commentaries", None, 1426),
    "owen_hebrews": ("round4_owen.db", "commentaries", None, 182),
    "baptist_catechisms": ("round4_baptist_catechisms.db", "creeds",
                           "creeds_sources", 114),
    "abbott_smith": ("round4_abbott_smith.db", "dictionaries",
                     "dictionary_sources", 5131),
}

COLS = {
    "commentaries": "source_id, book, book_order, start_chapter, start_verse, end_chapter, end_verse, text",
    "creeds": "source_id, volume, title, text",
    "dictionaries": "source_id, term, text",
}


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    con = sqlite3.connect(DB)
    existing_sources = {r[0] for r in con.execute("SELECT source_id FROM sources")}
    clash = set(MANDATED) & existing_sources
    if clash:
        raise SystemExit(f"Already ingested, refusing: {clash}")
    for sid, (sfile, _table, _cat, _n) in WORK.items():
        if not (STAGING / sfile).exists():
            raise SystemExit(f"Missing staging DB: {sfile}")
    before = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "commentaries": con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0],
        "creeds": con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0],
        "dictionaries": con.execute("SELECT COUNT(*) FROM dictionaries").fetchone()[0],
    }
    print(f"before: {before}")
    print(f"backup present: {BACKUP} ({BACKUP.stat().st_size} bytes)")

    # Schema check: every live content table must have the same columns
    # as its staging counterpart before any write happens.
    for sid, (sfile, table, _cat, _n) in WORK.items():
        con.execute(f"ATTACH DATABASE '{STAGING / sfile}' AS stg")
        live_cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
        stg_cols = [r[1] for r in con.execute(f"PRAGMA stg.table_info({table})")]
        assert live_cols == stg_cols, (sid, table, live_cols, stg_cols)
        con.execute("DETACH DATABASE stg")
    print("schema check ok: live and staging columns match for all 3 tables")

    for sid, (sfile, table, cat, _n) in WORK.items():
        con.execute(f"ATTACH DATABASE '{STAGING / sfile}' AS stg")
        row = con.execute(
            "SELECT source_id, kind, title, rights, rights_basis, version, "
            "sha256, tradition, tradition_label, sensitivity FROM stg.sources"
        ).fetchone()
        assert row is not None and row[0] == sid, (sid, row)
        kind, trad, trad_label = MANDATED[sid]
        assert (row[1], row[7], row[8]) == (kind, trad, trad_label), (sid, row)
        assert row[3] and row[4] and row[9] == "general", (sid, row)
        con.execute(
            "INSERT INTO sources (source_id, kind, title, rights, rights_basis, "
            "version, sha256, tradition, tradition_label, sensitivity) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)", row)
        if cat:
            rows = con.execute(
                f"SELECT source_id, title, rights, rights_basis, attribution, "
                f"retrieved FROM stg.{cat}").fetchall()
            assert len(rows) == 1 and rows[0][0] == sid, (sid, rows)
            con.executemany(f"INSERT INTO {cat} VALUES (?,?,?,?,?,?)", rows)
        cols = COLS[table]
        n = con.execute(
            f"INSERT INTO {table} ({cols}) SELECT {cols} FROM stg.{table}"
        ).rowcount
        assert n == WORK[sid][3], (sid, n, WORK[sid][3])
        print(f"  {sid}: {n} rows into {table}")
        # Commit before DETACH: the INSERT...SELECT still holds a read
        # lock on the attached DB, and DETACH fails while it is locked.
        con.commit()
        con.execute("DETACH DATABASE stg")

    con.commit()

    # Verify.
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    after = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "commentaries": con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0],
        "creeds": con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0],
        "dictionaries": con.execute("SELECT COUNT(*) FROM dictionaries").fetchone()[0],
    }
    assert after["sources"] == before["sources"] + 4, after
    assert after["commentaries"] == before["commentaries"] + 1426 + 182, after
    assert after["creeds"] == before["creeds"] + 114, after
    assert after["dictionaries"] == before["dictionaries"] + 5131, after
    assert con.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL").fetchone()[0] == 0
    # No empty text in any new row.
    for table in ("commentaries", "creeds", "dictionaries"):
        n = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE text IS NULL OR text=''").fetchone()[0]
        assert n == 0, (table, n)
    # Spot lookups: each new source must return its anchor row.
    checks = [
        ("commentaries", "maclaren", "2 Peter", 1, 1),
        ("commentaries", "maclaren", "2 Samuel", 23, 3),
        ("commentaries", "owen_hebrews", "Hebrews", 1, 3),
        ("commentaries", "owen_hebrews", "Hebrews", 10, 39),
    ]
    for table, sid, book, ch, v in checks:
        rows = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE source_id=? AND book=? AND "
            f"start_chapter<=? AND end_chapter>=? AND "
            f"(start_chapter<? OR (start_chapter=? AND start_verse<=?)) AND "
            f"(end_chapter>? OR (end_chapter=? AND (end_verse=0 OR end_verse>=?)))",
            (sid, book, ch, ch, ch, ch, v, ch, ch, v)).fetchone()[0]
        assert rows >= 1, (table, sid, book, ch, v)
        print(f"  spot ok: {sid} {book} {ch}:{v} ({rows} covering rows)")
    for table, sid, col, like in [
        ("creeds", "baptist_catechisms", "title",
         "Q. 96: How do Baptism and the Lord's Supper become effectual%"),
        ("creeds", "baptist_catechisms", "title", "Q. 1: Who is the first%"),
        ("dictionaries", "abbott_smith", "term", "ABadiav"),
        ("dictionaries", "abbott_smith", "term", "Aapdy"),
        ("dictionaries", "abbott_smith", "term", "kaBaipw"),
    ]:
        rows = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE source_id=? AND {col} LIKE ?",
            (sid, like)).fetchone()[0]
        assert rows >= 1, (table, sid, like)
        print(f"  spot ok: {sid} {col} LIKE {like[:40]} ({rows} rows)")
    # Documented gaps must hold in live: MacLaren has no rows for the
    # 9 truly missing books; Owen has no rows for Hebrews 6-7 or 11-13
    # (vols. XXII and XXIV were not ingested).
    for book in ("Song of Songs", "2 Timothy", "Titus", "Philemon",
                 "Hebrews", "James", "2 John", "3 John", "Jude", "Revelation"):
        n = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='maclaren' "
            "AND book=?", (book,)).fetchone()[0]
        assert n == 0, ("maclaren gap", book, n)
    for ch in (6, 7, 11, 12, 13):
        n = con.execute(
            "SELECT COUNT(*) FROM commentaries WHERE source_id='owen_hebrews' "
            "AND start_chapter=?", (ch,)).fetchone()[0]
        assert n == 0, ("owen gap", ch, n)
    print(f"after: {after}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
