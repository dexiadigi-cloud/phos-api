#!/usr/bin/env python3
"""Merge the OpenBible Topical staging DB (Viz.Bible Phase 3, Nov 19, 2026)
into data/study.db (Phos).

Follows scripts/merge_stepbible_phase2.py:
  - refuses if openbible_topical already exists in the live DB
  - requires the pre-merge backup
    data/study.db.bak-20261119-openbible-topical (made and verified
    before this script runs: sha256 identical to live)
  - creates the new tables (topics_openbible, topics_sources) in the
    live DB with the exact DDL used in staging
  - copies the sources row, the per-kind sources row, then the entries
  - verifies counts, quick_check, and spot lookups

Staging input: data/staging/openbible_topical_staging.db
Expected: topics_openbible=1112 rows across 77 topics.
Sources total goes 99 -> 100.
"""
import hashlib
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "openbible_topical_staging.db"
BACKUP = ROOT / "data" / "study.db.bak-20261119-openbible-topical"

EXPECTED_ROWS = 1112
EXPECTED_TOPICS = 77
NEW_SOURCE = "openbible_topical"


def fail(msg):
    print(f"MERGE ABORTED: {msg}", file=sys.stderr)
    raise SystemExit(1)


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    if not STAGING.is_file():
        fail(f"staging DB missing: {STAGING}")
    if not BACKUP.is_file():
        fail(f"backup {BACKUP} missing; back up the live DB first")
    if sha256_file(DB) != sha256_file(BACKUP):
        fail("backup sha256 does not match live DB; do not proceed")
    print(f"backup sha256 matches live: {sha256_file(DB)[:16]}...")

    scon = sqlite3.connect(f"file:{STAGING}?mode=ro", uri=True)
    n = scon.execute("SELECT COUNT(*) FROM topics_openbible").fetchone()[0]
    n_topics = scon.execute(
        "SELECT COUNT(DISTINCT topic) FROM topics_openbible").fetchone()[0]
    if n != EXPECTED_ROWS:
        fail(f"staging topics_openbible={n} (expected {EXPECTED_ROWS})")
    if n_topics != EXPECTED_TOPICS:
        fail(f"staging distinct topics={n_topics} "
             f"(expected {EXPECTED_TOPICS})")
    print(f"staging topics_openbible ok: {n} rows, {n_topics} topics")
    scon.close()

    con = sqlite3.connect(DB)
    cur = con.cursor()
    if cur.execute(
            "SELECT COUNT(*) FROM sources WHERE source_id=?",
            (NEW_SOURCE,)).fetchone()[0]:
        fail(f"{NEW_SOURCE} already in live sources; refusing to re-merge")
    existing_tables = cur.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name IN "
        "('topics_openbible','topics_sources')"
    ).fetchone()[0]
    if existing_tables:
        fail("Phase 3 tables already exist in live DB; refusing to re-merge")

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

    cur.execute(f"ATTACH DATABASE '{STAGING}' AS st")
    cur.execute(
        "INSERT INTO sources SELECT * FROM st.sources "
        "WHERE source_id = ?", (NEW_SOURCE,))
    cur.execute("INSERT INTO topics_sources SELECT * FROM st.topics_sources")
    cur.execute("INSERT INTO topics_openbible SELECT * FROM st.topics_openbible")
    con.commit()

    counts = {
        "topics_openbible": cur.execute(
            "SELECT COUNT(*) FROM topics_openbible").fetchone()[0],
        "distinct_topics": cur.execute(
            "SELECT COUNT(DISTINCT topic) FROM topics_openbible").fetchone()[0],
    }
    n_sources = cur.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    qc = cur.execute("PRAGMA quick_check").fetchone()[0]
    anx = cur.execute(
        "SELECT verse_ref, vote_rank FROM topics_openbible "
        "WHERE topic='anxiety' ORDER BY vote_rank LIMIT 3").fetchall()
    screened = cur.execute(
        "SELECT COUNT(*) FROM topics_openbible WHERE topic IN "
        "('the da vinci code','condoms','gypsies','women as pastors')",
    ).fetchone()[0]
    con.close()
    print(f"live counts: {counts}")
    print(f"live sources total: {n_sources} (was 99)")
    print(f"quick_check: {qc}")
    print(f"spot check anxiety top 3: {anx}")
    print(f"screened-out rows in live DB (must be 0): {screened}")
    assert counts == {"topics_openbible": EXPECTED_ROWS,
                      "distinct_topics": EXPECTED_TOPICS}, counts
    assert n_sources == 100, n_sources
    assert qc == "ok"
    assert anx == [("Philippians 4:6-7", 1), ("1 Peter 5:7", 2),
                   ("John 14:27", 3)], anx
    assert screened == 0
    print("OPENBIBLE TOPICAL MERGE OK")


if __name__ == "__main__":
    main()
