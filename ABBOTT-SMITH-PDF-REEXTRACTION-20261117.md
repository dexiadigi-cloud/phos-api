# Abbott-Smith PDF Re-extraction — Feasibility Attempt (Nov 18, 2026)

Jeremiah's decision, Nov 17, 2026: "Try PDF re-extraction instead"
(instead of going outside the sourcing rule for the First1KGreek TEI
transcription). Staging-only attempt; live DB untouched, nothing merged,
no API or test changes, no push/deploy.

## Verdict: NO-GO

The IA PDF's text layer is the same garbled IA OCR as the djvu.txt
already ingested — not a second transcription. It recovers **0 of the
5,131 entries** with a clean, verifiable Greek headword. Do not merge
anything from this path. The only routes left to a Greek-keyed
Abbott-Smith are the ones not attempted here: fresh OCR with a
Greek-trained engine over the page images, or the First1KGreek TEI
transcription. Both need a fresh decision; neither was tried.

## Method

- Source (inside the CCEL/IA/Gutenberg rule): Internet Archive item
  `manualgreeklexic00abborich`, file `manualgreeklexic00abborich.pdf`,
  35,776,640 bytes, md5 `aec78e9d09b78d53fff62b37b8db665b`, 536 pages.
  Size matches the manifest's stated PDF size exactly; 1922 first
  edition only, no substitute edition.
- Extraction: PyMuPDF (scripture-desk `.venv`) `page.get_text()` per
  page, plus an independent `pdftotext` cross-check. No new OCR engine,
  no model download, nothing paid.
- Script: `data/staging/abbott_smith_pdf/extract_pdf_text.py`.

## Evidence

| Check | Result |
|---|---|
| Greek-range chars, PyMuPDF extraction (1,454,664 chars) | **0** |
| Greek-range chars, pdftotext extraction (1,543,331 chars) | **0** |
| Greek-range chars, djvu.txt (1,445,457 chars) | **0** |
| Lines containing Greek, PDF text | **0** |
| Round 4 OCR headwords found verbatim in PDF text | **5,131 of 5,131** |
| Spot strings identical in PDF text and djvu.txt | Aapdy, ABadiav, kaBaipw, xaGapds (1 each); "MANUAL GREEK LEXICON" x489 in both |

The PDF text layer IS the djvu OCR. The two files differ only in
line wrapping and page furniture, not in content.

## Sample verdicts (eye-verified against the scan)

Rendered pages at 150 dpi and read by eye. The printed image carries
real Greek with accents and breathers; the text layer garbles the same
words. Full table with verbatim layer quotes in
`data/staging/abbott_smith_pdf/mapping.json` (7 samples; every quoted
layer string verified present verbatim in the extracted text).

| OCR term (live DB) | Printed headword (scan, read by eye) | PDF text layer |
|---|---|---|
| Aapdy | Ἀαρών, Aaron | "Aapdy (Heb. 7I79N), indecl. (in FlJ, -dvos) |
| ABadiav | Ἀβαδδών, Abaddon | “ABadiav (Heb. fitax, destruction; LXX, |
| A, a, adda | ἄλφα, alpha | A, a, adda (q.v.), 76, indecl., alpha |
| &Bapis | ἀβαρής, without weight | * &Bapis, -és (<< Bapos), without weight |
| kaBaipw | καθαίρω, to cleanse | kaBaipw (<(xaGapds), |
| xa0dtep | καθάπερ, just as | xa0dtep (for ka admep = xaGa), adv. |
| K, x, kama | κάππα, kappa | K, x, kama, 7d, indecl., kappa, k |

Rendered check images: `data/staging/abbott_smith_pdf/check_Aapdy_p21.png`
(printed lexicon p. 1) and `check_kaBaipw_p242.png` (printed p. 222).

## What breaks

Observed, not theorised — the failure is in the OCR layer itself, so
re-extracting that layer cannot fix it:

- Greek capitals read as Latin lookalikes (Α→A, Β→B, Κ→k, Χ→x).
- Accents and breathers dropped or turned into punctuation/digits
  (τό → 76, -ῶνος → -dvos, κάππα → kama).
- Hebrew glosses garbled too (אַהֲרֹן → 7I79N).
- Mixed Greek/Latin lines collapse both ways; morphology forms
  inside entries are affected as well (καθαρός → xaGapds), so even a
  partial headword-only repair would leave entry bodies garbled.

## What would still be needed to merge (and whether it is worth it)

A merge from this path is not worth attempting: there is nothing new
to merge — the coverage is 0 of 5,131, and the English text is already
in Phos from the same OCR.

What a Greek-keyed Abbott-Smith would actually require, as a separate
decision:

1. **Fresh OCR** with a Greek-trained engine (e.g. Tesseract with
   `grc` + `eng`, or a comparable engine) run over the 536 page
   images in this PDF, then entry segmentation re-run against the
   Round 4 parser, then sample verification against the scan at
   Phos quality. Effort and accuracy unknown until a pilot page run;
   accents, breathers, and ligatures are the known risk points.
   The scan images are legible to the eye (see check images), so a
   pilot is plausible — but it is a new job, not a continuation of
   this attempt.
2. **Or the First1KGreek TEI transcription** (github.com/
   biblicalhumanities/Abbott-Smith) — outside the sourcing rule,
   with its own unresolved license-of-markup and file-authority
   questions (see tracker §2.3 and
   `~/workspace/flockpath/output/phos-sourcing-inventory-20261116.md`
   §3). Jeremiah chose not to go this way on Nov 17.

Either route needs his go-ahead before work starts. Until then the
English-only Abbott-Smith stands as-is: 5,131 entries, garbled
headwords, Greek lookup unavailable.

## Files (staging only)

- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/manualgreeklexic00abborich.pdf`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/pdf_text_pymupdf.txt`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/pdf_text_pdftotext.txt`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/extract_pdf_text.py`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/coverage_counts.json`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/mapping.json`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/FAILURES.log`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/check_Aapdy_p21.png`
- `~/workspace/scripture-desk/data/staging/abbott_smith_pdf/check_kaBaipw_p242.png`

Live DB `data/study.db` not touched (no new backup, no writes).
