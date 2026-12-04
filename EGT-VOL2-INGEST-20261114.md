# EGT Vol. II Ingest — 2026-11-14

Expositor's Greek Testament Vol. II (Acts, Romans, 1 Corinthians) added to
Phos (`study.db`), into the **existing** `egt` source. No new source row;
the set now holds all 5 volumes. Jeremiah approved this round Nov 14, 2026.

## Source

- File: `data/raw_direct_20261114/expositor-greek-testament/expositorsgreekt02nico_djvu.txt`
- The TRUE Vol. II: Princeton Theological Seminary Library scan, 1897,
  974 images; title page "VOLUME II"; Acts by R. J. Knowling, Romans by
  James Denney, 1 Corinthians by G. G. Findlay. md5
  `1c104b87ae3f200b3c75806eaf96bdb4` verified against IA metadata.
  (Full find/verification: `~/workspace/flockpath/output/egt-vol2-find-20261114.md`.)
- **Not touched:** `expositorsgree02nico_djvu.txt` in the same folder — a
  duplicate scan of Vol. IV (IA metadata wrongly called it volume 2).
  Ingesting it would have double-counted Vol. IV.
- Rights: pre-1923 US publication; recorded in the `egt` `rights_basis`
  (see "Source row" below).

## Rows added

| Book | Rows | Chapters | Range-covered verses |
|------|------|----------|----------------------|
| Acts | 920 | 28/28 | 920 / 1,007 |
| Romans | 307 | 16/16 | 307 / 433 |
| 1 Corinthians | 236 | 16/16 | 239 / 437 |
| **Total** | **1,463** | | |

Live DB after merge: sources **76** (unchanged), commentaries **78,445 → 79,908**,
`egt` **4,349 → 5,812**, `egt` now covers **27 books** (was 24).
Live DB size 802,652,160 → 807,878,656 bytes.

## Scripts and files

- Parse: `scripts/parse_egt_vol2.py` (adapted from
  `scripts/parse_direct10_egt.py`; same "Ver. N." markers, footnote folding,
  lookalike verse-number repair, chapter-reset backup, Greek-token dropping).
- Staging: `data/staging/egt_vol2.db` (1,463 rows), log
  `data/staging/egt_vol2.log` (1,026 lines), rows JSON
  `data/staging/egt_vol2_rows.json`.
- Backup (pre-merge): `data/study.db.bak-20261114-vol2` (802,652,160 bytes,
  sha256 `57b6b8ff3241ebfc38cbacd6e6dfda1067559a9a2b8410a241f0f1e4caf870ea`,
  identical to the pre-merge live DB).
- Merge: `scripts/merge_egt_vol2.py` (pattern after `merge_direct10.py`,
  commit-before-detach; refuses if Vol. II books are already present in
  `egt`; updates the `egt` `rights_basis`; verifies counts, integrity,
  spot lookups).
- Tests: `api/tests/test_direct10.py` — `egt` count assertion updated
  4349 → 5812, plus two new Vol. II tests (per-book counts; `/v1/commentary`
  for Acts 2:38, Rom 3:23, 1 Cor 15:5, 1 Cor 16:21).

## Source row

The `egt` `rights_basis` no longer says Vol. II is missing. It now reads
(after the unchanged publication line): "Vol. II (Acts, Romans,
1 Corinthians) added 2026-11-14 from the 1897 Princeton Theological
Seminary Library scan (IA item expositorsgreekt02nico_djvu.txt, 974 images;
the '02' file in the same folder is a second scan of Vol. IV and was NOT
ingested): 1,463 rows (Acts 920, Romans 307, 1 Corinthians 236). The set now
holds all 5 volumes."

## Defects found in run 1, fixed before merge

Run 1 (1,432 rows) exposed two real defects in 1 Corinthians 15/16, both
fixed in `parse_egt_vol2.py` and re-verified in run 3 (1,463 rows).

### 1. Chapter 15/16 misassignment — forced boundaries

The chapter counter stayed at 14 through the whole of ch. 15, because
ch. 15 has no "Ver. 1" marker (its commentary opens with a "Vv. 1, 2"
section) and no CHAPTER XV heading was matched in OCR, and ch. 16's heading
was likewise missed. Consequences in run 1: the (14,40) row was 54,781
chars (14:40 note + ch. 15 notes); the (15,1) row was 86,232 chars (14:37-38
section + ch. 15 sections + 16:1); ch. 16 notes were keyed as ch. 15; 1 Cor
16 had zero rows; 1 Cor 15:2-58 lookups failed.

Fix: `FORCED_BOUNDARIES = {"1 Corinthians": [(121703, 15), (125890, 16)]}`
(0-based line indices, verified by inspection):
- Ch. 15 boundary at line 121704 (1-based): "Division V.: THE RESURRECTION
  OF THE BODY, CHAP. xv." — the ch. 15 introduction start; the 14:39-40
  section ends just before it. The file order is interleaved (the ch. 15
  Greek text block sits inside the 14:38 note), so the boundary is after
  the whole of ch. 14, not at the Greek text.
- Ch. 16 boundary at line 125891 (1-based): the Greek-text line
  "XVI. 1. Περὶ δὲ τῆς λογίας"; overview follows; "Ver. 1" at line 126008.

Boundary handling (in `parse_book`'s loop, checked at the top of each
iteration): fold pending into the current entry, filtering out
majority-Greek lines (the printed Greek text block); flush; set chapter,
`prev_verse=1`, `first_row_done=True`, `seen_chapter_heading=True`;
pre-create `cur=(chapter,1,chapter,1)`; set `cur_boundary=True`,
`in_preamble=True`. While in a preamble, majority-Greek lines with no
Ver./CHAPTER/Vv. marker are dropped (Greek ranges U+0370-U+03FF and
U+1F00-U+1FFF vs Latin A-Z); the preamble clears at the first resolved
Ver. marker or CHAPTER heading. A boundary-pre-created row is extended
to end at (first marker verse − 1), so (15,1) covers (15,1)-(15,4).
For ch. 16, the "Ver. 1" marker appends to the pre-created (16,1) row
(same-verse branch), so the extension fires at "Ver. 2" and (16,1)
covers (16,1) only.

### 2. Cross-reference "Ver. 11 simi-." — premature (15,11) row

After the boundary fix (run 2), a mid-sentence cross-reference in the
15:1-2 exposition — "also you are being saved”. Ver. 11 simi-." — was
read as a note marker, creating a premature (15,11) row. The real
"Ver. 5"–"Ver. 8" markers then backward-folded into it, and the
lookalike repairs made (15,12) the 15:9 note and (15,13) the 15:10 note.

Fix: a "Ver. N" marker whose following text is a hyphenated word
fragment (regex `^\s*\.?\s*[A-Za-z]+-\.?\s*$`) is a citation inside the
current note, not a note start; it is folded, never a row. A real note's
rest begins with a period + Greek lemma, "f." + English, or a complete
English word — never a hyphenated fragment. Logged as `crossref-folded`.
Run 3: (15,5)–(15,13) are all correctly keyed (15:9 from repaired 'g',
15:10 from repaired 'το', 15:11 the real note "Ver. 11 breaks off the
comparison...").

## Verification

### Staging (run 3, before merge)

- Row counts: Acts 920, Romans 307, 1 Corinthians 236 (total 1,463);
  21 duplicates merged.
- Chapter coverage: Acts 28/28, Romans 16/16, 1 Corinthians 16/16.
- Integrity ok; 0 null/empty text; 0 bad ranges; 0 over-max verses.
- Longest rows: Acts 7:57 (36,341 chars), Romans 4:24 (30,238),
  Acts 15:41 (26,344), Acts 2:47 (22,260), 1 Cor 15:27 (19,401).
  No giant mixed rows (run 1's 54,781 / 86,232-char rows are gone).
- Spot lookups (row whose range contains the verse): Acts 2:38 ✓,
  Acts 1:8 ✓, Romans 3:23 ✓, Romans 8:29 ✓, 1 Cor 15:3 ✓ (via
  (15,1)-(15,4)), 1 Cor 15:5 ✓ (own row; text contains "ὤφθη Κηφᾷ"),
  1 Cor 15:11 ✓, 1 Cor 16:2 ✓, 1 Cor 16:21 ✓.
  1 Cor 16:1 contains "collection" and "Ver. 1" ✓.
  1 Cor 15:1 contains "RESURRECTION" and the folded "Ver. 11 simi-."
  cross-reference ✓.

### Live DB (after merge)

- `merge_egt_vol2.py` printed MERGE OK: sources 76, commentaries 79,908,
  egt 5,812; per-book live counts Acts 920, Romans 307, 1 Cor 236;
  spot lookups Acts 2:38, Acts 1:8, Romans 3:23, Romans 8:29,
  1 Cor 13:13, 1 Cor 15:3, 1 Cor 15:5, 1 Cor 15:11, 1 Cor 16:2,
  1 Cor 16:21 all ok; integrity ok.

### API test suite

- Full suite: **268 passed, 0 failed** (was 266 after direct-10; +2 new
  Vol. II tests). The one failure on the first post-merge run was the
  expected count change (`egt` 4349 → 5812 in
  `test_direct10_commentary_counts`); the assertion was updated, not the
  data. Re-ran green.

### Live server (port 8123, test key, stopped afterward)

- `/v1/sources` 200, 76 sources; `egt` row carries the updated
  `rights_basis` with the Vol. II addition.
- `/v1/commentary` (the API route; singular): Acts 2:38 → 1 egt entry
  (3,466 chars, "Ver. 38. βαπτισθήτω..."); Rom 3:23 → 1 (1,220 chars);
  1 Cor 15:5 → 1 (6,246 chars); 1 Cor 16:21 → 1 (465 chars);
  Mt 28:11 (pre-existing egt) → 1, still serving.
- No key → 401; bad source → 400.

## Deferred / known gaps (documented, not fixed)

- **Romans 8:28 has no own row.** No "Ver. 28" marker exists for Romans 8
  in the raw file (the "Ver. 28" hits in the Romans range are 2:28, 3:28,
  11:28, 15:28). Denney treats 8:28-30 together under "Ver. 29 f."; the
  (8,29) row's text discusses 8:28 ("These verses give the proof that God
  in all things co-operates for good with the called"). Same pattern
  limitation as direct-10 (in the live DB, Matthew 5:18, 7:13, 9:35,
  Mark 6:36 are likewise uncovered after "Ver. N f." rows). The 'f'
  handling is kept identical to direct-10; no fix.
- **1 Cor 13:4-7 not reachable by range lookup.** Findlay discusses
  vv. 4-7 in a "Vv. 4-7" section whose text folds into the (13,8) row
  (first paragraph "Vv. 4-7. In vv. 1-3 Paul's utterance began to rise..."),
  so the commentary IS in the DB but a 13:4 lookup returns nothing.
  Same mechanism accounts for most of 1 Cor's 198 uncovered verses
  (range coverage 239/437, vs Acts 920/1,007 and Romans 307/433):
  Findlay groups verses into "Vv. A-B" sections far more often than
  Knowling or Denney, and a section folds into the next note's row
  without extending that row's range backward. A possible future
  improvement (not done here, would change range semantics for all EGT
  books): extend a new row's start verse back to a pending "Vv. A-B"
  section's start verse when it does not overlap the previous row.
- **Preamble Greek-drop side effect.** The majority-Greek filter dropped
  one English fragment line of the ch. 15 introduction outline ("ence
  between the σῶμα πνευματικὸν" — 15 Greek vs 14 Latin letters in the
  line fragment). One fragment line lost; the surrounding outline text
  is intact. Acceptable; the filter is needed to keep the printed Greek
  text out of the commentary rows.
- **(16,1) row starts with a footnote fragment** ("e See vii. 17; for pl.
  in local use, ver. 19...") — a footnote tail folded into the boundary
  row before the chapter overview. Cosmetic; the row contains the
  overview, §57, and the "Ver. 1" collection note.

## Exclusions honored

No CCEL-sourced works; no bundle swap; no Flockpath v2 work; no Dec 1
items; no push/deploy. This round is Vol. II only. The 16 CCEL-sourced
works still wait on Harry Plantinga's reply (permission resent Nov 14).
