# Trench Synonyms — Section-Numbering Full Check (Nov 18, 2026)

Verification only. Nothing in the live DB was touched; no API, test, or
merge change. Jeremiah's Nov 18 direction ("ignore Princeton, move to the
next thing") made this the next Phos item: tracker §2.8.

## Sources checked

- Staged file: `data/raw_direct_20261114/trench-synonyms/trench-synonyms-1901-ia-djvu.txt`
  (875 KB, 20,194 lines; IA item `synonymsofnewtes0000tren`, 1901 new edition).
  Manifest md5 `9eafec1e41472edc9f4bf7f140462780`.
- Ingest parser: `scripts/parse_direct10_trench_synonyms.py` (its hand-pinned
  `HEADINGS` list of 107 heading lines, and its `TERMS` table, were the
  comparison baseline — not taken on trust; every pin was re-read in the file).
- Live DB: `data/study.db`, table `synonyms` (note: `trench_synonyms` lives
  in the `synonyms` table, not `dictionaries`). Staging DB:
  `data/staging/direct10_trench_synonyms.db`.
- Method: read every pinned heading line in the file; scanned the whole body
  (lines 1190–18154) for any other section-marker line; read the printed
  CONTENTS list in the front matter (lines 939–1187) in file order and
  matched its headwords against the sections; compared live vs staging rows
  term-by-term and text-by-text.

## Verdict: PASS, with three recorded nits (two already known, one new)

All 107 sections (§§ i–cvii) are present, in order, with no duplicates and
no gaps, in the body headings and in the live DB. The printed CONTENTS list
as OCR'd covers i–xcvii only (see nit 3).

## 1. Body headings — all 107 verified

Every pinned heading line was read in the file. Each carries a section
marker whose headwords match that section, and the pins run in strictly
increasing line order (1190 → 17943). No other section-heading line exists
in the body: the scan's only other hits were prose words beginning with "S"
("Scripture", "Schmidt", "Siculus" — a loose prefix match, not markers),
inline cross-references with Arabic numerals ("§ 35", "§ 12-16", "§ 26"),
and one stray fragment, line 10259 `S Iii : r`, immediately before the
§ lvii heading — scan noise with no headwords and no following text, not a
missed section.

Numeral OCR variants (i/l/v/1 confusion) occur on about a quarter of the
headings, e.g. § ii "il", § iii "ill", § xi "xl", § l "1", § lxi and § lxiii
both reading "lx", § lxxii reading "xxii", § xcii "xell", § xciii "xelll",
§ cvi "GVl", § cvii "evii", § cv "Sev". In every case the headwords
disambiguate the section, and no two headings share headwords. One variant
deserves its own line: the § xiii heading (line 3107) reads "§ xii." —
the same numeral string as the § xii heading (line 2938). A naive numeral
scan would report a duplicate § xii and a missing § xiii; the headwords
settle it (xii = agapao/phileo, xiii = thalassa/pelagos).

§ i has no heading in the file: the body starts at line 1190 with the
printed p. 2 running header, and the text begins mid-sentence at line 1193
("939) was the lawful assembly..."). Printed p. 1 is absent from the OCR.
Confirmed — the § i row is the surviving remainder, as §4.7 records.

§ cvii: all 17 numbered notes are present, in order (lines 17951–18142).
Item 14 reads "14," with a comma, not a period (line 18097: "14, edeos,
oixtipyos"), so a naive `^\d+\.` scan misses it; it is present, not a gap.

## 2. Printed CONTENTS list — i–xcvii present, xcviii–cvii absent from the OCR

- §§ i–xxiv (lines 939–962): 24 entries in order, numeral + headwords on
  each line; headword counts match the sections for all 24 (Greek heavily
  garbled but recognizable, e.g. i "’ExrAnota, cvvaywyh, mavnyupis").
- § xxv (line 966): numeral + headwords (bosko/poimaino) present.
- §§ xxvi–lxii: the numeral column (lines 966–1026) is heavily garbled in
  places ("xe" = xl, "adie" = xli, "Ibs" = lx, "xlyii" = xlvii,
  "xlviil" = xlviii) but positionally 38 numerals in order; the headword
  column (lines 1032–1085) holds 37 entries plus 4 fragment lines, each
  matching its section's headwords by content (checked one by one, e.g.
  line 1032 zelos/phthonos = xxvi, line 1069 the 7 prayer words = li,
  line 1085 kapeleuo/doloo = lxii).
- §§ lxiii–xcvii (lines 1143–1187): 35 entries in order, numerals garbled
  with I/l confusion but positional; headwords match (lxiii
  agathosyne/chrestotes through xcvii bomos/thysiasterion).
- §§ xcviii–cvii: NOT in the contents as OCR'd. Searched the whole front
  matter (lines 0–1189) for skotos, gnophos, baptistes, mochthos, amomos,
  bradys, demiourgos, asteios, bebelos, koinos — zero hits. The contents
  list as OCR'd ends at § xcvii (p. 340). The 10 sections themselves are
  verified present in the body (see §1), so this is a contents-OCR gap —
  a contents page's text missing from the djvu layer — not a missing
  section. The djvu.txt alone cannot say whether the print contents omits
  them (implausible) or the scan dropped a page; either way no section is
  lost from Phos.

## 3. Known nits — both verified

1. **§ lxvi "asebeia": VERIFIED.** The contents entry (lines 1147–1149)
   lists 10 words including "aoéBera" (asebeia) in 3rd place; the section
   heading (lines 11568–11569) lists 9 words with no asebeia; the DB term
   lists the same 9. The parser correctly followed the heading, not the
   contents. Asebeia is not discussed in the section.
2. **§ cvii items 6–7 reconstructions: VERIFIED as present and correctly
   reconstructed — with one honesty note.** Item 6 (line 18023) reads
   "dvapryors, iropvyows" and item 7 (line 18031) reads "dpos, téAos"
   (phoros with its initial φ lost). The OCR Greek does not support the
   reconstructions letter by letter; they rest on the attributions and
   the quoted matter — item 6 Ammonius on recollection vs being reminded
   (anamnesis/hypomnesis), item 7 Grotius on tribute vs toll, Rom 13:7
   (phoros/telos). Both reconstructions are sound on that evidence, and
   both items are in the DB term as listed.

## 4. §4.7 note — verified

§ i partial (above) and noisy body Greek are both as recorded. Sample:
the § c heading reads "oxdtos, yvddos, Codos; axdis" for
skotos/gnophos/zophos/achlys — garbled but recognizable, and the DB term
carries the clean transliteration.

## 5. Live DB cross-check — no drift

- Live `synonyms` rows for `trench_synonyms`: 107. Staging DB: 107.
- Terms identical, texts identical (sha256 of term+text identical:
  `9f1c274188c2c70d`, both). Live DB term numerals run 1–107 in order,
  no gaps, no duplicates.
- `synonym_sources`: 1 row, `trench_synonyms` present.
- Correction to the task brief: the source lives in the `synonyms`
  table, not `dictionaries` (0 rows there for this source).

## Recommendation

Record §2.8 as DONE/verified; no fix needed. The two known nits stand as
recorded (heading followed over contents for § lxvi; § cvii items 6–7
reconstructions sound but OCR-unsupported letter by letter). The new nit —
contents OCR ends at § xcvii, §§ xcviii–cvii absent from the contents
list — is a contents-layer gap, not a section gap; worth one line in the
tracker, no action. §4.7 stays ACCEPTED as recorded. No DB, API, or test
change follows from this check.
