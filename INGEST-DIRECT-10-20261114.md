# Direct-10 ingest record — Nov 14, 2026

Ten verified public-domain works ingested into Phos (`data/study.db`),
following the Nov 2 pattern: staging DBs first, backup, merge, verify,
API exposure, full test suite, live-server check. This round is separate
from the Dec 1 update; none of the Dec 1 items were touched.

## Before / after (live DB, verified by the coordinator)

| Table / count | Before | After | Delta |
|---|---|---|---|
| `sources` rows | 66 | 76 | +10 |
| `commentaries` rows | 72,475 | 78,445 | +5,970 |
| `sermons` rows (new table) | — | 2,430 | +2,430 |
| `theology` rows (new table) | — | 142 | +142 |
| `synonyms` rows (new table) | — | 107 | +107 |
| `dictionaries` rows / sources | 140,616 / 7 | unchanged | 0 |
| `encyclopedias` rows / sources | 61,420 / 35 | unchanged | 0 |
| Sources with null tradition | 0 | 0 | 0 |
| Integrity (`PRAGMA integrity_check`) | ok | ok | — |

New `sources` kinds: commentary 8→13, sermon 0→2, theology 0→2,
synonyms 0→1. All other kinds unchanged.

Backup: `data/study.db.bak-20261114` (705,761,280 bytes), sha256 identical
to the pre-merge live DB, integrity ok on both.

## Per-work ingest record

| # | Work (source_id) | Table | Rows | Rights / tradition | Verification |
|---|---|---|---|---|---|
| 1 | Expositor's Greek Testament, Nicoll, 5 vols. (`egt`) | commentaries | 4,349 | PD by age; non-denominational / "Interdenominational evangelical (Nicoll, ed.)" | 24 NT books, 0 empty, 0 bad ranges. Spot: Mt 28:11. See EGT gap below. |
| 2 | Poole, Annotations, 2 vols. (`poole`) | commentaries | 889 | PD by age; presbyterian / "Presbyterian (English nonconformist)" | All 66 books, chapter-level, 0 long-s left. Spot: Gen 1. See Psalms note below. |
| 3 | Simeon, Horae Homileticae, 21 vols. (`simeon`) | sermons | 2,340 | PD by age; anglican / "Anglican (evangelical)" | 65 books, 0 empty/bad rows. Spot: Gen 1:26 "Creation of Man". See edition split below. |
| 4 | Barnes, Notes on Daniel, Isaiah, Job, Psalms, 8 vols. (`barnes_ot`) | commentaries | 270 | PD by age; presbyterian / "Presbyterian (New School)" | Isaiah 66, Job 42, Psalms 150, Daniel 12. Ps 103/110 recovered. Spot: Isa 53:5. |
| 5 | Hodge, Romans 1871 rev., Ephesians 1856, 2 Cor 1860 (`hodge_pauline`) | commentaries | 52 | PD by age; presbyterian / "Presbyterian (Old School, Princeton)" | Romans 33 sections, Ephesians 6, 2 Cor 13. Romans confirmed 1871 revised ed. Spot: Rom 8:28. |
| 6 | Ryle, Expository Thoughts on the Gospels, 7 vols. (`ryle`) | commentaries | 410 | PD by age; anglican / "Anglican (evangelical)" | Matthew 95, Mark 76, Luke 143, John 96. Both Luke vols. parsed. Spot: John 21:18. |
| 7 | M'Cheyne, Sermons, 90 sermons I–XC (`mcheyne`) | sermons | 90 | PD by age; presbyterian / "Presbyterian (Church of Scotland)" | All 90 present, 32 books. Spot: John 14:6. |
| 8 | The Fundamentals, 12 vols. (`fundamentals`) | theology | 102 | PD by age; evangelical / "Evangelical (American fundamentalist, multi-author)" | All 12 vols. confirmed from text (not IA metadata alone). 19 cross-volume duplicate essays kept as separate rows (1917 reprint behavior, not a parse error). |
| 9 | A. A. Hodge, System of Theology + Commentary on the Confession (`aa_hodge`) | theology | 40 | PD by age; presbyterian / "Presbyterian (Old School, Princeton)" | System 5 divisions, Commentary 35 (Intro I–II + Conf. chs. I–XXXIII). Commentary scan is a 1901 reprint of the 1869 text (recorded in rights_basis). |
| 10 | Trench, Synonyms of the NT, 1901 (`trench_synonyms`) | synonyms | 107 | PD by age; anglican / "Anglican (linguistic reference)" | §§ i–cvii complete, no gaps/duplicates. Term = transliterated Greek headwords + English gloss. Spot: "agapao / phileo — love". |

Total new rows: 8,649. Category decision recorded: Trench is a **synonym**
work, not a dictionary source — `DICTIONARY_SOURCES` stays at 7.

## Staging, scripts, merge

- Staging DBs: `data/staging/direct10_<work>.db` (one per work), each with
  the exact live schema; parse scripts `scripts/parse_direct10_<work>.py`
  (stdlib only, re-runnable). Per-category sources tables
  (`sermon_sources`, `theology_sources`, `synonym_sources`) mirror
  `dictionary_sources` and carry the rights_basis verbatim.
- Merge script: `scripts/merge_direct10.py` (refuses if a target source
  already exists; requires the backup; asserts expected row counts;
  verifies counts, integrity, and spot lookups).
- Merge incidents (both fixed in the script, data unaffected):
  1. First run failed at the first `DETACH DATABASE` ("database stg is
     locked") — the `INSERT...SELECT` still held a read lock. Fix: commit
     before detach. The uncommitted data rolled back; the DDL
     (six new tables + three indexes) had auto-committed and was left
     behind empty. The script was patched to `CREATE TABLE/INDEX IF NOT
     EXISTS` and re-run.
  2. Second run inserted all 10 works and passed 8 of 9 spot checks, then
     tripped on the aa_hodge check: it looked for "System of Theology" in
     the `title` column, but that string lives in the `volume` column
     (titles are chapter titles). The check was wrong, not the data — all
     inserts had already committed per work. The check was fixed (volume
     column) and the live DB was verified separately: counts, integrity,
     0 null traditions, all 10 sources present.

## API exposure

- `api/study.py`: `COMMENTARY_SOURCES` now 13 (added egt, poole,
  barnes_ot, hodge_pauline, ryle); new `SERMON_SOURCES`,
  `THEOLOGY_SOURCES`, `SYNONYM_SOURCES`; new `get_sermon_sources()` +
  `sermons_covering()`, `get_theology_sources()` + `lookup_theology()`,
  `get_synonym_sources()` + `lookup_synonyms()`; all three `*_sources`
  functions LEFT JOIN `sources` for tradition labels. Docstring updated.
  `DICTIONARY_SOURCES` untouched (7).
- `api/app.py`: six new endpoints — `GET /v1/sermons/sources`,
  `GET /v1/sermons`, `GET /v1/theology/sources`, `GET /v1/theology`,
  `GET /v1/synonyms/sources`, `GET /v1/synonyms` (400 unknown source,
  401 without key, 404 no match, 400 blank query). "All eight
  commentaries" → "all thirteen commentaries" in all three places.
- `api/openapi.json` regenerated via `gen_openapi.py`; `api/README.md`
  endpoint table updated.
- Tests: `test_sources_labels.py` 66 → 76 sources; new
  `api/tests/test_direct10.py` (41 tests). `test_commentaries_dictionaries.py`
  needed no update (it asserts no total commentary count).
- Full suite (coordinator re-ran independently): **266 passed, 0 failed**
  (Nov 2 baseline 222; +44 = 41 new Direct-10 tests + 3
  `test_sources_labels` tests). No behavior changed for existing sources.
- Live-server check (uvicorn test port 8123, then stopped): `/v1/sources`
  76 rows; `/v1/dictionary/sources` 7; `/v1/encyclopedia/sources` 35;
  `/v1/commentary?ref=Mt 28:11&source=egt` 1 entry; `/v1/sermons?ref=Gen
  1:26&source=simeon` 1 entry; `/v1/sermons/sources` mcheyne 90, simeon
  2340; `/v1/theology?q=criticism&source=fundamentals` 11 entries;
  `/v1/theology/sources` aa_hodge 40, fundamentals 102;
  `/v1/synonyms?term=agapao` 1 entry; `/v1/synonyms/sources`
  trench_synonyms 107; no-key request 401; bad source 400.

## Did not ingest cleanly / deferred (recorded, not blocking)

- **EGT Vol. II is MISSING.** The manifest's "5/5 vols." is wrong on
  contents: `expositorsgree02nico_djvu.txt` is a second scan of Volume IV
  (title page "VOLUME IV"). Only 4 distinct volumes are staged (I, III,
  IV, V). No Acts, Romans, or 1 Corinthians rows exist for EGT. The
  gap is recorded in the `egt` rights_basis. A later round needs a Vol. II
  scan from IA.
- **Poole Psalms is one row (1,150), 1,574,987 chars.** Psalms has no
  "CHAP." headings; per-psalm splitting would mislabel psalms, so the
  single honest row preserves 100% of the content. 118 Poole rows span
  >1 chapter (largest: Revelation 17–22, Judges 1–5, Nehemiah 1–5);
  Proverbs 1:1–13 fragments sit in the Psalms row's tail (scan interleave).
- **Simeon edition split corrected.** The task wording said vols. 1–11
  are the 1819–1820 first edition; verified from the files, vol. 7 is the
  1832–1833 second edition (imprint MDCCCXXXII). The `sources` and
  `sermon_sources` rights_basis use the corrected wording. Discourses
  655–752 (first-ed. vol. 7) and 1222–1415 are not in the staged files;
  discourses 797–896 exist in BOTH editions with different texts (kept as
  separate rows); discs 1462–1465 are skeletons with no body text
  (correctly absent). Rev 22:18–19 appears twice as distinct discourses.
- **Trench § i is partial** (printed p. 1 absent from the OCR; the row is
  the surviving remainder). Body Greek stays OCR-noisy; § lxvi's Contents
  adds "asebeia", which is not a headword in the section text (heading
  followed). § cvii items 6–7 are reconstructions from garbled OCR.
- **Barnes two-column OCR interleave:** Ps 52, Ps 117, Ps 118 rows each
  open with a few lines of the previous psalm's tail; their own psalm's
  material is complete, so the bleed was left as-is.
- **Ryle:** headerless passages fall in the previous row (Mt 8:27,
  Lk 20:1–8); several over-read corrections logged; Mt 18:15-20 accepted
  on verse tiling (chapter numeral unreadable). Lk 1:67–80 has no Notes
  section in the source itself.
- **Fundamentals:** 19 cross-volume duplicate essays kept as separate
  (volume, title) rows — faithful to the 1917 reprint, not a parse error.
- **M'Cheyne:** the unnumbered Communion Address stays inside sermon
  XXVI; John 5:40 preached twice as two different sermons (kept both).

## Exclusions honored

None of the 16 CCEL-sourced works were touched (they wait on CCEL's
reply); Trench's Seven Churches files in the same folder were not read or
ingested. No hymnals, no MacLaren, Owen Hebrews, Abbott-Smith, Princeton
journals, or Baptist catechisms. `scripts/repair_encyc_gaps.py` not
re-run. No push, deploy, or bundle swap. Flockpath bundle v2 /
PHOS-USE-IN-PACKS.md implementation is NOT part of this round.

## What remains

- CCEL reply still owed (16 works wait on it).
- EGT Vol. II gap-fill (IA scan) in a later round.
- Caveated works (MacLaren, Owen, Abbott-Smith, Princeton, Baptist) in
  later rounds.
- Flockpath bundle v2 + in-packs implementation, each step separately
  approved.
- Dec 1 update items are untouched by this round (re-measure the trimmed
  DB with the new tables included; docs count check; optional
  rights_basis date fix).
