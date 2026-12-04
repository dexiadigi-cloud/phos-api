"""Tradition labels (Nov 2, 2026): every source carries a tradition,
a human label, and a sensitivity, served by /v1/sources and joined
into the dictionary and encyclopedia source endpoints."""

import study


def test_sources_endpoint_labels(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    body = r.json()
    by_id = {s["id"]: s for s in body}
    # 76 after the direct-10 round; 89 after CCEL-16 (Nov 16, 2026);
    # 93 after Round 4 (Nov 16, 2026); 94 after the Jewish-reference
    # shelf (Rashi on Genesis, Nov 18, 2026); 95 after the OpenBible
    # Geocoding ingest (Viz.Bible Phase 1, Nov 19, 2026); 99 after the
    # STEPBible Phase 2 ingest (Viz.Bible Phase 2, Nov 19, 2026:
    # step_tipnr, step_tehmc, step_tegmc, step_tvtms); 100 after the
    # OpenBible Topical ingest (Viz.Bible Phase 3, Nov 19, 2026:
    # openbible_topical).
    assert len(body) == 100
    assert by_id["gill"]["tradition"] == "baptist"
    assert by_id["gill"]["tradition_label"] == "Baptist (Particular)"
    assert by_id["gill"]["sensitivity"] == "general"
    assert by_id["practice_presence"]["tradition"] == "catholic"
    assert by_id["practice_presence"]["sensitivity"] == "opt-in"
    assert by_id["jewish_encyclopedia_vol1"]["tradition"] == "jewish"
    assert by_id["jewish_encyclopedia_vol1"]["sensitivity"] == "context-only"
    assert by_id["rashi_genesis"]["tradition"] == "jewish"
    assert by_id["rashi_genesis"]["tradition_label"] == (
        "Jewish reference (not Christian doctrinal commentary)")
    assert by_id["rashi_genesis"]["sensitivity"] == "context-only"
    assert by_id["webster1913"]["tradition"] == "secular"
    assert by_id["webster1913"]["sensitivity"] == "secular"
    assert by_id["bcp1662"]["tradition"] == "anglican"
    assert by_id["bcp1662"]["sensitivity"] == "opt-in"
    assert all(s["tradition"] and s["tradition_label"] and s["sensitivity"] for s in body)


def test_dictionary_sources_carry_labels(client, auth):
    r = client.get("/v1/dictionary/sources", headers=auth)
    assert r.status_code == 200
    by_id = {s["id"]: s for s in r.json()}
    assert len(by_id) == 8
    assert by_id["hitchcock"]["tradition"] == "congregational"
    assert by_id["smith"]["tradition"] == "non-denominational"


def test_encyclopedia_sources_carry_labels(client, auth):
    r = client.get("/v1/encyclopedia/sources", headers=auth)
    assert r.status_code == 200
    by_id = {s["id"]: s for s in r.json()}
    assert len(by_id) == 35
    assert by_id["mcclintock_vol4"]["tradition"] == "methodist"
    assert by_id["schaff_herzog_vol4"]["tradition"] == "reformed"
    assert by_id["concise_cyclopedia"]["tradition"] == "congregational"
