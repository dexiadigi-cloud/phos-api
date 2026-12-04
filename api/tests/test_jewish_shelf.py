"""Tests for the Jewish-reference shelf (Nov 18, 2026): Rashi on
Genesis, Rosenbaum & Silbermann English translation, London 1929
(Shapiro, Vallentine & Co.), IA item
pentateuch-with-rashis-commentary-london-1929-1934-images, V1 djvu.txt
(1,369,211 bytes, md5 0e05ba187346ee21e3b3535b9aaecd1e). 1,027 rows, one
per verse, Genesis 1-50, 1,027 of 1,533 Genesis verses covered (67%).

Labeling (Jeremiah's decision Nov 17: add the shelf, clearly labeled
as reference): tradition 'jewish', tradition_label 'Jewish reference
(not Christian doctrinal commentary)', sensitivity 'context-only' -
the same sensitivity the 12 Jewish Encyclopedia volumes carry.
Reference material, NOT Christian doctrinal commentary; it is NOT in
any Flockpath voice rotation or bundle (that needs his approval).

Left out (no obtainable PD English text): Abarbanel, Midrash Aggadah,
Haamek Davar, Ralbag, Midrash Lekach Tov, Bekhor Shor, Malbim, and
Midrash Rabbah on Genesis - Hebrew PD text exists for most on IA but
cannot be verse-keyed and verified at Phos quality, and the Soncino
Midrash Rabbah English (1939) is still in copyright until 2035.
The Exodus volume (V2, 1930) is NOT ingested - Genesis only.
"""

import study

EXPECTED_LABEL = "Jewish reference (not Christian doctrinal commentary)"

# Per-chapter row counts (spot checks across the book).
CHAPTER_COUNTS = {1: 24, 5: 7, 24: 45, 50: 14}


def test_jewish_shelf_source_registered_with_labels(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    by_id = {s["id"]: s for s in r.json()}
    assert "rashi_genesis" in by_id
    src = by_id["rashi_genesis"]
    assert src["kind"] == "commentary"
    assert src["tradition"] == "jewish"
    assert src["tradition_label"] == EXPECTED_LABEL
    assert src["sensitivity"] == "context-only"
    assert src["rights"] == "Public Domain"
    assert "1929" in src["rights_basis"]
    assert "pentateuch-with-rashis-commentary-london-1929-1934-images" in (
        src["rights_basis"])


def test_jewish_shelf_row_count():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='rashi_genesis'"
    )
    assert rows[0]["n"] == 1027
    rows = study._query(
        "SELECT COUNT(DISTINCT start_chapter) AS n FROM commentaries "
        "WHERE source_id='rashi_genesis'"
    )
    assert rows[0]["n"] == 50


def test_jewish_shelf_chapter_counts():
    rows = study._query(
        "SELECT start_chapter AS ch, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='rashi_genesis' GROUP BY start_chapter"
    )
    got = {r["ch"]: r["n"] for r in rows}
    for ch, n in CHAPTER_COUNTS.items():
        assert got[ch] == n, ch
    assert sum(got.values()) == 1027


def test_jewish_shelf_single_verse_rows():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='rashi_genesis' AND (start_chapter != end_chapter "
        "OR start_verse != end_verse OR book != 'Genesis' "
        "OR book_order != 1)"
    )
    assert rows[0]["n"] == 0


def test_jewish_shelf_no_hebrew_chars():
    # Hebrew pages were excluded at extraction; rows are English only.
    # (Checked in Python: SQLite GLOB cannot express a Unicode range.)
    import re
    rows = study._query(
        "SELECT text FROM commentaries WHERE source_id='rashi_genesis'"
    )
    hebrew = re.compile(r"[\u0590-\u05FF]")
    assert not [r for r in rows if hebrew.search(r["text"])]


def test_jewish_shelf_verse_study_genesis_1_1(client, auth):
    r = client.get("/v1/verse-study/Genesis/1/1", headers=auth)
    assert r.status_code == 200
    d = r.json()
    comm = [c for c in d["commentaries"] if c["source"] == "rashi_genesis"]
    assert len(comm) == 1
    assert comm[0]["text"].startswith("(1) IN THE BEGINNING")
    assert comm[0]["ref_range"] == "Genesis 1:1"
    srcs = {s["id"]: s for s in d["sources"]}
    assert srcs["rashi_genesis"]["tradition"] == "jewish"
    assert srcs["rashi_genesis"]["tradition_label"] == EXPECTED_LABEL
    assert srcs["rashi_genesis"]["sensitivity"] == "context-only"


def test_jewish_shelf_verse_study_genesis_24_1(client, auth):
    # The hand-cleaned row (Hebrew-page OCR garbage cut, Nov 18).
    r = client.get("/v1/verse-study/Genesis/24/1", headers=auth)
    assert r.status_code == 200
    d = r.json()
    comm = [c for c in d["commentaries"] if c["source"] == "rashi_genesis"]
    assert len(comm) == 1
    assert comm[0]["text"].startswith("(1) THE LORD HAD")
    assert "PINT TON" not in comm[0]["text"]


def test_jewish_shelf_uncovered_verse_has_no_row(client, auth):
    # Genesis 5:2 has no Rashi comment in the 1929 edition's text as
    # extracted (chapter 5 is the thinnest: 7 of 32 verses).
    r = client.get("/v1/verse-study/Genesis/5/2", headers=auth)
    assert r.status_code == 200
    d = r.json()
    assert not [c for c in d["commentaries"]
                if c["source"] == "rashi_genesis"]
