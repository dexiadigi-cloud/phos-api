"""Tests for the Owen Hebrews gap-fill (Nov 17, 2026): Hebrews 6:1-7:28
and 11:1-13:25, the two Goold vols. (XXII, XXIV) that had no IA items,
filled from the Williams 1790 edition (London: T. Pitcher, ed. Edward
Williams, "REVISED AND ABRIDGED", vols. III-IV) — 88 rows, one edition
for both gaps. The 1811 New York reprint was downloaded but NOT used;
the 1980 Baker reprint was NOT used. The gap-fill rows are condensed
Owen (an abridgment), and the edition mix is recorded on the source
row (title, version, rights_basis). The source count stays 93: no new
source was added, the rows were appended to `owen_hebrews`.
"""

import study

GAP_CHAPTER_COUNTS = {6: 6, 7: 15, 11: 32, 12: 20, 13: 15}
GAP_CHAPTER_VERSES = {6: 20, 7: 28, 11: 40, 12: 29, 13: 25}
# Overlap chapters already in from Goold (must be unchanged: no dupes).
OVERLAP_CHAPTER_COUNTS = {5: 12, 8: 8, 9: 28, 10: 34}


def test_round4b_owen_total_count():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews'"
    )
    # 182 Goold rows (Round 4) + 88 Williams 1790 gap-fill rows.
    assert rows[0]["n"] == 270


def test_round4b_gap_chapter_row_counts():
    rows = study._query(
        "SELECT start_chapter AS ch, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND text LIKE 'Hebrews %' "
        "AND start_chapter IN (6,7,11,12,13) GROUP BY start_chapter"
    )
    got = {r["ch"]: r["n"] for r in rows}
    assert got == GAP_CHAPTER_COUNTS


def test_round4b_overlap_chapters_unchanged():
    rows = study._query(
        "SELECT start_chapter AS ch, COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND text LIKE 'Hebrews %' "
        "AND start_chapter IN (5,8,9,10) GROUP BY start_chapter"
    )
    got = {r["ch"]: r["n"] for r in rows}
    assert got == OVERLAP_CHAPTER_COUNTS


def test_round4b_full_verse_coverage_gap_chapters():
    for ch, nverses in GAP_CHAPTER_VERSES.items():
        rows = study._query(
            "SELECT start_verse, end_verse FROM commentaries "
            "WHERE source_id='owen_hebrews' AND start_chapter=?",
            [ch],
        )
        cov = set()
        for r in rows:
            cov.update(range(r["start_verse"], r["end_verse"] + 1))
        assert cov == set(range(1, nverses + 1)), ch


def test_round4b_edition_mix_recorded():
    rows = study._query(
        "SELECT title, version, rights_basis FROM sources "
        "WHERE source_id='owen_hebrews'"
    )
    assert len(rows) == 1
    title, version, basis = rows[0]["title"], rows[0]["version"], rows[0]["rights_basis"]
    assert "Williams 1790 vols. III-IV" in title, title
    assert "Williams 1790" in (version or ""), version
    assert "EDITION MIX" in basis, basis
    assert "REVISED AND ABRIDGED" in basis, basis
    assert "1980 Baker reprint was NOT used" in basis, basis
    assert "condensed Owen" in basis, basis


def test_round4b_gap_rows_carry_williams_header():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND start_chapter IN (6,7,11,12,13)"
    )
    assert rows[0]["n"] == 88
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND start_chapter IN (6,7,11,12,13) "
        "AND text LIKE '%[Williams 1790, Vol. III]%'"
    )
    assert rows[0]["n"] == 21  # Heb 6 (6) + Heb 7 (15)
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND start_chapter IN (6,7,11,12,13) "
        "AND text LIKE '%[Williams 1790, Vol. IV]%'"
    )
    assert rows[0]["n"] == 67  # Heb 11 (32) + Heb 12 (20) + Heb 13 (15)


def test_round4b_no_running_head_leakage():
    # All-caps running-head words must not appear in gap-fill row bodies.
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND start_chapter IN (6,7,11,12,13) "
        "AND (text GLOB '*EPISTLE*' OR text GLOB '*HEBREWS*' "
        "OR text GLOB '*EXPOSITION*')"
    )
    assert rows[0]["n"] == 0


def test_round4b_exercitations_unchanged():
    rows = study._query(
        "SELECT COUNT(*) AS n FROM commentaries "
        "WHERE source_id='owen_hebrews' AND text LIKE 'Exercitation%'"
    )
    assert rows[0]["n"] == 34


def test_round4b_no_new_source_added():
    rows = study._query("SELECT COUNT(*) AS n FROM sources")
    # 93 when the gap-fill landed (Nov 17, 2026): the gap-fill added no
    # new source. 94 now: the +1 is the Jewish-reference shelf
    # (rashi_genesis, Nov 18, 2026), not a second Owen source. 95 now:
    # the +1 is the OpenBible Geocoding ingest (Viz.Bible Phase 1,
    # Nov 19, 2026). 99 now: the +4 is the STEPBible Phase 2 ingest
    # (Viz.Bible Phase 2, Nov 19, 2026: step_tipnr, step_tehmc,
    # step_tegmc, step_tvtms). 100 now: the +1 is the OpenBible
    # Topical ingest (Viz.Bible Phase 3, Nov 19, 2026:
    # openbible_topical).
    assert rows[0]["n"] == 100
    rows = study._query(
        "SELECT COUNT(*) AS n FROM sources WHERE source_id LIKE 'owen%'")
    assert rows[0]["n"] == 1


def _norm(text):
    # The Williams OCR text has irregular double-spacing; collapse
    # whitespace before matching so the assertions test content, not
    # the scan's spacing.
    return " ".join(text.split())


def _williams_row_present(client, auth, ref):
    r = client.get(
        "/v1/commentary",
        params={"ref": ref, "source": "owen_hebrews"},
        headers=auth,
    )
    assert r.status_code == 200
    body = r.json()
    assert body
    assert any("Williams 1790" in c["text"] for c in body), ref
    return body


def test_commentary_endpoint_owen_hebrews_6_4(client, auth):
    body = _williams_row_present(client, auth, "Hebrews 6:4")
    assert any("for it is impossible for those who were once" in _norm(c["text"])
               for c in body)


def test_commentary_endpoint_owen_hebrews_7_1(client, auth):
    _williams_row_present(client, auth, "Hebrews 7:1")


def test_commentary_endpoint_owen_hebrews_11_1(client, auth):
    body = _williams_row_present(client, auth, "Hebrews 11:1")
    assert any("faith is the substance of things hoped for" in _norm(c["text"])
               for c in body)


def test_commentary_endpoint_owen_hebrews_12_1(client, auth):
    _williams_row_present(client, auth, "Hebrews 12:1")


def test_commentary_endpoint_owen_hebrews_13_22(client, auth):
    body = _williams_row_present(client, auth, "Hebrews 13:22")
    assert any("I BESEECH YOU, BRETHREN, SUFFER THE WORD" in _norm(c["text"])
               for c in body)
