#!/usr/bin/env python3
"""Merge Schaff-Herzog staging DB into data/study.db (Phos, Nov 2026).

Creates the encyclopedias tables (mirroring dictionaries):
  encyclopedias(id, source_id, term, text)
  encyclopedia_sources(source_id, title, rights, rights_basis, attribution,
                       retrieved)
and a sources row with kind='encyclopedia'.

Refuses if source_id already exists in encyclopedias. Backs up study.db
first (data/study.db.bak-encyc-batch1-20261102).
"""
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging" / "encyc_schaff_herzog.db"
BACKUP = ROOT / "data" / "study.db.bak-encyc-batch1-20261102"

SID = "schaff_herzog"
TITLE = ("Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
         "of Religious Knowledge (1908-1914 edition)")
RIGHTS_BASIS = (
    "Revised edition published 1908-1914 (12 volumes plus index), based on "
    "the third edition of Herzog's Realencyklopadie; pre-1930 US "
    "publication. Digital edition: CCEL ThML, whose per-volume headers "
    "declare Rights: Public Domain (print basis Baker Book House 1951-1953 "
    "reprints of the 1908-1914 edition). Text volumes only: CCEL Vols I, "
    "II and IX (Aachen-Basilians, Basilica-Chambers, Petri-Reuchlin); "
    "Vols III-VIII and X-XII are Images Only on CCEL and Vol XIII is the "
    "alphabetical index, so they are NOT included. Retrieved 2026-11-02."
)


def main():
    con = sqlite3.connect(DB)
    existing = {r[0] for r in con.execute(
        "SELECT DISTINCT source_id FROM encyclopedias")} if con.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' "
        "AND name='encyclopedias'").fetchone()[0] else set()
    if SID in existing:
        raise SystemExit(f"Already ingested, refusing: {SID}")
    if not BACKUP.exists():
        shutil.copy2(DB, BACKUP)
        print(f"backup: {BACKUP}")
    con.execute(
        """CREATE TABLE IF NOT EXISTS encyclopedias(
             id INTEGER PRIMARY KEY,
             source_id TEXT NOT NULL,
             term TEXT NOT NULL,
             text TEXT NOT NULL)"""
    )
    con.execute(
        """CREATE INDEX IF NOT EXISTS idx_encyclopedias_lookup
           ON encyclopedias(source_id, term)"""
    )
    con.execute(
        """CREATE TABLE IF NOT EXISTS encyclopedia_sources(
             source_id TEXT PRIMARY KEY,
             title TEXT,
             rights TEXT,
             rights_basis TEXT,
             attribution TEXT,
             retrieved TEXT)"""
    )
    src = sqlite3.connect(f"file:{STAGING}?mode=ro", uri=True)
    rows = src.execute("SELECT source_id, term, text FROM rows").fetchall()
    src.close()
    con.executemany(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        rows,
    )
    con.execute(
        """INSERT OR REPLACE INTO sources
           (source_id, kind, title, rights, rights_basis, version, sha256)
           VALUES (?, 'encyclopedia', ?, 'Public Domain', ?, ?, NULL)""",
        (SID, TITLE, RIGHTS_BASIS, "CCEL text Vols I, II, IX"),
    )
    con.execute(
        """INSERT OR REPLACE INTO encyclopedia_sources
           (source_id, title, rights, rights_basis, attribution, retrieved)
           VALUES (?, ?, 'Public Domain', ?, NULL, '2026-11-02')""",
        (SID, TITLE, RIGHTS_BASIS),
    )
    con.commit()
    n = con.execute(
        "SELECT COUNT(*) FROM encyclopedias WHERE source_id=?", (SID,)
    ).fetchone()[0]
    print(f"verify encyclopedias {SID}: {n}")
    print("integrity:", con.execute("PRAGMA integrity_check").fetchone()[0])
    for term in ("Aaron", "Basilica"):
        r = con.execute(
            "SELECT substr(text,1,80) FROM encyclopedias "
            "WHERE lower(term)=lower(?) AND source_id=? LIMIT 1",
            (term, SID)).fetchone()
        print(f"spot {term}: {r[0] if r else 'MISSING'}")
        assert r, f"spot lookup failed: {term}"
    con.close()
    print(f"TOTAL encyclopedia rows added: {len(rows)}")
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
