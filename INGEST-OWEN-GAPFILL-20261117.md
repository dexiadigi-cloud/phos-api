# Ingest — Owen Hebrews gap-fill (Williams 1790 vols. III–IV)

**Result:** the two missing Goold vols. (XXII, Heb 6:1–7:28; XXIV, Heb
11:1–13:25) are now filled from the Williams 1790 edition. **+88 rows**,
sources **93 → 93** (no new source; rows appended to `owen_hebrews`,
182 → 270). Commentaries **100,873 → 100,961**. API suite **362 passed,
0 failed** (338 before + 14 new Round-4b tests + 10 MacLaren-tail tests
from the parallel coordinator). Live-server check passed on port 8123;
server stopped after.

## Summary

| Work | source_id | Table | Rows | Edition |
|---|---|---|---|---|
| Owen, Exposition of Hebrews — gap chapters Heb 6, 7, 11, 12, 13 | `owen_hebrews` | commentaries | 88 | Williams 1790 (abridged), vols. III–IV |

## Decision (Jeremiah, Nov 16, 2026)

Fill from the **1790/1811 pre-Goold editions**, not the 1980 Baker
reprint. The gap-fill uses ONE edition for both gaps: Williams 1790
(London: T. Pitcher, ed. Edward Williams, "REVISED AND ABRIDGED",
4 vols.). The 1811 New York reprint (Beers & Howe) was downloaded but
NOT used; the 1980 Baker reprint was NOT used. The Round 4 manifest
had missed that IA also holds 1790 vols. 1 and 4 — vol. 4's existence
is what makes the single-edition fill possible.

## Sourcing (verified)

| File | IA identifier | Edition | Vol. | Coverage |
|---|---|---|---|---|
| expositionofepis03owen_djvu.txt (1,469,823 B, md5 962b8af11e76f1d9a3373755efa18b1c) | expositionofepis03owen | 1790 Williams | III | Heb 5:1–9:28 |
| expositionofepis04owen_djvu.txt (1,113,568 B, md5 a699fe2c8eeb89654643a0403a9f1724) | expositionofepis04owen | 1790 Williams | IV | Heb 10:1–13:25 |

All md5s verified against IA metadata exactly. Only the gap chapters
were parsed: Heb 6–7 from vol. III, Heb 11–13 from vol. IV. Overlap
chapters (Heb 5, 8, 9, 10) already in from Goold were NOT duplicated
(their row counts are unchanged: 12, 8, 28, 34).

License: John Owen d. 1683; editor Edward Williams d. 1813; 1790
edition pre-1923 US public domain. Manifest:
`data/raw_direct_20261114/owen-hebrews-pregoold/MANIFEST.md`.

## Edition mix — recorded, not hidden

The Williams edition is an ABRIDGMENT, so the gap chapters are
condensed Owen, not the full Goold text. Recorded in three places:
- Source row `title`: "...(Goold edition, Works vols. XVIII, XIX, XX,
  XXI, XXIII; Williams 1790 vols. III-IV for Heb 6-7, 11-13)".
- Source row `version`: "Goold ed. + Williams 1790 gap-fill (IA _djvu.txt)".
- Source row `rights_basis`: "EDITION MIX, recorded: ..." naming the
  Williams edition, the abridgment, and that the Baker reprint was NOT
  used. The old "PARTIAL COVERAGE - known gap" paragraph is replaced.
- Every gap-fill row's header names the edition:
  "Hebrews 6:4-6:6 [Williams 1790, Vol. III]" (same header convention
  as the Goold rows, e.g. "Hebrews 1:1-1:2 [Works Vol. XX]").

## Parser

- Parser: `scripts/parse_round4_owen.py` pattern followed;
  `scripts/parse_round4b_owen_gapfill.py`; staging
  `data/staging/round4b_owen_gapfill.db` (md5
  1cdedb57ee4f655f87e18932d3d73e93) + log
  `data/staging/round4b_owen_gapfill.log` (74 lines).
- Williams structure differs from Goold: verse blocks are delimited by
  standalone "Verses N—M." headings (quoted verse text in caps + §
  outline + § exposition); only the volume's first chapter gets a
  standalone chapter heading; later chapters open inline ("CHAP. VII."
  is the one exception). Chapter-first blocks usually lack a heading
  (Heb 6:1-3, 11:1-5, 12:1-8, 13:1-4); ranges confirmed from the
  running heads. Running heads lag up to a page and carry 3↔8 OCR
  confusion — used as corroboration only.
- Repairs (all quote-verified, logged): Heb 11:13 printed "15" (quote
  "these all died in faith"; the real v15 heading follows); Heb 11:30
  printed "2^"; Heb 7:13 printed "i^*"; Heb 13:17 printed "ly";
  Heb 13:22 printed "^2"; Heb 6:8 printed "S"; Heb 12:13 printed
  "i^"; roman "i" = 1 throughout.
- Heb 11:35 is split across two rows (33–35 quotes v35a, "Women
  received their dead raised to life again"; 35–37 quotes v35b–37,
  "and others were tortured..."), kept as Round 4 revisits.
- Running-head strip fix: the first run leaked 246 "EPISTLE" + 269
  "AN EXPOSITION" occurrences into row bodies (DJVU irregular
  double-spacing defeated the single-space check). Fixed by collapsing
  whitespace before matching; final scan: 0 all-caps EPISTLE / HEBREWS /
  EXPOSITION in any row body (verified independently with GLOB).

## Coverage (verified in the staging DB and again in live)

| Chapter | Rows | Verses | Embedded-only verses |
|---|---|---|---|
| Heb 6 | 6 | 1–20, all | none |
| Heb 7 | 15 | 1–28, all | none |
| Heb 11 | 32 | 1–40, all | none |
| Heb 12 | 20 | 1–29, all | none |
| Heb 13 | 15 | 1–25, all | none |

Zero embedded verses — every verse the brief flagged for checking has
its own sub-heading row. Hebrews as a whole now has all 13 chapters
with verse rows; the 34 exercitations are unchanged; "A Day of Sacred
Rest" still excluded (0 rows).

## Merge

- Merge script: `scripts/merge_round4b_owen_gapfill.py` (appends to the
  existing source; updates the source row; asserts the gap holds
  before, schema match, per-chapter full coverage, spot lookups).
- Backup `data/study.db.bak-20261117-owen-gapfill` (1,151,623,168 bytes,
  sha256 3daa10405a9a954709f3f1780ced6deaa556d2a2a8187ef2e41f5b638e224603 —
  identical to live pre-merge).
- Merge output: before sources 93, commentaries 100,873,
  owen_hebrews 182; after sources 93, commentaries 100,961,
  owen_hebrews 270. MERGE OK.
- Verification in the merge: integrity ok; 0 null traditions; 0 empty
  text; spot lookups passed (Heb 6:4, 7:1, 11:1, 12:1, 13:22, plus the
  pre-existing 1:3 and 10:39); overlap chapters unchanged.

## Tests

- New file `api/tests/test_round4b.py` (14 tests): total count 270,
  per-chapter row counts, overlap chapters unchanged, full verse
  coverage of the 5 gap chapters, edition mix recorded (title /
  version / rights_basis), Williams headers on all 88 rows (21 vol. III,
  67 vol. IV), no running-head leakage, exercitations still 34, no new
  source added, endpoint lookups for Heb 6:4, 7:1, 11:1, 12:1, 13:22.
- `api/tests/test_round4.py` updated: owen count 182 → 270; chapter
  list now all 13 chapters; docstring note updated.
- First full run after the fix: 349 passed / 3 failed — all 3 in
  test_round4b.py endpoint text assertions (OCR double-spacing in the
  Williams text broke the literal substrings); fixed by collapsing
  whitespace before matching (verified the phrases exist normalized),
  then the targeted files went 43 passed. Full suite: **362 passed,
  0 failed** (338 + 14 new + 10 MacLaren-tail tests from the parallel
  coordinator, which landed between the two full runs).
- Suite run with `api/.venv/bin/python -m pytest tests/ -q`.

## Live-server check (port 8123, uvicorn, stopped after)

- `/health`: status ok, verse_count 490,335.
- `/v1/sources`: 93 total.
- `/v1/commentary?ref=Hebrews 6:4&source=owen_hebrews`: 35 rows
  (34 exercitations + 1 Williams row). Same for Heb 7:1, 11:1, 12:1,
  13:22 — each 35 rows with exactly 1 Williams row.
- `/v1/commentary?ref=Hebrews 1:3&source=owen_hebrews`: 35 rows,
  0 Williams rows (Goold only, as it should be).
- Server stopped after the check; port 8123 confirmed down, no uvicorn
  process running.

## What was NOT done

- The MacLaren tail, the hymn verification batches, and the Flockpath
  v57 build were NOT touched (separate coordinators).
- No bundle swap, no Flockpath code, no push/deploy. The new Owen rows
  reach Flockpath only through a future bundle swap, which needs
  Jeremiah's approval.
- The 1811 volumes and the 1980 Baker reprint were not used.
