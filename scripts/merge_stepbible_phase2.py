#!/usr/bin/env python3
"""Merge the STEPBible Phase 2 staging DB (Viz.Bible Phase 2, Nov 19, 2026)
into data/study.db (Phos).

Follows scripts/merge_openbible_geo.py:
  - refuses if any of step_tipnr / step_tehmc / step_tegmc / step_tvtms
    already exists in the live DB
  - requires the pre-merge backup
    data/study.db.bak-20261119-stepbible-phase2 (made and verified
    before this script runs: sha256 identical to live)
  - creates the new tables (proper_names, proper_name_verses,
    morphology_codes_hebrew, morphology_codes_greek, names_sources,
    morphology_sources) in the live DB with the exact DDL used in staging
  - copies the sources rows, the per-kind sources rows, then the entries
  - verifies counts, quick_check, and spot lookups

Staging input: data/staging/stepbible_phase2_staging.db
Expected: proper_names=4237, proper_name_verses=31768,
morphology_codes_hebrew=1013, morphology_codes_greek=1730.
Sources total goes 95 -> 99.
"""
import hashlib
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "stepbible_phase2_staging.db"
BACKUP = ROOT / "data" / "study.db.bak-20261119-stepbible-phase2"

EXPECTED = {
    "proper_names": 4237,
    "proper_name_verses": 31768,
    "morphology_codes_hebrew": 1013,
    "morphology_codes_greek": 1730,
}
NEW_SOURCES = ("step_tipnr", "step_tehmc", "step_tegmc", "step_tvtms")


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
    for table, expected in EXPECTED.items():
        n = scon.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if n != expected:
            fail(f"staging {table}={n} (expected {expected})")
        print(f"staging {table} ok: {n}")
    scon.close()

    con = sqlite3.connect(DB)
    cur = con.cursor()
    for sid in NEW_SOURCES:
        if cur.execute(
                "SELECT COUNT(*) FROM sources WHERE source_id=?",
                (sid,)).fetchone()[0]:
            fail(f"{sid} already in live sources; refusing to re-merge")
    existing_tables = cur.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE name IN "
        "('proper_names','proper_name_verses','morphology_codes_hebrew',"
        "'morphology_codes_greek','names_sources','morphology_sources')"
    ).fetchone()[0]
    if existing_tables:
        fail("Phase 2 tables already exist in live DB; refusing to re-merge")

    cur.execute("""CREATE TABLE proper_names (
        name_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        kind TEXT NOT NULL,
        strong_numbers TEXT NOT NULL,
        name_forms TEXT NOT NULL,
        family_links TEXT NOT NULL,
        openbible_name TEXT,
        geo_area TEXT,
        tribe_nation TEXT)""")
    cur.execute("CREATE INDEX idx_proper_names_name ON proper_names(name)")
    cur.execute("CREATE INDEX idx_proper_names_kind ON proper_names(kind)")
    cur.execute("""CREATE TABLE proper_name_verses (
        name_id TEXT NOT NULL,
        book TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        verse INTEGER NOT NULL,
        PRIMARY KEY (name_id, book, chapter, verse))""")
    cur.execute("CREATE INDEX idx_proper_name_verses_ref "
                "ON proper_name_verses(book, chapter, verse)")
    cur.execute("""CREATE TABLE morphology_codes_hebrew (
        code TEXT NOT NULL,
        scope TEXT NOT NULL,
        elements TEXT,
        gloss TEXT,
        explanation TEXT,
        example TEXT,
        PRIMARY KEY (code, scope))""")
    cur.execute("""CREATE TABLE morphology_codes_greek (
        code TEXT NOT NULL,
        scope TEXT NOT NULL,
        elements TEXT,
        gloss TEXT,
        explanation TEXT,
        example TEXT,
        PRIMARY KEY (code, scope))""")
    cur.execute("""CREATE TABLE names_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")
    cur.execute("""CREATE TABLE morphology_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")

    cur.execute(f"ATTACH DATABASE '{STAGING}' AS st")
    placeholders = ",".join("?" for _ in NEW_SOURCES)
    cur.execute(
        f"INSERT INTO sources SELECT * FROM st.sources "
        f"WHERE source_id IN ({placeholders})", NEW_SOURCES)
    cur.execute("INSERT INTO names_sources SELECT * FROM st.names_sources")
    cur.execute(
        "INSERT INTO morphology_sources SELECT * FROM st.morphology_sources")
    cur.execute("INSERT INTO proper_names SELECT * FROM st.proper_names")
    cur.execute(
        "INSERT INTO proper_name_verses SELECT * FROM st.proper_name_verses")
    cur.execute(
        "INSERT INTO morphology_codes_hebrew "
        "SELECT * FROM st.morphology_codes_hebrew")
    cur.execute(
        "INSERT INTO morphology_codes_greek "
        "SELECT * FROM st.morphology_codes_greek")
    con.commit()

    counts = {t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in EXPECTED}
    n_sources = cur.execute("SELECT COUNT(*) FROM sources").fetchone()[0]
    qc = cur.execute("PRAGMA quick_check").fetchone()[0]
    aaron = cur.execute(
        "SELECT name, kind FROM proper_names "
        "WHERE name_id='Aaron@Exo.4.14-Heb=H0175'").fetchone()
    aaron_v = cur.execute(
        "SELECT COUNT(*) FROM proper_name_verses "
        "WHERE name_id='Aaron@Exo.4.14-Heb=H0175'").fetchone()[0]
    morph = cur.execute(
        "SELECT gloss FROM morphology_codes_greek "
        "WHERE code='V-AAI-3S' AND scope='full'").fetchone()
    con.close()
    print(f"live counts: {counts}")
    print(f"live sources total: {n_sources} (was 95)")
    print(f"quick_check: {qc}")
    print(f"spot check Aaron: {aaron} verses={aaron_v}")
    print(f"spot check morphology V-AAI-3S: {morph}")
    assert counts == EXPECTED, counts
    assert n_sources == 99, n_sources
    assert qc == "ok"
    assert aaron == ("Aaron", "person") and aaron_v == 333
    assert morph and morph[0].startswith("Verb Aorist")
    print("STEPBIBLE PHASE 2 MERGE OK")


if __name__ == "__main__":
    main()
