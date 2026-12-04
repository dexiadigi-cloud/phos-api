#!/usr/bin/env python3
"""Ingest OpenBible.info Bible Geocoding Data (CC BY 4.0) into a staging DB.

Viz.Bible Phase 1, Nov 19, 2026. DATA ONLY. Re-runnable: rebuilds
data/staging/openbible_geo_staging.db from the pinned repo clone at
data/raw/openbible_geo/repo (github.com/openbibleinfo/Bible-Geocoding-Data).

SCOPE, hard limits (plan ~/workspace/flockpath/output/mit-clean-plan-20261116.md):
- Ingest ONLY data/ancient.jsonl and data/modern.jsonl.
- Do NOT ingest geometry.jsonl, any GeoJSON/KML, image.jsonl,
  source.jsonl, or linked_data. No ODbL geometry enters the DB.
- Do NOT ingest OpenBible cross-references (Phos already has TSK).
- Do NOT ingest any verse text (the site quotes ESV, copyrighted).
  Only topic-free facts are taken: place names, modern identifications,
  coordinates, confidence scores, and verse references (USX), which
  Phos renders in BSB/KJV from its own stores.

Resolution rule (plan): each ancient place resolves to its
highest-scoring modern_association only; lonlat is taken from
modern.jsonl, never from identifications/resolutions (those carry
OSM-derived geometry roles). Confidence bands, from the adjusted
score (OpenBible's own scale, 1000 = certain):
  score >= 700  -> high, coordinates kept
  300 <= score < 700 -> medium, coordinates kept
  score < 300 or no association -> low, coordinates NULL, never a
  guessed point. The best-guess modern name is still recorded, with
  confidence low, so the guess is visible as a guess.
Threshold 300 follows the independent "confident identification"
cut used for this dataset elsewhere; it is recorded here and in
the report so it can be revisited, and the raw score is stored
so bands can be recomputed without re-ingesting.

Verse links: only verses where "kjv" is in the verse's translations
list are kept, so place_verses stays on KJV versification, the
anchor Phos uses. Non-KJV-only links (1,142 of 8,742) are counted
and dropped, not silently kept.

Attribution (REQUIRED in API docs/code):
  "Place data courtesy of OpenBible.info, licensed under CC BY 4.0."
"""
import hashlib
import json
import os
import sqlite3

BASE = os.path.expanduser("~/workspace/scripture-desk")
REPO = os.path.join(BASE, "data/raw/openbible_geo/repo")
OUT = os.path.join(BASE, "data/staging/openbible_geo_staging.db")

COMMIT = "7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f"
COMMIT_DATE = "2021-10-31"
ATTRIBUTION = ("Place data courtesy of OpenBible.info, licensed "
               "under CC BY 4.0.")

# USX book code -> Phos full book name (same map as
# flockpath/scripts/phos_context.py BOOKS, first element).
BOOKS = {
    "GEN": "Genesis", "EXO": "Exodus", "LEV": "Leviticus",
    "NUM": "Numbers", "DEU": "Deuteronomy", "JOS": "Joshua",
    "JDG": "Judges", "RUT": "Ruth", "1SA": "1 Samuel",
    "2SA": "2 Samuel", "1KI": "1 Kings", "2KI": "2 Kings",
    "1CH": "1 Chronicles", "2CH": "2 Chronicles", "EZR": "Ezra",
    "NEH": "Nehemiah", "EST": "Esther", "JOB": "Job",
    "PSA": "Psalms", "PRO": "Proverbs", "ECC": "Ecclesiastes",
    "SNG": "Song of Songs", "ISA": "Isaiah", "JER": "Jeremiah",
    "LAM": "Lamentations", "EZK": "Ezekiel", "DAN": "Daniel",
    "HOS": "Hosea", "JOL": "Joel", "AMO": "Amos", "OBA": "Obadiah",
    "JON": "Jonah", "MIC": "Micah", "NAM": "Nahum", "HAB": "Habakkuk",
    "ZEP": "Zephaniah", "HAG": "Haggai", "ZEC": "Zechariah",
    "MAL": "Malachi", "MAT": "Matthew", "MRK": "Mark",
    "LUK": "Luke", "JHN": "John", "ACT": "Acts", "ROM": "Romans",
    "1CO": "1 Corinthians", "2CO": "2 Corinthians", "GAL": "Galatians",
    "EPH": "Ephesians", "PHP": "Philippians", "COL": "Colossians",
    "1TH": "1 Thessalonians", "2TH": "2 Thessalonians",
    "1TI": "1 Timothy", "2TI": "2 Timothy", "TIT": "Titus",
    "PHM": "Philemon", "HEB": "Hebrews", "JAS": "James",
    "1PE": "1 Peter", "2PE": "2 Peter", "1JN": "1 John",
    "2JN": "2 John", "3JN": "3 John", "JUD": "Jude", "REV": "Revelation",
}

COORD_MIN_SCORE = 300


def confidence(score):
    if score is None:
        return "low"
    if score >= 700:
        return "high"
    if score >= COORD_MIN_SCORE:
        return "medium"
    return "low"


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    ancient_path = os.path.join(REPO, "data", "ancient.jsonl")
    modern_path = os.path.join(REPO, "data", "modern.jsonl")
    ancient_sha = sha256_file(ancient_path)
    modern_sha = sha256_file(modern_path)
    # Single sha256 for the master sources row: hash of the two
    # per-file hashes concatenated, formula recorded in rights_basis.
    combined_sha = hashlib.sha256(
        (ancient_sha + modern_sha).encode("ascii")).hexdigest()

    modern = {}
    with open(modern_path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                modern[row["id"]] = row
    with open(ancient_path, encoding="utf-8") as f:
        ancient = [json.loads(line) for line in f if line.strip()]

    if os.path.exists(OUT):
        os.remove(OUT)
    con = sqlite3.connect(OUT)
    cur = con.cursor()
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
    cur.execute("""CREATE TABLE sources (
        source_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        title TEXT NOT NULL,
        rights TEXT NOT NULL,
        rights_basis TEXT NOT NULL,
        version TEXT,
        sha256 TEXT,
        tradition TEXT,
        tradition_label TEXT,
        sensitivity TEXT)""")

    rights_basis = (
        "CC BY 4.0; license: https://creativecommons.org/licenses/by/4.0/; "
        "data: OpenBible.info Bible Geocoding Data, "
        "https://github.com/openbibleinfo/Bible-Geocoding-Data, commit "
        f"{COMMIT} ({COMMIT_DATE}). "
        "Publisher readme: 'This data is licensed under a Creative Commons "
        "Attribution 4.0 license. OpenStreetMap data is licensed under "
        "ODbL 1.0.' No OSM geometry was ingested: geometry.jsonl, GeoJSON, "
        "KML, image.jsonl, source.jsonl and linked_data were excluded; "
        "only point lonlat from modern.jsonl was taken. "
        f"ancient.jsonl sha256={ancient_sha}; "
        f"modern.jsonl sha256={modern_sha}; "
        "sources.sha256 is sha256(ancient_sha256 + modern_sha256). "
        "Attribution must appear in API docs/code.")
    cur.execute(
        "INSERT INTO places_sources VALUES (?,?,?,?,?,date('now'))",
        ("openbible_geo", "OpenBible.info Bible Geocoding Data",
         "CC BY 4.0", rights_basis, ATTRIBUTION))
    cur.execute(
        "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("openbible_geo", "places",
         "OpenBible.info Bible Geocoding Data", "CC BY 4.0",
         rights_basis, COMMIT, combined_sha,
         "non-denominational", "Non-denominational reference", "general"))

    n_verses_total = 0
    n_verses_kept = 0
    n_verses_non_kjv = 0
    n_verses_unparsed = 0
    n_verses_dup = 0
    conf_counts = {"high": 0, "medium": 0, "low": 0}
    n_null_coords = 0
    for row in ancient:
        ma = row.get("modern_associations") or {}
        best_id, best = None, None
        for mid, assoc in ma.items():
            s = assoc.get("score")
            if s is not None and (best is None or s > best.get("score")):
                best_id, best = mid, assoc
        score = best.get("score") if best else None
        conf = confidence(score)
        conf_counts[conf] += 1
        modern_name = None
        lat = lon = None
        if best_id and score is not None and score >= COORD_MIN_SCORE:
            mrow = modern.get(best_id)
            if mrow and mrow.get("lonlat"):
                try:
                    lon_s, lat_s = mrow["lonlat"].split(",")
                    lon, lat = float(lon_s), float(lat_s)
                except ValueError:
                    lon = lat = None
            modern_name = (mrow.get("friendly_id")
                           if mrow else best.get("name"))
        elif best:
            modern_name = best.get("name")
        if lat is None:
            n_null_coords += 1
        types = row.get("types") or []
        cur.execute(
            "INSERT INTO places VALUES (?,?,?,?,?,?,?,?)",
            (row["id"], row.get("friendly_id"), modern_name, lat, lon,
             conf, score, types[0] if types else None))
        for v in row.get("verses") or []:
            n_verses_total += 1
            if "kjv" not in (v.get("translations") or []):
                n_verses_non_kjv += 1
                continue
            usx = (v.get("usx") or "").split()
            if len(usx) != 2 or usx[0] not in BOOKS:
                n_verses_unparsed += 1
                continue
            try:
                ch, vs = usx[1].split(":")
                chapter, verse = int(ch), int(vs)
            except ValueError:
                n_verses_unparsed += 1
                continue
            before = cur.execute(
                "SELECT COUNT(*) FROM place_verses").fetchone()[0]
            cur.execute(
                "INSERT OR IGNORE INTO place_verses VALUES (?,?,?,?)",
                (row["id"], BOOKS[usx[0]], chapter, verse))
            after = cur.execute(
                "SELECT COUNT(*) FROM place_verses").fetchone()[0]
            if after == before:
                n_verses_dup += 1
            else:
                n_verses_kept += 1

    con.commit()
    n_places = cur.execute("SELECT COUNT(*) FROM places").fetchone()[0]
    n_pv = cur.execute("SELECT COUNT(*) FROM place_verses").fetchone()[0]
    n_with_coords = cur.execute(
        "SELECT COUNT(*) FROM places WHERE latitude IS NOT NULL").fetchone()[0]
    con.close()
    print(f"ancient.jsonl rows={len(ancient)} sha256={ancient_sha}")
    print(f"modern.jsonl rows={len(modern)} sha256={modern_sha}")
    print(f"combined sha256={combined_sha}")
    print(f"places={n_places} with_coords={n_with_coords} "
          f"null_coords={n_null_coords} confidence={conf_counts}")
    print(f"place_verses total_links={n_verses_total} kept_kjv={n_verses_kept} "
          f"non_kjv_dropped={n_verses_non_kjv} "
          f"unparsed={n_verses_unparsed} dup_ignored={n_verses_dup} "
          f"stored={n_pv}")
    assert n_places == len(ancient) == 1342, n_places
    assert n_pv == n_verses_kept
    print("OPENBIBLE GEO STAGING OK")


if __name__ == "__main__":
    main()
