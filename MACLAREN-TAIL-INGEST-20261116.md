# MacLaren tail ingest — Nov 16-17, 2026

**Result:** the IA Scranton 1900 tail is ingested into the existing
`maclaren` source: **133 rows**, MacLaren **1,426 → 1,559 rows,
52 → 61 books**. Sources stay **93**. Total commentaries
**100,961 → 101,094**. API suite **362 passed, 0 failed**. No
push, deploy, or bundle swap (none authorized; none done).

**Correction to the task brief's expected totals:** the brief said 134
rows / 1,560, counting 5 expositions for 3 John. The contents lists
show 3 John has **4** (A PROSPEROUS SOUL, FOR THE SAKE OF THE NAME,
FELLOW-WORKERS WITH THE TRUTH, THE CHRISTIAN'S WITNESSES TO
CHARACTER). Verified totals are **136 contents entries → 133 rows**
(the 4 ARTICLES entries share one body heading) and **1,559**
MacLaren rows. The live total before this merge was 100,961, not the
brief's 100,873: 88 `owen_hebrews` rows (Williams 1790 gap-fill) landed
separately Nov 17 — not this round's work.

## Books covered (per-book tail rows)

| Book | Rows | Notes |
|---|---|---|
| 2 Timothy | 14 | chs. 1-4 complete |
| Titus | 7 | chs. 2-3 |
| Philemon | 1 | v. 19 |
| Hebrews | 57 | chs. 2-13 (60 entries, ARTICLES 4-in-1) |
| James | 10 | chs. 1-3 (contents run to iii. 13) |
| 1 John | 5 | ch. 5 only; Round 4 had ch. 1-4 (13 rows), now 18 total |
| 2 John | 1 | v. 3 |
| 3 John | 4 | vv. 2, 7, 8, 12 |
| Jude | 3 | vv. 8, 20-21, 24-25 |
| Revelation | 31 | chs. 1-22 (contents run to xxii. 14; last exposition xxii. 17) |

## Still missing (recorded, not expanded)

- **Song of Solomon:** no IA MacLaren coverage (IA search returned 0
  hits). Stays missing; not hunted further.
- **Joel, Obadiah, Nahum, Lamentations:** no MacLaren expositions in
  these two volumes, and none in the 15 Gutenberg volumes either.
  Scope was not expanded to a third volume.

## Edition

- S. S. Scranton Co., Hartford, 1900, Alexander MacLaren,
  *Expositions of Holy Scripture*, author d. 1910 (US public domain
  by age). Internet Archive scans, text only:
  - `data/raw_direct_20261114/maclaren-tail/expositionsofhol151macl_djvu.txt`
    (1,520,529 bytes, md5 `4342330484a771d409999273a7891ca0`)
  - `data/raw_direct_20261114/maclaren-tail/expositionsofhol171macl_djvu.txt`
    (1,160,598 bytes, md5 `0af7e56d1c37f8433668b01286a3291f`)
- v.15 is two physical volumes in one scan (part A: 2 Tim-Heb VI;
  part B: Heb VII-James). v.17 is one volume plus the general Index
  to all 32 volumes (excluded from parsing).
- Live `maclaren` source row updated: title now reads "15 Gutenberg
  volumes + 2 Scranton 1900 volumes"; version "Project Gutenberg
  ebooks + Scranton 1900 edition (IA scans)"; rights_basis carries
  the tail paragraph (edition, coverage, remaining gaps). The
  Round-4 rights_basis sentence claiming the tail was "in inventory
  only (not pulled)" was replaced verbatim. Note: that Round-4 text
  also lists the gap as "(9 books)" over 10 names (Song of Solomon
  plus the 9 tail books); the count in the new paragraph is the
  correct one and the old sentence was left verbatim as Round 4's
  record.

## Parser

Script: `scripts/parse_maclaren_tail.py` (adapts Round 4's
ref-parsing core for the noisier IA OCR: mixed-case contents, running
heads, wrapped headings). Staging DB
`data/staging/maclaren_tail.db` (133 rows) + log
`data/staging/maclaren_tail.log`. Six parser runs; the defects found
by the runs and fixed in the script (all logged):

1. **Kind-1 prefix steal:** the contents OCR truncated "THE TRUE
   IDEAL" to bare "TRUE", which prefix-matched ANY body title
   starting with TRUE and jumped the in-order pointer past 40
   entries. Fixed: kind 1 needs a >= 2-word shorter title; the
   `"[DEAL"` fragment is repaired to "IDEAL" (`[` = small-caps I).
2. **One-word-difference steal:** "PURPOSE OF GRACE" vs "SCHOOL OF
   GRACE" differ in one word but are unrelated, and kind 2 beat
   SCHOOL's own kind-3 match, shifting every later Titus/Hebrews
   ref by one entry. Fixed: the differing words must be OCR-similar
   (difflib ratio >= 0.5).
3. **Roman-prefix strip:** the old regex stripped a bare "L" from
   "LAODICEA"/"LAOPICGA", dropping the title below the kind-3
   length floor. Fixed: the numeral needs a punctuation separator.
4. **Ref-paren detection:** `\b` failed between a digit and a book
   name ("2John3"), swallowing the next entry; a comma after the
   book ("Heb, xii. 1") also failed. Fixed: letter-lookbehind
   instead of `\b`; comma allowed in the lookahead. (Restored the
   PROSPEROUS SOUL, WEIGHTS AND SINS, and GREAT HOPES entries.)
5. **Mixed-case headings:** "he RESISTING UNTO BLOOD", "REFUSING
   GOD'S VOICE if ss", "IlII—THE VICTORS LIFE-SECRET" failed the
   caps test. Fixed: a heading core strips OCR noise (mixed-case
   roman prefix, up to 3 leading/trailing lowercase words) for the
   test; the stored title keeps its roman prefix.
6. **ARTICLES guard:** the next-line-is-caps guard killed the
   ARTICLES heading because its next line is the "I." subhead.
   Fixed: two caps lines must follow, not one. The I/II/IV subheads
   are section heads, not expositions: roman-prefixed unmatched
   headings are never quote-keyed into rows (IV's quote would
   otherwise have made a second Hebrews 8:12 row).
7. **Attribution verse lists:** the attribution regex stopped at
   the first comma, so "xii. 1, 2" truncated to verse 1 (CLOUD
   keyed 12:1). Fixed: a comma ends the capture only when not
   followed by a digit. CLOUD is now 12:1-12:2.
8. **Lost-dash verse numbers:** "2 Tim. iv.68" clamped to 4:22;
   "Heb. ix. 11-14,2428" clamped the end to 28. Fixed: a verse
   token that splits into two valid verses is split (68 → 6-8,
   2428 → 24-28). PRISONER'S is now 2 Tim. 4:6-4:8; PRIEST IN THE
   HOLY PLACE is Heb. 9:11-9:28.

Final parser stats: **136 contents entries, 0 unmatched,
150 body-heading candidates, 133 rows, 0 opening-quote audit
mismatches.** 66 of the 133 rows have a parseable opening-quotation
attribution and all 66 agree with their row ref; the other 67 fail
on OCR noise in the attribution text itself ("2 Tm.", "Huz.",
"Rkrv." and the like), not on the row refs — the contents lists
(136/136 matched) are the primary authority. 17 skipped no-ref
headings are all junk: title-page lines, running heads ("B44
HEBREWS", "LXXXVIII)."), and the ARTICLES I/II/IV subheads.

Hand-verified repairs (each logged in the parser log):

- A FAITHFUL GOD → 2 Tim. 2:13 (contents "FAIRARVUR GOP", ratio
  0.56, attribution garbled "2 Tn. iL. 18"; recorded in CORRECTIONS).
- THE HAPPY HOPE → Titus 2:13, keyed by its own quote ("Trrus ii.
  13"; "trrus" added as a Titus alias).
- A FIELD WHICH THE LORD HATH BLESSED → Heb. 6:7 (contents lost
  its ref; quote "HEs. vi. 7."; Round-4 CORRECTIONS entry).
- THE ARTICLES OF THE NEW COVENANT → Heb. 8:10-8:12, one row from
  4 entries; its text holds all four sections (I-IV).
- THE CLOUD OF WITNESSES AND THEIR LEADER → Heb. 12:1-12:2
  (contents "xii. 2 2" unparsed; quote "HEB. xii. 1, 2.").
- LAODICEA → Rev. 3:15-3:19 (contents "Rey. iii, 15,19"; "rey"
  is a Revelation alias; quote covers v. 15 only).

Same-key pairs (legitimate, documented): two distinct expositions
share one verse key in **Hebrews 12:1** (THE CHRISTIAN LIFE A RACE
+ WEIGHTS AND SINS) and **Titus 2:14** (CHRIST'S GIFT OF HIMSELF +
ZEALOUS OF GOOD WORKS). The live table has no unique constraint on
the range, and lookups return all covering rows. Overlapping ranges
within the tail are normal (e.g. NEW JERUSALEM 21:1-27 overlaps NO
MORE SEA 21:1; KING OF GLORY 1:9-20 overlaps THREEFOLD 1:9) — the
merge asserts zero overlap only against the 1,426 pre-existing
MacLaren rows, and found **0 collisions**. Note the Round-4
Gutenberg rows have many same-key pairs of their own, so the
no-duplicates test is scoped to the tail books.

## Merge

Script: `scripts/merge_maclaren_tail.py` (new; `merge_round4.py`
refuses if the source exists, so it could not be reused). Backup
`data/study.db.bak-20261116-maclaren-tail` (1,153,007,616 bytes,
sha256 `e906e588eeb766f81bc12c1cc1a53fa73051913cd4d8306a6d81b027222b7b51`,
verified identical to live before merging). One transaction:
inserted 133 rows, updated the source row. Post-merge
`PRAGMA integrity_check`: ok. Before/after, verified in the live DB:
sources 93, maclaren 1,426 → 1,559 rows, 52 → 61 books,
commentaries 100,961 → 101,094. Spot lookups all return their row:
Rev 22:1, James 1:4, 1 John 5:4, Heb 7:2, 2 Tim 1:1, Titus 2:10,
Philemon 1:19, Jude 1:8, 2 John 1:3, 3 John 1:2. Gaps hold: Song of
Songs, Joel, Obadiah, Nahum, Lamentations 0 rows each. The merge
took ~15 minutes, almost all of it the post-merge integrity check
on the 1.15 GB DB.

## Tests

- New file `api/tests/test_maclaren_tail.py` (10 tests): tail books
  present with expected counts (1 John 18 total: 13 + 5), 1 John
  ch. 5 rows exact (5:4, 5:18, 5:19, 5:20, 5:20-21) with ch. 1-4
  untouched, no duplicate rows except the two documented pairs,
  Song of Songs / Joel / Obadiah / Nahum / Lamentations 0 rows,
  ARTICLES merged into one row (8:10-8:12, all four sections in
  text), source row updated (title, rights_basis, version),
  endpoint lookups (Rev 22:1, James 1:4, Philemon 1:19,
  2 Tim 2:13).
- Updated `api/tests/test_round4.py`: maclaren count 1,426 → 1,559;
  52 books → 61; the 9-book gap test became a closed-gap test
  (tail counts per book + Song of Songs 0); docstring updated.
  The Owen worker's concurrent edits to the same file (Nov 17
  Williams 1790 gap-fill: owen 270, chapters 1-13, test_round4b.py)
  were left untouched.
- Full suite: **362 passed, 0 failed** (7 min 33 s). That is the
  338 Round-4 baseline + 10 tail tests + 14 Owen gap-fill tests
  (test_round4b.py, landed separately Nov 17). Note: the first full
  run showed 359 passed / 3 failed, all three Owen endpoint tests
  in test_round4b.py; they passed in isolation immediately after,
  and the full re-run went green — treated as transient flakes
  (concurrent DB activity during that run), not a defect in this
  merge. No test file other than test_round4.py was changed for
  counts; the suite's other count assertions (sources 93, creeds,
  dictionaries) already matched the live DB.

## Live-server check (port 8123, uvicorn, stopped after)

- `/health`: status ok, verse_count 490,335.
- `/v1/sources`: 93 total; maclaren title and rights_basis show the
  tail paragraph.
- `/v1/commentary?ref=Revelation 22:1&source=maclaren`: 1 row,
  "THE CITY, THE CITIZENS, AND THE KING (Revelation 22:1-22:11)".
- `/v1/commentary?ref=James 1:4&source=maclaren`: 1 row,
  "PATIENCE AND HER WORK (James 1:4)".
- `/v1/commentary?ref=1 John 5:4&source=maclaren`: 1 row,
  "FAITH CONQUERING THE WORLD (1 John 5:4)".
- `/v1/commentary?ref=Philemon 1:19&source=maclaren`: 1 row,
  "OWING OURSELVES TO CHRIST (Philemon 1:19)".
- Round-4 endpoints re-checked: 2 Peter 1:1 maclaren (LIKE PRECIOUS
  FAITH), Hebrews 1:3 owen_hebrews (35 rows), creeds Q96, dictionary
  Aapdy (Aaron).
- Server stopped after the check; port 8123 confirmed down
  (connection refused), no uvicorn process running.

## Files

- `scripts/parse_maclaren_tail.py` (parser; run 6 is the shipped run)
- `data/staging/maclaren_tail.db` (133 rows) + `data/staging/maclaren_tail.log`
- `scripts/merge_maclaren_tail.py` (merge; backup
  `data/study.db.bak-20261116-maclaren-tail`)
- `api/tests/test_maclaren_tail.py` (new, 10 tests)
- `api/tests/test_round4.py` (MacLaren assertions updated)
- `MACLAREN-TAIL-INGEST-20261116.md` (this report)
