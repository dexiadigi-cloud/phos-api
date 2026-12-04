"""API tests: morphology code glosses (Viz.Bible Phase 2, Nov 19, 2026).

TEHMC / TEGMC expansions are served as a plain-words `morphology_gloss`
on the existing interlinear endpoints (/v1/interlinear and the key
words of /v1/verse-study). No new endpoint.
"""

import study


def test_morphology_gloss_greek_verb(client, auth):
    # John 3:16: ἠγάπησεν is V-AAI-3S.
    r = client.get("/v1/interlinear/John/3/16", headers=auth)
    assert r.status_code == 200
    words = {w["word"]: w for w in r.json()["words"]}
    loved = next(w for w in r.json()["words"] if w["strongs"] == "G0025")
    assert loved["morphology"] == "V-AAI-3S"
    assert loved["morphology_gloss"] == (
        "Verb Aorist Active Indicative 3rd Singular"
    )


def test_morphology_gloss_greek_prep(client, auth):
    r = client.get("/v1/interlinear/John/3/16", headers=auth)
    assert r.status_code == 200
    preps = [w for w in r.json()["words"] if w["morphology"] == "PREP"]
    assert preps
    assert all(w["morphology_gloss"] == "Preposition" for w in preps)


def test_morphology_gloss_hebrew_noun(client, auth):
    # Genesis 1:1: אֱלֹהִים is HNcmpa (noun, common, masculine,
    # plural, absolute).
    r = client.get("/v1/interlinear/Genesis/1/1", headers=auth)
    assert r.status_code == 200
    nouns = [w for w in r.json()["words"] if w["morphology"] == "HNcmpa"]
    assert nouns
    assert nouns[0]["morphology_gloss"] == (
        "Noun (Plural Masculine, Absolute)"
    )


def test_morphology_gloss_combined_code(client, auth):
    # Combined prefix+stem codes gloss every segment: Hc/Vqw3ms is a
    # consecutive conjunction + a verb form.
    full, brief = study.get_morphology_maps("OT")
    gloss = study.gloss_morphology("Hc/Vqw3ms", full, brief, "OT")
    assert gloss is not None
    assert gloss.startswith("Consecutive Conjunction + ")
    assert "Verb" in gloss


def test_morphology_gloss_all_live_codes(client, auth):
    # Every distinct morphology code in the live interlinear table
    # glosses in full (verified at ingest time; re-checked live here).
    rows = study._query(
        "SELECT DISTINCT morphology, testament FROM interlinear_words "
        "WHERE morphology IS NOT NULL AND morphology <> ''"
    )
    assert len(rows) == 4247
    for testament in ("OT", "NT"):
        full, brief = study.get_morphology_maps(testament)
        for row in rows:
            if row["testament"] != testament:
                continue
            gloss = study.gloss_morphology(
                row["morphology"], full, brief, testament
            )
            assert gloss, row["morphology"]


def test_morphology_gloss_on_verse_study_key_words(client, auth):
    r = client.get("/v1/verse-study/John/3/16", headers=auth)
    assert r.status_code == 200
    key_words = r.json()["key_words"]
    assert key_words
    loved = next(w for w in key_words if w["strongs"] == "G25")
    assert loved["morphology"] == "V-AAI-3S"
    assert loved["morphology_gloss"] == (
        "Verb Aorist Active Indicative 3rd Singular"
    )
