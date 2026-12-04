"""Tests for the Round-4 ingest (Nov 16, 2026): MacLaren, Expositions of
Holy Scripture (15 Gutenberg vols., 1,426 expositions, plus the Nov 16
Scranton 1900 tail: vols. v.15 + v.17, 133 expositions, 1,559 total);
Owen, Exposition of Hebrews (5 of 7 Goold vols., 34 exercitations +
148 verse rows); the Baptist catechisms (Collins 1764 + Keach 1851,
one lineage, 114 questions); Abbott-Smith, A Manual Greek Lexicon
(1922 first edition, 5,131 headword entries in `dictionaries`, not
`lexicon` -- no Strong's numbers, so the lexicon table cannot hold them).
Nov 18, 2026 Greek merge: +625 recovered rows (djvu re-parse), 5,756
total; verified Greek headwords merged for 4,458 (see
test_abbott_smith_merge.py). The 198 false rows were then deleted
Nov 18, 2026 (Jeremiah approved): 5,558 total, Greek 4,459.

NOTE: the three hymnals (Watts, Wesley Poetical Works, Winkworth/Neale)
and the Princeton journals are NOT ingested here. MacLaren's 9-book gap
(Song of Songs, 2 Timothy, Titus, Philemon, Hebrews, James, 2 John,
3 John, Jude, Revelation) was CLOSED Nov 16-17, 2026 by the Scranton
tail except Song of Songs, which has no IA MacLaren coverage and
remains 0 rows (see test_maclaren_tail.py). Owen's vols. XXII
(Heb 6-7) and XXIV (Heb 11-13) were a recorded gap at Round 4 and
were FILLED Nov 17, 2026 from the Williams 1790 edition (88 rows; see
test_round4b.py) — the counts below are the post-gap-fill totals.
"""

import study

EXPECTED_ROUND4_COMMENTARY_COUNTS = {
    # 1,426 Gutenberg rows (Round 4) + 133 Scranton 1900 tail rows
    # (Nov 16-17: v.15 + v.17).
    "maclaren": 1559,
    # 182 Goold rows (Round 4) + 88 Williams 1790 gap-fill rows (Nov 17).
    "owen_hebrews": 270,
}

EXPECTED_ROUND4_CREEDS_COUNTS = {
    "baptist_catechisms": 114,
}

EXPECTED_ROUND4_DICT_COUNTS = {
    # 5,131 Round-4 rows + 625 recovered rows (Nov 18, 2026 djvu
    # re-parse merge) - 198 false rows deleted Nov 18, 2026.
    "abbott_smith": 5558,
}

# Tradition labels for the four new sources (from the `sources` table).
EXPECTED_TRADITIONS = {
    "maclaren": "baptist",
    "owen_hebrews": "congregational",
    "baptist_catechisms": "baptist",
    "abbott_smith": "non-denominational",
}

# The Round-4 9-book gap, CLOSED Nov 16-17, 2026 by the Scranton 1900
# tail (v.15 + v.17, 133 rows): per-book tail counts. The 9 books are
# the gap list minus Song of Songs, which has no IA MacLaren coverage
# and stays 0 rows; 1 John ch. 5 (5 rows) closed the partial 1 John
# gap (Round 4 had ch. 1-4 only, 13 rows).
MACLAREN_TAIL_BOOK_COUNTS = {
    "2 Timothy": 14, "Titus": 7, "Philemon": 1, "Hebrews": 57,
    "James": 10, "2 John": 1, "3 John": 4, "Jude": 3, "Revelation": 31,
}


def test_round4_sources_registered_with_labels(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    # 93 after Round 4 (Nov 16, 2026); 94 after the Jewish-reference
    # shelf (Rashi on Genesis, Nov 18, 2026); 95 after the OpenBible
    # Geocoding ingest (Viz.Bible Phase 1, Nov 19, 2026); 99 after the
    # STEPBible Phase 2 ingest (Viz.Bible Phase 2, Nov 19, 2026:
    # step_tipnr, step_tehmc, step_tegmc, step_tvtms); 100 after the
    # OpenBible Topical ingest (Viz.Bible Phase 3, Nov 19, 2026:
    # openbible_topical).
    assert len(body) == 100
    by_id = {s["id"]: s for s in body}
    for sid, tradition in EXPECTED_TRADITIONS.items():
        assert sid in by_id, sid
        assert by_id[sid]["tradition"] == tradition, sid
        assert by_id[sid]["tradition_label"], sid
        assert by_id[sid]["sensitivity"], sid
        assert by_id[sid]["rights"] == "Public Domain", sid
        assert by_id[sid]["rights_basis"], sid
    kinds = {sid: by_id[sid]["kind"] for sid in EXPECTED_TRADITIONS}
    assert kinds == {
        "maclaren": "commentary",
        "owen_hebrews": "commentary",
        "baptist_catechisms": "creeds",
        "abbott_smith": "dictionary",
    }
    assert by_id["maclaren"]["tradition_label"] == "Baptist (MacLaren)"
    assert by_id["owen_hebrews"]["tradition_label"] == (
        "Congregational (Puritan, Owen)")
    assert by_id["baptist_catechisms"]["tradition_label"] == (
        "Baptist (Collins/Keach catechisms)")
    assert by_id["abbott_smith"]["tradition_label"] == (
        "Linguistic tool (author: Abbott-Smith)")


def test_round4_commentary_sources_registered():
    for sid in EXPECTED_ROUND4_COMMENTARY_COUNTS:
        assert sid in study.COMMENTARY_SOURCES, sid
    assert len(study.COMMENTARY_SOURCES) == 18


def test_round4_commentary_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('maclaren','owen_hebrews') GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_ROUND4_COMMENTARY_COUNTS


def test_round4_commentary_book_orders_canonical():
    bad = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('maclaren','owen_hebrews') "
        "AND (book_order < 1 OR book_order > 66)"
    )
    assert bad[0]["n"] == 0


def test_round4_maclaren_covers_61_books():
    rows = study._query(
        "SELECT COUNT(DISTINCT book) AS n FROM commentaries "
        "WHERE source_id='maclaren'"
    )
    assert rows[0]["n"] == 61


def test_round4_maclaren_tail_gap_closed():
    # The Round-4 gap books now have exactly the tail counts, and
    # Song of Songs (no IA MacLaren coverage) is still 0 rows.
    rows = study._query(
        "SELECT book, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='maclaren' AND book IN "
        "('2 Timothy','Titus','Philemon','Hebrews','James','2 John',"
        "'3 John','Jude','Revelation') GROUP BY book"
    )
    got = {r["book"]: r["n"] for r in rows}
    assert got == MACLAREN_TAIL_BOOK_COUNTS
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='maclaren' AND book='Song of Songs'"
    )
    assert rows[0]["n"] == 0


def test_round4_maclaren_corrected_books_present():
    # 2 Samuel 20, 1 Kings 24, 2 Kings 22, 2 Peter 8 -- the manifest
    # said these were missing; the staged files prove otherwise.
    rows = study._query(
        "SELECT book, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='maclaren' AND book IN "
        "('2 Samuel','1 Kings','2 Kings','2 Peter') GROUP BY book"
    )
    got = {r["book"]: r["n"] for r in rows}
    assert got == {
        "2 Samuel": 20, "1 Kings": 24, "2 Kings": 22, "2 Peter": 8,
    }


def test_round4_owen_exercitations():
    # 34 exercitations (Works vols. XVIII-XIX), stored as Hebrews
    # chapter-1 rows whose text opens with the exercitation header.
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND text LIKE 'Exercitation%'"
    )
    assert rows[0]["n"] == 34


def test_round4_owen_chapters_present_and_missing():
    rows = study._query(
        "SELECT DISTINCT start_chapter AS ch FROM commentaries "
        "WHERE source_id='owen_hebrews' ORDER BY ch"
    )
    got = [r["ch"] for r in rows]
    # Round 4 had [1, 2, 3, 4, 5, 8, 9, 10]; the Nov 17 Williams 1790
    # gap-fill added ch. 6, 7, 11, 12, 13 (88 rows; see test_round4b.py),
    # so all 13 Hebrews chapters are now present.
    assert got == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]


def test_round4_owen_sacred_rest_excluded():
    # Vol. XIX also contains the separate treatise "A Day of Sacred
    # Rest" (not Hebrews exposition); none of its text was ingested.
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND text LIKE '%Sacred Rest%'"
    )
    assert rows[0]["n"] == 0


def test_commentary_endpoint_maclaren_2_peter(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "2 Peter 1:1", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "maclaren" for c in body)
    assert any("LIKE PRECIOUS FAITH" in c["text"] for c in body)


def test_commentary_endpoint_maclaren_2_samuel(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "2 Samuel 23:3", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert any("THE ROYAL JUBILEE" in c["text"] for c in body)


def test_commentary_endpoint_owen_hebrews_1_3(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Hebrews 1:3", "source": "owen_hebrews"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "owen_hebrews" for c in body)


def test_commentary_endpoint_owen_hebrews_10_39(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Hebrews 10:39", "source": "owen_hebrews"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "owen_hebrews" for c in body)


# --- Creeds ----------------------------------------------------------------- #


def test_round4_creeds_sources_registered():
    assert set(study.CREEDS_SOURCES) == {
        "westminster", "heidelberg", "ancient_creeds", "baptist_catechisms",
    }


def test_round4_creeds_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM creeds "
        "WHERE source_id='baptist_catechisms' GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_ROUND4_CREEDS_COUNTS


def test_round4_baptist_q96_collins_only():
    # Collins Q96 ("How do Baptism and the Lord's Supper become
    # effectual means of Salvation?") has no Keach counterpart; it is
    # the one row taken from the rough Collins 1764 OCR.
    rows = study._query(
        "SELECT title FROM creeds WHERE source_id='baptist_catechisms' "
        "AND title LIKE 'Q. 96:%'"
    )
    assert len(rows) == 1
    assert rows[0]["title"] == (
        "Q. 96: How do Baptism and the Lord's Supper become effectual "
        "means of Salvation?")


def test_round4_baptist_numbering():
    rows = study._query(
        "SELECT COUNT(DISTINCT title) AS n FROM creeds "
        "WHERE source_id='baptist_catechisms'"
    )
    assert rows[0]["n"] == 114


def test_creeds_sources_endpoint_baptist(client, auth):
    r = client.get("/v1/creeds/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    assert "baptist_catechisms" in by_id
    assert by_id["baptist_catechisms"]["entries"] == 114
    assert by_id["baptist_catechisms"]["rights"] == "Public Domain"
    assert by_id["baptist_catechisms"]["rights_basis"]
    assert by_id["baptist_catechisms"]["tradition"] == "baptist"
    assert by_id["baptist_catechisms"]["tradition_label"] == (
        "Baptist (Collins/Keach catechisms)")


def test_creeds_endpoint_baptist_q1(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "first and best of beings", "source": "baptist_catechisms"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(
        e["source"]["id"] == "baptist_catechisms" for e in body["entries"]
    )
    assert any(
        e["title"].startswith("Q. 1: Who is the first")
        for e in body["entries"]
    )


def test_creeds_endpoint_baptist_q96(client, auth):
    r = client.get(
        "/v1/creeds",
        params={
            "q": "effectual means of Salvation",
            "source": "baptist_catechisms",
        },
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert any(
        e["title"].startswith("Q. 96: How do Baptism")
        for e in body["entries"]
    )


# --- Dictionaries (Abbott-Smith) -------------------------------------------- #


def test_round4_dictionary_sources_registered():
    assert set(study.DICTIONARY_SOURCES) == {
        "easton", "hitchcock", "isbe", "naves", "smith", "torrey",
        "webster1913", "abbott_smith",
    }


def test_round4_dictionary_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM dictionaries "
        "WHERE source_id='abbott_smith' GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_ROUND4_DICT_COUNTS


def test_round4_abbott_smith_not_in_lexicon():
    # Abbott-Smith went into `dictionaries`, not `lexicon`: no Strong's
    # numbers, so it must not appear in the Strong's-keyed table.
    rows = study._query(
        "SELECT COUNT(*) AS n FROM lexicon WHERE source_id='abbott_smith'"
    )
    assert rows[0]["n"] == 0


def test_round4_abbott_smith_key_entries():
    rows = study._query(
        "SELECT term, text FROM dictionaries "
        "WHERE source_id='abbott_smith' AND term IN "
        "('Aapdy','ABadiav','kaBaipw')"
    )
    got = {r["term"]: r["text"] for r in rows}
    assert set(got) == {"Aapdy", "ABadiav", "kaBaipw"}
    assert "Aaron" in got["Aapdy"]
    assert "Abaddon" in got["ABadiav"]
    assert "to cleanse" in got["kaBaipw"]


def test_dictionary_sources_endpoint_abbott_smith(client, auth):
    r = client.get("/v1/dictionary/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    assert "abbott_smith" in by_id
    assert by_id["abbott_smith"]["entries"] == 5558
    assert by_id["abbott_smith"]["rights"] == "Public Domain"
    assert by_id["abbott_smith"]["rights_basis"]
    assert by_id["abbott_smith"]["title"]
    assert by_id["abbott_smith"]["tradition"] == "non-denominational"
    assert by_id["abbott_smith"]["tradition_label"] == (
        "Linguistic tool (author: Abbott-Smith)")


def test_dictionary_lookup_abbott_smith_aaron(client, auth):
    # The OCR headword is "Aapdy" (Aaron); lookup is case-insensitive.
    r = client.get(
        "/v1/dictionary",
        params={"term": "Aapdy", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["term"] == "Aapdy"
    assert len(body["entries"]) == 1
    assert body["entries"][0]["source"]["id"] == "abbott_smith"
    assert "Aaron" in body["entries"][0]["text"]


def test_dictionary_lookup_abbott_smith_abaddon(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "ABadiav", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["entries"]) == 1
    assert "Abaddon" in body["entries"][0]["text"]


def test_dictionary_lookup_abbott_smith_lowercase(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "aapdy", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"]
