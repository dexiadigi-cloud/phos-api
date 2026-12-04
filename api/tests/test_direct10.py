"""Tests for the Direct-10 ingest (Nov 14, 2026): five new commentaries,
two sermon collections, two theology works, and Trench's Synonyms, all
exposed through the API with tradition labels.

NOTE: Trench's Synonyms is a synonym work, NOT a dictionary source:
DICTIONARY_SOURCES stays at 7 in this round (Round 4, Nov 16, 2026,
later adds Abbott-Smith as the 8th) and the encyclopedia sources stay
at 35.
"""

import study

EXPECTED_DIRECT10_COMMENTARY_COUNTS = {
    # egt was 4349 at the direct-10 merge; EGT Vol. II (Acts, Romans,
    # 1 Corinthians) added 1,463 rows on 2026-11-14
    # (scripts/merge_egt_vol2.py), so the live egt total was 5812.
    # §4.4 re-keying 2026-11-18 (scripts/merge_egt_vv_fix.py): 5,812 to
    # 5,810 rows (Luke -2 on dedupe regrouping, all other books unchanged).
    "egt": 5810,
    "poole": 889,
    "barnes_ot": 270,
    "hodge_pauline": 52,
    "ryle": 410,
}

# EGT Vol. II (Nov 14, 2026): Acts, Romans, 1 Corinthians, from the
# 1897 Princeton scan (scripts/parse_egt_vol2.py, merge_egt_vol2.py).
EXPECTED_EGT_VOL2_COUNTS = {
    "Acts": 920,
    "Romans": 307,
    "1 Corinthians": 236,
}

EXPECTED_SERMON_COUNTS = {
    "simeon": 2340,
    "mcheyne": 90,
    # CCEL-16 (Nov 16, 2026) added two sermon collections.
    "spurgeon_sermons": 3530,
    "whitefield": 126,
}

EXPECTED_THEOLOGY_COUNTS = {
    "fundamentals": 102,
    "aa_hodge": 40,
    # CCEL-16 (Nov 16, 2026) added two theology works.
    "edwards": 61,
    "hodge_systematic": 52,
}

EXPECTED_SYNONYM_COUNTS = {
    "trench_synonyms": 107,
}

# Tradition labels for the ten new sources (from the `sources` table).
EXPECTED_TRADITIONS = {
    "egt": "evangelical",
    "poole": "presbyterian",
    "barnes_ot": "presbyterian",
    "hodge_pauline": "presbyterian",
    "ryle": "anglican",
    "simeon": "anglican",
    "mcheyne": "presbyterian",
    "fundamentals": "evangelical",
    "aa_hodge": "presbyterian",
    "trench_synonyms": "non-denominational",
    # CCEL-16 (Nov 16, 2026) added thirteen sources.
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


def test_direct10_sources_registered_with_labels(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    # 76 after the direct-10 round; 89 after CCEL-16 (Nov 16, 2026);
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
        "egt": "commentary",
        "poole": "commentary",
        "barnes_ot": "commentary",
        "hodge_pauline": "commentary",
        "ryle": "commentary",
        "simeon": "sermon",
        "mcheyne": "sermon",
        "fundamentals": "theology",
        "aa_hodge": "theology",
        "trench_synonyms": "synonyms",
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


def test_direct10_commentary_sources_registered():
    for sid in EXPECTED_DIRECT10_COMMENTARY_COUNTS:
        assert sid in study.COMMENTARY_SOURCES, sid
    # 13 after the direct-10 round; 16 after CCEL-16 (Nov 16, 2026);
    # 18 after Round 4 (Nov 16, 2026).
    assert len(study.COMMENTARY_SOURCES) == 18


def test_direct10_commentary_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('egt','poole','barnes_ot','hodge_pauline','ryle') "
        "GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_DIRECT10_COMMENTARY_COUNTS


def test_direct10_commentary_sources_in_rights_table():
    rows = study.get_sources()
    by_id = {r["source_id"]: r for r in rows}
    for sid in EXPECTED_DIRECT10_COMMENTARY_COUNTS:
        assert sid in by_id, sid
        assert by_id[sid]["kind"] == "commentary"
        assert by_id[sid]["rights"] == "Public Domain"
        assert by_id[sid]["rights_basis"]


def test_direct10_commentary_book_orders_canonical():
    bad = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id IN ('egt','poole','barnes_ot','hodge_pauline','ryle') "
        "AND (book_order < 1 OR book_order > 66)"
    )
    assert bad[0]["n"] == 0


# --- /v1/commentary serves each new commentary source ---------------------- #


def test_commentary_endpoint_egt(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Mt 28:11", "source": "egt"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "egt" for c in body)


# --- EGT Vol. II (Nov 14, 2026): Acts, Romans, 1 Corinthians ------------ #


def test_egt_vol2_book_counts():
    rows = study._query(
        "SELECT book, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='egt' AND book IN ('Acts', 'Romans', '1 Corinthians') "
        "GROUP BY book"
    )
    got = {r["book"]: r["n"] for r in rows}
    assert got == EXPECTED_EGT_VOL2_COUNTS


def test_commentary_endpoint_egt_vol2(client, auth):
    # Each Vol. II book serves through /v1/commentary, including the
    # verses whose chapter assignment the forced-boundary fix corrected
    # (1 Cor 15:5, 1 Cor 16:21).
    for ref in ("Acts 2:38", "Rom 3:23", "1 Cor 15:5", "1 Cor 16:21"):
        r = client.get(
            "/v1/commentary",
            params={"ref": ref, "source": "egt"},
            headers=auth,
        )
        assert r.status_code == 200, ref
        body = r.json()
        assert body, ref
        assert all(c["source"] == "egt" for c in body), ref
        assert all(c["text"] for c in body), ref


# --- EGT §4.4 "Vv. A-B" re-keying (Nov 18, 2026) -------------------------- #


def test_egt_vv_rekey_1cor13(client, auth):
    # §4.4: a row carrying a pending "Vv. A-B" section now starts at the
    # section's start verse. 1 Cor 13:4-7 used to fold into the (13,8)
    # row, so a 13:4 lookup returned nothing; it now returns its own row.
    r = client.get(
        "/v1/commentary",
        params={"ref": "1 Cor 13:4", "source": "egt"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert any(c["text"].startswith("Vv. 4-7.") for c in body)
    # 13:8 returns the same row (the section text plus the Ver. 8 note);
    # 13:9 returns the following section row.
    r = client.get(
        "/v1/commentary",
        params={"ref": "1 Cor 13:8", "source": "egt"},
        headers=auth,
    )
    assert r.status_code == 200
    assert any(c["text"].startswith("Vv. 4-7.") for c in r.json())
    r = client.get(
        "/v1/commentary",
        params={"ref": "1 Cor 13:9", "source": "egt"},
        headers=auth,
    )
    assert r.status_code == 200
    assert any(c["text"].startswith("Vv. 9,") for c in r.json())
    # Spot check in another book: Luke 18:12 now returns the "Vv. 11-19"
    # ten-lepers section as well as its own verse note.
    r = client.get(
        "/v1/commentary",
        params={"ref": "Luke 18:12", "source": "egt"},
        headers=auth,
    )
    assert r.status_code == 200
    assert any(c["text"].startswith("Vv. 11-19.") for c in r.json())


def test_commentary_endpoint_poole(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Gen 1", "source": "poole"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "poole" for c in body)


def test_commentary_endpoint_barnes_ot(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Isa 53:5", "source": "barnes_ot"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "barnes_ot" for c in body)


def test_commentary_endpoint_hodge_pauline(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "Rom 8:28", "source": "hodge_pauline"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "hodge_pauline" for c in body)


def test_commentary_endpoint_ryle(client, auth):
    r = client.get(
        "/v1/commentary",
        params={"ref": "John 21:18", "source": "ryle"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert all(c["source"] == "ryle" for c in body)


# --- Sermons ---------------------------------------------------------------- #


def test_sermon_sources_registered():
    assert set(study.SERMON_SOURCES) == set(EXPECTED_SERMON_COUNTS)


def test_sermon_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM sermons GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_SERMON_COUNTS


def test_sermon_sources_endpoint(client, auth):
    r = client.get("/v1/sermons/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    for sid, count in EXPECTED_SERMON_COUNTS.items():
        assert sid in by_id, sid
        assert by_id[sid]["entries"] == count
        assert by_id[sid]["rights"] == "Public Domain"
        assert by_id[sid]["rights_basis"]
        assert by_id[sid]["title"]
        assert by_id[sid]["tradition"]
        assert by_id[sid]["tradition_label"]
    assert by_id["simeon"]["tradition"] == "anglican"
    assert by_id["mcheyne"]["tradition"] == "presbyterian"


def test_sermons_covering_simeon_gen_1_26(client, auth):
    r = client.get(
        "/v1/sermons",
        params={"ref": "Gen 1:26", "source": "simeon"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["source"] == "simeon"
    assert body[0]["title"] == "Creation or Man"
    assert body[0]["ref_range"] == "Genesis 1:26"
    assert body[0]["text"]
    assert body[0]["truncated"] is False
    assert body[0]["full_length"] == len(body[0]["text"])


def test_sermons_covering_mcheyne_john_14_6(client, auth):
    r = client.get(
        "/v1/sermons",
        params={"ref": "John 14:6", "source": "mcheyne"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["source"] == "mcheyne"
    assert body[0]["title"] == "I am the way, the truth, and the life"
    assert body[0]["ref_range"] == "John 14:6"


def test_sermons_bad_source_400(client, auth):
    r = client.get(
        "/v1/sermons",
        params={"ref": "Gen 1:26", "source": "not_a_source"},
        headers=auth,
    )
    assert r.status_code == 400


def test_sermons_no_key_401(client):
    r = client.get("/v1/sermons", params={"ref": "Gen 1:26"})
    assert r.status_code == 401


def test_sermon_sources_no_key_401(client):
    r = client.get("/v1/sermons/sources")
    assert r.status_code == 401


# --- Theology --------------------------------------------------------------- #


def test_theology_sources_registered():
    assert set(study.THEOLOGY_SOURCES) == set(EXPECTED_THEOLOGY_COUNTS)


def test_theology_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM theology GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_THEOLOGY_COUNTS


def test_theology_sources_endpoint(client, auth):
    r = client.get("/v1/theology/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    for sid, count in EXPECTED_THEOLOGY_COUNTS.items():
        assert sid in by_id, sid
        assert by_id[sid]["entries"] == count
        assert by_id[sid]["rights"] == "Public Domain"
        assert by_id[sid]["rights_basis"]
        assert by_id[sid]["title"]
        assert by_id[sid]["tradition"]
        assert by_id[sid]["tradition_label"]
    assert by_id["fundamentals"]["tradition"] == "evangelical"
    assert by_id["aa_hodge"]["tradition"] == "presbyterian"


def test_theology_fundamentals_title_search(client, auth):
    r = client.get(
        "/v1/theology",
        params={"q": "criticism", "source": "fundamentals"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["q"] == "criticism"
    assert len(body["entries"]) == 11
    assert all(e["source"]["id"] == "fundamentals" for e in body["entries"])
    assert all("criticism" in e["title"].lower() for e in body["entries"])
    for e in body["entries"]:
        assert e["text"]
        assert e["source"]["title"]
        assert e["source"]["rights"] == "Public Domain"


def test_theology_fundamentals_volume_filter(client, auth):
    r = client.get(
        "/v1/theology",
        params={"q": "criticism", "source": "fundamentals", "volume": "1"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["entries"]
    assert all(e["volume"] == "1" for e in body["entries"])


def test_theology_aa_hodge_both_volumes(client, auth):
    for volume in (
        "System of Theology",
        "Commentary on the Confession of Faith",
    ):
        r = client.get(
            "/v1/theology",
            params={"source": "aa_hodge", "volume": volume, "q": "of"},
            headers=auth,
        )
        assert r.status_code == 200, volume
        body = r.json()
        assert body["entries"], volume
        assert all(e["volume"] == volume for e in body["entries"]), volume
        assert all(
            e["source"]["id"] == "aa_hodge" for e in body["entries"]
        ), volume


def test_theology_unknown_term_404(client, auth):
    r = client.get("/v1/theology", params={"q": "ZzxqNotAWord"}, headers=auth)
    assert r.status_code == 404


def test_theology_bad_source_400(client, auth):
    r = client.get(
        "/v1/theology", params={"q": "creation", "source": "not_a_source"},
        headers=auth,
    )
    assert r.status_code == 400


def test_theology_blank_q_400(client, auth):
    r = client.get("/v1/theology", params={"q": "   "}, headers=auth)
    assert r.status_code == 400


def test_theology_no_key_401(client):
    r = client.get("/v1/theology", params={"q": "creation"})
    assert r.status_code == 401


def test_theology_sources_no_key_401(client):
    r = client.get("/v1/theology/sources")
    assert r.status_code == 401


# --- Synonyms --------------------------------------------------------------- #


def test_synonym_sources_registered():
    assert set(study.SYNONYM_SOURCES) == set(EXPECTED_SYNONYM_COUNTS)


def test_synonym_counts():
    rows = study._query(
        "SELECT source_id, COUNT(*) AS n FROM synonyms GROUP BY source_id"
    )
    got = {r["source_id"]: r["n"] for r in rows}
    assert got == EXPECTED_SYNONYM_COUNTS


def test_synonym_sources_endpoint(client, auth):
    r = client.get("/v1/synonyms/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    assert by_id["trench_synonyms"]["entries"] == 107
    assert by_id["trench_synonyms"]["rights"] == "Public Domain"
    assert by_id["trench_synonyms"]["rights_basis"]
    assert by_id["trench_synonyms"]["title"]
    assert by_id["trench_synonyms"]["tradition"] == "non-denominational"
    assert by_id["trench_synonyms"]["tradition_label"]


def test_synonyms_lookup_agapao(client, auth):
    r = client.get(
        "/v1/synonyms",
        params={"term": "agapao", "source": "trench_synonyms"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["term"] == "agapao"
    assert len(body["entries"]) == 1
    assert body["entries"][0]["source"]["id"] == "trench_synonyms"
    assert "agapao" in body["entries"][0]["term"].lower()
    assert body["entries"][0]["text"]


def test_synonyms_lookup_case_insensitive(client, auth):
    for variant in ("AGAPAO", " Agapao "):
        r = client.get("/v1/synonyms", params={"term": variant}, headers=auth)
        assert r.status_code == 200, variant
        assert r.json()["entries"], variant


def test_synonyms_unknown_term_404(client, auth):
    r = client.get("/v1/synonyms", params={"term": "ZzxqNotAWord"}, headers=auth)
    assert r.status_code == 404


def test_synonyms_bad_source_400(client, auth):
    r = client.get(
        "/v1/synonyms", params={"term": "agapao", "source": "not_a_source"},
        headers=auth,
    )
    assert r.status_code == 400


def test_synonyms_blank_term_400(client, auth):
    r = client.get("/v1/synonyms", params={"term": "   "}, headers=auth)
    assert r.status_code == 400


def test_synonyms_no_key_401(client):
    r = client.get("/v1/synonyms", params={"term": "agapao"})
    assert r.status_code == 401


def test_synonym_sources_no_key_401(client):
    r = client.get("/v1/synonyms/sources")
    assert r.status_code == 401


# --- Unchanged neighbors: dictionaries still 7, encyclopedias still 35 ----- #


def test_dictionary_sources_eight_no_trench(client, auth):
    # Round 4 (Nov 16, 2026) adds Abbott-Smith as the 8th dictionary
    # source; Trench's Synonyms is still a synonym work, not a
    # dictionary source.
    r = client.get("/v1/dictionary/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 8
    assert "trench_synonyms" not in {s["id"] for s in body}


def test_encyclopedia_sources_still_thirty_five(client, auth):
    r = client.get("/v1/encyclopedia/sources", headers=auth)
    assert r.status_code == 200
    assert len(r.json()) == 35
