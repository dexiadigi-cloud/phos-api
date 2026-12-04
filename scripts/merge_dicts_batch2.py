#!/usr/bin/env python3
"""Merge batch-2 dictionary staging DBs into data/study.db (Phos, Nov 2026).

Mirrors scripts/merge_commentaries_dicts.py for dictionaries:
  - refuses if any target source_id already exists in dictionaries
  - caller must have backed up data/study.db first (this script does it
    itself: data/study.db.bak-dicts-batch2-20261102)
  - inserts sources rows (kind=dictionary, rights=Public Domain) and
    dictionary_sources rows, then the entries
  - verifies counts and integrity, plus spot lookups

Staging inputs: data/staging/dict_{smith,hitchcock,webster1913}.db
"""
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging"
BACKUP = ROOT / "data" / "study.db.bak-dicts-batch2-20261102"

SOURCES = {
    "smith": {
        "title": "William Smith, A Dictionary of the Bible (1884 edition)",
        "rights_basis": (
            "Expanded 4-volume US edition of 1884 (original 3-volume set "
            "1863); pre-1930 US publication. Digital edition: CrossWire "
            "SWORD module Smith v1.3, whose conf declares "
            "DistributionLicense=Public Domain and About states '(1884) "
            "Public domain.' Retrieved 2026-11-02."
        ),
        "version": "SWORD Smith 1.3",
    },
    "hitchcock": {
        "title": "Roswell D. Hitchcock, Hitchcock's Bible Names Dictionary (c.1869)",
        "rights_basis": (
            "Proper-names dictionary appended to Hitchcock's New and Complete "
            "Analysis of the Holy Bible, about 1869; pre-1930 US publication. "
            "Digital edition: CrossWire SWORD module Hitchcock v2.0, whose "
            "conf declares DistributionLicense=Public Domain and states 'It "
            "is out of copyright, so feel free to copy and distribute it.' "
            "TextSource=CCEL. Retrieved 2026-11-02."
        ),
        "version": "SWORD Hitchcock 2.0",
    },
    "webster1913": {
        "title": "Webster's Revised Unabridged Dictionary of the English Language (1913)",
        "rights_basis": (
            "Published 1913 by C. & G. Merriam Co., Springfield, Mass., under "
            "Noah Porter; reprint of the 1890 Webster's International with a "
            "1900 supplement; pre-1930 US publication. Digital edition: "
            "CrossWire SWORD module Webster1913 v2.0, whose conf declares "
            "DistributionLicense=Public Domain, TextSource=Project Gutenberg "
            "(MICRA digitization). General English dictionary, not a Bible "
            "dictionary. Retrieved 2026-11-02."
        ),
        "version": "SWORD Webster1913 2.0",
    },
}


def main():
    con = sqlite3.connect(DB)
    existing = {r[0] for r in con.execute(
        "SELECT DISTINCT source_id FROM dictionaries")}
    clash = set(SOURCES) & existing
    if clash:
        raise SystemExit(f"Already ingested, refusing: {clash}")
    for sid in SOURCES:
        spath = STAGING / f"dict_{sid}.db"
        if not spath.exists():
            raise SystemExit(f"Missing staging DB: {spath}")

    if not BACKUP.exists():
        shutil.copy2(DB, BACKUP)
        print(f"backup: {BACKUP}")
    else:
        print(f"backup already present: {BACKUP}")

    total = 0
    for sid, meta in SOURCES.items():
        src = sqlite3.connect(f"file:{STAGING / f'dict_{sid}.db'}?mode=ro", uri=True)
        rows = src.execute("SELECT source_id, term, text FROM rows").fetchall()
        src.close()
        con.executemany(
            "INSERT INTO dictionaries (source_id, term, text) VALUES (?, ?, ?)",
            rows,
        )
        con.execute(
            """INSERT OR REPLACE INTO sources
               (source_id, kind, title, rights, rights_basis, version, sha256)
               VALUES (?, 'dictionary', ?, 'Public Domain', ?, ?, NULL)""",
            (sid, meta["title"], meta["rights_basis"], meta["version"]),
        )
        con.execute(
            """INSERT OR REPLACE INTO dictionary_sources
               (source_id, title, rights, rights_basis, attribution, retrieved)
               VALUES (?, ?, 'Public Domain', ?, NULL, '2026-11-02')""",
            (sid, meta["title"], meta["rights_basis"]),
        )
        total += len(rows)
        print(f"dictionaries {sid}: {len(rows)} rows")
    con.commit()

    for sid in SOURCES:
        n = con.execute(
            "SELECT COUNT(*) FROM dictionaries WHERE source_id=?", (sid,)
        ).fetchone()[0]
        print(f"verify dictionaries {sid}: {n}")
    print("total dictionaries:",
          con.execute("SELECT COUNT(*) FROM dictionaries").fetchone()[0])
    print("integrity:", con.execute("PRAGMA integrity_check").fetchone()[0])
    # Spot lookups through the same case-insensitive path the API uses
    for term, sid in (("Aaron", "smith"), ("Aaron", "hitchcock"), ("grace", "webster1913")):
        r = con.execute(
            "SELECT substr(text,1,80) FROM dictionaries "
            "WHERE lower(term)=lower(?) AND source_id=? LIMIT 1",
            (term, sid)).fetchone()
        print(f"spot {sid} {term}: {r[0] if r else 'MISSING'}")
        assert r, f"spot lookup failed: {sid} {term}"
    con.close()
    print(f"TOTAL dictionary rows added: {total}")
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
