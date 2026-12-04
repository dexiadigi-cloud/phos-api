# Wesley Notes — 2 Samuel 24 gap filled (2026-11-17)

Jeremiah decided Nov 17: "Fill it" (not leaving the gap).

## The gap

2 Samuel 24 had 0 rows in `wesley_notes` (the `commentaries` table,
`source_id='wesley_notes'`). Genuinely absent from the staged CCEL
pull — the notes subtree ends at chapter 23. Everything else was in:
66 books, 1,188 chapters, 17,872 rows.

## Source

John Wesley, *Explanatory Notes upon the Old Testament* (1765),
Vol. 2, Internet Archive item
`per_explanatory-notes-upon-the-old-testament_john-wesley-ma_1765_2`
(`_djvu.txt`, 2,601,470 bytes,
md5 `b7643514ff5d629c5866a40af7d03144`).

Why IA, not CCEL: CCEL's own pages for 2 Samuel 24
(`notes.ii.xi.xxv`, `.i`, `.ii`) return empty navigation shells with
no commentary content. Verified live 2026-11-18: all three files are
~22.5 KB shells with 0 `book-content` divs, while the chapter 23 page
fetched the same way (plain curl, same headers) carries its full text
(35,740 bytes, content present). The gap is real on CCEL, not a pull
artifact. The IA 1765 edition is the same edition family as CCEL's
source text, and it stays inside the standing CCEL / IA / Gutenberg
sourcing rule.

## Verification (second source)

Second IA scan of the same 1765 edition,
`bim_eighteenth-century_explanatory-notes-upon-t_1765_2`
(`_djvu.txt`, 2,808,748 bytes,
md5 `ec01063da529cf4c88bc56409c4082f5`). Every note was cross-checked
word by word against both scans. The two OCRs disagree only on
punctuation and single letters, resolved as follows:

- V.2 ends with a period after "host" (both OCRs read a comma; the
  sentence is complete, and final-stop OCR is unreliable — cf. V.13,
  where the two copies disagree comma vs period).
- V.13 ends with a period after "consider" (bim reads a period, per
  reads a comma).
- V.16 "as appears from ver. 25" (per); bim reads "ver. 23", a
  misread — the prayers and sacrifices are in v. 25, "mentioned
  afterward".
- V.18 "Gibeon" twice (per reads "Gideon", bim "Gibbon"/"Gon");
  1 Chron. xxi. 29, 30 is unambiguously Gibeon, and the temple
  reference is 2 Chron. iii. 1.
- V.24 "six hundred shekels" (bim confirms; per "fix" = six).

Text conventions copied from the existing `wesley_notes` rows (e.g.
2 Samuel 23) and the CCEL parser's output: long-s normalized to s;
em-dash rendered " - " (zero em-dashes exist in the table); verse
ranges with hyphen ("ver. 1-9"); marginal cross-references
(dagger / double dagger / section marks) DROPPED — zero
`wesley_notes` rows carry them; inline scripture references kept as
printed. Chapter summary folded into the verse-1 row, blank line,
then the note (same as 2 Samuel 23 v.1).

Note: the 1765 print's V.39 note on 2 Samuel 23 ("Thirty seven")
is absent from CCEL's ch. 23 page and from the DB — the CCEL text
itself lacks it. That is a CCEL-text difference, not a parse loss,
and it does not affect this fill.

## Rows added (14)

`commentaries`, `source_id='wesley_notes'`, book "2 Samuel",
`book_order` 10, chapter 24, one row per verse noted in the print:

| Verse | Note head |
|---|---|
| 1 | Again (chapter summary folded in) |
| 2 | May know |
| 9 | There were |
| 10 | Smote |
| 13 | Seven |
| 14 | Into his hand |
| 15 | From the morning |
| 16 | Angel |
| 17 | What have they done |
| 18 | Gad came |
| 21 | Wherefore |
| 22 | Oxen |
| 23 | As a king |
| 24 | Which cost |

No note on vv. 3-8, 11-12, 19-20, 25 in the print, matching Wesley's
selective commenting elsewhere (2 Samuel 23 has 17 rows for 39
verses).

## Verification in the live DB

- Backup: `data/study.db.bak-20261117-wesley-2sam24` (taken before
  the merge; only the 14 new rows added).
- `wesley_notes` 17,872 → 17,886 (+14); 2 Samuel 24 rows = 14,
  verses 1, 2, 9, 10, 13, 14, 15, 16, 17, 18, 21, 22, 23, 24.
- API suite: **362 passed, 0 failed**. Two tests updated to the new
  state (they had encoded the gap): `EXPECTED_CCEL16_COMMENTARY_COUNTS`
  `wesley_notes` 17872 → 17886, and
  `test_ccel16_wesley_2_samuel_24_absent` replaced by
  `test_ccel16_wesley_2_samuel_24_present` (14 verses + summary
  check) in `api/tests/test_ccel16.py`.
- Live-server check (port 8123, stopped after): `/health` ok;
  `GET /v1/verse-study/2 Samuel/24/1` returns `wesley_notes` with the
  chapter summary + v.1 note; `GET /v1/verse-study/2 Samuel/24/24`
  returns `wesley_notes` "24. Which cost - ...".

## Files

- Ingest script: `data/staging/wesley_2sam24/ingest_2sam24.py`
- Sources: `data/staging/wesley_2sam24/ia1765-vol2_djvu.txt`,
  `ia1765-vol2-bim_djvu.txt`, `region-per-2sam24.txt`,
  `region-bim-2sam24.txt`, plus the three empty CCEL shell files
  (`notes.ii.xi.xxv*.html`) proving the CCEL gap.
- Tracker: `PHOS-PENDING-ADDITIONS.md` §2.6 / §3.6 marked decided
  + filled.

Not touched: hymn index, Flockpath app, bundle, any other Phos
source. No push/deploy. The fill reaches Flockpath only with the
next bundle build.
