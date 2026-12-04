# Jewish-Reference Shelf — Rashi on Genesis (Nov 18, 2026)

Jeremiah's decision, Nov 17, 2026: "Add the shelf, just make sure it's
clearly labeled and labeled as reference." Done Nov 18, 2026.

## What was added

**One work, one source: `rashi_genesis` — Rashi on Genesis, 1,027 rows.**

- **Source:** Rashi on the Pentateuch, Vol. I: Genesis — English
  translation by M. Rosenbaum and A. M. Silbermann (Shapiro, Vallentine
  & Co., London, 1929).
- **File:** Internet Archive item
  `pentateuch-with-rashis-commentary-london-1929-1934-images`, V1
  `Pentateuch-with-Rashi's-Commentary_V1_London_1929_djvu.txt`
  (1,369,211 bytes, md5 `0e05ba187346ee21e3b3535b9aaecd1e`, sha256
  `62dadcf081cb2dbaf9d4e29b349a0bd348a37e2fd7d654f1ae28cf015eaceca9`).
- **Public-domain basis:** published London 1929; US public domain by
  age (95-year publication term, PD Jan 1, 2025). No permission needed.
- **Rows:** 1,027 commentary rows, one per verse, Genesis chapters
  1–50, covering **1,027 of 1,533 Genesis verses (67.0%)**. The other
  506 verses have no Rashi comment in this edition as extracted (the
  thinnest chapter is 5: 7 of 32 verses; the fullest is 24: 45 of 67).
- **Counts in the live DB (verified):** sources 93 → **94**;
  commentaries 101,108 → **102,135** (+1,027).
- **Backup:** `data/study.db.bak-20261118-jewish-shelf` (taken before
  ingest).

## Exact labeling applied

No new field was needed: the existing schema already has the place.

| field | value |
|---|---|
| `tradition` | `jewish` |
| `tradition_label` | `Jewish reference (not Christian doctrinal commentary)` |
| `sensitivity` | `context-only` |

This is the same sensitivity the 12 Jewish Encyclopedia volumes
already carry (`jewish_encyclopedia_vol1`–`vol12`, tradition_label
"Jewish scholarship"). The 12 encyclopedia volumes were NOT relabeled
or touched. The label is visible in the API:

- `GET /v1/sources` lists `rashi_genesis` with all three fields
  (verified live, 94 sources).
- `GET /v1/verse-study/Genesis/1/1` returns the Rashi commentary and
  the response's `sources` entry carries the same three fields
  (verified live). Note: the `CommentaryItem` itself carries only
  source id, title, ref range, and text; the label travels in the
  response's `sources` list, as it does for every other source.
- The `/v1/sources` endpoint description now reads "context-only
  (Jewish reference shelf and Jewish Encyclopedia, background only)"
  and `api/openapi.json` was regenerated from the app.

## What was left out and why

Of the 9 triaged candidates (all Hebrew-language Genesis
commentaries), only Rashi has a public-domain English translation
obtainable in usable form. The other 8 stay out:

| work | why it stays out |
|---|---|
| Abarbanel on Genesis | No PD English translation. Hebrew PD text exists on IA (Perush ha-Torah, 1568, `ldpd_15994603_000`) but Hebrew OCR cannot be verse-keyed and verified at Phos quality. |
| Midrash Aggadah on Genesis | No IA text found at all; no PD English translation. |
| Haamek Davar on Genesis | No IA text found at all; no PD English translation. |
| Ralbag (Gersonides) on Genesis | No PD English translation. Hebrew PD text exists on IA (Venice 1547, Mantua 1480) but same Hebrew-OCR problem as Abarbanel. |
| Midrash Lekach Tov on Genesis | No PD English translation. Hebrew PD text exists on IA (1884, 1887) but same Hebrew-OCR problem. |
| Bekhor Shor on Genesis | No PD English translation. Hebrew PD text exists on IA (Jellinek 1856); sampled djvu has Hebrew characters present but unusable for verse-keyed QA. |
| Malbim on Genesis | No PD English translation. Hebrew PD text exists on IA (Warsaw 1880, Vilna 1912) but same Hebrew-OCR problem. |
| Midrash Rabbah (Bereshit Rabbah) | No PD English translation. Hebrew PD text exists on IA (Theodor 1903 edition). The Soncino English translation (1939) is still in copyright until 2035. |

Also **not** shipped:

- **The Exodus volume (V2, 1930)** of the same Rosenbaum & Silbermann
  translation — Genesis only, per the decision; the Exodus volume is a
  follow-on, not part of this shelf.
- **Sefaria CC BY text as if it were PD** — not used anywhere. Only
  the 1929 public-domain translation was ingested.
- **Gutenberg** could not be verified live (search page 503, Gutendex
  no response); no Rashi/Midrash commentary is catalogued there as far
  as known. The Christian Open Library path was not used for anything
  (closed completely Nov 14).

## How the rows were built and cleaned

1. **Extraction** (`data/staging/jewish_shelf/extract_rashi_genesis.py`,
   1,342 lines): parsed the V1 djvu.txt, keyed comments to verses,
   excluded the English verse translation, Hebrew pages, front matter,
   preface, notes footnote sections, and appendix. Raw output:
   1,016 rows, 1,016 of 1,533 verses (66%).
2. **Cleaning v8** (`clean_rashi_rows.py`): known-word density windows
   (12-token window, < 0.5 known = garbage; vocabulary built from
   Wesley/Clarke/Henry commentary text already in Phos, 32,572 words).
   The v6 dense-caps detector missed garbage interleaved with lowercase
   fragments, and a 0.70 whole-row density gate dropped good rows, so
   v8 cuts density-bad spans per comment segment instead, protecting
   the lemma prefix. Result: 1,014 kept, 2 dropped (Gen 41:5, 59 chars;
   Gen 42:35, 389 chars — both unrecoverable OCR fragments with no
   clean run).
3. **Splitting** (`split_rashi_rows.py`): the extractor sometimes
   grouped a following verse's short comment into the current row.
   12 trailing comments were split into their own rows, verified
   against the KJV verse text (e.g. Gen 11:10 → 11:28, 35:4 → 35:5,
   14:23 → 14:24). Total 1,026.
4. **Final trim** (`final_trim_rashi_rows.py`): cut 16 remaining
   garbage residues (each logged in `rashi_trim.log`); 1 row (Gen
   19:28) was left as-is because the flagged window is a legitimate
   Old French gloss ("torche; Engl. torch"), not garbage.
5. **Hand fixes** (`handfix_rashi_rows.py`, 7 fixes, each an exact
   string cut I read by eye): Gen 24:1, 16:5, 4:23, 36:9, 30:35,
   41:15 garbage spans cut; Gen 27:12 → 27:15 split. Final total
   **1,027 rows**.

Final checks on the ingested rows: 0 duplicate verse keys, 0 empty
rows, 0 rows without a `(n)` marker, 0 rows containing Hebrew
characters, all book Genesis, all single-verse, all book_order 1.
One row (Gen 19:28) still trips the 12-token density check at 0.33 —
read by eye, it is a real comment and is kept.

**Known imperfections (accepted, recorded here):** the 1929 OCR
leaves mangled Hebrew transliterations throughout (e.g. `mwsn`,
`ywa>n`, `pany meansa`), Old French glosses (`O. F. torche; Engl.
torch`), and a few stray fragments (`Seir.t)` at the end of Gen 36:9,
"The wrong to me" in Gen 16:5 where the OCR lost the word "done").
These are source-text artifacts, not wrong verse keying. 506 Genesis
verses have no Rashi row — that is the edition as extracted, not a
gap to fill from another source without a new decision.

## Verification

- **Live DB (verified by me):** sources 94; commentaries 102,135;
  `rashi_genesis` 1,027 rows, chapters 1–50, 50 distinct chapters;
  Gen 1:1 text reads correctly ("(1) IN THE BEGINNING — Rabbi Isaac
  said: ...").
- **API suite:** **370 passed, 0 failed** (baseline 362 + 8 new tests
  in `api/tests/test_jewish_shelf.py`). Pinned counts updated: source
  total 93 → 94 in `test_ccel16.py`, `test_direct10.py`,
  `test_round4.py`, `test_sources_labels.py`; the Round 4b
  "no new source" test now asserts 94 total with 1 Owen source.
- **Live server (port 8123, test key, stopped after):** `/health` ok;
  `/v1/sources` lists 94 including `rashi_genesis` with the reference
  label; `/v1/verse-study/Genesis/1/1` returns the Rashi commentary
  with the label in the response's `sources` list. Port confirmed down
  after.

## What was NOT done

- The hymn index was not touched.
- The Flockpath app and bundle were not touched.
- No existing Phos source was modified (the 12 Jewish Encyclopedia
  volumes keep their existing labels).
- **The shelf is NOT in any Flockpath voice rotation or bundle.**
  That is a separate step needing Jeremiah's approval.
- No push/deploy.

## Files

- Report: this file.
- Staging: `data/staging/jewish_shelf/` — `rashi-genesis-1929_djvu.txt`
  (source), `extract_rashi_genesis.py`, `clean_rashi_rows.py` (v8),
  `split_rashi_rows.py`, `final_trim_rashi_rows.py`,
  `handfix_rashi_rows.py`, `ingest_rashi_genesis.py`,
  `rashi_genesis_rows_final2.json` (ingested rows), `rashi_clean.log`,
  `rashi_split.log`, `rashi_trim.log`, `rashi_handfixes.log`,
  `rashi_genesis_qa.log`.
- Tests: `api/tests/test_jewish_shelf.py` (8 tests).
- Backup: `data/study.db.bak-20261118-jewish-shelf`.
