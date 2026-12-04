"""API tests: OpenBible Geocoding places (Viz.Bible Phase 1, Nov 19, 2026).

Covers GET /v1/places (by verse and by name), GET /v1/places/sources,
auth, error paths, and the attribution / null-coordinate rules:
- coordinates are present only for high/medium confidence places
- low-confidence places return null coordinates, never a guessed point
- every place carries the CC BY 4.0 source and attribution
"""

# --- sources --------------------------------------------------------------- #


def test_places_sources(client, auth):
    r = client.get("/v1/places/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert set(rows) == {"openbible_geo"}
    src = rows["openbible_geo"]
    assert src["rights"] == "CC BY 4.0"
    assert src["attribution"] == (
        "Place data courtesy of OpenBible.info, licensed under CC BY 4.0."
    )
    assert src["entries"] == 1342
    assert "7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f" in src["rights_basis"]


def test_places_sources_requires_key(client):
    assert client.get("/v1/places/sources").status_code == 401


# --- by verse --------------------------------------------------------------- #


def test_places_by_verse_jerusalem(client, auth):
    # Acts 2:5 names Jerusalem; it must be high confidence with coordinates.
    r = client.get("/v1/places?verse=Acts+2:5", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["verse"] == "Acts 2:5"
    names = {p["name"] for p in body["places"]}
    assert "Jerusalem" in names
    jer = next(p for p in body["places"] if p["name"] == "Jerusalem")
    assert jer["confidence"] == "high"
    assert jer["score"] == 1000
    assert jer["latitude"] == 31.776667
    assert jer["longitude"] == 35.234167
    assert jer["modern_name"] == "Jerusalem"
    assert jer["source"]["id"] == "openbible_geo"
    assert jer["source"]["rights"] == "CC BY 4.0"
    assert "OpenBible.info" in body["rights_note"]


def test_places_by_verse_bethlehem(client, auth):
    # Matthew 2:1 names Bethlehem 1 (the Judean Bethlehem).
    r = client.get("/v1/places?verse=Matthew+2:1", headers=auth)
    assert r.status_code == 200
    names = {p["name"] for p in r.json()["places"]}
    assert "Bethlehem 1" in names
    beth = next(p for p in r.json()["places"] if p["name"] == "Bethlehem 1")
    assert beth["modern_name"] == "Bethlehem"
    assert beth["confidence"] == "high"


def test_places_by_verse_none(client, auth):
    # John 3:16 names no place in the OpenBible data.
    r = client.get("/v1/places?verse=John+3:16", headers=auth)
    assert r.status_code == 404


def test_places_by_verse_bad_ref(client, auth):
    r = client.get("/v1/places?verse=Notabook+1:1", headers=auth)
    assert r.status_code == 400


# --- by name ----------------------------------------------------------------- #


def test_places_by_name(client, auth):
    r = client.get("/v1/places?name=Jerusalem", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Jerusalem"
    assert any(p["name"] == "Jerusalem" for p in body["places"])
    assert all(p["source"]["rights"] == "CC BY 4.0" for p in body["places"])


def test_places_by_name_case_insensitive(client, auth):
    r = client.get("/v1/places?name=jerusalem", headers=auth)
    assert r.status_code == 200
    assert any(p["name"] == "Jerusalem" for p in r.json()["places"])


def test_places_by_name_no_match(client, auth):
    r = client.get("/v1/places?name=Zzxq", headers=auth)
    assert r.status_code == 404


def test_places_by_name_low_confidence_has_no_coords(client, auth):
    # Bether 1: best score -87, confidence low, coordinates must be null.
    r = client.get("/v1/places?name=Bether+1", headers=auth)
    assert r.status_code == 200
    row = next(p for p in r.json()["places"] if p["name"] == "Bether 1")
    assert row["confidence"] == "low"
    assert row["score"] == -87
    assert row["latitude"] is None
    assert row["longitude"] is None
    assert row["modern_name"] == "Khirbet al Yahud"


def test_places_low_confidence_never_has_coords(client, auth):
    # Every low-confidence place in the table must have null coordinates.
    import study

    rows = study._query(
        "SELECT COUNT(*) AS n FROM places "
        "WHERE confidence='low' AND latitude IS NOT NULL"
    )
    assert rows[0]["n"] == 0


# --- parameter errors -------------------------------------------------------- #


def test_places_needs_exactly_one_param(client, auth):
    assert client.get("/v1/places", headers=auth).status_code == 400
    r = client.get("/v1/places?verse=John+3:16&name=Jerusalem", headers=auth)
    assert r.status_code == 400


def test_places_requires_key(client):
    assert client.get("/v1/places?verse=John+3:16").status_code == 401


# --- sources table ----------------------------------------------------------- #


def test_places_source_in_all_sources(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert "openbible_geo" in rows
    assert rows["openbible_geo"]["kind"] == "places"
    assert rows["openbible_geo"]["rights"] == "CC BY 4.0"
