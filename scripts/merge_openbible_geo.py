#!/usr/bin/env python3
"""Merge the OpenBible Geocoding staging DB (Viz.Bible Phase 1, Nov 19, 2026)
into data/study.db (Phos).

Follows scripts/merge_ccel16.py / merge_direct10.py:
  - refuses if source_id openbible_geo already exists in the live DB
  - requires the pre-merge backup data/study.db.bak-20261119-openbible-geo
    (made and verified before this script runs: sha256 identical to live,
    integrity ok)
  - creates the new tables (places, place_verses, places_sources) in the
    live DB with the exact DDL used in staging
  - copies the sources row, the places_sources row, then the entries
  - verifies counts, integrity, and spot lookups

Staging input: data/staging/openbible_geo_staging.db
Expected: places=1342, place_verses=7600 (KJV-only links).
"""
import hashlib
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "openbible_geo_staging.db"
BACKUP = ROOT / "data" / "study.db.bak-20261119-openbible-geo"

EXPECTED_PLACES = 1342
EXPECTED_PLACE_VERSES = 7600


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
    s_places = scon.execute("SELECT COUNT(*) FROM places").fetchone()[0]
    s_pv = scon.execute("SELECT COUNT(*) FROM place_verses").fetchone()[0]
    if s_places != EXPECTED_PLACES or s_pv != EXPECTED_PLACE_VERSES:
        fail(f"staging counts wrong: places={s_places} "
             f"place_verses={s_pv} (expected {EXPECTED_PLACES}/"
             f"{EXPECTED_PLACE_VERSES})")
    print(f"staging counts ok: places={s_places} place_verses={s_pv}")
    scon.close()

    con = sqlite3.connect(DB)
    cur = con.cursor()
    existing = cur.execute(
        "SELECT COUNT(*) FROM sources WHERE source_id='openbible_geo'"
    ).fetchone()[0]
    if existing:
        fail("openbible_geo already in live sources; refusing to re-merge")
    if cur.execute(
        "SELECT COUNT(*) FROM sqlite_master "
        "WHERE name IN ('places','place_verses','places_sources')"
    ).fetchone()[0]:
        fail("places tables already exist in live DB; refusing to re-merge")

    cur.execute("""CREATE TABLE places (
        place_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        modern_name TEXT,
        latitude REAL,
        longitude REAL,
        confidence TEXT NOT NULL,
        score INTEGER,
        place_type TEXT)""")
    cur.execute("CREATE INDEX idx_places_name ON places(name)")
    cur.execute("CREATE INDEX idx_places_modern ON places(modern_name)")
    cur.execute("""CREATE TABLE place_verses (
        place_id TEXT NOT NULL,
        book TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        verse INTEGER NOT NULL,
        PRIMARY KEY (place_id, book, chapter, verse))""")
    cur.execute(
        "CREATE INDEX idx_place_verses_ref "
        "ON place_verses(book, chapter, verse)")
    cur.execute("""CREATE TABLE places_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")

    cur.execute(f"ATTACH DATABASE '{STAGING}' AS st")
    cur.execute(
        "INSERT INTO sources SELECT * FROM st.sources "
        "WHERE source_id='openbible_geo'")
    cur.execute("INSERT INTO places_sources SELECT * FROM st.places_sources")
    cur.execute("INSERT INTO places SELECT * FROM st.places")
    cur.execute("INSERT INTO place_verses SELECT * FROM st.place_verses")
    con.commit()

    n_places = cur.execute("SELECT COUNT(*) FROM places").fetchone()[0]
    n_pv = cur.execute("SELECT COUNT(*) FROM place_verses").fetchone()[0]
    n_coords = cur.execute(
        "SELECT COUNT(*) FROM places WHERE latitude IS NOT NULL").fetchone()[0]
    n_low_coords = cur.execute(
        "SELECT COUNT(*) FROM places WHERE confidence='low' "
        "AND latitude IS NOT NULL").fetchone()[0]
    integ = cur.execute("PRAGMA integrity_check").fetchone()[0]
    jer = cur.execute(
        "SELECT name, modern_name, latitude, longitude, confidence "
        "FROM places WHERE place_id='a15257a'").fetchone()
    jer_v = cur.execute(
        "SELECT COUNT(*) FROM place_verses WHERE place_id='a15257a'"
    ).fetchone()[0]
    con.close()
    print(f"live places={n_places} place_verses={n_pv} with_coords={n_coords}")
    print(f"low-confidence places with coordinates (must be 0): {n_low_coords}")
    print(f"integrity: {integ}")
    print(f"spot check Jerusalem: {jer} verses={jer_v}")
    assert n_places == EXPECTED_PLACES
    assert n_pv == EXPECTED_PLACE_VERSES
    assert n_low_coords == 0
    assert integ == "ok"
    assert jer[0] == "Jerusalem" and jer[4] == "high" and jer_v > 0
    print("OPENBIBLE GEO MERGE OK")


if __name__ == "__main__":
    main()
