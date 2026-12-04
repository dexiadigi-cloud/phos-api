"""Tests for the MacLaren tail ingest (Nov 16-17, 2026): the IA Scranton
1900 vols. v.15 (expositionsofhol151macl) and v.17
(expositionsofhol171macl), 133 expositions appended to the existing
`maclaren` source (no new source row). The tail closes the Round-4
gap for 2 Timothy, Titus, Philemon, Hebrews, James, 2 John, 3 John,
Jude, Revelation, plus 1 John ch. 5 (Round 4 had ch. 1-4 only).
Song of Songs has no IA MacLaren coverage and stays 0 rows; Joel,
Obadiah, Nahum, Lamentations have no MacLaren expositions in these
volumes either.
"""

import study

# Per-book tail counts (verified from the contents lists before parsing;
# the parser log records 136 contents entries -> 133 rows: the 4
# ARTICLES OF THE NEW COVENANT entries share one body heading).
TAIL_BOOK_COUNTS = {
    "2 Timothy": 14, "Titus": 7, "Philemon": 1, "Hebrews": 57,
    "James": 10, "1 John": 5, "2 John": 1, "3 John": 4, "Jude": 3,
    "Revelation": 31,
}

# The only same-key pairs in the tail: two distinct expositions on one
# verse each (MacLaren preached both halves of Hebrews 12:1 and both
# clauses of Titus 2:14 separately). The live table has no unique
# constraint on the range, and lookups return all covering rows.
DOCUMENTED_SAME_KEY_PAIRS = {
    ("Hebrews", 12, 1, 12, 1): ("RACE", "WEIGHTS"),
    ("Titus", 2, 14, 2, 14): ("GIFT", "ZEALOUS"),
}


def test_maclaren_tail_books_present_with_expected_counts():
    rows = study._query(
        "SELECT book, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='maclaren' AND book IN "
        "('2 Timothy','Titus','Philemon','Hebrews','James','1 John',"
        "'2 John','3 John','Jude','Revelation') GROUP BY book"
    )
    got = {r["book"]: r["n"] for r in rows}
    # 1 John total is 13 (Round 4, ch. 1-4) + 5 (tail, ch. 5) = 18.
    assert got == dict(TAIL_BOOK_COUNTS, **{"1 John": 18})


def test_maclaren_tail_1_john_chapter_5_present():
    rows = study._query(
        "SELECT start_chapter, start_verse, end_chapter, end_verse "
        "FROM commentaries WHERE source_id='maclaren' AND book='1 John' "
        "AND start_chapter=5 ORDER BY start_verse"
    )
    assert [(r["start_chapter"], r["start_verse"],
             r["end_chapter"], r["end_verse"]) for r in rows] == [
        (5, 4, 5, 4), (5, 18, 5, 18), (5, 19, 5, 19),
        (5, 20, 5, 20), (5, 20, 5, 21),
    ]
    # Round-4 ch. 1-4 rows are untouched (13 rows).
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='maclaren' AND book='1 John' AND start_chapter<5"
    )
    assert rows[0]["n"] == 13


def test_maclaren_tail_no_duplicate_rows_except_documented_pairs():
    # Scoped to the tail books: the Round-4 Gutenberg rows have many
    # same-key pairs of their own (MacLaren preached several
    # expositions on one verse throughout), so a whole-source check
    # would fail on pre-existing rows.
    rows = study._query(
        "SELECT book, start_chapter, start_verse, end_chapter, end_verse, "
        "GROUP_CONCAT(text, ' || ') AS texts FROM commentaries "
        "WHERE source_id='maclaren' AND book IN "
        "('2 Timothy','Titus','Philemon','Hebrews','James','1 John',"
        "'2 John','3 John','Jude','Revelation') "
        "GROUP BY book, start_chapter, "
        "start_verse, end_chapter, end_verse HAVING COUNT(*) > 1"
    )
    got = {}
    for r in rows:
        key = (r["book"], r["start_chapter"], r["start_verse"],
               r["end_chapter"], r["end_verse"])
        got[key] = r["texts"]
    assert set(got) == set(DOCUMENTED_SAME_KEY_PAIRS), got.keys()
    for key, fragments in DOCUMENTED_SAME_KEY_PAIRS.items():
        for frag in fragments:
            assert frag in got[key], (key, frag)


def test_maclaren_tail_song_of_songs_still_zero_rows():
    for book in ("Song of Songs", "Joel", "Obadiah", "Nahum", "Lamentations"):
        rows = study._query(
            "SELECT COUNT(*) AS n FROM commentaries "
            "WHERE source_id='maclaren' AND book=?", (book,)
        )
        assert rows[0]["n"] == 0, book


def test_maclaren_tail_articles_merged_into_one_row():
    # The 4 ARTICLES OF THE NEW COVENANT contents entries (Heb. viii.
    # 10, 10, 11, 12) share one body heading; they merge into a single
    # row keyed Hebrews 8:10-8:12 whose text holds all four sections.
    rows = study._query(
        "SELECT text FROM commentaries WHERE source_id='maclaren' "
        "AND book='Hebrews' AND start_chapter=8 AND start_verse=10 "
        "AND end_chapter=8 AND end_verse=12"
    )
    assert len(rows) == 1
    text = rows[0]["text"]
    assert text.startswith("THE ARTICLES OF THE NEW COVENANT")
    for section in ("GOD'S WRITING ON THE HEART",
                    "THEIR GOD, MY PEOPLE",
                    "FORGIVENESS THE FUNDAMENTAL BLESSING"):
        assert section in text, section


def test_maclaren_tail_source_row_updated(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    by_id = {s["id"]: s for s in r.json()}
    mac = by_id["maclaren"]
    assert "Scranton" in mac["title"]
    assert "TAIL INGEST 2026-11-16" in mac["rights_basis"]
    assert "Song of Solomon" in mac["rights_basis"]
    # `version` is not exposed by /v1/sources; check it in the DB.
    rows = study._query(
        "SELECT version FROM sources WHERE source_id='maclaren'"
    )
    assert "Scranton" in rows[0]["version"]


def test_commentary_endpoint_maclaren_revelation_22_1(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Revelation 22:1", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "maclaren" for c in body)
    assert any("THE CITY, THE CITIZENS, AND THE KING" in c["text"]
               for c in body)


def test_commentary_endpoint_maclaren_james_1_4(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "James 1:4", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "maclaren" for c in body)
    assert any("PATIENCE AND HER WORK" in c["text"] for c in body)


def test_commentary_endpoint_maclaren_philemon_19(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Philemon 1:19", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert any("OWING OURSELVES TO CHRIST" in c["text"] for c in body)


def test_commentary_endpoint_maclaren_2_timothy_2_13(client, auth):
    # A FAITHFUL GOD: the contents entry was too corrupt to match, so
    # the ref comes from the hand-verified correction (2 Tim. 2:13).
    r = client.get(
        "/v1/commentary",
        params={"ref": "2 Timothy 2:13", "source": "maclaren"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert any("A FAITHFUL GOD" in c["text"] for c in body)
