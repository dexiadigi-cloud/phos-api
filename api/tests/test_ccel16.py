"""Tests for the CCEL-16 ingest (Nov 16, 2026): three new commentaries
(Expositor's Bible, Wesley Notes, Trench Seven Churches), two sermon
collections (Spurgeon, Whitefield), the Church Fathers (ANF, NPNF),
three creeds collections (Westminster, Heidelberg, ancient creeds),
Spurgeon's Faith's Checkbook, and two theology works (Edwards, Hodge
Systematic), all exposed through the API with tradition labels.

NOTE: the three hymnals (Watts, Wesley Poetical Works, Winkworth/Neale)
are NOT ingested here -- hymnal candidates only, no individual hymn
cleared. Hymns belong in Hymn Desk, not Phos.
"""

import study

EXPECTED_CCEL16_COMMENTARY_COUNTS = {
    "expositor_bible": 1418,
    "wesley_notes": 17886,
    "trench_seven_churches": 67,
}

EXPECTED_CCEL16_SERMON_COUNTS = {
    "spurgeon_sermons": 3530,
    "whitefield": 126,
}

EXPECTED_FATHERS_COUNTS = {
    "anf": 6770,
    # NPNF staged 11,859 rows; 101 editorial Prolegomena/introduction/
    # apparatus rows were excluded at merge (see
    # data/staging/ccel16_npnf_drop_ids.txt).
    "npnf": 11758,
}

EXPECTED_CREEDS_COUNTS = {
    "westminster": 336,
    "heidelberg": 257,
    "ancient_creeds": 62,
}

EXPECTED_CCEL16_THEOLOGY_COUNTS = {
    "edwards": 61,
    "hodge_systematic": 52,
}

EXPECTED_CCEL16_DEVOTIONAL_COUNTS = {
    "faiths_checkbook": 366,
}

# Tradition labels for the thirteen new sources (from the `sources` table).
EXPECTED_TRADITIONS = {
    "expositor_bible": "evangelical",
    "spurgeon_sermons": "baptist",
    "anf": "non-denominational",
    "npnf": "non-denominational",
    "wesley_notes": "methodist",
    "westminster": "presbyterian",
    "heidelberg": "reformed",
    "faiths_checkbook": "baptist",
    "edwards": "congregational",
    "hodge_systematic": "presbyterian",
    "whitefield": "anglican",
    "trench_seven_churches": "anglican",
    "ancient_creeds": "non-denominational",
}


def test_ccel16_sources_registered_with_labels(client, auth):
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
    kinds = {sid: by_id[sid]["kind"] for sid in EXPECTED_TRADITIONS}
    assert kinds == {
        "expositor_bible": "commentary",
        "spurgeon_sermons": "sermon",
        "anf": "fathers",
        "npnf": "fathers",
        "wesley_notes": "commentary",
        "westminster": "creeds",
        "heidelberg": "creeds",
        "faiths_checkbook": "devotional",
        "edwards": "theology",
        "hodge_systematic": "theology",
        "whitefield": "sermon",
        "trench_seven_churches": "commentary",
        "ancient_creeds": "creeds",
    }


def test_ccel16_commentary_sources_registered():
    for sid in EXPECTED_CCEL16_COMMENTARY_COUNTS:
        assert sid in study.COMMENTARY_SOURCES, sid
    # 16 after CCEL-16 (Nov 16, 2026); 18 after Round 4 (Nov 16, 2026).
    assert len(study.COMMENTARY_SOURCES) == 18


def test_ccel16_commentary_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('expositor_bible','wesley_notes',"
        "'trench_seven_churches') GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_CCEL16_COMMENTARY_COUNTS


def test_ccel16_commentary_book_orders_canonical():
    bad = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('expositor_bible','wesley_notes',"
        "'trench_seven_churches') AND (book_order < 1 OR book_order > 66)"
    )
    assert bad[0]["n"] == 0


def test_ccel16_expositor_covers_all_66_books():
    rows = study._query(
        "SELECT COUNT(DISTINCT book) AS n FROM commentaries "
        "WHERE source_id='expositor_bible'"
    )
    assert rows[0]["n"] == 66


def test_ccel16_wesley_2_samuel_24_present():
    # Gap filled Nov 17, 2026 from the 1765 IA edition (Vol. 2):
    # 2 Samuel 24 was genuinely absent from the staged CCEL pull
    # (the notes subtree ends at chapter 23). 14 verse notes.
    rows = study._query(
        "SELECT start_verse, text FROM commentaries "
        "WHERE source_id='wesley_notes' AND book='2 Samuel' "
        "AND start_chapter=24 ORDER BY start_verse"
    )
    assert [r["start_verse"] for r in rows] == [
        1, 2, 9, 10, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24,
    ]
    assert rows[0]["text"].startswith(
        "David numbers the people, ver. 1-9."
    )


def test_commentary_endpoint_expositor(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Gen 1:1", "source": "expositor_bible"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "expositor_bible" for c in body)


def test_commentary_endpoint_wesley(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Gen 1:1", "source": "wesley_notes"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "wesley_notes" for c in body)


def test_commentary_endpoint_trench_seven_churches(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Rev 2:1", "source": "trench_seven_churches"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "trench_seven_churches" for c in body)


# --- Sermons ---------------------------------------------------------------- #


def test_ccel16_sermon_sources_registered():
    assert set(study.SERMON_SOURCES) == {
        "simeon", "mcheyne", "spurgeon_sermons", "whitefield",
    }


def test_ccel16_sermon_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM sermons "
        "WHERE source_id IN ('spurgeon_sermons','whitefield') "
        "GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_CCEL16_SERMON_COUNTS


def test_sermons_covering_spurgeon_no_1(client, auth):
    # Spurgeon sermon No. 1, "The Immutability of God", is on Malachi 3:6.
    r = client.get(
        "/v1/sermons",
        params={"ref": "Mal 3:6", "source": "spurgeon_sermons"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(s["source"] == "spurgeon_sermons" for s in body)
    assert any(s["title"] == "No. 1: The Immutability of God" for s in body)


def test_sermons_covering_whitefield(client, auth):
    # Whitefield, Selected Sermons 1, "The Seed of the Woman", is on
    # Genesis 3:15.
    r = client.get(
        "/v1/sermons",
        params={"ref": "Gen 3:15", "source": "whitefield"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(s["source"] == "whitefield" for s in body)


# --- Church Fathers --------------------------------------------------------- #


def test_ccel16_fathers_sources_registered():
    assert set(study.FATHERS_SOURCES) == set(EXPECTED_FATHERS_COUNTS)


def test_ccel16_fathers_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM fathers GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_FATHERS_COUNTS


def test_ccel16_fathers_no_intro_leakage():
    # The 101 editorial Prolegomena/introduction/apparatus rows were
    # excluded at merge: no section-sign titles, no General Introduction.
    rows = study._query(
        "SELECT COUNT(*) AS n FROM fathers WHERE source_id='npnf' AND "
        "(title LIKE '§%' OR title LIKE 'General Introduction%')"
    )
    assert rows[0]["n"] == 0


def test_fathers_sources_endpoint(client, auth):
    r = client.get("/v1/fathers/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    for sid, count in EXPECTED_FATHERS_COUNTS.items():
        assert sid in by_id, sid
        assert by_id[sid]["entries"] == count
        assert by_id[sid]["rights"] == "Public Domain"
        assert by_id[sid]["rights_basis"]
        assert by_id[sid]["title"]
        assert by_id[sid]["tradition"] == "non-denominational"
        assert by_id[sid]["tradition_label"]
    assert by_id["anf"]["tradition_label"] == (
        "Early Church, pre-schism (ante-Nicene Fathers)")
    assert by_id["npnf"]["tradition_label"] == (
        "Early Church, pre-schism (Nicene and post-Nicene Fathers)")


def test_fathers_endpoint_city_of_god(client, auth):
    r = client.get(
        "/v1/fathers",
        params={"q": "City of God, Book I", "source": "npnf"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["q"] == "City of God, Book I"
    assert body["entries"]
    assert all(e["source"]["id"] == "npnf" for e in body["entries"])
    assert any(
        "Of the Adversaries of the Name of Christ" in e["title"]
        for e in body["entries"]
    )


def test_fathers_endpoint_anf_reuben(client, auth):
    r = client.get(
        "/v1/fathers",
        params={"q": "Testament of Reuben", "source": "anf"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["source"]["id"] == "anf" for e in body["entries"])


def test_fathers_endpoint_volume_filter(client, auth):
    r = client.get(
        "/v1/fathers",
        params={
            "q": "Confessions",
            "source": "npnf",
            "volume": "NPNF Series I, Vol. I",
        },
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(
        e["volume"] == "NPNF Series I, Vol. I" for e in body["entries"]
    )


def test_fathers_endpoint_unknown_source(client, auth):
    r = client.get(
        "/v1/fathers",
        params={"q": "City of God", "source": "bogus"},
        headers=auth,
    )
    assert r.status_code == 400


def test_fathers_endpoint_blank_q(client, auth):
    r = client.get("/v1/fathers", params={"q": "  "}, headers=auth)
    assert r.status_code == 400


def test_fathers_endpoint_no_match(client, auth):
    r = client.get(
        "/v1/fathers",
        params={"q": "zzzz-no-such-title"},
        headers=auth,
    )
    assert r.status_code == 404


# --- Creeds ----------------------------------------------------------------- #


def test_ccel16_creeds_sources_registered():
    # Round 4 (Nov 16, 2026) adds baptist_catechisms as a 4th creeds
    # source; the CCEL-16 three are still registered.
    assert set(EXPECTED_CREEDS_COUNTS) <= set(study.CREEDS_SOURCES)


def test_ccel16_creeds_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM creeds "
        "WHERE source_id IN ('westminster','heidelberg','ancient_creeds') "
        "GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_CREEDS_COUNTS


def test_ccel16_creeds_volumes():
    rows = study._query(
        "SELECT source_id, volume, COUNT(*) AS n FROM creeds "
        "GROUP BY source_id, volume ORDER BY source_id, volume"
    )
    got = {(r["source_id"], r["volume"]): r["n"] for r in rows}
    # Westminster: Confession 33 chapters + Larger 196 + Shorter 107.
    assert got[("westminster", "Westminster Confession of Faith")] == 33
    assert got[("westminster", "Larger Catechism")] == 196
    assert got[("westminster", "Shorter Catechism")] == 107
    # Heidelberg: Catechism 129 + Ursinus 128.
    assert got[("heidelberg", "Heidelberg Catechism")] == 129
    assert got[("heidelberg", "Ursinus Commentary")] == 128
    # Ancient creeds: Apostles' 12 + Nicene 5 + Athanasian 44 + Chalcedon 1.
    assert got[("ancient_creeds", "Apostles' Creed")] == 12
    assert got[("ancient_creeds", "Nicene Creed")] == 5
    assert got[("ancient_creeds", "Athanasian Creed")] == 44
    assert got[("ancient_creeds", "Chalcedonian Definition")] == 1


def test_creeds_sources_endpoint(client, auth):
    r = client.get("/v1/creeds/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    for sid, count in EXPECTED_CREEDS_COUNTS.items():
        assert sid in by_id, sid
        assert by_id[sid]["entries"] == count
        assert by_id[sid]["rights"] == "Public Domain"
        assert by_id[sid]["rights_basis"]
        assert by_id[sid]["title"]
        assert by_id[sid]["tradition"]
        assert by_id[sid]["tradition_label"]
    assert by_id["westminster"]["tradition"] == "presbyterian"
    assert by_id["heidelberg"]["tradition"] == "reformed"
    assert by_id["ancient_creeds"]["tradition"] == "non-denominational"


def test_creeds_endpoint_ten_commandments(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "ten commandments", "source": "westminster"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["source"]["id"] == "westminster" for e in body["entries"])
    assert any(
        e["title"].startswith("Q. 100: What special things")
        for e in body["entries"]
    )


def test_creeds_endpoint_heidelberg_q1(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "only comfort", "source": "heidelberg"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["source"]["id"] == "heidelberg" for e in body["entries"])


def test_creeds_endpoint_apostles_creed(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "Article 1", "source": "ancient_creeds"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["source"]["id"] == "ancient_creeds" for e in body["entries"])


def test_creeds_endpoint_unknown_source(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "Article 1", "source": "bogus"},
        headers=auth,
    )
    assert r.status_code == 400


def test_creeds_endpoint_no_match(client, auth):
    r = client.get(
        "/v1/creeds",
        params={"q": "zzzz-no-such-title"},
        headers=auth,
    )
    assert r.status_code == 404


# --- Theology --------------------------------------------------------------- #


def test_ccel16_theology_sources_registered():
    assert set(study.THEOLOGY_SOURCES) == {
        "fundamentals", "aa_hodge", "edwards", "hodge_systematic",
    }


def test_ccel16_theology_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM theology "
        "WHERE source_id IN ('edwards','hodge_systematic') "
        "GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_CCEL16_THEOLOGY_COUNTS


def test_theology_endpoint_edwards(client, auth):
    r = client.get(
        "/v1/theology",
        params={"q": "Charity, or Love", "source": "edwards"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["source"]["id"] == "edwards" for e in body["entries"])


def test_theology_endpoint_hodge_systematic(client, auth):
    r = client.get(
        "/v1/theology",
        params={"q": "On Method", "source": "hodge_systematic"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(
        e["source"]["id"] == "hodge_systematic" for e in body["entries"]
    )


# --- Devotional ------------------------------------------------------------- #


def test_ccel16_devotional_source_registered():
    assert "faiths_checkbook" in study.DEVOTIONAL_SOURCES


def test_ccel16_devotional_counts():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM devotionals "
        "WHERE source_id='faiths_checkbook'"
    )
    assert rows[0]["n"] == 366


def test_devotional_endpoint_faiths_checkbook(client, auth):
    # Day 1 is Jan 1 ("The Bible's First Promise", Genesis 3:15); the
    # single daily entry is served as the morning entry (My Utmost
    # precedent) and evening is null.
    r = client.get(
        "/v1/devotional",
        params={"date": "2026-01-01", "source": "faiths_checkbook"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "faiths_checkbook"
    assert body["morning"]["title"] == "The Bible's First Promise"
    assert body["evening"] is None


def test_devotional_endpoint_faiths_checkbook_leap_day(client, auth):
    # Feb 29 is day 60 in the API's leap-year mapping ("What Follows Us",
    # Psalms 23:6). Dec 31 of a leap year is day 366.
    r = client.get(
        "/v1/devotional",
        params={"date": "2028-02-29", "source": "faiths_checkbook"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["day"] == 60
    assert body["morning"]["title"] == "What Follows Us"
    r = client.get(
        "/v1/devotional",
        params={"date": "2028-12-31", "source": "faiths_checkbook"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["day"] == 366
    assert body["morning"]["title"] == "No Stranger in Heaven"


def test_devotional_endpoint_faiths_checkbook_mar1_nonleap(client, auth):
    # Non-leap Mar 1 reads Mar 1's entry (day 61), never Feb 29's.
    r = client.get(
        "/v1/devotional",
        params={"date": "2027-03-01", "source": "faiths_checkbook"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["day"] == 61
    assert body["morning"]["title"] == "Joy for the Cast-out"
