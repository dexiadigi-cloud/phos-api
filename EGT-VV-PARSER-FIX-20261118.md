# EGT §4.4 "Vv. A–B" Parser Fix — 2026-11-18

**Status: MERGED into the live DB.** Tracker §4.4 now DONE.

## The defect

Findlay discusses 1 Cor 13:4–7 in a "Vv. 4–7" section whose text folded
into the (13,8) row, so a 13:4 lookup returned nothing even though the
commentary IS in the DB. 1 Cor range coverage was 239/437 (Findlay groups
verses into sections far more than Knowling 920/1,007 or Denney 307/433).

## The change

In both EGT parsers (`scripts/parse_direct10_egt.py` for vols. I, III, IV,
V and `scripts/parse_egt_vol2.py` for Vol. II: Acts, Romans,
1 Corinthians), `parse_book` now tracks pending "Vv. A–B" section headings
(`pending_vv`) and, when a new row is created carrying that section's text,
extends the row's start verse back to the section's start verse when that
does not overlap the previous row (same chapter, section start <= previous
row's end verse → skipped and logged). Heading position only: an inline
"Vv." cross-reference inside prose is not a section start. The tracker is
cleared when pending text is dropped (first chapter heading, forced
boundary) and filtered at consumption by whether the heading chunk is
still in pending. Romans 8:28 (§4.3, the 'f' pattern) was not touched.

### The same-verse fix (found during staging, before merge)

The first staging run exposed a second-order bug: the same-verse
continuation branch compared the incoming Ver marker against `cur[1]`,
the row's range start. After extension, `cur[1]` is the section start,
not the verse that opened the row, so continuation notes (e.g. a second
"Ver. 18" in 1 John) stopped appending and became spurious new rows
(+6 rows, 14 same-key text diffs, 17 overlaps in the first run). Both
parsers now track `cur_marker_verse` (the verse of the Ver marker that
opened the row; 1 for forced-boundary rows), and the same-verse branch
compares against it and collapses the row end to it. In the unextended
parsers `cur[1]` always equalled the marker verse, so this is
behavior-preserving for every other case. After the fix the staging diff
below is the one that was merged.

## Baseline reproduction (before any change)

Re-running the original parsers (copies in
`data/staging/egt_vv_fix/orig_parse_direct10_egt.py` and
`orig_parse_egt_vol2.py`) reproduces the live DB exactly: same 5,812
keys, identical text, 0 keys only in live, 0 only in baseline, 0
same-key text diffs, per-book counts identical. Staging baseline:
`data/staging/egt_vv_fix/baseline.db` (+ rows JSON, log).

## Staging diff (baseline vs fixed)

Driver: `scripts/reparse_egt_vv.py` (loads both parser modules, runs
their FILES, dedupes, writes staging DBs). Diff:
`data/staging/egt_vv_fix/diff_egt.py`, `diff.json`.
Log counts: **386 extensions, 53 overlap skips, 99 ignored headings**.

| | Baseline | Fixed |
|---|---|---|
| egt rows | 5,812 | **5,810** |
| Total text chars (post-dedupe) | 11,430,338 | 11,430,342 (+4) |
| Overlap pairs | 2 | 9 |
| Covered verses | 5,819 | **6,455 (+636)** |
| Verses whose covering row changed | — | 1,015 (636 newly covered, 379 changed row, **0 lost coverage**) |

- **377 rows moved start with byte-identical text** (e.g. 1 Cor (3,8) →
  (3,6); (7,35) → (7,27)). Per-book row counts: only Luke changes
  (737 → 735); every other book is identical.
- **Pre-dedupe entry text multiset is identical**: 5,914 entries in
  both runs, 11,431,006 chars in both. No text was lost, duplicated, or
  altered; only keys changed. The +4 post-dedupe chars are exactly the
  two extra "\n\n" dedupe separators from 104 vs 102 merged duplicates.
- **6 same-key text diffs**, all Luke 18 (5) + Revelation 3:10 (1):
  in each, the fixed text is a substring of the baseline text, and the
  rest now lives in the extended row. Cause: a pre-existing parser
  artifact (see below), not lost text.
- **Per-book coverage gains**: Luke +169 (737 → 906/1,151), Matthew
  +143 (785 → 928/1,071), 1 Cor +100 (239 → 339/437), Mark +52,
  Revelation +47, Hebrews +25, Galatians +22, 1 John +17, 2 Cor +14,
  John +13, 1 Peter +10, James +5, Romans +5, Acts +4, Philippians +3,
  2 Thessalonians +2, Colossians +2, Ephesians +1, 1 Thessalonians +1,
  Jude +1. **0 verses with fewer covering rows.**

### 1 Cor 13:4–7 — fixed, with evidence

Fixed 1 Cor 13 rows in the live DB:

| Row | Text head |
|---|---|
| (13,1) | Ver. 1. This way will be described in vv. 4-7... |
| (13,2) | Ver. 2. Prophecy in its widest range... |
| (13,3) | Ver. 3. The suppositions of these three vv... |
| **(13,4)–(13,8)** | **Vv. 4-7. In vv. 1-3 Paul's utterance began to rise...** |
| (13,9)–(13,11) | Vv. 9, το: reasons why Prophecy and Knowledge must be abolished... |
| (13,12) | Ver. 12 figures in another way... |
| (13,13) | Ver. 13. vuvi δὲ µένει... |

The fixed (13,4) row is 7,643 chars, **byte-identical to the baseline
(13,8) row** (same section text + the Ver. 8 note), now reachable from
13:4. Source eye-check: `expositorsgreekt02nico_djvu.txt` line 118684
reads "Vv. 4-7. In vv. 1-3 Paul's utterance began to rise with the
elevation of his theme into the Hebraic rhythm..." — matches the row
head verbatim.

### Eye-check in another book: Matthew

Fixed Matthew (5,10)–(5,11) row begins "Vv. 10-12. οἷ δεδιωγμένοι ε.
Sux. The original form of the Beatitude was probably..." — source
`expositorsgreek01nico_djvu.txt` line 9246 reads "Vv. 10-12. οἷ
δεδιωγμένοι ε. Sux. The ..." — the section heading matches; the row was
created at the Ver. 11 note and extended back to 10. Correct.

## Regressions checked

- **Text loss/duplication**: none. Pre-dedupe text multiset identical
  (above); every baseline row text is accounted for in fixed rows and
  vice versa (the only "unaccounted" rows at DB level are the 6 split
  merged rows in baseline and the 8 merged rows in fixed — all Luke 18
  + Rev 3, all explained by split/merge regrouping, pieces verified).
- **Coverage**: 0 verses lost; 0 verses with fewer covering rows.
- **Wrong commentary**: none found. Every verse whose covering row
  changed is now covered by the section row whose heading names that
  verse's range, or by a note row for that verse.
- **Overlaps: 2 → 9.** The 7 new pairs are all the same shape as the 2
  baseline pairs (Hebrews 9:1–9:14 + 9:4 note; 1 John 4:2–4:6 + 4:3
  note): an extended section row overlapping a verse-note row inside
  its range, where both rows genuinely discuss the shared verse (e.g.
  Luke 18:12 returns the "Vv. 11-19" ten-lepers section AND the Ver. 12
  note; Revelation 3:9 returns the "Vv. 8-11" section AND the Ver. 9
  note). The API already returns multiple egt rows for the 2 baseline
  overlap verses, so this is the accepted shape, extended by the fix's
  own honest range semantics — not a regression. Suppressing the
  extension wherever a note row sits inside the range would gut the
  fix (Plummer almost always has Ver notes inside a section) and would
  apply it to Findlay but not Plummer for no principled reason.
- **Row count 5,812 → 5,810 (−2, Luke only)**: dedupe regrouping, not
  lost rows. Luke 18's (18,16) and (18,36) texts merged into the
  extended (18,15)–(18,16) and (18,35)–(18,36) rows. Cause: a
  **pre-existing parser artifact** — Luke 17's tail is mis-keyed as
  chapter 18 by an early chapter reset ("chapter-reset Luke 17->18 at
  ver 1") and dedupe-merges with the real chapter 18 rows. That
  artifact predates this change, is outside §4.4 scope, and was not
  touched.

## Merge outcome — MERGED 2026-11-18

- Backup first: `data/study.db.bak-20261118-egt-vv-fix`, 1,156,468,736
  bytes, sha256 `537a95bd96c75d37c77210d7d77817e0396490b5425664f4b293dd1c4395c196`,
  verified identical to the pre-merge live DB.
- Merge script: `scripts/merge_egt_vv_fix.py` (backup required, sha256
  checked, idempotency: refuses unless live egt is still 5,812 rows with
  the (13,8) row carrying the "Vv. 4-7" text; deletes all egt rows and
  inserts the fixed staging set with fresh ids — staging ids 1..5810
  would collide with other sources' ids; ids are opaque, no test pins
  egt row ids; appends a §4.4 note to the egt `rights_basis`).
- Verified in the live DB after merge: egt **5,810** rows; commentaries
  102,135 → 102,133; sources still **94**; `PRAGMA integrity_check` ok;
  live egt key/text set **equals the staging set exactly**; 1 Cor 13
  rows as the table above; old (13,8) key gone.
- Pinned test updated: `api/tests/test_direct10.py` egt 5812 → 5810,
  plus a new regression test `test_egt_vv_rekey_1cor13` (13:4 returns
  the Vv. 4-7 text, 13:8 the same text, 13:9 the Vv. 9 text, Luke 18:12
  the Vv. 11-19 section). Vol. II per-book counts (Acts 920, Romans
  307, 1 Cor 236) unchanged, not touched.
- Full API suite: **384 passed, 0 failed** (383 baseline + 1 new test).
- Live-server check (port 8123, test key, stopped after): `/health`
  200; 1 Cor 13:4 → 1 entry, "Vv. 4-7..."; 1 Cor 13:8 → the same text;
  1 Cor 13:9 → "Vv. 9, το:..."; Luke 18:12 → 2 entries (section +
  note); Matthew 5:10 → "Vv. 10-12..."; `/v1/sources` 94, egt carries
  the §4.4 note in `rights_basis`. Server stopped after; port 8123
  confirmed down, no uvicorn left.

### Process notes (for the record)

- A runtime restart interrupted the merge command after the merge script
  had already printed MERGED; the merge was NOT re-run. The live DB
  state was verified afterwards by direct read-only queries (counts,
  1 Cor 13 rows, integrity, rights_basis, backup sha256) before the
  suite and live-server check ran.
- The first live-server start used the wrong env var (`PHOS_DB_PATH`
  pointed at study.db, which has no `verses` table → /health 500).
  Correct setup is the defaults: verses from `data/scripture.db`,
  study from `data/study.db` (`PHOS_STUDY_DB_PATH`).
- A `pkill -f` pattern matched the invoking shell's own command text
  and killed it (the standing footgun). The server was then stopped by
  exact PID instead.

## What this closes

Tracker §4.4 is DONE. 1 Cor 13:4–7 is reachable, and EGT coverage rose
5,819 → 6,455 verses with no text changed and no verse losing coverage.
Reaches Flockpath only with the next bundle build. No other §4 item,
no bundle swap, no PHOS-USE-IN-PACKS steps, no Flockpath work, no
push/deploy.
