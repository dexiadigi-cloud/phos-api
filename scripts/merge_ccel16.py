#!/usr/bin/env python3
"""Merge the CCEL-16 ingest (Nov 16, 2026) into data/study.db (Phos).

Follows scripts/merge_direct10.py:
  - refuses if any target source_id already exists in the live DB
  - requires the pre-merge backup data/study.db.bak-20261116 (made and
    verified before this script runs: sha256 identical to live, integrity ok)
  - creates the new tables (fathers, fathers_sources, creeds,
    creeds_sources) in the live DB with the exact DDL used in staging
  - copies the 13 sources rows from staging (asserting kind / tradition /
    tradition_label against the mandated map), the *_sources rows for
    sermons / theology / fathers / creeds, then the entries
  - NPNF: excludes 101 editorial Prolegomena/introduction/apparatus rows
    (ids in data/staging/ccel16_npnf_drop_ids.txt); ANF has no such rows
  - verifies counts, integrity, and spot lookups

Staging inputs: data/staging/ccel16_<work>.db (one per work).
Sources: 3 commentaries (expositor_bible, wesley_notes,
trench_seven_churches), 2 sermons (spurgeon_sermons, whitefield),
2 fathers (anf, npnf), 3 creeds (westminster, heidelberg,
ancient_creeds), 1 devotional (faiths_checkbook), 2 theology
(edwards, hodge_systematic).

Excluded from this round (do NOT add here): the 3 hymnals (Watts,
Wesley Poetical Works, Winkworth/Neale) -- hymnal candidates only, no
individual hymn cleared; MacLaren, Owen, Abbott-Smith, Princeton
journals, Baptist catechisms (later rounds). No commentary_sources
rows are merged: the live DB has no commentary_sources table (same as
the direct-10 round); the staging copies remain the record.
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging"
BACKUP = ROOT / "data" / "study.db.bak-20261116"
DROP_IDS = STAGING / "ccel16_npnf_drop_ids.txt"

# source_id -> (kind, tradition, tradition_label)
MANDATED = {
    "expositor_bible": ("commentary", "evangelical",
                        "Interdenominational evangelical (Nicoll, ed.)"),
    "spurgeon_sermons": ("sermon", "baptist", "Baptist (Particular, Spurgeon)"),
    "anf": ("fathers", "non-denominational",
            "Early Church, pre-schism (ante-Nicene Fathers)"),
    "npnf": ("fathers", "non-denominational",
             "Early Church, pre-schism (Nicene and post-Nicene Fathers)"),
    "wesley_notes": ("commentary", "methodist", "Methodist (Wesleyan-Arminian)"),
    "westminster": ("creeds", "presbyterian",
                    "Presbyterian (Westminster Standards)"),
    "heidelberg": ("creeds", "reformed", "Reformed (Heidelberg Catechism)"),
    "faiths_checkbook": ("devotional", "baptist",
                         "Baptist (Particular, Spurgeon)"),
    "edwards": ("theology", "congregational", "Congregational (New England)"),
    "hodge_systematic": ("theology", "presbyterian",
                         "Presbyterian (Old School, Princeton)"),
    "whitefield": ("sermon", "anglican", "Anglican (evangelical revivalist)"),
    "trench_seven_churches": ("commentary", "anglican", "Anglican (Trench)"),
    "ancient_creeds": ("creeds", "non-denominational",
                       "Early Church, pre-schism (ancient creeds)"),
}

# source_id -> (staging file, content table, category-sources table or None,
#               expected rows merged)
WORK = {
    "expositor_bible": ("ccel16_expositor_bible.db", "commentaries", None, 1418),
    "spurgeon_sermons": ("ccel16_spurgeon.db", "sermons", "sermon_sources", 3530),
    "anf": ("ccel16_anf.db", "fathers", "fathers_sources", 6770),
    "npnf": ("ccel16_npnf.db", "fathers", "fathers_sources", 11758),
    "wesley_notes": ("ccel16_wesley_notes.db", "commentaries", None, 17872),
    "westminster": ("ccel16_westminster.db", "creeds", "creeds_sources", 336),
    "heidelberg": ("ccel16_heidelberg.db", "creeds", "creeds_sources", 257),
    "faiths_checkbook": ("ccel16_faiths_checkbook.db", "devotionals", None, 366),
    "edwards": ("ccel16_edwards.db", "theology", "theology_sources", 61),
    "hodge_systematic": ("ccel16_hodge_systematic.db", "theology",
                         "theology_sources", 52),
    "whitefield": ("ccel16_whitefield.db", "sermons", "sermon_sources", 126),
    "trench_seven_churches": ("ccel16_trench_seven_churches.db", "commentaries",
                              None, 67),
    "ancient_creeds": ("ccel16_ancient_creeds.db", "creeds", "creeds_sources", 62),
}

CREATE = {
    "fathers": """CREATE TABLE IF NOT EXISTS fathers (
  id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, volume TEXT,
  title TEXT NOT NULL, text TEXT NOT NULL)""",
    "fathers_sources": """CREATE TABLE IF NOT EXISTS fathers_sources (
  source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, rights_basis TEXT,
  attribution TEXT, retrieved TEXT)""",
    "creeds": """CREATE TABLE IF NOT EXISTS creeds (
  id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, volume TEXT,
  title TEXT NOT NULL, text TEXT NOT NULL)""",
    "creeds_sources": """CREATE TABLE IF NOT EXISTS creeds_sources (
  source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, rights_basis TEXT,
  attribution TEXT, retrieved TEXT)""",
}
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_fathers_lookup ON fathers(source_id, volume, title)",
    "CREATE INDEX IF NOT EXISTS idx_creeds_lookup ON creeds(source_id, volume, title)",
]

COLS = {
    "commentaries": "source_id, book, book_order, start_chapter, start_verse, end_chapter, end_verse, text",
    "sermons": "source_id, book, book_order, start_chapter, start_verse, end_chapter, end_verse, title, text",
    "fathers": "source_id, volume, title, text",
    "creeds": "source_id, volume, title, text",
    "devotionals": "source_id, day, part, title, anchor_ref, body",
    "theology": "source_id, volume, title, text",
}


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    if not DROP_IDS.exists():
        raise SystemExit(f"Missing NPNF drop list: {DROP_IDS}")
    drop_ids = [int(l) for l in DROP_IDS.read_text().split() if l.strip()]
    assert len(drop_ids) == 101 and len(set(drop_ids)) == 101, len(drop_ids)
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
        "sermons": con.execute("SELECT COUNT(*) FROM sermons").fetchone()[0],
        "theology": con.execute("SELECT COUNT(*) FROM theology").fetchone()[0],
        "devotionals": con.execute("SELECT COUNT(*) FROM devotionals").fetchone()[0],
    }
    print(f"before: {before}")
    print(f"backup present: {BACKUP} ({BACKUP.stat().st_size} bytes)")

    for table, sql in CREATE.items():
        con.execute(sql)
    for sql in INDEXES:
        con.execute(sql)

    # Schema check: every live content table must have the same columns
    # as its staging counterpart before any write happens.
    for sid, (sfile, table, _cat, _n) in WORK.items():
        con.execute(f"ATTACH DATABASE '{STAGING / sfile}' AS stg")
        live_cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
        stg_cols = [r[1] for r in con.execute(f"PRAGMA stg.table_info({table})")]
        assert live_cols == stg_cols, (sid, table, live_cols, stg_cols)
        con.execute("DETACH DATABASE stg")
    print("schema check ok: live and staging columns match for all 6 tables")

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
        if sid == "npnf":
            placeholders = ",".join("?" * len(drop_ids))
            n = con.execute(
                f"INSERT INTO {table} ({cols}) SELECT {cols} FROM stg.{table} "
                f"WHERE id NOT IN ({placeholders})", drop_ids).rowcount
        else:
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
        "sermons": con.execute("SELECT COUNT(*) FROM sermons").fetchone()[0],
        "theology": con.execute("SELECT COUNT(*) FROM theology").fetchone()[0],
        "devotionals": con.execute("SELECT COUNT(*) FROM devotionals").fetchone()[0],
        "fathers": con.execute("SELECT COUNT(*) FROM fathers").fetchone()[0],
        "creeds": con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0],
    }
    assert after["sources"] == before["sources"] + 13, after
    assert after["commentaries"] == before["commentaries"] + 1418 + 17872 + 67, after
    assert after["sermons"] == before["sermons"] + 3530 + 126, after
    assert after["theology"] == before["theology"] + 61 + 52, after
    assert after["devotionals"] == before["devotionals"] + 366, after
    assert after["fathers"] == 6770 + 11758, after
    assert after["creeds"] == 336 + 257 + 62, after
    assert con.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL").fetchone()[0] == 0
    # No empty text/body in any new row.
    empty_checks = {
        "commentaries": "text IS NULL OR text=''",
        "sermons": "text IS NULL OR text=''",
        "theology": "text IS NULL OR text=''",
        "devotionals": "body IS NULL OR body=''",
        "fathers": "text IS NULL OR text=''",
        "creeds": "text IS NULL OR text=''",
    }
    for table, cond in empty_checks.items():
        n = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE {cond}").fetchone()[0]
        assert n == 0, (table, n)
    # Spot lookups: each new source must return its anchor row.
    checks = [
        ("commentaries", "expositor_bible", "Genesis", 1, 1),
        ("commentaries", "wesley_notes", "Genesis", 1, 1),
        ("commentaries", "trench_seven_churches", "Revelation", 2, 1),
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
        ("sermons", "spurgeon_sermons", "title", "No. 1: The Immutability of God"),
        ("sermons", "whitefield", "title",
         "Selected Sermons, 1. The Seed of the Woman%"),
        ("fathers", "anf", "title", "%Testament of Reuben%"),
        ("fathers", "npnf", "title", "%City of God, Book I — Chapter 1%"),
        ("creeds", "westminster", "title", "Q. 100: What special things%"),
        ("creeds", "heidelberg", "title", "Q. 100: Is then the profaning%"),
        ("creeds", "ancient_creeds", "title", "Article 1"),
        ("devotionals", "faiths_checkbook", "title", "The Bible's First Promise"),
        ("devotionals", "faiths_checkbook", "title", "What Follows Us"),
        ("theology", "edwards", "title", "Lecture I: Charity, or Love%"),
        ("theology", "hodge_systematic", "title", "Introduction, Chapter I: On Method"),
    ]:
        rows = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE source_id=? AND {col} LIKE ?",
            (sid, like)).fetchone()[0]
        assert rows >= 1, (table, sid, like)
        print(f"  spot ok: {sid} {col} LIKE {like[:40]} ({rows} rows)")
    # Documented gaps must hold in live: Wesley 2 Samuel 24 absent;
    # no NPNF row may carry a section-sign title (all dropped at merge).
    assert con.execute(
        "SELECT COUNT(*) FROM commentaries WHERE source_id='wesley_notes' "
        "AND book='2 Samuel' AND start_chapter=24").fetchone()[0] == 0
    assert con.execute(
        "SELECT COUNT(*) FROM fathers WHERE source_id='npnf' AND "
        "title LIKE '§%'").fetchone()[0] == 0
    assert con.execute(
        "SELECT COUNT(*) FROM fathers WHERE source_id='npnf' AND "
        "title LIKE 'General Introduction%'").fetchone()[0] == 0
    print(f"after: {after}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
