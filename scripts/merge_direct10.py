#!/usr/bin/env python3
"""Merge the Direct-10 ingest (Nov 14, 2026) into data/study.db (Phos).

Follows scripts/merge_dicts_batch2.py:
  - refuses if any target source_id already exists in the live DB
  - requires the pre-merge backup data/study.db.bak-20261114 (made and
    verified before this script runs: sha256 identical to live, integrity ok)
  - creates the new tables (sermons, sermon_sources, theology,
    theology_sources, synonyms, synonym_sources) in the live DB
  - inserts 10 sources rows (kind, title, rights, rights_basis, version,
    tradition, tradition_label, sensitivity) plus the *_sources rows
    copied from staging, then the entries
  - verifies counts, integrity, and spot lookups

Staging inputs: data/staging/direct10_<work>.db (one per work).
Sources: 5 commentaries (egt, poole, barnes_ot, hodge_pauline, ryle),
2 sermons (simeon, mcheyne), 2 theology (fundamentals, aa_hodge),
1 synonyms (trench_synonyms).

Excluded from this round (do NOT add here): the 16 CCEL-sourced works,
hymnals, MacLaren, Owen Hebrews, Abbott-Smith, Princeton journals,
Baptist catechisms. Trench's Epistles to the Seven Churches (CCEL) is
excluded; only Synonyms of the NT (IA) is merged.
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
STAGING = ROOT / "data" / "staging"
BACKUP = ROOT / "data" / "study.db.bak-20261114"

# source_id -> (kind, title, rights_basis, version, tradition, tradition_label)
SOURCES = {
    "egt": (
        "commentary",
        "W. Robertson Nicoll (ed.), The Expositor's Greek Testament (5 vols., 1897-1910)",
        "Expositor's Greek Testament, ed. W. Robertson Nicoll, 5 vols., 1897-1910; "
        "pre-1923 US publication. Digital edition: Internet Archive 'nico' scan series, "
        "_djvu.txt OCR. Retrieved 2026-11-14. NOTE: the staged set holds 4 distinct "
        "volumes (I, III, IV, V); Vol. II (Acts, Romans, 1 Corinthians) is missing — "
        "the '02' file is a second scan of Vol. IV. No Acts/Romans/1 Corinthians rows.",
        "IA nico scans",
        "evangelical", "Interdenominational evangelical (Nicoll, ed.)",
    ),
    "poole": (
        "commentary",
        "Matthew Poole, Annotations upon the Holy Bible (2 vols., 1683-1685)",
        "Matthew Poole, Annotations upon the Holy Bible, 2 vols., 1683-1685; "
        "pre-1930 US publication. Digital edition: Internet Archive microfilm OCR. "
        "Retrieved 2026-11-14.",
        "IA microfilm OCR",
        "presbyterian", "Presbyterian (English nonconformist)",
    ),
    "barnes_ot": (
        "commentary",
        "Albert Barnes, Notes on the Old Testament: Daniel, Isaiah, Job, Psalms (8 vols.)",
        "Albert Barnes, Notes on the Old Testament (Daniel, Isaiah, Job, Psalms), 8 vols., "
        "1847-1871; pre-1930 US publication. Digital edition: Internet Archive _djvu.txt OCR. "
        "Psalms vol. 3 is an 1864 printing. Retrieved 2026-11-14.",
        "IA _djvu.txt",
        "presbyterian", "Presbyterian (New School)",
    ),
    "hodge_pauline": (
        "commentary",
        "Charles Hodge, Commentaries on Romans (1871 rev.), Ephesians (1856), 2 Corinthians (1860)",
        "Charles Hodge, Commentary on Romans (1871 revised edition), Commentary on Ephesians "
        "(1856), Exposition of the Second Epistle to the Corinthians (1860 first edition); "
        "pre-1930 US publication. Digital edition: Internet Archive _djvu.txt OCR. "
        "Retrieved 2026-11-14.",
        "IA _djvu.txt",
        "presbyterian", "Presbyterian (Old School, Princeton)",
    ),
    "ryle": (
        "commentary",
        "J. C. Ryle, Expository Thoughts on the Gospels (7 vols., 1856-1860)",
        "J. C. Ryle, Expository Thoughts on the Gospels, 7 vols., 1856-1860; pre-1930 US "
        "publication. Digital edition: Internet Archive / Google scans, _djvu.txt OCR. "
        "Retrieved 2026-11-14.",
        "IA/Google scans",
        "anglican", "Anglican (evangelical)",
    ),
    "simeon": (
        "sermon",
        "Charles Simeon, Horae Homileticae (21 vols., 1819-1833)",
        "Charles Simeon, Horae Homileticae, 21 vols.; vols. 1-6 and 8-11 are the 1819-1820 "
        "first edition, vols. 7 and 12-21 the 1832-1833 second edition; pre-1930 US publication. "
        "Digital edition: Internet Archive _djvu.txt OCR. Retrieved 2026-11-14. (Edition split "
        "verified from the files: vol. 7 carries the library stamp 'BS 491.5.S5 1832 v.7' and "
        "the imprint 'MDCCC XXXII'.)",
        "IA _djvu.txt",
        "anglican", "Anglican (evangelical)",
    ),
    "mcheyne": (
        "sermon",
        "Robert Murray M'Cheyne, Sermons (Complete in One Volume, 1863)",
        "Robert Murray M'Cheyne, Sermons (Complete in One Volume), New York: Robert Carter & "
        "Brothers, 1863; author d. 1843; pre-1930 US publication. Digital edition: Internet "
        "Archive _djvu.txt OCR. Retrieved 2026-11-14.",
        "IA _djvu.txt",
        "presbyterian", "Presbyterian (Church of Scotland)",
    ),
    "fundamentals": (
        "theology",
        "The Fundamentals: A Testimony to the Truth (12 vols., 1910-1915)",
        "The Fundamentals: A Testimony to the Truth, 12 vols., 1910-1915; pre-1930 US "
        "publication. Digital edition: Internet Archive _djvu.txt OCR. Retrieved 2026-11-14.",
        "IA _djvu.txt",
        "evangelical", "Evangelical (American fundamentalist, multi-author)",
    ),
    "aa_hodge": (
        "theology",
        "A. A. Hodge, System of Theology (1888) and Commentary on the Confession of Faith (1869)",
        "A. A. Hodge, System of Theology (1888) and Commentary on the Confession of Faith "
        "(1869); pre-1930 US publication. Digital edition: Internet Archive _djvu.txt OCR. "
        "Retrieved 2026-11-14. (Commentary scan is a 1901 reprint of the 1869 text.)",
        "IA _djvu.txt",
        "presbyterian", "Presbyterian (Old School, Princeton)",
    ),
    "trench_synonyms": (
        "synonyms",
        "Richard Chenevix Trench, Synonyms of the New Testament (1901)",
        "Richard Chenevix Trench, Synonyms of the New Testament, new edition, London: Kegan "
        "Paul, Trench, Trübner & Co., 1901 (with etymological notes by A. L. Mayhew); author "
        "d. 1886; pre-1930 US publication. Digital edition: Internet Archive item "
        "synonymsofnewtes0000tren, _djvu.txt OCR. Retrieved 2026-11-14.",
        "IA _djvu.txt",
        "non-denominational", "Linguistic tool (author: Anglican)",
    ),
}

# source_id -> (staging file, content table, category-sources table or None)
WORK = {
    "egt": ("direct10_egt.db", "commentaries", None),
    "poole": ("direct10_poole.db", "commentaries", None),
    "barnes_ot": ("direct10_barnes_ot.db", "commentaries", None),
    "hodge_pauline": ("direct10_hodge_pauline.db", "commentaries", None),
    "ryle": ("direct10_ryle.db", "commentaries", None),
    "simeon": ("direct10_simeon.db", "sermons", "sermon_sources"),
    "mcheyne": ("direct10_mcheyne.db", "sermons", "sermon_sources"),
    "fundamentals": ("direct10_fundamentals.db", "theology", "theology_sources"),
    "aa_hodge": ("direct10_aa_hodge.db", "theology", "theology_sources"),
    "trench_synonyms": ("direct10_trench_synonyms.db", "synonyms", "synonym_sources"),
}

CREATE = {
    "sermons": """CREATE TABLE IF NOT EXISTS sermons (
  id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, book TEXT NOT NULL,
  book_order INTEGER NOT NULL, start_chapter INTEGER NOT NULL,
  start_verse INTEGER NOT NULL, end_chapter INTEGER NOT NULL,
  end_verse INTEGER NOT NULL, title TEXT, text TEXT NOT NULL)""",
    "sermon_sources": """CREATE TABLE IF NOT EXISTS sermon_sources (
  source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, rights_basis TEXT,
  attribution TEXT, retrieved TEXT)""",
    "theology": """CREATE TABLE IF NOT EXISTS theology (
  id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, volume TEXT,
  title TEXT NOT NULL, text TEXT NOT NULL)""",
    "theology_sources": """CREATE TABLE IF NOT EXISTS theology_sources (
  source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, rights_basis TEXT,
  attribution TEXT, retrieved TEXT)""",
    "synonyms": """CREATE TABLE IF NOT EXISTS synonyms (
  id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, term TEXT NOT NULL,
  text TEXT NOT NULL)""",
    "synonym_sources": """CREATE TABLE IF NOT EXISTS synonym_sources (
  source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, rights_basis TEXT,
  attribution TEXT, retrieved TEXT)""",
}
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_sermons_lookup ON sermons(source_id, book_order, start_chapter, start_verse)",
    "CREATE INDEX IF NOT EXISTS idx_theology_lookup ON theology(source_id, volume, title)",
    "CREATE INDEX IF NOT EXISTS idx_synonyms_lookup ON synonyms(source_id, term)",
]

EXPECTED = {
    "egt": 4349, "poole": 889, "barnes_ot": 270, "hodge_pauline": 52,
    "ryle": 410, "simeon": 2340, "mcheyne": 90, "fundamentals": 102,
    "aa_hodge": 40, "trench_synonyms": 107,
}


def main():
    if not BACKUP.exists():
        raise SystemExit(f"Missing pre-merge backup: {BACKUP}")
    con = sqlite3.connect(DB)
    existing_sources = {r[0] for r in con.execute("SELECT source_id FROM sources")}
    clash = set(SOURCES) & existing_sources
    if clash:
        raise SystemExit(f"Already ingested, refusing: {clash}")
    for sid, (sfile, _table, _cat) in WORK.items():
        if not (STAGING / sfile).exists():
            raise SystemExit(f"Missing staging DB: {sfile}")
    before = {
        "sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0],
        "commentaries": con.execute("SELECT COUNT(*) FROM commentaries").fetchone()[0],
    }
    print(f"before: sources={before['sources']} commentaries={before['commentaries']}")
    print(f"backup present: {BACKUP} ({BACKUP.stat().st_size} bytes)")

    for table, sql in CREATE.items():
        con.execute(sql)
    for sql in INDEXES:
        con.execute(sql)

    for sid, (kind, title, rights_basis, version, trad, trad_label) in SOURCES.items():
        con.execute(
            "INSERT INTO sources (source_id, kind, title, rights, rights_basis, "
            "version, sha256, tradition, tradition_label, sensitivity) "
            "VALUES (?, ?, ?, 'Public Domain', ?, ?, NULL, ?, ?, 'general')",
            (sid, kind, title, rights_basis, version, trad, trad_label),
        )

    for sid, (sfile, table, cat) in WORK.items():
        con.execute(f"ATTACH DATABASE '{STAGING / sfile}' AS stg")
        if cat:
            rows = con.execute(
                f"SELECT source_id, title, rights, rights_basis, attribution, retrieved "
                f"FROM stg.{cat}").fetchall()
            assert len(rows) == 1 and rows[0][0] == sid, (sid, rows)
            con.executemany(f"INSERT INTO {cat} VALUES (?,?,?,?,?,?)", rows)
        cols = {
            "commentaries": "source_id, book, book_order, start_chapter, start_verse, end_chapter, end_verse, text",
            "sermons": "source_id, book, book_order, start_chapter, start_verse, end_chapter, end_verse, title, text",
            "theology": "source_id, volume, title, text",
            "synonyms": "source_id, term, text",
        }[table]
        n = con.execute(
            f"INSERT INTO {table} ({cols}) SELECT {cols} FROM stg.{table}").rowcount
        assert n == EXPECTED[sid], (sid, n, EXPECTED[sid])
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
        "synonyms": con.execute("SELECT COUNT(*) FROM synonyms").fetchone()[0],
    }
    assert after["sources"] == before["sources"] + 10, after
    assert after["commentaries"] == before["commentaries"] + 5970, after
    assert after["sermons"] == 2430, after
    assert after["theology"] == 142, after
    assert after["synonyms"] == 107, after
    assert con.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL").fetchone()[0] == 0
    # Spot lookups: each new source must return its anchor row.
    checks = [
        ("commentaries", "egt", "Matthew", 28, 11),
        ("commentaries", "poole", "Genesis", 1, 0),
        ("commentaries", "barnes_ot", "Isaiah", 53, 5),
        ("commentaries", "hodge_pauline", "Romans", 8, 28),
        ("commentaries", "ryle", "John", 21, 18),
        ("sermons", "simeon", "Genesis", 1, 26),
        ("sermons", "mcheyne", "John", 14, 6),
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
        ("theology", "fundamentals", "title", "%Testimony%"),
        ("theology", "aa_hodge", "volume", "%System of Theology%"),
        ("synonyms", "trench_synonyms", "term", "%agapao%"),
    ]:
        rows = con.execute(
            f"SELECT COUNT(*) FROM {table} WHERE source_id=? AND {col} LIKE ?",
            (sid, like)).fetchone()[0]
        assert rows >= 1, (table, sid, like)
        print(f"  spot ok: {sid} {col} LIKE {like} ({rows} rows)")
    print(f"after: {after}")
    print("MERGE OK")
    con.close()


if __name__ == "__main__":
    main()
