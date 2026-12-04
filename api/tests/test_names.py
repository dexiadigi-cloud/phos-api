"""API tests: STEPBible TIPNR proper names (Viz.Bible Phase 2, Nov 19, 2026).

Covers GET /v1/names (by verse and by name), GET /v1/names/sources,
auth, error paths, and the scope rules:
- only the structured part was ingested: name forms, Strong numbers,
  verse references, family links; no prose descriptions are served
- verse references are on KJV versification (psalm-title refs map to
  verse 1, ESV refs remapped per TVTMS)
- every name carries the CC BY 4.0 source and attribution
"""

# --- sources --------------------------------------------------------------- #


def test_names_sources(client, auth):
    r = client.get("/v1/names/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert set(rows) == {"step_tipnr"}
    src = rows["step_tipnr"]
    assert src["rights"] == "CC BY 4.0"
    assert src["attribution"] == (
        "Proper names: STEP Bible (www.STEPBible.org), CC BY 4.0."
    )
    assert src["entries"] == 4237
    assert "5de0a47f35f0fc13dfe1430d104e5db8a4285f9c" in src["rights_basis"]


def test_names_sources_requires_key(client):
    assert client.get("/v1/names/sources").status_code == 401


# --- by verse --------------------------------------------------------------- #


def test_names_by_verse_aaron(client, auth):
    # Exodus 4:14 names Aaron; family links must be structured, not prose.
    r = client.get("/v1/names?verse=Exodus+4:14", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["verse"] == "Exodus 4:14"
    names = {n["name_id"]: n for n in body["names"]}
    assert "Aaron@Exo.4.14-Heb=H0175" in names
    aaron = names["Aaron@Exo.4.14-Heb=H0175"]
    assert aaron["name"] == "Aaron"
    assert aaron["kind"] == "person"
    assert aaron["strong_numbers"] == ["G0002", "H0175"]
    assert "Moses@Exo.2.10-Rev" in aaron["family_links"]["siblings"]
    assert "Miriam@Exo.15.20-Mic" in aaron["family_links"]["siblings"]
    assert "Amram@Exo.6.18-1Ch" in aaron["family_links"]["parents"]
    assert "Jochebed@Exo.6.20-Num" in aaron["family_links"]["parents"]
    assert "Elisheba@Exo.6.23" in aaron["family_links"]["partners"]
    assert "Eleazar@Exo.6.23-Ezr" in aaron["family_links"]["offspring"]
    assert aaron["source"]["id"] == "step_tipnr"
    assert aaron["source"]["rights"] == "CC BY 4.0"
    assert "STEP Bible" in body["rights_note"]


def test_names_by_verse_bethlehem_place(client, auth):
    # Matthew 2:1 names Bethlehem (Judean), with its OpenBible join name.
    r = client.get("/v1/names?verse=Matthew+2:1", headers=auth)
    assert r.status_code == 200
    names = {n["name_id"]: n for n in r.json()["names"]}
    assert "Bethlehem@Gen.35.16-Jhn=H1035G" in names
    beth = names["Bethlehem@Gen.35.16-Jhn=H1035G"]
    assert beth["kind"] == "place"
    assert beth["openbible_name"] == "Bethlehem_1"


def test_names_by_verse_psalm_title(client, auth):
    # Psalm 3:1 carries David in its title (TIPNR Psa.3.0 -> KJV 3:1).
    r = client.get("/v1/names?verse=Psalm+3:1", headers=auth)
    assert r.status_code == 200
    ids = {n["name_id"] for n in r.json()["names"]}
    assert "David@Rut.4.17-Rev=H1732" in ids


def test_names_by_verse_none(client, auth):
    # John 3:16 names no proper noun in the TIPNR data.
    r = client.get("/v1/names?verse=John+3:16", headers=auth)
    assert r.status_code == 404


def test_names_by_verse_bad_ref(client, auth):
    r = client.get("/v1/names?verse=Notabook+1:1", headers=auth)
    assert r.status_code == 400


# --- by name ----------------------------------------------------------------- #


def test_names_by_name(client, auth):
    r = client.get("/v1/names?name=Aaron", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Aaron"
    assert any(
        n["name_id"] == "Aaron@Exo.4.14-Heb=H0175" for n in body["names"]
    )
    assert all(n["source"]["rights"] == "CC BY 4.0" for n in body["names"])


def test_names_by_name_case_insensitive(client, auth):
    r = client.get("/v1/names?name=aaron", headers=auth)
    assert r.status_code == 200
    assert any(
        n["name_id"] == "Aaron@Exo.4.14-Heb=H0175" for n in r.json()["names"]
    )


def test_names_by_name_no_match(client, auth):
    r = client.get("/v1/names?name=Zzxq", headers=auth)
    assert r.status_code == 404


def test_names_have_no_description_text(client, auth):
    # No served name may carry prose description fields: the response
    # model has no description key at all.
    import study

    rows = study._query(
        "SELECT COUNT(*) AS n FROM proper_names "
        "WHERE name_forms LIKE '%Moses'' brother%' "
        "OR family_links LIKE '%first high priest%'"
    )
    assert rows[0]["n"] == 0
    r = client.get("/v1/names?name=Aaron", headers=auth)
    assert r.status_code == 200
    for n in r.json()["names"]:
        assert "description" not in n
        assert "brief" not in n
        assert "article" not in n


# --- parameter errors -------------------------------------------------------- #


def test_names_needs_exactly_one_param(client, auth):
    assert client.get("/v1/names", headers=auth).status_code == 400
    r = client.get("/v1/names?verse=John+3:16&name=Aaron", headers=auth)
    assert r.status_code == 400


def test_names_requires_key(client):
    assert client.get("/v1/names?verse=John+3:16").status_code == 401


# --- sources table ----------------------------------------------------------- #


def test_names_sources_in_all_sources(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    for sid in ("step_tipnr", "step_tehmc", "step_tegmc", "step_tvtms"):
        assert sid in rows
        assert rows[sid]["rights"] == "CC BY 4.0"
    assert rows["step_tipnr"]["kind"] == "proper_names"
    assert rows["step_tehmc"]["kind"] == "morphology"
    assert rows["step_tvtms"]["kind"] == "versification"
