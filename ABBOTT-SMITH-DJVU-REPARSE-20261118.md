# Abbott-Smith Djvu Re-parse — 2026-11-18

Staging-only. Live DB untouched, nothing merged, no API or test changes, no push/deploy.

## 0. Verdict in one paragraph

The Round 4 parser dropped real entries whose djvu line starts with the garbled
dagger marker, and it admitted English words inside definitions as entries.
The re-parse fixes the detector, reproduces the live DB exactly with the old
detector first, then recovers **625 real entries** the live DB was missing and
counts **198 false entries** (3.86% of 5,131) now sitting in the live DB.
Reconciled: Abbott-Smith should have **5,558 real entries** (4,933 real rows
already in the DB + 625 recovered). Clean Greek headwords rise from 3,880 to
**4,458 (80.2%)** once the recovered rows are merged and the false rows'
wrong pairings are removed. **1,100 real rows still have no Greek**
(691 uncertain, 409 missing). All 14 sample-page recovered entries were
confirmed by eye against the rendered scan pages. The false-entry deletion
and the merge itself are separate decisions for Jeremiah — nothing is deleted
or merged by this report.

## 1. The detector bug and the fix

### 1.1 The bug

The Round 4 parser (`scripts/parse_round4_abbott_smith.py`) drops a headword
when its djvu line starts with the garbled dagger marker. In the djvu text
layer the dagger renders as Latin `t` (`t Sedidw`, `*t SerotBatpovia`),
as `¥` (U+00A5), or inside a `*t` / `+t` / `**t` prefix. The old `ENTRY_RE`
does not accept those prefixes, so the line never becomes an entry start.
On just 4 sample pages (PDF 120, 250, 380, 470) that lost 14 real entries.

Sibling gaps the re-parse exposed and fixed:

- **Case:** morphology signals matched case-sensitively, so `v.S.` / `v.s.`
  (vs `V.S.`) and similar variants were missed.
- **Article signals:** `, oi` / `, ai` / `, ra` / `, ta` must match as a
  PAIR (`δέκα, οἱ, αἱ, τά`), not a lone match — a lone `, ra` / `, ai`
  fires on English words like `radiance`, `airnua`.
- **Cross-ref signal:** for `t`-prefixed lines only, `, =` is a valid
  cross-ref signal (e.g. `κάμοι = καὶ ἐμοί`).
- **Wrapped morphology:** `fix_wrap` (joining the next line into the
  morphology probe) was measured and REJECTED — it borrows the NEXT
  entry's signal and admits 472 candidates, overwhelmingly English
  continuation fragments. Kept in the script as a measured variant only.

### 1.2 Per-fix contributions (same djvu.txt, body = 0-based lines 876-31650)

| Fix | New starts | Notes |
|---|---|---|
| fix_t (dagger as Latin `t`) | +487 | `t ` / `*t ` / `+t ` / `**t ` + headword |
| fix_case (case-insensitive signals) | +51 | `, ro` and `, to` kept case-sensitive: the first attempt made them case-insensitive and admitted ~197 false positives by matching `, Ro` (Romans citations) |
| fix_signals (pair-article) | +2 | article signals must match as a pair |
| fix_yen (`¥` = dagger) | +60 | 87 body lines start with `¥` |
| fix_tref (`, =` for t-lines only) | +3 over fix_t | cross-ref signal, t-prefixed lines only |
| fix_wrap | REJECTED | +472 candidates, overwhelmingly false |
| **All fixes (minus wrap)** | **633 new starts, 5,764 total rows** | Zero old starts lost |

A few lines (e.g. `*¥ xaitovye` = καίτοι) are found only by the combination
of fixes, not by any single fix: 30 new starts are found by no single fix,
12 only by fix_case+fix_wrap in combination.

### 1.3 The sim gate is unreliable in both directions

Each new start was scored against fresh-OCR segments on its PDF page (±1),
reusing the full run's confusion-map similarity, in two passes (all segments,
then unused segments only: 4,588 used of 6,764; 2,448 unused). The similarity
score was NOT used as a verdict, because it fails both ways:

- Real entries often score low: the segmenter misses short dagger entries
  (no standalone δέκα or τρεῖς segment exists on PDF 120/469; garbles like
  `mdtw` for πιάζω score ~0.22).
- False continuations can score high by stealing a neighbour's segment
  (e.g. `persons` vs τρόπος; `Nayos` pairs with παγίς at sim 0.8, but the
  true Greek is πάγος — the παγίς segment belongs to the Ἄρειος πάγος
  context in the same line).

The alphabetical-order check was also discarded (442/567 "false" — garbled
first letters vary too much). Acceptance of the 622 detector recoveries rests
on entry SHAPE (headword + morphology + definition + citations), verified
line by line against the previous entry, not on similarity.

## 2. Reproduction check

Re-running the Round 4 detector (`scripts/parse_round4_abbott_smith.py`,
copied to staging with output redirected) reproduces the live DB:

- 5,131 starts, same order as the live DB rows ordered by id.
- Signal counts identical to the Round 4 report (", -" 3,068; "[in LXX"
  1,010; ", to" 334; "V.S." 159; "indecl." 158; "(<" 92; "adv." 68; "WH,"
  67; "Rec." 36; ", 6," 32; "prep." 26; ", ro" 19; "prop." 18; "subst."
  16; ", 7," 13; "—" 6; "adj." 5; "imperat." 4).
- One nuance: 1 headword differs by a leading-¥ strip (row 1514:
  baseline `t'EXAnnams` vs live `¥t'EXAnnams`); order is identical.

The fixed detector loses zero old starts: all 5,131 reproduce, plus 633 new.

## 3. Recovered entries: 625

### 3.1 Detector recoveries: 622 accepted of 633

The 11 rejected fix_case candidates are English continuations, not entries:
`relative`, `amd`, `as`, `morot`, `between`, `hyacinth`, `written`, `l.c`,
`R` x2, `Edd`. The other 40 fix_case candidates are real. The 138 weak
non-fix_case candidates (unused-sim <0.45) all show true entry shape.

Every accepted row carries its English definition text from the djvu
(entry text runs to the next start; `reparse.db` holds it, 0 rows with
empty text) and a candidate Greek headword from an unused full-run OCR
segment. Unused-segment similarity bands for the 622:

| Band | Count | Meaning |
|---|---|---|
| ≥0.55 (strong) | 341 | segment Greek probably right |
| 0.45-0.55 (middling) | 140 | segment Greek plausible, eye-check advised |
| <0.45 (weak) | 141 | segment exists but similarity is low; Greek is the segment's best guess, eye-check advised |
| No segment | 0 | every accepted detector recovery has an unused-segment pairing |

### 3.2 Manual recoveries: +3 (no principled detector rule catches them)

| Djvu line | Greek | Evidence |
|---|---|---|
| `mdtw` (body 22501) | πιάζω | morphology `[in LXX` wrapped onto the next line; Greek from PDF 380 segment line 7; eye-confirmed on the scan (see §3.3) |
| `LAC Vier v.s. Kadapvaovp.` (file line 15227) | Καπερναούμ | standalone line between κανών and καπηλεύω; two-token headword, no comma; NO Καπερναούμ segment exists on PDF 250; Greek certain from alphabetical position + cross-ref target `Kadapvaovp` = Καφαρναούμ; eye-confirmed on the scan |
| `t 8exa-oxtd, T for déxa dxro, eighteen` (file line 7088) | δέκα-οκτώ | no morphology signal of its own; Greek from "eighteen" + `déxa dxro`; no segment; eye-confirmed on the scan |

### 3.3 Eye-verification against the rendered scan pages

All 14 sample-page recovered entries confirmed by eye on PDF 120, 250, 380,
470 (printed pp. 100, 230, 360, 450; renders in
`data/staging/abbott_smith_full_run/review/p{120,250,380,470}_{top,bottom}.png`):

- PDF 120: δειλιάω ("† δειλιάω, -ῶ (< δειλία)... to be cowardly, timid,
  fearful: Jo 14:27"), δεισιδαιμονία ("*† δεισιδαιμονία, -ας, ἡ...
  fear of the gods... Ac 25:19"), δέκα ("δέκα, οἱ, αἱ, τά, ten:
  Mt 20:24"), δέκα-δύω, δέκα-ἕξ, δέκα-οκτώ ("† δέκα-οκτώ, T for δέκα
  ὀκτώ, eighteen: Lk 13:4"), δέκα-πέντε, δεκατέσσαρες.
- PDF 250: Κανανίτης ("Κανανίτης, v.s. Καναναῖος."), Καπερναούμ
  ("Καπερναούμ, v.s. Καφαρναούμ." — standalone line between κανών and
  καπηλεύω); κάμοι ("κάμοι = καὶ ἐμοί, v.s. ἐγώ.") also visible.
- PDF 380: πιάζω ("πιάζω (cf. MGr. πιάνω...)... to lay hold of: Ac 3:7...
  to take, capture, apprehend"), πιθανολογία ("* πιθανολογία, -ας, ἡ...
  persuasive speech: Col 2:4"), Πιλάτος ("Πιλάτος, v.s. Πειλᾶτος.").
- PDF 470: τρίστεγος ("**† τρίστεγος, -ον (τρεῖς, στέγη)... of three
  stories: τὸ τ. (sc. οἴκημα), the third story, Ac 20:9").

14 of 14 confirmed. No recovered entry on the four sample pages failed
the eye check.

### 3.4 Known wrong segment pairings (12 recovered rows)

For these 12 the segment Greek CONTRADICTS the definition (except
`dpetpopar`, whose segment agrees but at low sim 0.421). At merge time
their Greek must come from the djvu line + definition, NOT the segment:

| Djvu headword | Segment says (sim) | True Greek | Why |
|---|---|---|---|
| `SerypatiLw` (body 6156) | δειλιάω (0.333) | δειγματίζω | etymology `(<< dSetyya)` = `(<< δειγμα)`; "to make a show", Col 2:15. Correction to the full-run report: this line is δειγματίζω, NOT δειλιάω; δειλιάω is the separate entry at body 6177 |
| `2€-.cydw` (9953) | ἐξ-ουδενόω (0.286) | ἐξισχύω | "to have strength enough" |
| `Muppa` (18623) | οὐρανῶν (0.5) | μύρρα | v.s. μύρον |
| `Nayos` (20807) | παγίς (0.8) | πάγος | v.s. Ἄρειος (πάγος); the παγίς segment is the neighbour's word |
| `odpavd0ev` (20554) | οὐσία (0.286) | οὐρανόθεν | "from heaven" |
| `maduvyeveoia` (21004) | πανπληθεί (0.381) | παλιγγενεσία | "new birth" |
| `otkov` (14447) | Ὥροην (0.4) | οἴκοι | "at home", Ac 24:27; eye-check recommended |
| `Spordtw` (19832) | ὁλοτελής (0.4) | ὁμοιόω | "to be like", Mt 23:27 |
| `dpetpopar` (19794) | ὀλοθρευτής (0.421) | ὀλοθρευτής | segment AGREES; low sim only, eye-check recommended |
| `cup-pdvysts` (26503) | συμ-μορφίζω (0.3) | συμφωνία | "concord, agreement"; eye-check recommended |
| `pdx` (30567) | ᾧδή (0.333) | ψάω | "to rub", Lk 6:1; eye-check recommended |
| `épa` (11186) | ἡμέραι (0.444) | εἶπα | aorist of λέγω, v.s. λέγω p. 496 |

### 3.5 Resolved: the body 6199 "detector gap" is not a gap

Line body 6199 `* Serot-Saipwv, -ov (<< deidu, to fear; Saipwy, deity),
reverent to the...` (δεισιδαίμων) was flagged as missed by both detectors.
Running the actual detector function on it returns
`('Serot-Saipwv', ', -')` under both the old and the fixed detector, and
the entry IS in the live DB (id 141680, row 1063, body 6199) and in
`reparse.db`. It was never missing. Its continuation line (body 6200) is
the false `deity` entry #1 (see §4.2). No detector change follows from this.

## 4. False entries in the live DB: 198

### 4.1 Method

The wordlist `words_alpha.txt` (dwyl/english-words, 370,105 words, fetched
Nov 18, 2026 — NOTE: it lives in /tmp, which is ephemeral; re-download for
any re-run) matched **310 old headwords** (275 distinct). Each was bucketed
by the position of the first morphology signal in the detector's probe, then
adjudicated line by line against the previous entry's text. A second scan
matched lines starting with a scholar/author name (proper names are not in
the wordlist) and found 10 more. The wordlist only builds a candidate pool,
never a verdict: real entries whose headword garbled to an English word
exist (e.g. `dye` = δεῦτε, `pods` = μισθός/πόνος, `hip` = λίψ, `modus` =
πολύς, `Box` = βοή, `Kas` = Κῶς, `Tats` = παῖς, `Pax` = Ῥαχήλ), and the
eye test is whether the line reads as headword + morphology + definition
(real) or as definition prose continuing the previous line's sentence
(false).

### 4.2 The mechanism

A wrapped continuation line starts with an English word + comma, and a
morphology signal fires late in the probe on definition prose: ", to" on
", too" / ", to <verb>", "subst.", "[in LXX", "indecl.", "WH,", "Rec.",
"prep.", "—". The signal alone never discriminates. Four mechanisms were
confirmed visually on the scans:

- `deity` #1 (id 141681, body 6200): continuation of δεισιδαίμων — the
  scan reads "(< δειδω, to fear; δαίμων, deity), reverent to the deity,
  religious; compar. -μονεστέρους (AV, too superstitious..."; the
  detector fired on ", to" inside ", too superstitious".
- `Thackeray` #1 (id 144307, body 22495): citation inside πῆχυς's
  definition — the scan reads "(for Att. -εων, v. WH, App., 157;
  Thackeray, Gr., 151; Deiss., BS, 153), [in LXX chiefly..."; fired on
  "[in LXX".
- `animals` (id 145300, body 28194): continuation of τρίζω — the scan
  reads "1. prop., of sounds by animals, to cry, chirp, etc."; fired on
  ", to cry".
- `needle` (id 145320, body 28268): tail of τρῆμα's definition — the scan
  reads "a perforation, hole: ῥαφίδος, Mt 19:24, WH, txt."; the djvu
  "needle, Mt 19:24 (WH, txt., ῥαφίς)" is that tail.

### 4.3 Count, by bucket

| Bucket | Rows | False | Real |
|---|---|---|---|
| English-word candidates, first signal ≤15 chars ("to"-openers: line starts `word, to ...`) | 60 | 59 | 1 (`ness` = νήφω, "to be sober", 1 Th 5:6 — the sole real `, to` opener) |
| English-word candidates, first signal ≤15, other signals (morphology at pos ≤2 = SAFE) | 98 | 0 | 98 (spot-checked 19 of 98, all real entry shape) |
| English-word candidates, first signal ≤15, other signals (FRAGILE: gloss/citation precedes the signal) | 47 | 36 | 11 (`ads`, `Box`, `Boas`, `Kas`, `Tats`, `hip` = λίψ, `mod` = ποῦ, `Pax` = Ῥαχήλ, `modus` = πολύς, `pirn` = φίλος-slot cross-ref, `yas` = χλαμύς) |
| English-word candidates, first signal 16-40 chars | 68 | 64 | 4 (`Sei` = δεῖ, `vod`, `ays`, `gas`) |
| English-word candidates, first signal 41+ chars | 35 | 29 | 6 (`hither` = δεῦτε, `before` = πρό, `against` = κατά, `Tas` = πᾶς, `tis` = τίς, `change` = διαλλάσσω) |
| English-word candidates, paren form | 2 | 0 | 2 (`Sid` = διά, `iSe` = ἴδε) |
| Proper-name / scholar-name starts (outside the wordlist) | 10 | 10 | 0 |
| **Total** | **320** | **198** | **122** |

The 10 proper-name false rows: `Thackeray` x2 (144307, 145226),
`Moffatt` (142026, citation inside αὐτός), `Tr` (143058, Trench mg.),
`Plut` x2 (143473, 143598, Plutarch citations), `Thuc` (144356),
`Thayer` (144459), `Dalman` (144592), `Swete` (144960).

Two adjudications rest on direct verification, not just reading: `fatherland`
is FALSE — the πατρίς headword line `martpis` is id 144193 at body 21892,
so body 21899 is the πατρίς definition's gloss line after a blank line.
`behold` is FALSE — the σκοπέω headword line `oxoméw` is id 144837 at body
25665, so body 25667 is σκοπέω's gloss line.

Correction to an earlier claim: `crate` is FALSE, not real. The ἁγιάζω
entry is `dyidfw`; `crate, sanctify ; [in LXX...` is its continuation
line ("to make holy, consecrate, sanctify; [in LXX...").

### 4.4 The 3 known false entries — actually 5 rows / 3 distinct words

All confirmed in the live DB:

- `deity` id 141681 (body 6200, continuation of δεισιδαίμων) and id 142798
  (body 13285, continuation of ἱερός; fired on "subst.").
- `Thackeray` id 144307 (body 22495, citation inside πῆχυς) and id 145226
  (body 27775, citation inside τεσσαράκοντα; fired on "indecl.").
- `animals` id 145300 (body 28194, continuation of τρίζω; fired on
  ", to cry").

The full-run mapping caught only 3 of the 198 as `false_entry` (deity #1,
Thackeray #1, animals). The other 195 were classified `missing` (128),
`recovered` (42), `uncertain` (20), `aligned` (5) — and **47 of the 198
false rows were given a "clean" Greek headword by the full-run alignment**
(42 `recovered` + 5 `aligned`), i.e. a real neighbouring segment stolen by
a false row (e.g. `ava` → ἀνὰ at sim 1.0, `xii` → χὶΐ, `Kors` → κενός,
`riots` → πίστις, `ort` → ὅτι). Those 47 pairings are wrong and disappear
with the deletion; they must not be carried into the merge.

False rate: **198 / 5,131 = 3.86%**. The full-run report's "~3.5%"
estimate is close; the counted number is 3.86%.

## 5. Reconciled totals

| | Count |
|---|---|
| Live DB rows (abbott_smith) | 5,131 |
| False entries in the live DB (§4) | −198 |
| Real entries already in the live DB | 4,933 |
| Recovered real entries (§3) | +625 |
| **Total real Abbott-Smith entries** | **5,558** |
| Old real rows with clean Greek (full-run aligned/recovered/corrected, minus the 47 false rows' wrong pairings) | 3,833 |
| Recovered rows with a Greek headword | 625 (623 segment + 2 djvu-derived) |
| **Total with a Greek headword** | **4,458 (80.2% of 5,558)** |
| Old real rows still without Greek | 1,100 (691 uncertain + 409 missing) |

Greek confidence among the 625 recovered: 341 strong segment (unused-sim
≥0.55), 140 middling (0.45-0.55), 141 weak (<0.45), 1 manual segment
(πιάζω), 2 djvu-derived (Καπερναούμ certain; δέκα-οκτώ eye-confirmed).
The 12 rows in §3.4 need djvu-derived Greek instead of their segment.

What remains uncertain/missing after the merge: the 1,100 old real rows
(691 uncertain, 409 missing) keep Greek NULL. Nothing in this re-parse
supplies their Greek — that would need a fresh OCR pass with a better
segmenter, or the TEI path (§2.3 of the tracker, still unattempted).

## 6. Updated merge proposal (proposal only — needs Jeremiah's go-ahead)

The full-run report said "do NOT add new DB rows in the merge (grc-only
OCR cannot supply their English text)". That no longer holds: the re-parse
supplies the English text from the djvu (`reparse.db`, entry text to the
next start), so new rows CAN be added.

**What merges now:**

1. Add nullable `dictionaries.greek_term` + `greek_term_norm`, keep the
   garbled `term` as the stable key (unchanged from the §9 proposal).
2. Fill Greek for the 3,833 old real rows with clean Greek (full-run
   verdicts aligned / recovered / corrected), excluding the 47 false rows'
   pairings — those rows are deleted, not merged.
3. Add the 625 recovered rows as NEW rows: garbled term as key, English
   text from `reparse.db`, Greek from the unused-segment pairing, with a
   confidence band recorded (strong 341 / middling 140 / weak 141) —
   except the 12 rows in §3.4, which take djvu-derived Greek, and the 2
   djvu-derived rows (Καπερναούμ, δέκα-οκτώ).
4. `/v1/dictionary` matches on garbled term OR normalized Greek
   (unchanged).

**What still stays out:**

- The 1,100 old real rows (691 uncertain, 409 missing) keep Greek NULL.
- The 12 segment pairings in §3.4 (use djvu-derived Greek instead).
- No bundle swap, no PHOS-USE-IN-PACKS steps, no Flockpath v2 work —
  all still need separate approval.

**Separate decision — false-entry deletion (NOT part of the merge):**

Delete the 198 rows listed in
`data/staging/abbott_smith_reparse/false_entry_ids_final.json` (live DB
ids, verified present in the DB). Deletion is its own decision because it
removes rows from a shipped source; the merge works either way (the merge
simply skips the 198 ids), but the false rows stay searchable until they
are deleted.

**Open question for Jeremiah (decisions one by one):**

1. Merge the 625 recovered rows + fill the 3,833 Greek headwords now?
2. Delete the 198 false rows?
3. The 141 weak-segment recovered rows: merge with a low-confidence flag,
   or hold them for eye-check first? (Recommendation: merge with the flag;
   the entry shape is verified and the Greek is the segment's best guess,
   and holding 141 rows blocks the other 484 for no reason. But it is his
   call.)

## 7. Staging inventory

All under `~/workspace/scripture-desk/data/staging/abbott_smith_reparse/`:

- `reparse.py` — fixed detector v3 (+ variants, incl. the rejected
  fix_wrap as a measured variant).
- `reparse.db` — 5,764 rows (`dictionaries` + `body_line_idx`); English
  text for every row, 0 empty.
- `repro_old.db` — 5,131 rows, old-detector reproduction.
- `starts_diff.json` — the 633 new starts (body_line_idx, file_line,
  headword, signal, found_by, line).
- `validation.json` / `validation_unused.json` — per-new-start best
  segment (overall + unused-only), with sim and Greek.
- `recovered_accepted_with_greek.json` — the 622 accepted detector
  recoveries with their unused-segment Greek.
- `old_starts_with_signal.json` — per-row body_line_idx + signal for the
  5,131 old starts.
- `english_word_candidates.json` (310 rows), `english_word_buckets.json`,
  `english_word_buckets2.json`, `english_word_buckets3.json` — the
  false-entry candidate pool and buckets.
- `false_candidates.json` (41-row high-risk set),
  `false_candidates_morph_fragile.json` (47 fragile rows),
  `fragile_adjudication.json` (47 verdicts),
  `name_start_candidates.json` (19 scholar/author-name rows),
  `nonwordlist_ascii_candidates.json` (dead end — garbled Greek is ASCII
  too, so the filter is useless; superseded by the name scan),
  `titlecase_candidates.json` (686 rows — same dead end: garbled Greek
  proper nouns are Titlecase too).
- `false_entry_ids.json` (152, intermediate), `false_entry_ids_final.json`
  (**198, the deletion list**).
- `parse_repro_old.py`, `reparse.log`, `repro_old.log`, `validate.py`,
  `validate_unused.py`, `weak_dump.txt`.

Live DB untouched throughout (verified: no writes to `data/study.db`;
the only live-DB operations were read-only SELECTs). First1KGreek TEI
file untouched.

## 8. Decisions log (this task)

- Nov 18, 2026: Jeremiah — "Hold for the djvu re-parse first" (before
  merging the clean 3,880 Greek headwords). This report is that re-parse.
- Merge and false-entry deletion both await his go-ahead, one decision
  at a time.
