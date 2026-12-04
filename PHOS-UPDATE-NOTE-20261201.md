# Phos update note - December 1, 2026

Reminder set by Jeremiah on Nov 2, 2026: on Dec 1, 2026, update Phos with
the new verified resources. This note says exactly where those resources
live and what the update must include. Read this file first when the
reminder fires. Do NOT push to GitHub, redeploy a live site, change v23
generation, or swap the Flockpath bundled database without Jeremiah's
go-ahead on that step.

## What is already in the database (verified Nov 2, 2026)

Live database: `~/workspace/scripture-desk/data/study.db` (integrity ok).

New resources, all verified and merged:
- Dictionaries, 140,616 rows across 7 sources: easton, hitchcock, isbe,
  naves, smith, torrey, webster1913. (Was 18,664 across 4 before Nov 2.)
- Encyclopedias, 61,420 rows across 35 per-volume source_ids, 4 works:
  concise_cyclopedia, jewish_encyclopedia, mcclintock, schaff_herzog.
  Transcription pass closed every leftover gap (Creed proven truncated in
  print itself; Athenagoras, Waldensian Aid Society, EDDY Mary Baker,
  Jochanan Ben-Zachai added; Moon and Patronage bibliographies completed;
  ISST, IWM, IMS, and the mashed Jerusalem row removed).

Older resources, already in the database and untouched by the Nov 2 work:
- Commentaries 72,475; cross-references 573,192; devotionals 1,964;
  lexicon 55,685; interlinear words 447,748; liturgy 703.

API exposure, already built Nov 2, 2026 (verified by test client, not yet
by a live server check):
- `api/study.py`: `get_encyclopedia_sources()` (35 rows, work derived from
  source_id), `lookup_encyclopedia(term, source)`; dictionary lookup serves
  all 7 sources.
- `api/app.py`: GET /v1/encyclopedia/sources and GET /v1/encyclopedia
  (key auth, 400 unknown source, 404 no hit).
- `api/openapi.json`: regenerated Nov 2, 2026, includes both routes.

## Where to find everything

- Live DB: `~/workspace/scripture-desk/data/study.db`
- Backups (in `data/`): `study.db.bak-dicts-batch2-20261102`,
  `study.db.bak-encyc-batch1-20261102`,
  `study.db.bak-encyc-batch2-20261102` (514,023,424 bytes, pre-merge),
  `study.db.bak-encyc-repair-20261102` (705,527,808 bytes, pre-repair),
  `study.db.bak-encyc-transcribe-20261102` (705,740,800 bytes),
  `study.db.bak-encyc-transcribe2-20261102` (705,761,280 bytes),
  `study.db.bak-encyc-transcribe3-20261102` (705,761,280 bytes).
- Staging DBs: `data/staging/dict_*.db` (Smith, Hitchcock, Webster),
  `data/staging/encyc_*.db` (per-volume encyclopedia staging),
  `data/staging/fixed/` (fixed copies used for the merge).
- Raw downloads: `data/raw_v2/` - Smith.zip, Hitchcock.zip,
  Webster1913.zip (SWORD modules, all Public Domain in their .conf);
  `data/raw_v2/schaff_herzog_scan/`, `data/raw_v2/mcclintock/`,
  `data/raw_v2/jewish_encyclopedia/`, `data/raw_v2/concise_cyclopedia/`;
  verification texts in `data/raw_v2/verification/` (JE guide djvu.txt,
  CCEL Schaff-Herzog Vol XIII index).
- Ingest/merge/fix scripts (`scripts/`): `ingest_dicts_batch2.py`,
  `merge_dicts_batch2.py`, `merge_encyc_batch1.py`,
  `merge_encyc_batch2.py`, `fix_mcclintock.py`, `repair_encyc_gaps.py`
  (one-shot, do NOT re-run against the repaired DB),
  `apply_transcriptions.py`, `apply_transcriptions2.py`,
  `apply_transcriptions3.py`.
- Verification docs: `ENCYC-GAP-CLOSURE-REPORT-20261102.md`,
  `scripts/repair_encyc_gaps.log`, and the Nov 2, 2026 conversation
  (HathiTrust transcription reports for Creed, Athenagoras, Waldensian
  Aid, Moon, Patronage, Year The Church, Eddy, Jo'bab entry 5,
  Jochanan Ben-Zachai).
- Flockpath side: `~/workspace/flockpath/PHOS-USE-IN-PACKS.md`
  (plan, NOT implemented), `~/workspace/flockpath/scripts/phos_context.py`
  (docstring fixed Nov 2 to say bundled, not API), Flockpath roadmap
  step 5 (Phos bundling, queued).

## What the Dec 1 update must include

DONE EARLY, Nov 2, 2026 (denomination track build, Jeremiah
approved): items 1-3 below are complete and verified, and the
tradition-labels work is done too. Do NOT redo them Dec 1;
verify they are still green instead.
- Tradition labels: all 66 `sources` rows carry tradition,
  tradition_label, sensitivity (script
  `scripts/add_tradition_labels.py`, backup
  `data/study.db.bak-tradition-labels-20261102`, integrity ok).
  New endpoint GET /v1/sources (66 rows), labels joined into
  GET /v1/dictionary/sources (7) and GET /v1/encyclopedia/sources
  (35), openapi.json regenerated, new tests
  `api/tests/test_sources_labels.py` (3 passed).
- Item 1: `test_dictionary_counts` now expects 7 sources and
  passes. Item 2: `study.DICTIONARY_SOURCES` now lists all 7.
  Item 3: live-server check DONE Nov 2 (uvicorn on a test port):
  /v1/sources 66 rows, /v1/dictionary/sources 7,
  /v1/encyclopedia/sources 35, no-key request 401. Full suite
  Nov 2: 222 passed.
- Full API suite Nov 2, 2026: 222 passed (was 78 passed + 1
  failed before the dictionary fix).

REMAINING for Dec 1:
3. (Done above; re-verify live on Dec 1, do not re-derive.)
4. Re-measure the trimmed Flockpath database. The old 398 MB figure
4. Re-measure the trimmed Flockpath database. The old 398 MB figure
   predates the dictionary and encyclopedia additions (live DB is now
   about 706 MB) and covered only 6 tables. Re-measure with the new
   tables included, and confirm bundle output is still identical, before
   any bundling swap. The swap itself needs Jeremiah's approval.
5. PHOS-USE-IN-PACKS.md implementation, each step separately approved:
   bundle v2 fields behind a flag; prompt additions for leader background
   and kid name meanings only; review toggles; PDF leader-page rendering.
   Nothing in v23 generation changes under this plan.
6. Quick docs check: confirm README and any source lists do not still
   quote the old counts (18,664 dictionaries, no encyclopedias). Fix if
   they do.
7. Cosmetic, optional: encyclopedia_sources rights_basis strings say
   "Fixed 2026-11-03" (UTC date used by the merge worker). Correct to
   2026-11-02 only if touching those rows for another reason.

## Explicitly NOT in this update

- No BibleSupport e-Sword module text: license clauses 2 and 3 forbid
  extraction and commercial-package distribution. Jeremiah declined the
  exception request on Nov 2, 2026. Do not re-offer unless he asks.
- No Catholic Encyclopedia (excluded by Jeremiah Nov 2, 2026).
- No Thompson 1934 (enters US public domain Jan 1, 2030) and no Tyndale
  2023 (copyrighted).
- No book introductions (Jeremiah: "Let's not worry about the
  introductions").
- No change to v23 Flockpath generation without a separate approval.
