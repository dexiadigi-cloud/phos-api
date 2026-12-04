# Abbott-Smith Fresh Greek OCR Pilot — GO (Nov 18, 2026)

Jeremiah's decision, Nov 18, 2026: "Try a fresh Greek OCR pilot"
(after the PDF re-extraction no-go of Nov 18: the IA PDF text layer is
the same garbled OCR, 0 Greek chars). Pilot only — 9 pages, staging
only. **Recommendation: GO for a full run.** Details and numbers below.

## Verdict

Tesseract with Ancient Greek (`grc`) alone, at 300 dpi, recovers real
polytonic Greek headwords at **91.8% exact (56 of 61 sampled entries),
98.4% exact-or-close (60 of 61)**. The single miss is a diacritic
doubling on one entry, not a Latin fallback. The IA OCR it replaces
scores 0% on the same measure (0 Greek chars in 5,131 headwords).

## Engine used

- **Tesseract 5.3.4** (Ubuntu noble packages `tesseract-ocr`,
  `tesseract-ocr-grc` 4.1.0-2), language **`grc`** (Ancient Greek,
  polytonic), `--psm 6`, renders at 300 dpi via `pdftoppm`.
- License: **Apache 2.0** (Tesseract + tessdata), free for commercial
  use, no attribution encumbrance. Installed system-wide with apt
  (one-time ~14 min download through the slow proxy; now installed,
  no reinstall needed for a full run).
- Also installed and tested for comparison: `tesseract-ocr-ell`
  (Modern Greek, not used — monotonic, wrong for polytonic text) and
  `eng`. The venv already holds `rapidocr-onnxruntime` 1.4.4; not
  used — its default models are Chinese/English, no Greek model.
- No TEI file touched. No new OCR engine, nothing paid.

## Pilot sample (9 pages, spread across the alphabet)

PDF page = printed page + 20 (front matter). Rendered at 300 dpi.

| PDF p. | Printed p. | Letters | Sample entries eye-read from the scan |
|---|---|---|---|
| 21 | 1 | Α | Ἀαρών, Ἀβαδδών, ἄλφα, ἀβαρής |
| 110 | 90 | Γ | γενεαλογία, γενέσια, γένεσις, γενετή, γένημα, γεννάω, γέννημα, Γεννησαρέτ, γέννησις, γεννητός |
| 200 | 180 | Ε | ἔρις, ἐρίφιον, ἔριφος, Ἑρμᾶς, ἑρμηνεία, ἑρμηνευτής, ἑρμηνεύω, ἑρμηνία, Ἑρμῆς, Ἑρμογένης, ἑρπετόν, ἐρυθρός |
| 242 | 222 | Κ | καθαίρω, καθάπερ, κάππα |
| 320 | 300 | Ν | Ναιμάν, Ναΐν, ναός, Ναούμ, νάρδος, Νάρκισσος, ναυαγέω |
| 400 | 380 | Π | προ-εἶδον, προ-εἶπον, προ-εἴρηκα, προ-ἐλπίζω, προ-ενάρχομαι, προ-επ-αγγέλλω, προ-έρχομαι, προ-ερέω |
| 480 | 460 | Υ | ὕπνος, ὑπό, ὑπο-βάλλω |
| 500 | 480 | Χ | χαριτόω, Χαρράν, χάρτης, χάσμα, χεῖλος, χειμάζω |
| 530 | 510 | App. B | περιζωσαι, περιθέντες, περιπέσητε, πεσεῖν, πέτηται, πιάσαι, πίε, πικρανεῖ (two-column verb-form list) |

61 headwords total, each read by eye from the rendered scan first
(`ground_truth.json`), then searched for in the OCR output.
Scoring: **exact** = headword verbatim (NFC) in OCR text;
**close** = same letters after stripping all diacritics;
**wrong** = otherwise. Hyphenated headwords scored on the full
printed string; a word split across lines was allowed via a
line-join check.

## Results

| Config | Exact | Close | Wrong | Exact-or-close | s/page |
|---|---|---|---|---|---|
| **grc, 300 dpi (recommended)** | **54/61 (88.5%)** | 6 | 1 | **60/61 (98.4%)** | 12.4 |
| grc + breathing-fold post-processing | **56/61 (91.8%)** | 4 | 1 | 60/61 (98.4%) | — |
| grc+eng, 300 dpi | 50/61 (82.0%) | 5 | 6 | 55/61 (90.2%) | 17.4 |
| grc, 200 dpi (2 pages only) | 14/18 | 4 | 0 | 18/18 | 9.3 |

Greek characters per page in grc OCR: ~1,150–2,200 (App. B: 2,208).
IA text layer on the same pages: 0.

### Why grc alone beats grc+eng

With `eng` in the mix, Tesseract falls back to Latin lookalikes on
**italic** Greek headwords: γ→y, ν→v, τ→r, π→m (e.g. γενεαλογία →
"yeveadoyia", ναυαγέω → "vauvayéw", προ-εἶδον → "mpo-etdor").
Starred entries and Appendix B are set in italic, so grc+eng lost
6 entries that grc alone gets right. Dropping `eng` fixed all of
them except one. The running header (small caps) still garbles under
grc; irrelevant for headwords.

### The breathing-fold (deterministic post-processing)

Tesseract emits a capital's breathing as a separate spacing mark:
U+1FBF psili / U+1FFE dasia + vowel, e.g. "᾿Ααρών" for Ἀαρών.
Folding spacing-breathing + vowel into the precomposed polytonic
vowel (᾿Α → Ἀ, ᾿ά → ἄ, etc.) converts 2 pilot entries from close
to exact (Ἀαρών, Ἀβαδδών). It is a fixed lookup table, no judgement
involved (`rescore_folded.py`).

### The 5 non-exact entries under grc + fold (all accent-level)

- **προ-εἶδον** (p400) — the only "wrong": OCR gave "προ-εῖἴδον",
  a doubled iota with diaeresis. Right letters plus one extra
  diacritic character. At 200 dpi the same entry scored close.
- **προ-εἴρηκα** (p400) — close: OCR "προ-είρηκα", acute+diaeresis
  on ι lost.
- **προ-ἐλπίζω** (p400) — close: OCR "προ-ελπίζω", smooth breathing
  lost on ε.
- **περιζωσαι** (p530, App. B) — close: accent differs.
- **πέτηται** (p530, App. B) — close: accent differs.

No sampled headword came back as Latin garbage under grc alone.

## Full-run estimate (536 pages)

- Render at 300 dpi (`pdftoppm`): ~5.7 s/page → **~50 min**.
- OCR grc: ~12.4 s/page → **~1 h 50 min**.
- Total unattended compute: **~2 h 40 min**. 200 dpi would save
  ~25% of OCR time but cost accent accuracy (p400: 5 exact → 4 exact
  at 200 dpi); recommend staying at 300 dpi.
- Cleanup after OCR: headwords must be extracted per entry and
  aligned to the existing 5,131 garbled entries (same entry order
  per page gives the alignment for free). At 91.8% exact, roughly
  8% (~420 entries) would be flagged for review; the close ones are
  accent-only and mostly auto-matchable against a canonical form.
  Estimate a few hours of agent work for alignment + flagged-entry
  review, not days. The merge itself (what column/table the Greek
  headword lands in, and how `/v1/dictionary` keys it) is a design
  decision for the merge step, not settled here.

## Failure modes to carry into a full run

1. Italic Greek headwords: fixed by grc-only (do not add `eng`).
2. Spacing breathing marks on capitals: fixed by the breathing-fold.
3. Accent/diaeresis loss or doubling on a small minority (~5–8%):
   needs the flagged-review pass, not a different engine.
4. Two-column Appendix B: reads in column order under psm 6 in the
   pilot (entries scored fine); verify column order on a second
   appendix page in the full run.
5. Page headers / small caps: garbled, ignore.
6. Hebrew glosses in entries: still garbled (as in IA OCR); out of
   scope — headwords are the goal.

## What was NOT done

- No full 536-page run (pilot only, by design).
- No merge: live DB untouched — still 94 sources, `abbott_smith`
  still 5,131 rows (verified after the pilot). No API/test changes,
  no push/deploy.
- No TEI file touched.

## Files

- Report: `~/workspace/scripture-desk/ABBOTT-SMITH-OCR-PILOT-20261118.md` (this file)
- Staging: `~/workspace/scripture-desk/data/staging/abbott_smith_ocr_pilot/`
  - `pages/` — 9 rendered pages at 300 dpi (+ top-half crops used
    for eye-reading, + 2 pages at 200 dpi for the resolution test)
  - `ocr/` — Tesseract output per page: `p*_grc.txt` (recommended
    config), `p*_grc-eng.txt` (comparison), `p*_200dpi_grc.txt`
  - `ground_truth.json` — 61 eye-read headwords with printed pages
  - `run_pilot.py` — pilot runner + scorer (grc config)
  - `rescore_folded.py` — breathing-fold + grc-only comparison
  - `scores_grc.json`, `scores_grc-eng.json`,
    `scores_grc_folded_totals.json` — per-page and total scores
- Tracker: `~/workspace/scripture-desk/PHOS-PENDING-ADDITIONS.md`
  §2.3 updated to record the pilot and its GO outcome.
