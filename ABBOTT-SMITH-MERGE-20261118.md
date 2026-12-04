# Abbott-Smith Greek Merge — Done (Nov 18, 2026)

Jeremiah approved Nov 18, 2026 ("Yes, merge now", decision 1, one by
one): the merge proposal in `ABBOTT-SMITH-DJVU-REPARSE-20261118.md`
§6, nothing more. The 198 false rows were NOT deleted — that is a
separate decision Jeremiah has not made yet.

## Before / after (verified in the live DB)

| | Before | After |
|---|---|---|
| `abbott_smith` rows in `dictionaries` | 5,131 | **5,756** (+625 recovered) |
| Rows with a Greek headword | 0 | **4,459** |
| Rows with Greek NULL | 5,131 | **1,297** |
| Old rows filled with clean Greek | — | **3,834** (see §3) |
| Old real rows still without Greek | — | 1,099 |
| False rows (198) with Greek | — | 0 (kept, still searchable) |
| Sources | 94 | 94 (unchanged) |
| `PRAGMA integrity_check` | ok | ok |

Backup: `data/study.db.bak-20261118-abbott-merge` (1,156,026,368 bytes,
sha256 `e2830a241b1446ffbb0a972f64b5614ddc91ad43b5298a5e68b2a3a9b8cd8a52`,
verified identical to the pre-merge live DB; integrity ok, abbott
5,131, sources 94 — checked before any write).

## What merged

1. **Columns:** nullable `dictionaries.greek_term TEXT`,
   `greek_term_norm TEXT` (diacritic-stripped, lowercased, final
   sigma folded to sigma), `greek_confidence TEXT`. Garbled `term`
   untouched as the stable key.
2. **Old rows filled (3,833 as proposed):** full-run mapping verdicts
   aligned / recovered / corrected from
   `data/staging/abbott_smith_full_run/mapping.json`, minus the 47
   false rows' pairings. Confidence band `clean`.
3. **625 recovered rows added as NEW rows** (ids 145748–146372):
   garbled term as key, English text from the re-parse staging DB
   (`data/staging/abbott_smith_reparse/reparse.db`, 0 empty texts),
   Greek from the unused-segment pairing, bands strong 341 /
   middling 140 / weak 141 by unused-segment sim, + 1 manual
   (πιάζω, body 22501, segment from PDF 380, eye-confirmed) + 2
   djvu-derived (Καπερναούμ, δέκα-οκτώ). The 12 rows in re-parse
   §3.4 took djvu-derived Greek, not their segment Greek.
4. **1,100 old real rows** (691 uncertain + 409 missing) keep Greek
   NULL, as proposed.
5. **198 false rows skipped**, Greek NULL, still in the DB.

Confidence bands in the live DB after the merge (plus §3 corrections):
clean 3,831, corrected 3, strong 341, middling 140, weak 140,
manual 1, djvu-derived 3, NULL 1,297.

Three new-row terms collide with live terms (`Sos`, `Seria`,
`eixw`): genuine homographs — two different Greek words collapsing
to the same garbled form (e.g. `Sos` = ὕψος "height" and δέος
"fear"; `Seria` = δειλία and διετία). The live DB already has 61
duplicate garbled terms (e.g. `trans` x7), so this is the existing
lossy-key behaviour; Greek-term lookup disambiguates them.

## Corrections found during verification (4 rows)

Verifying the merge by eye against the scans caught two stolen
segments the full-run alignment had paired with the wrong old rows,
one wrong §3.4 value, and one row wrongly left NULL. All four were
eye-confirmed on rendered scans (PDF pp. 119, 417, 443; copies in
`data/staging/abbott_smith_full_run/review/`:
`fixcheck-119-119.png`, `fixcheck-443-443.png`,
`rheda-check-417.png`) and fixed in the live DB. Reproducible fix:
`scripts/fix_abbott_smith_stolen_segments.py` (idempotent; re-running
it reports all four already fixed).

| id | term | Was (wrong) | Now (eye-confirmed) | Evidence |
|---|---|---|---|---|
| 141671 | `Seiypa` | δειγματίζω | **δεῖγμα** | Scan p. 99: "*δεῖγμα, -τος, τό (< δείκνυμι); 1. (cl.) a thing shown, a specimen." The δειγματίζω segment belonged to the following entry (recovered `SerypatiLw`). |
| 144986 | `oup-pwvéw` | συμφωνία | **συμ-φωνέω** | Scan p. 423: "συμ-φωνέω, -ῶ, [in LXX: Ge 14³ ...] 1. prop., to agree in sound, be in harmony." The συμφωνία segment belonged to the following entry (`cundevin`). |
| 146279 | `cup-pdvysts` (new) | συμφωνία | **συμ-φώνησις** | Re-parse §3.4 said συμφωνία — wrong. Djvu line "-εως, ἡ (< συμφωνέω), concord, agreement: seq. πρός" is the scan's συμφωνησις entry (p. 423), not the συμφωνία entry that follows it. |
| 144987 | `cundevin` | NULL | **συμφωνία** | Scan p. 423: "συμφωνία, -ας, ἡ (< σύμφωνος), [in LXX: Da LXX TH 3⁵,¹⁵, ..." Its segment (PDF 443 line 45) was the one stolen by `oup-pwvéw`. |

Net effect on the proposal's counts: old rows filled 3,833 → 3,834,
total with Greek 4,458 → 4,459, NULL 1,298 → 1,297. Total rows
unchanged (5,756). The `weak` band is now 140, not 141: the 141st
weak row was `cup-pdvysts`, corrected to djvu-derived συμφωνησις
(it is no longer low-confidence).

One more re-parse correction, found while building the merge:
body 24807, headword `6é8m`, has NO segment pairing at all
(unused_best_sim 0.0, Greek None) — the re-parse report's "every
accepted detector recovery has an unused-segment pairing" is wrong
for this one row (621 of 622 have one). Its Greek is **ῥέδη**,
read from the definition "(a Gallic word), a chariot: Re 18:13"
and eye-confirmed on the scan, PDF p. 417 (printed p. 397):
"*† ῥέδη (v. WH, App., 151), -ης, ἡ (a Gallic word), a chariot:
Re 18¹³.†" (My first guess from the definition alone was ῥέδα —
wrong; the scan shows ῥέδη.) It merged as a 13th djvu-derived
Greek (band stays `weak`, sim 0.0, so the 141 weak rows stay
identifiable by band). The merge script records this in
`scripts/merge_abbott_smith_greek.py` (`DJVU_DERIVED_GREEK`).

## API change

`/v1/dictionary` (`api/study.py::lookup_dictionary`,
`api/app.py::DictionaryEntry`) now matches on the garbled term OR
the normalized Greek headword, and returns optional `greek_term`
(null for non-Abbott-Smith rows and for Abbott-Smith rows whose
Greek is still unverified). Backwards compatible: garbled-term
lookups return the same rows as before, plus `greek_term`.
`api/openapi.json` regenerated from the app (the committed copy was
also stale for endpoints added since its last regeneration, so that
diff is larger than this change alone).

## Tests

New file `api/tests/test_abbott_smith_merge.py` (13 tests): Greek
lookup exact / case-insensitive / accent-insensitive, garbled lookup
still works, recovered strong + weak rows, the 4 corrected rows,
`greek_term` null for other sources, lexicon absence, count test
against the staging mapping + false list, sources count.
Pinned counts updated: `test_commentaries_dictionaries.py`
(`abbott_smith` 5,131 → 5,756), `test_round4.py` (dict count and
`/v1/dictionary/sources` entries 5,131 → 5,756, docstring noted).

**Full API suite: 383 passed, 0 failed** (370 baseline after the
Jewish shelf + 13 new). Run: `../.venv/bin/python -m pytest
api/tests -q` (138 s).

## Live-server check (port 8123, test key, stopped after)

- `/health` → 200.
- `/v1/dictionary?term=Ἀαρών&source=abbott_smith` → 1 entry,
  term `Aapdy`, `greek_term` Ἀαρών.
- `?term=Aapdy` → same entry. `?term=Ααρων` (no accents, capital)
  → same entry.
- `/v1/dictionary/sources` → `abbott_smith` entries 5,756;
  8 dictionary sources.
- `?term=συμφωνια` → only `cundevin` (συμφωνία).
- `?term=ῥέδη` → `6é8m`.
- Server stopped after; port 8123 confirmed down, no uvicorn left.

## Files

- Merge script: `scripts/merge_abbott_smith_greek.py` (dry-run
  verification first: all counts must match the proposal exactly
  or it aborts with no changes; dry-run passed before the apply).
- Corrections script: `scripts/fix_abbott_smith_stolen_segments.py`.
- Report (this file): `ABBOTT-SMITH-MERGE-20261118.md`.
- Backup: `data/study.db.bak-20261118-abbott-merge`.

## Still open (not part of this merge)

- Delete the 198 false rows — separate decision, not made. List:
  `data/staging/abbott_smith_reparse/false_entry_ids_final.json`.
- The 1,099 old real rows still without Greek (691 uncertain + 408
  missing after the cundevin correction) — nothing in this round
  supplies their Greek; that would need a fresh OCR pass with a
  better segmenter, or the TEI path.
- No bundle swap, no PHOS-USE-IN-PACKS steps, no Flockpath work,
  no push/deploy. TEI file untouched.
