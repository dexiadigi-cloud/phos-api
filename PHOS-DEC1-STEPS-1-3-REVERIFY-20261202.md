# Phos Dec 1 steps 1-3 re-verification - Dec 2, 2026

Jeremiah approved Dec 2, 2026. Note read first:
`~/workspace/scripture-desk/PHOS-UPDATE-NOTE-20261201.md` (numbers from
Nov 2, 2026; the DB has moved since). All numbers below were measured
in the live DB or on a live server by me, Dec 2, 2026.

## Measured live DB ground truth

`~/workspace/scripture-desk/data/study.db`, 1.1 GB, modified Nov 21, 2026.

| Table | Rows | Distinct sources |
|---|---|---|
| dictionaries | 146,174 | 8 |
| encyclopedias | 61,420 | 35 per-volume source_ids |
| sources | 100 | - |

Dictionary rows by source (measured): abbott_smith 5,558; easton 3,961;
hitchcock 2,616; isbe 9,349; naves 4,726; smith 4,637; torrey 628;
webster1913 114,699. Total 146,174.

## Step 1 - test_dictionary_counts

No change needed. `api/tests/test_commentaries_dictionaries.py`
`EXPECTED_DICT_COUNTS` already lists all 8 sources including
abbott_smith 5,558 (updated during the Nov 18, 2026 merge/false-row
deletion work; the comment in the file records the 5,131 + 625 - 198
history). `test_dictionary_counts` compares the live DB group-by
against that dict exactly.

Full API suite, `.venv/bin/python -m pytest api/tests -q`:
**430 passed, 0 failed** (3 warnings, all pre-existing deprecation
notices). Up from 384 on Nov 18 - new tests added since (Jewish shelf,
Abbott-Smith merge, and others).

## Step 2 - study.DICTIONARY_SOURCES

No fix needed. `api/study.py` already lists all 8 sources, including
abbott_smith, and `test_dictionary_sources_registered` asserts the
constant matches `EXPECTED_DICT_COUNTS` exactly (passes in the suite
above).

## Step 3 - live-server check

uvicorn on port 8123, test key, live `study.db`, stopped after.
All with `X-API-Key: test-key-phos-m2` unless noted.

| Endpoint | Result |
|---|---|
| GET /health | 200 |
| GET /v1/sources | 200, 100 rows (note said 66 on Nov 2) |
| GET /v1/dictionary/sources | 200, 8 sources, per-source entries match the DB exactly (abbott_smith 5,558; easton 3,961; hitchcock 2,616; isbe 9,349; naves 4,726; smith 4,637; torrey 628; webster1913 114,699) |
| GET /v1/encyclopedia/sources | 200, 35 rows (matches the note) |
| GET /v1/encyclopedia?term=Creed | 200, 3 entries: jewish_encyclopedia_vol4, mcclintock_supp2, mcclintock_vol2 |
| GET /v1/dictionary?term=Aaron | 200, 5 entries (easton, hitchcock, isbe, naves, smith) |
| GET /v1/dictionary?term=Ἀαρών&source=abbott_smith | 200, 1 entry, term `Aapdy`, greek_term Ἀαρών |
| GET /v1/sources with no key | 401 |

Server stopped after; port 8123 confirmed down, no uvicorn process left.

## Verdict

Steps 1-3 are green with no changes made. The Nov 2 items were already
brought current by the Nov 17-18 work (Abbott-Smith merge and false-row
deletion): the test and the constant already expect 8 dictionary
sources, and the live server confirms all three endpoint counts.

## Out of scope (not done)

No GitHub push, no site redeploy, no v23 Flockpath generation change,
no Flockpath bundle swap. Steps 4-6 of the note (Flockpath DB
re-measure, PHOS-USE-IN-PACKS, docs check) not run. No BibleSupport
e-Sword, Catholic Encyclopedia, Thompson 1934, Tyndale 2023, or book
introductions re-offered.
