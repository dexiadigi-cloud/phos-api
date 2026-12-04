# Phos Dec 1 steps 4 and 6 - Dec 2, 2026

Jeremiah approved Dec 2, 2026. Note read first:
`~/workspace/scripture-desk/PHOS-UPDATE-NOTE-20261201.md`.
Step 5 (PHOS-USE-IN-PACKS.md implementation) was NOT in scope and
nothing in it was implemented. No bundle swap was done. No GitHub
push, no site redeploy, no v23 Flockpath generation change.

## Step 4 - Re-measured trimmed Flockpath database

### How the trimmed bundle is built

`~/workspace/flockpath/mac-package/build-phos-db.py` copies exactly
14 tables from the live `study.db` (with schema and indexes, then
VACUUM): sources, crossrefs, commentaries, interlinear_words,
lexicon, devotionals, dictionaries, places, place_verses,
proper_names, proper_name_verses, morphology_codes_hebrew,
morphology_codes_greek, topics_openbible. Commentaries and sources
are copied with `WHERE source_id != 'rashi_genesis'` (Rashi on
Genesis is excluded from every Flockpath bundle by Jeremiah's
Nov 18 decision). The app reads the result as `data/phos.db`.

Note: the 14-table set does NOT include encyclopedias (61,420 rows),
sermons (6,086), fathers (18,528), creeds (769), theology (255),
synonyms (107), liturgy (703), or strongs. Those live in the Phos
API database only and are not in any Flockpath bundle. The
dictionary and encyclopedia additions the note worried about land
differently: dictionaries ARE in the trimmed bundle (and grew);
encyclopedias are NOT in it at all.

### Fresh trimmed build from the current live DB

Built Dec 2, 2026 with `build-phos-db.py` from live `study.db`
(1,163,186,176 bytes, modified Nov 21, 2026) into workspace
scratch `~/workspace/phos-dec1-scratch/phos-fresh.db`.

Build note: the build process was cut off by a VM/runtime restart
while in its final verification phase (row-count checks), after
VACUUM had finished. The artifact was verified by hand instead:
`PRAGMA integrity_check` returns ok, all 14 table counts match
live-minus-Rashi exactly, and a row-for-row SHA-256 digest of
every table matches the working-copy `data/phos.db` (see below).
No re-run was needed.

Fresh trimmed DB: **638,066,688 bytes (608.6 MiB)**, 155,778 pages
x 4096, freelist 0, integrity ok. The old figures are retired:
398 MB (6 tables, pre-dictionary/encyclopedia) and the note's
~706 MB live-DB figure (the live DB is now 1,163 MB).

| Table | Rows | Table + indexes, bytes |
|---|---|---|
| commentaries | 101,106 | 392,073,216 (~374 MiB) |
| dictionaries | 146,174 | 79,937,536 (~76 MiB) |
| interlinear_words | 447,748 | 75,280,384 (~72 MiB) |
| crossrefs | 573,192 | 53,563,392 (~51 MiB) |
| lexicon | 55,685 | 26,165,248 (~25 MiB) |
| devotionals | 2,330 | 4,349,952 (~4.1 MiB) |
| proper_name_verses | 31,482 | 3,538,944 |
| proper_names | 4,237 | 1,187,840 |
| place_verses | 7,600 | 569,344 |
| morphology_codes_greek | 1,730 | 540,672 |
| morphology_codes_hebrew | 1,013 | 446,464 |
| places | 1,342 | 184,320 |
| topics_openbible | 1,112 | 151,552 |
| sources | 99 | 65,536 |

Per-table bytes are `dbstat` sums (table pages + its indexes).
All 14 counts were checked against the live DB: every table
equals live exactly except commentaries (102,133 live - 1,027
rashi_genesis = 101,106) and sources (100 live - rashi = 99).

### Fresh build vs the working-copy data/phos.db (Nov 21)

The working copy `~/workspace/flockpath/data/phos.db`
(638,066,688 bytes, Nov 21, 2026) is **logically identical** to
the fresh build: row-for-row SHA-256 digests match on all 14
tables. It differs at the byte level (different md5, ~606M of
~638M bytes differ) because the two files have different physical
page layout from separate build runs - same rows, different
arrangement on disk. Content is the same; the file is not
byte-identical. No action needed; this is expected for two
separate builds of the same content.

### Fresh build vs the bundle shipped in v59

The v59 update zip carries no database (0 .db files), so the
bundle in effect after a v59 install is the v58 bundle:
`phos.db` (631,164,928 bytes, built Nov 17, 2026 18:35) inside
`flockpath-update-mac-test-20261214.zip`. It has 7 tables only
and 93 sources. Comparison is by row-for-row SHA-256 digest
on the 7 shared tables, plus per-source counts.

**They do NOT match - and the differences are exactly the
Nov 17-21 changes, nothing else:**

1. **7 new tables in the fresh build** (Viz.Bible rebuild,
   Nov 19): places (1,342), place_verses (7,600),
   proper_names (4,237), proper_name_verses (31,482),
   morphology_codes_hebrew (1,013), morphology_codes_greek
   (1,730), topics_openbible (1,112). The v58 bundle has none
   of these.
2. **6 new sources, none removed (93 -> 99):**
   openbible_geo, openbible_topical, step_tegmc, step_tehmc,
   step_tipnr, step_tvtms (all Viz.Bible sources).
3. **Dictionaries: abbott_smith 5,131 -> 5,558 (+427)** - the
   Nov 18 merge (625 recovered entries) minus the Nov 18
   false-row deletion (198). Every other dictionary source
   is byte-identical to v58.
4. **Commentaries: wesley_notes +14, egt -2 (net +12,
   101,094 -> 101,106).** The +14 are the Wesley Notes
   2 Samuel 24 fill (14 rows, 0 in v58). The -2 is the Nov 18
   EGT "Vv." rekey regrouping in Luke. 1 Cor 13 proves the
   fix: v58 keys the "Vv. 4-7" text at (13,8) with no (13,4)
   row; the fresh build keys it at (13,4)-(13,8).
5. **Identical (SHA-256 match):** crossrefs (573,192),
   interlinear_words (447,748), lexicon (55,685),
   devotionals (2,330).
6. **Rashi: absent from both** (0 rows), as designed.

**Swap status: NOT swapped.** The fresh 638 MB trimmed DB sits
in scratch (`~/workspace/phos-dec1-scratch/phos-fresh.db`) only.
Swapping it into a Mac package needs Jeremiah's separate
approval. If approved, the swap also needs the usual
package-verify (bundle outputs diffed against the full DB,
which is what this report is) and a regression run.

## Step 6 - Docs source-count check

Checked: `README.md`, `api/README.md`, and all of
`docs/public/` (api-reference.md, coverage-and-availability.md,
examples.md, privacy-policy.md, sources-and-attribution.md,
terms-of-service.md), plus a tree-wide grep for stale figures
(18,664; 140,616; 72,475/72,493; 66/93 sources; 7 dictionary
sources).

### Fixed

`docs/public/coverage-and-availability.md` (the only live doc
with stale counts). All figures re-read from the live DB
Dec 2, 2026; every table below sums to its heading total.

- Header: now says Bible translation counts are as of
  2026-09-20 (scripture.db, NOT re-verified) and study
  resource counts were re-read 2026-12-02.
- Commentaries: 72,493 -> **102,133 entries**, 19 sources.
  Added Wesley's Notes 17,886 (whole Bible), Expositor's
  Greek Testament 5,810 (NT), MacLaren 1,559 (61 books;
  no Song of Solomon, Joel, Obadiah, Nahum, Lamentations),
  Expositor's Bible 1,418 (discourses, whole Bible), Rashi
  on Genesis 1,027 (Genesis only; labeled Jewish reference,
  not Christian doctrinal commentary), Poole 889 (selected
  passages, whole Bible), Ryle 410 (four Gospels), Barnes OT
  270 (Job, Psalms, Isaiah, Daniel), Owen on Hebrews 270,
  Trench Seven Churches 67 (Revelation 2-3), Hodge 52
  (Romans, 2 Corinthians, Ephesians). Barnes split into NT
  7,354 and OT-partial 270 rows. Book coverage per source
  was measured from the live DB, not assumed.
- Dictionaries: 18,664 entries (15,499 distinct terms) ->
  **146,174 entries (121,763 distinct terms)**, 8 sources.
  Added Webster's 1913 114,699, Abbott-Smith 5,558,
  Smith 4,637, Hitchcock 2,616.
- Encyclopedias: **new section, 61,420 entries across 35
  per-volume source_ids** - McClintock & Strong 35,189
  (12 vols), Jewish Encyclopedia 13,949 (12 vols),
  Schaff-Herzog 8,467 (10 vols), Concise Cyclopedia 3,815.
- Devotionals: 1,964 -> **2,330 entries**; added Spurgeon,
  Faith's Checkbook, 366.
- Unchanged and confirmed still correct: lexicon 55,685,
  interlinear 447,748, cross-references 573,192, liturgy 703.

### Checked, no fix needed

- `README.md`, `api/README.md`: no counts quoted.
- `docs/public/sources-and-attribution.md`: the 573,192
  cross-reference figure is still correct.
- `docs/public/api-reference.md`, `examples.md`,
  `privacy-policy.md`, `terms-of-service.md`: no stale counts.

### Deliberately left alone

- `BUILD_LOG.md` and `verification/v2/commentaries-dictionaries-report.md`:
  historical records quoting the counts as of their dates, not
  live source lists. Editing them would falsify the record.
- `INGEST-DIRECT-10-20261114.md`, `INGEST-ROUND4-20261116.md`:
  dated ingest reports, correct for their dates.
- `PHOS-UPDATE-NOTE-20261201.md` and
  `PHOS-PENDING-ADDITIONS.md`: the note itself quotes the old
  counts as the thing step 6 had to fix.

## Out of scope (not done)

No PHOS-USE-IN-PACKS.md step was implemented. No bundle swap.
No GitHub push, no site redeploy, no v23 Flockpath generation
change. No BibleSupport e-Sword, Catholic Encyclopedia,
Thompson 1934, Tyndale 2023, or book introductions re-offered.
