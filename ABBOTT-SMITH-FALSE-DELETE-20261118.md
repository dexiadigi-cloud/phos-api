# Abbott-Smith False-Row Deletion — Nov 18, 2026

Jeremiah approved Nov 18, 2026: "Yes, delete the 198 false rows"
(decision 2, one by one, after the merge decision).

## What was deleted

The 198 false Abbott-Smith entries counted by the djvu re-parse
(`ABBOTT-SMITH-DJVU-REPARSE-20261118.md` §4, 3.86% of 5,131):
English words inside definitions mistaken for entries by the
Round 4 parser — to-openers 59, fragile-morph 36, sig16-40 64,
sig41+ 29, proper names 10 (Thackeray x2, Moffatt, Plut x2, Thuc,
Thayer, Dalman, Swete). The 3 known false words (`deity`,
`Thackeray`, `animals`) are 5 rows. Deletion list:
`data/staging/abbott_smith_reparse/false_entry_ids_final.json`
(198 live DB ids).

## Backup

`data/study.db.bak-20261118-abbott-false-delete` (1.1 GB), taken
before any delete, sha256-verified identical to the pre-delete
live DB (both
`43e5fd8b3f0e1932ef06fec887f1692bd9e4cc39dfe929cfa7fa4b8bc74581ae`).
The delete is reversible on its own from this backup, separate
from the merge backup (`study.db.bak-20261118-abbott-merge`).

## Pre-delete verification (all passed before deleting)

- All 198 ids present in the live DB, all `abbott_smith` rows,
  all with Greek NULL (none carried a Greek term).
- Before: abbott_smith 5,756 rows, Greek 4,459, NULL 1,297;
  sources 94.

## Delete

Exactly the 198 listed ids deleted, nothing else (single
transaction, rowcount 198).

## After — verified in the live DB by direct query

- abbott_smith: 5,756 → **5,558 rows** (5,558 real entries, matching
  the re-parse reconciled total).
- Greek headwords: **4,459 (unchanged)**.
- Greek NULL: 1,297 → **1,099**.
- None of the 198 ids remain in the DB (count 0).
- `deity` and `Thackeray` lookups in abbott_smith: 0 rows.
- Sources still 94.

## Tests

Pinned counts updated in three test files (5,756 → 5,558, NULL
1,297 → 1,099): `api/tests/test_abbott_smith_merge.py`
(totals test, sources-count test, and the false-rows test renamed
to `test_abbott_false_rows_deleted`, now asserting the 198 ids
are gone; confidence-band NULL count 1,297 → 1,099),
`api/tests/test_commentaries_dictionaries.py`, and
`api/tests/test_round4.py` (counts + docstrings).

**Full API suite: 383 passed, 0 failed** (same count as after
the merge). Run: `.venv/bin/python -m pytest api/tests -q`.

## Live-server check (port 8123, test key, stopped after)

- `/health` → 200.
- `/v1/dictionary?term=deity&source=abbott_smith` → "No dictionary
  entry for 'deity' in source 'abbott_smith'."
- `/v1/dictionary?term=Thackeray&source=abbott_smith` → same,
  no entry.
- `/v1/dictionary?term=Ἀαρών&source=abbott_smith` → 1 entry,
  term `Aapdy`, `greek_term` Ἀαρών (a real entry still returns).
- `/v1/dictionary/sources` → abbott_smith entries **5,558**.
- Server stopped after; port 8123 confirmed down, no uvicorn left.

## What this closes

Abbott-Smith is now complete at 5,558 real entries with Greek
headwords on 4,459 (80.2%). 1,099 rows still lack a Greek
headword (uncertain + missing from the full OCR run). No bundle
swap, no PHOS-USE-IN-PACKS steps, no Flockpath work, no
push/deploy. TEI file untouched.
