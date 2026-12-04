# Abbott-Smith Full 536-Page Greek OCR Run — 2026-11-18

Staging only. Nothing merged; live DB untouched (94 sources,
`abbott_smith` still 5,131 rows in `dictionaries`).
Jeremiah approved the run Nov 18, 2026 ("Yes, run the full 536-page
OCR run") after the pilot GO. The merge was NOT approved — this report
ends in a merge-design proposal only.

## 1. Config (pilot-proven, reused exactly)

- Engine: Tesseract 5.3.4, `-l grc` only, `--psm 6`, renders at 300 dpi
  via `pdftoppm`. License: Tesseract + tessdata Apache 2.0, free for
  commercial use.
- Post-processing: the pilot's deterministic breathing-fold (spacing
  psili/dasia U+1FBF/U+1FFE + vowel -> precomposed polytonic vowel).
- Source: `data/staging/abbott_smith_pdf/manualgreeklexic00abborich.pdf`
  (35,776,640 bytes, 536 pages, 1922 first edition only; IA item
  `manualgreeklexic00abborich`).
- Staging: `data/staging/abbott_smith_full_run/` — `pages/` (536 PNGs),
  `ocr/` (raw + folded `.txt` per page), `scripts/`, `logs/`,
  `segments.json`, `djvu_pages.json`, `mapping.json`, `review_log.json`,
  `review/` (eye-check crops).

## 2. Run outcome

- **536/536 pages OCRed, 0 failed.** Render ~62 min; OCR 5,234.6 s
  (~87 min). Wall time ~08:37–11:37 UTC Nov 18, with two
  interruptions (see below).
- Page 536 took 136.4 s and holds 13,475 chars of mostly fragmentary
  text (back-matter scan noise, not lexicon body). Pages 533–535 are
  nearly empty (98–760 chars).
- Interruptions, both recovered from on-disk state (resume worked):
  1. Filename bug: `pdftoppm` writes `p-{page:03d}.png` (hyphenated)
     but the driver expected `p{page:03d}.png`; render log showed
     `pages_done: 0`. Killed at 242 pages rendered, fixed
     `page_png()`, relaunched; resume skipped rendered chunks.
     Lesson: never `pkill -f` with a pattern matching your own command
     text (first kill attempt SIGTERM'd its own shell).
  2. VM restart/reset ~09:47 UTC: the driver was gone; on-disk state
     survived (536/536 pages rendered, 34 OCRed). Relaunch failed —
     the apt-installed Tesseract was lost with the replaced VM (system
     state is ephemeral; only `~` persists). Reinstalled via apt
     (~14 min; log `logs/apt_tesseract.log`), verified back as 5.3.4
     with `grc` in `--list-langs`, relaunched; OCR resumed from
     page 35 and ran to completion.

## 3. djvu -> PDF page mapping (verified from running heads)

The live DB's 5,131 entries come from the IA `djvu.txt` (body = file
lines 877–31651; Appendix A at 31653, Appendix B at 32279, both
excluded from the DB). Re-running the Round 4 entry detector
reproduces the DB exactly: 5,131 starts, 0 term mismatches vs DB order.

The djvu body holds 487 `MANUAL GREEK LEXICON` header lines. Header
j -> printed page j+3 (j <= 190), j+4 (191–427), j+5 (j >= 428);
PDF page = printed + 20. Two headers are genuinely missing in djvu
(printed p194 and p432), so djvu pages 190 and 427 each span two
printed pages; alignment units merge PDF 213+214 and PDF 451+452.
The 19 entries before the first header sit on PDF pp. 21–22.
Body = PDF pp. 21–511 (printed pp. 1–491); Appendix A starts PDF
p512, Appendix B ~p514; pp. 533–536 are back matter. The header page
numbers themselves are often OCR-misread ("1381" for 131, "3805" for
305, "932" for 232) — the index-based offset is the reliable mapping,
not the printed numbers.

## 4. Segmentation and alignment

- Segmenter v4 (`scripts/segment.py`): line-start + morphology
  signals, including `, [` (the `[in LXX` signal) and `, —`.
  **6,764 segments total** (6,054 body pp. 21–511; 710 appendix).
  Pilot ground truth: 53/61 found; the 8 misses include 3 that are
  not standalone entries (ἄλφα, κάππα, πίε on appendix p530), so real
  recall is 53/58 ≈ 91%.
- Alignment (`scripts/em_align.py`): per-page DP between expected DB
  entries (djvu order) and detected segments; similarity = difflib
  ratio between the Greek headword (diacritics stripped, lowercased,
  mapped through a Latin-lookalike confusion map) and the garbled DB
  term; match score `2*sim - 1.4`, skip penalty -0.3; variant-aware
  (strips 1–2 spurious leading capitals, e.g. `Ἐναυαγέω` -> `ναυαγέω`).
  EM over the confusion map ran 3 rounds and stabilized; the learned
  changes (σ->o, π->m, θ->o, δ->s) look like misaligned-pair artifacts,
  not real confusion — treat the learned map with suspicion.
- Gap recovery (`scripts/gap_recovery.py`): for entries left missing,
  search the fresh OCR text between their aligned neighbours for the
  headword; recovered 276.
- Token-alignment between djvu and fresh OCR was tried and FAILED
  (`scripts/proto_text_align.py`): per-page SequenceMatcher ratio
  0.01–0.06, 6/61 pilot headwords. Cause: the fresh OCR is grc-only,
  so all English definition text renders as Greek gibberish; the two
  OCRs share almost no identical tokens except digits. Do not retry
  this path with grc-only text.

## 5. Coverage — the mapping as it stands

`mapping.json`, one record per DB entry (`db_idx` = 0-based order in
`dictionaries` for `abbott_smith`):

| verdict | count | share |
|---|---|---|
| aligned (sim >= 0.55) | 3,599 | 70.1% |
| recovered (gap recovery, sim >= 0.45) | 275 | 5.4% |
| corrected (eye-review, §6) | 6 | 0.1% |
| uncertain (segment present, sim < 0.55) | 711 | 13.9% |
| missing (no segment) | 537 | 10.5% |
| false_entry (confirmed, §6) | 3 | 0.1% |
| **total** | **5,131** | |

**Clean Greek headword: 3,880 / 5,131 (75.6%).** Each record carries
`ocr_greek`, `ocr_greek_raw`, `ocr_page`, `ocr_line`, `sim`, `verdict`.
(4,591 records carry some Greek value; the extra 711 are the
`uncertain` set — a proposed headword at low similarity, not a clean
one.)

Important: the "uncertain" verdict over-flags. The eye sample (§6)
shows most uncertain pairings are CORRECT — the garbled term is just
very lossy (e.g. `kdprrw` -> κάμπτω, `métw` -> πιέζω, `mds` -> πιθός,
all correct at sim 0.44–0.50). Do not treat "uncertain" as "wrong".

## 6. Flagged review and fresh accuracy sample (eye-verified)

Four fresh pages, spread across the alphabet (PDF 120, 250, 380, 470),
eye-read from the rendered scans and compared against the mapping.
46 DB entries checked:

- **37 fully correct (80.4%)** — Greek headword exactly right.
- **2 pairing-right, value-wrong** — OCR read τ as π:
  `πτρημα` should be τρῆμα, `πριετία` should be τριετία (both p470).
  Corrected in the mapping.
- **4 missing or shifted** — δειλός and Δεκά-πολις (p120; detector
  segments existed, DP missed them — corrected); τριάκοντα /
  τριακόσιοι (p470; detector missed τριάκοντα, DP shifted the pairing
  — corrected).
- **3 false DB entries** — `deity` (p120, English gloss inside the
  δεισι-δαίμων entry), `Thackeray` (p380, author citation inside the
  πῆχυς entry), `animals` (p470, English word inside the τρίζω entry).
  Two were correctly left unmatched; `deity` had been wrongly paired
  by gap recovery to the fragment `ἴογ` — corrected to `false_entry`.
  Sample false-entry rate 3/46 ≈ 6.5%, higher than the earlier ~3.5%
  estimate. The same garbled term `Thackeray` recurs at db_idx 4609
  (not eye-verified; flagged as a candidate in the mapping note).

Corrections applied: 9 records (6 `corrected`, 3 `false_entry`),
logged in `review_log.json` with before/after values and notes.
Per-page scores: p120 6/9, p250 10/10, p380 10/11, p470 11/16 fully
correct (p470's shortfall is the τριάκοντα shift + the two π/τ values).

Pilot validation of the mapping (strict stripped-form match) gives
39/54 (72%), but it UNDERSTATES accuracy: it penalizes OCR variants
the eye sample counts as correct-or-fixable (diacritic doubling
προ-εῖἴδον, ν->γ ναύτης/νεκρός, π/τ). The eye sample's 80.4% fully
correct, with another ~4% fixable by the π/τ correction, is the
honest number for the aligned+recovered set.

### The bigger finding: the DB is missing real entries

On the same 4 sample pages, the fresh OCR found **14 real lexicon
entries that have no DB row at all**: p120 δειλιάω, δεισιδαιμονία,
δέκα, δέκα-δύω, δέκα-ἕξ, δέκα-οκτώ, δέκα-πέντε, δεκατέσσαρες;
p250 Κανανίτης, Καπερναούμ; p380 πιάζω, πιθανολογία, Πιλάτος;
p470 τρίστεγος. (Plus cross-refs κάμοι, Πιλάτος is a v.s. entry.)

Mechanism, verified in the djvu text: the Round 4 parser dropped
headwords whose djvu line starts with the garbled † marker
(`t Sedidw` = δειλιάω, `*t SerotBatpovia` = δεισιδαιμονία,
`t Sexa-80w` = δέκα-δύω, etc.) and some others (`Séka` = δέκα).
The 2,336 unused Greek-looking segments include these plus false
segments (continuation lines) — do NOT quote 2,336 as the missing
count. The sample suggests the DB's 5,131 rows undercount the
lexicon by a real but unmeasured amount; p120 (8 missing) is likely
an outlier (a page dense with †-marked entries). A full count needs
a re-parse of the djvu text with a fixed entry detector (§8).

## 7. Systematic failure modes

1. **Detector misses entries with no morphology signal** after the
   comma (τριάκοντα, προ-ευαγγελίζομαι, προέχω, δέκα): the headword
   is followed by `, οἱ, αἱ, τά` or garbled morphology the signals
   do not recognise. This is the largest single cause of the 537
   missing.
2. **π/τ and ν/γ OCR confusions in headwords** (τρῆμα -> πτρημα,
   τριετία -> πριετία, ναύτης -> γαύτης, νεκρός -> γεκρός).
   A targeted post-pass (τ/π and ν/γ swap + re-score against the
   garbled term) would fix a visible slice of the uncertain set.
3. **Diacritic doubling** on προ-εἶδον-type words (`προ-εῖἴδον`) —
   the pilot's single miss, still present in the full run.
4. **Spurious leading capitals** before real headwords (misread
   entry-start markers); the variant logic handles most of these
   but occasionally strips a genuine capital (Ναιμάν -> `αιν`).
5. **Entries starting mid-line** after the previous entry ends —
   Tesseract line breaks do not respect entry boundaries; the
   segmenter can only catch these when a morphology signal follows.
6. **EM confusion-map learning is unreliable** — learned σ->o,
   π->m, θ->o, δ->s from trusted pairs (sim >= 0.65) but these look
   like artifacts of misaligned pairs; the hand map + variant logic
   did most of the work. Do not trust the learned map as ground truth.

## 8. Remaining gaps

- 711 uncertain + 537 missing entries (24.3%) still need review or a
  better detector. The highest-value next step is a detector pass
  aimed at failure mode 1 (no-signal entries) plus a π/τ, ν/γ
  re-score pass on the uncertain set.
- DB-missing real entries (§6): needs a djvu re-parse with a fixed
  entry detector (handle the †-prefix lines) to recover their
  English definition text from djvu — the grc-only OCR cannot supply
  English text. Separate task; not part of this merge.
- False entries: 3 confirmed; sample rate suggests more (roughly
  3–7% of 5,131). A full false-entry sweep needs an English wordlist
  check against the garbled terms — not attempted here (pure
  lowercase-ASCII is NOT a signal: 1,608 real terms garble that way).
- Appendix pages (PDF 512–536, Appendix A/B verb forms) have no DB
  entries and were not aligned; out of scope for this merge.
- The pilot's flagged-review estimate (~8%, ~420 entries) did not
  hold: the flagged set is 1,248 entries (24.3%). The 4-page eye
  sample is the review that was actually done; a full 1,248-entry
  eye pass was not feasible in this run.

## 9. Merge-design proposal (proposal only — do not implement)

Grounded in the current code (`api/app.py`, `api/study.py`):
`dictionaries` is `(id, source_id, term, text)`; `/v1/dictionary`
keys on `lower(d.term) = ?` (exact match on the garbled term) and
`DictionaryEntry` returns `{term, text, source}` with no Greek field.

1. **Column:** add nullable `dictionaries.greek_term TEXT` holding
   the verified Greek headword. Keep `term` (garbled) untouched as
   the stable key — existing lookups and tests key on it, and
   overwriting it would break them. Also add `greek_term_norm TEXT`
   (diacritic-stripped, lowercased) so lookups can match without
   accents.
2. **Merge scope (first pass):** only verdicts `aligned`,
   `recovered`, `corrected` — 3,880 rows. `uncertain` and `missing`
   stay NULL until reviewed. `false_entry` rows get NO Greek term;
   their deletion is a separate decision for Jeremiah (do not
   silently delete — the English text is still served today).
3. **Endpoint:** `/v1/dictionary` lookup becomes
   `lower(d.term) = ? OR lower(d.greek_term_norm) = ?` (Greek query
   normalized the same way), so `?term=ναυαγεω` finds ναυαγέω.
   Response gains optional `greek_term` (null for non-Abbott-Smith
   rows) — backwards compatible. `/v1/dictionary/sources` entry
   count for `abbott_smith` is unchanged (5,131).
4. **DB-missing real entries (§6):** do NOT add new rows in this
   merge. New rows would have a Greek headword but no usable English
   definition (grc-only OCR renders English as gibberish). They
   belong to the djvu re-parse follow-up in §8, which can supply
   their English text from djvu and their Greek headword from this
   run's segments.
5. **Tests to add at merge time:** Greek-term lookup (exact,
   case-insensitive, accent-insensitive), `abbott_smith` still absent
   from `lexicon` (existing assertion), and a count test that the
   merged rows equal the mapping's aligned+recovered+corrected set.
   No push/deploy/bundle swap without Jeremiah's go-ahead, per the
   standing rule.

## 10. Files

- Report (this file): `ABBOTT-SMITH-FULL-OCR-RUN-20261118.md`
- Pilot report: `ABBOTT-SMITH-OCR-PILOT-20261118.md`
- Staging: `data/staging/abbott_smith_full_run/` — `pages/`,
  `ocr/`, `scripts/` (`run_full.py`, `segment.py`, `djvu_pages.py`,
  `align.py`, `em_align.py`, `gap_recovery.py`, `proto_text_align.py`),
  `logs/`, `segments.json`, `djvu_pages.json`, `mapping.json`,
  `review_log.json`, `review/` (eye-check crops for pp. 120, 250,
  380, 470).
