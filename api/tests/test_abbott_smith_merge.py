"""Tests for the Abbott-Smith Greek merge (Nov 18, 2026).

Jeremiah approved the merge Nov 18 ("Yes, merge now", decision 1).
What merged (see ABBOTT-SMITH-MERGE-20261118.md):
  - Nullable dictionaries.greek_term / greek_term_norm / greek_confidence;
    garbled `term` untouched as the stable key.
  - Greek filled for 3,833 old real rows (full-run mapping verdicts
    aligned / recovered / corrected, minus the 47 false rows' pairings).
  - 625 recovered rows added as NEW rows (garbled term as key, English
    from the djvu re-parse, Greek from unused-segment pairings, bands
    strong 341 / middling 140 / weak 141, + 1 manual + 2 djvu-derived).
  - The 1,100 old real rows (691 uncertain + 409 missing) keep NULL.
  - The 198 false rows were deleted Nov 18, 2026 (Jeremiah approved,
    decision 2); abbott_smith is now 5,558 rows, Greek still 4,459.

Four eye-verified corrections applied at merge time (scans PDF 119 and
443), so the live counts differ from the proposal by +1 filled row:
  - id 141671 'Seiypa': mapping said δειγματίζω (stolen segment);
    true headword is δεῖγμα (scan p. 99).
  - id 144986 'oup-pwvéw': mapping said συμφωνία (stolen segment);
    true headword is συμ-φωνέω (scan p. 423).
  - id 146279 'cup-pdvysts': re-parse §3.4 said συμφωνία; true
    headword is συμ-φώνησις ("-εως, ἡ (< συμφωνέω), concord,
    agreement", scan p. 423).
  - id 144987 'cundevin': was NULL; true headword is συμφωνία
    (its segment was the one stolen by oup-pwvéw; scan p. 423).
Live counts after those corrections: abbott_smith 5,756, Greek 4,459,
NULL 1,297, old rows filled 3,834. The 198 false rows were then deleted
Nov 18, 2026 (Jeremiah approved, decision 2): 5,558 rows, Greek 4,459,
NULL 1,099.
"""

import json
from pathlib import Path

import study

BASE = Path(__file__).resolve().parent.parent.parent
STAGING = BASE / "data/staging"


def _abbott_count(where=""):
    rows = study._query(
        "SELECT COUNT(*) AS n FROM dictionaries "
        f"WHERE source_id='abbott_smith' {where}"
    )
    return rows[0]["n"]


def test_abbott_merge_totals():
    # Nov 18, 2026 false-row deletion (Jeremiah approved): 5,756 - 198
    # false rows = 5,558; Greek count unchanged (all 198 had NULL Greek).
    assert _abbott_count() == 5558
    assert _abbott_count("AND greek_term IS NOT NULL") == 4459
    assert _abbott_count("AND greek_term IS NULL") == 1099


def test_abbott_merge_old_filled_matches_mapping_plus_correction():
    """Old rows filled = mapping clean set (3,833) + 1 (cundevin)."""
    mapping = json.load(
        open(STAGING / "abbott_smith_full_run/mapping.json")
    )["mapping"]
    false_ids = set(
        json.load(
            open(STAGING / "abbott_smith_reparse/false_entry_ids_final.json")
        )
    )
    clean = {
        m["db_id"]
        for m in mapping
        if m["verdict"] in ("aligned", "recovered", "corrected")
        and m["db_id"] not in false_ids
    }
    assert len(clean) == 3833
    # Old ids are the pre-merge range (new rows start above 145747).
    assert _abbott_count(
        "AND greek_term IS NOT NULL AND id <= 145747"
    ) == len(clean) + 1  # +1: cundevin, corrected at merge time
    # Old real rows still without Greek: 1,100 - 1 (cundevin).
    assert _abbott_count(
        "AND greek_term IS NULL AND id <= 145747 "
        "AND id NOT IN (SELECT id FROM dictionaries "
        "WHERE source_id='abbott_smith' AND id IN (%s))"
        % ",".join(str(i) for i in sorted(false_ids))
    ) == 1099


def test_abbott_false_rows_deleted():
    """The 198 false rows were deleted Nov 18, 2026 (Jeremiah approved,
    decision 2). None of the 198 ids may remain in the live DB."""
    false_ids = json.load(
        open(STAGING / "abbott_smith_reparse/false_entry_ids_final.json")
    )
    assert len(false_ids) == 198
    rows = study._query(
        "SELECT COUNT(*) AS n FROM dictionaries "
        "WHERE source_id='abbott_smith' AND id IN (%s)"
        % ",".join(str(i) for i in false_ids)
    )
    assert rows[0]["n"] == 0


def test_abbott_merge_confidence_bands():
    rows = study._query(
        "SELECT greek_confidence, COUNT(*) AS n FROM dictionaries "
        "WHERE source_id='abbott_smith' GROUP BY greek_confidence"
    )
    got = {r["greek_confidence"]: r["n"] for r in rows}
    assert got["clean"] == 3831  # 3,833 - 2 corrected old rows
    assert got["corrected"] == 3  # δεῖγμα, συμ-φωνέω, συμφωνία
    assert got["strong"] == 341
    assert got["middling"] == 140
    # 141 weak - 1 (cup-pdvysts, corrected to djvu-derived συμφωνησις)
    assert got["weak"] == 140
    assert got["manual"] == 1  # πιάζω
    # 2 manual djvu-derived + 1 corrected (συμ-φώνησις)
    assert got["djvu-derived"] == 3
    # 1,297 NULL at merge - 198 false rows deleted Nov 18, 2026
    assert got[None] == 1099


def test_abbott_smith_still_absent_from_lexicon():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM lexicon WHERE source_id='abbott_smith'"
    )
    assert rows[0]["n"] == 0


def test_dictionary_greek_lookup_exact(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "Ἀαρών", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["entries"]) == 1
    entry = body["entries"][0]
    assert entry["term"] == "Aapdy"
    assert entry["greek_term"] == "Ἀαρών"
    assert "Aaron" in entry["text"]


def test_dictionary_greek_lookup_case_insensitive(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "ἀαρών", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["greek_term"] == "Ἀαρών"


def test_dictionary_greek_lookup_accent_insensitive(client, auth):
    # No accents, capital Alpha: still finds Ἀαρών.
    r = client.get(
        "/v1/dictionary",
        params={"term": "Ααρων", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["greek_term"] == "Ἀαρών"
    # Unaccented συμφωνια finds the συμφωνία row (cundevin), not the
    # συμφωνέω / συμφωνησις rows.
    r = client.get(
        "/v1/dictionary",
        params={"term": "συμφωνια", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    terms = {e["term"] for e in r.json()["entries"]}
    assert terms == {"cundevin"}


def test_dictionary_garbled_lookup_still_works(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "Aapdy", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["greek_term"] == "Ἀαρών"


def test_dictionary_greek_lookup_recovered_row(client, auth):
    # Strong-band recovered row: ἀγαθοεργέω (garbled dyaboepyéw).
    r = client.get(
        "/v1/dictionary",
        params={"term": "ἀγαθοεργέω", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["term"] == "dyaboepyéw"
    # Weak-band recovered row still returns its Greek.
    r = client.get(
        "/v1/dictionary",
        params={"term": "ἄγναφος", "source": "abbott_smith"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["term"] == "dytacpds"


def test_dictionary_greek_lookup_corrected_rows(client, auth):
    cases = {
        "δεῖγμα": "Seiypa",
        "συμ-φωνέω": "oup-pwvéw",
        "συμ-φώνησις": "cup-pdvysts",
        "συμφωνία": "cundevin",
    }
    for greek, term in cases.items():
        r = client.get(
            "/v1/dictionary",
            params={"term": greek, "source": "abbott_smith"},
            headers=auth,
        )
        assert r.status_code == 200, greek
        terms = {e["term"] for e in r.json()["entries"]}
        assert term in terms, (greek, terms)


def test_dictionary_greek_term_null_for_other_sources(client, auth):
    r = client.get(
        "/v1/dictionary",
        params={"term": "Aaron", "source": "easton"},
        headers=auth,
    )
    assert r.status_code == 200
    assert r.json()["entries"][0]["greek_term"] is None


def test_dictionary_sources_count_after_merge(client, auth):
    r = client.get("/v1/dictionary/sources", headers=auth)
    assert r.status_code == 200
    by_id = {s["id"]: s for s in r.json()}
    assert by_id["abbott_smith"]["entries"] == 5558
