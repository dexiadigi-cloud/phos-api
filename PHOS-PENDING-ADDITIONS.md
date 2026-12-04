# Phos — pending additions tracker

Living list of everything still to add to Phos (and, separately, what
Flockpath still needs from Phos). Started Nov 16, 2026, at Jeremiah's
request ("Keep track of everything we need to add to Phos too").

**Current state (Nov 17, 2026, after the MacLaren tail):** live DB
`~/workspace/scripture-desk/data/study.db` holds **93 sources**,
MacLaren **1,559 rows / 61 books**, API suite **362 passed, 0 failed**
(338 Round-4 baseline + 10 tail tests + 14 Owen gap-fill tests from
`test_round4b.py`, landed separately Nov 17). DB size 1,155,297,280
bytes. Of the 30 works acquired and verified Nov 14 from CCEL /
Internet Archive / Gutenberg, **26 entries are ingested** (27 sources
— Trench counts twice, Synonyms and Seven Churches) and **4 entries
remain**: Princeton journals and the 3 hymnals (Watts, Wesley Poetical
Works, Winkworth/Neale).

**How to use this file:** when an item is done, move it to
"Completed" with the date and the evidence (report file, row counts,
suite result). Do not delete items. An ingest round always needs
Jeremiah's approval first; a bundle swap always needs his approval
first. Nothing in this file authorizes either.

Staging for the 30 works: `~/workspace/scripture-desk/data/raw_direct_20261114/`
(570 MB, 3,446 files, 30 manifests). Verification log:
`~/workspace/flockpath/output/direct-sourcing-verification-20261114.md`.

---

## 1. Ready to ingest when Jeremiah approves

Already acquired and verified; only his go-ahead is missing. Each of
these is partial or caveated — the caveat is part of the item, not a
reason to hold it unless he says so.

(All four §1 items were ingested in Round 4, Nov 16, 2026 — see
Completed. This section is empty until the next round stages new
ready items.)

---

## 2. Needs more sourcing or verification first

Each item names the exact blocker and what would remove it.

### 2.1 MacLaren tail — 9 missing Bible books via IA's 122 items
- **Status:** COMPLETED Nov 16–17, 2026 — moved to Completed below.
  (The item's What/Blocker text is preserved in the Completed entry.)

### 2.2 Owen gap-fill sourcing — vols. XXII and XXIV
- **What:** Hebrews vols. XXII (6:1–7:28) and XXIV (11:1–13:25).
- **Blocker:** neither exists on IA under any searched identifier.
  Candidates noted but NOT acquired: 1980 Baker 4-vol reprint;
  1790/1811 pre-Goold editions. Either mixes editions.
- **What unblocks it:** Jeremiah's edition decision first (§3.1),
  then acquire and verify the chosen edition.
- **Status:** DONE Nov 17, 2026 — see Completed. DECIDED Nov 16:
  1790/1811 pre-Goold editions. Sourced from the Williams 1790
  edition (IA vols. III–IV); the Round 4 manifest had missed that IA
  also holds 1790 vols. 1 and 4, which made a single-edition fill
  possible. 88 rows ingested; report `INGEST-OWEN-GAPFILL-20261117.md`.

### 2.3 Abbott-Smith Greek-keyed path — First1KGreek TEI transcription
- **What:** a Greek-keyed Abbott-Smith (headwords in real Greek).
- **Blocker:** the First1KGreek TEI transcription was not downloaded —
  it sits outside the CCEL/IA/Gutenberg sourcing rule and needs its
  own verification round. The alternative (PDF re-extraction) was not
  attempted.
- **What unblocks it:** a decision to go outside the sourcing rule for
  this one transcription (or to try PDF re-extraction), then acquire
  and verify it.
- **Status:** FULL 536-PAGE OCR RUN DONE Nov 18, 2026 — STAGING ONLY,
  nothing merged, live DB untouched (94 sources, abbott_smith
  5,131). Jeremiah approved the run Nov 18 ("Yes, run the full
  536-page OCR run"). Tesseract 5.3.4, `grc` only, `--psm 6`,
  300 dpi, breathing-fold: **536/536 pages, 0 failed** (render
  ~62 min, OCR ~87 min; two interruptions recovered from on-disk
  state — a pdftoppm filename bug, then a VM restart that lost the
  apt-installed Tesseract and needed reinstall). Mapping
  (`data/staging/abbott_smith_full_run/mapping.json`): clean Greek
  headword for **3,880 / 5,131 (75.6%)** — aligned 3,599, gap-recovered
  275, eye-corrected 6; uncertain 711, missing 537, false_entry 3.
  Fresh 4-page eye sample (PDF 120, 250, 380, 470; 46 entries):
  **37 fully correct (80.4%)**, 2 pairing-right/value-wrong (π/τ
  confusion), 4 missing/shifted, 3 false DB entries confirmed
  (`deity`, `Thackeray`, `animals` — English words inside definitions
  mistaken for entries by the Round 4 parser; sample rate ~6.5%).
  BIG FINDING: the DB is missing real entries — 14 found on the 4
  sample pages (δειλιάω, δεισιδαιμονία, δέκα, δέκα-δύω, δέκα-ἕξ,
  δέκα-οκτώ, δέκα-πέντε, δεκατέσσαρες, Κανανίτης, Καπερναούμ,
  πιάζω, πιθανολογία, Πιλάτος, τρίστεγος); the Round 4 parser
  dropped headwords whose djvu line starts with the garbled †
  marker (`t ` / `*t `). Those need a djvu re-parse with a fixed
  detector — do NOT add new DB rows in the merge (grc-only OCR
  cannot supply their English text). Merge design (proposal only,
  in the report): nullable `dictionaries.greek_term` (+
  `greek_term_norm`), merge only aligned/recovered/corrected,
  `/v1/dictionary` matches on garbled term OR normalized Greek.
  Report: `ABBOTT-SMITH-FULL-OCR-RUN-20261118.md`; staging:
  `data/staging/abbott_smith_full_run/`. The TEI path remains
  unattempted and still needs its own decision if the OCR route
  is ever set aside. UPDATE Nov 18, 2026 — djvu re-parse DONE
  (staging only): 625 real entries recovered, 198 false entries
  counted (3.86%), reconciled total 5,558 real entries, clean
  Greek 4,458 (80.2%); report
  `ABBOTT-SMITH-DJVU-REPARSE-20261118.md`. MERGE DONE Nov 18,
  2026 (Jeremiah approved, decision 1): abbott_smith 5,131 to
  5,756 rows, Greek 4,459, NULL 1,297; `/v1/dictionary` matches
  garbled term OR normalized Greek; suite 383 passed, 0 failed;
  report `ABBOTT-SMITH-MERGE-20261118.md`. FALSE-ROW DELETION
  DONE Nov 18, 2026 (Jeremiah approved, decision 2): the 198
  false rows deleted from the live DB (backup
  `data/study.db.bak-20261118-abbott-false-delete`, sha256-verified);
  abbott_smith 5,756 to 5,558 rows, Greek still 4,459, NULL 1,099;
  suite 383 passed, 0 failed; live-server check confirmed
  `deity` / `Thackeray` return no entry and sources show 5,558;
  report `ABBOTT-SMITH-FALSE-DELETE-20261118.md`. Abbott-Smith
  is now complete at 5,558 real entries; 1,099 rows still lack a
  Greek headword (691 uncertain + 409 missing, minus 1 corrected
  at merge).
- **Update Nov 18, 2026 — DJVU RE-PARSE DONE (staging only, live DB
  untouched):** fixed detector (dagger-as-`t` +487, case +51, pair-article
  +2, `¥` +60, `, =` cross-ref +3; fix_wrap REJECTED, +472 mostly false).
  Old detector reproduces the live DB exactly first (5,131 starts, same
  order, signal counts identical). **Recovered 625 real entries** the DB
  was missing (622 detector + 3 manual: πιάζω, Καπερναούμ, δέκα-οκτώ);
  all 14 sample-page recoveries eye-confirmed on PDF 120/250/380/470.
  **False entries counted: 198 (3.86%)** — English words / scholar names
  inside definitions mistaken for entries (to-openers 59, fragile-morph
  36, sig16-40 64, sig41+ 29, proper names 10: Thackeray x2, Moffatt,
  Tr, Plut x2, Thuc, Thayer, Dalman, Swete); the 3 known ones confirmed
  as 5 rows (`deity` x2, `Thackeray` x2, `animals`). 47 false rows had
  wrongly-paired "clean" Greek in the full-run mapping — those pairings
  die with the deletion. Reconciled: **5,558 real entries** (4,933 real
  in DB + 625 recovered); clean Greek **4,458 (80.2%)** (3,833 old real +
  625 recovered); **1,100 still without Greek** (691 uncertain + 409
  missing). 12 recovered rows need djvu-derived Greek, not their segment
  (segment contradicts the definition; worst case `Nayos` pairs with
  παγίς at sim 0.8, true Greek πάγος). Two earlier claims corrected:
  δεισιδαίμων was NEVER missing (id 141680, in the DB all along — no
  detector gap at body 6199); `crate` is FALSE, not real (continuation
  of ἁγιάζω). The full-run "do NOT add new rows" note is SUPERSEDED:
  English for the recovered rows comes from the djvu (`reparse.db`),
  so new rows CAN be added. Updated merge proposal in the report:
  nullable `greek_term` + `greek_term_norm`, fill 3,833, add 625 new
  rows with confidence bands, 1,100 keep Greek NULL. **Deletion of the
  198 false rows is a SEPARATE decision** (list:
  `data/staging/abbott_smith_reparse/false_entry_ids_final.json`).
  Open questions for Jeremiah, one by one: (1) merge now? (2) delete
  the 198? (3) the 141 weak-segment recovered rows — merge with a
  low-confidence flag, or hold for eye-check? Report:
  `ABBOTT-SMITH-DJVU-REPARSE-20261118.md`; staging:
  `data/staging/abbott_smith_reparse/`.
- **Update Nov 18, 2026 — MERGED (Jeremiah: "Yes, merge now",
  decision 1).** Backup `data/study.db.bak-20261118-abbott-merge`
  (sha256 verified, integrity ok) taken first. Nullable
  `dictionaries.greek_term` + `greek_term_norm` + `greek_confidence`;
  garbled `term` untouched. Filled 3,833 old real rows + added 625
  recovered rows as NEW rows (ids 145748–146372): **abbott_smith
  5,131 → 5,756**. 1,100 old real rows keep Greek NULL as proposed.
  The 198 false rows NOT deleted (separate decision, still open).
  `/v1/dictionary` matches garbled term OR normalized Greek and
  returns `greek_term`; 13 new tests; full suite 383 passed, 0
  failed; live-server check passed on port 8123, stopped after.
  Four eye-verified corrections found during verification (scans
  PDF 119, 417, 443): `Seiypa` is δεῖγμα not δειγματίζω,
  `oup-pwvéw` is συμ-φωνέω not συμφωνία, recovered `cup-pdvysts`
  is συμ-φώνησις not συμφωνία (§3.4 was wrong), `cundevin` is
  συμφωνία (was NULL — its segment had been stolen); plus body
  24807 `6é8m` has NO segment pairing (re-parse claim "every
  recovery has one" wrong for this row) — Greek ῥέδη, eye-confirmed
  on PDF 417. Net: total with Greek 4,459 (not 4,458), old filled
  3,834, NULL 1,297. Report: `ABBOTT-SMITH-MERGE-20261118.md`;
  scripts `merge_abbott_smith_greek.py`,
  `fix_abbott_smith_stolen_segments.py`. Still open: delete the
  198 false rows? (decision 2) and the 141 weak rows (decision 3,
  merged flagged low-confidence as recommended — weak band now
  140 after the `cup-pdvysts` correction).

### 2.4 Princeton journals — full pull (~65 MB) + per-volume verification
- **What:** the 108-vol run (1831–1929): Biblical Repertory /
  Princeton Review lineage, Presbyterian Review, Presbyterian and
  Reformed Review, Danville Quarterly Review. Only 5 sample
  `_djvu.txt` files are staged (3.9 MB), plus the full IA identifier
  inventory `princeton-journals/ia-inventory.csv` (1,005 rows; raw
  title hits 1,631, filtered). PD by date (all runs pre-1930); 1994
  new-series PTR items excluded.
- **Blocker:** the full text-only pull (~65 MB) has not been done, and
  per-volume verification is still owed. Known traps: the inventory
  counts IA items, not volumes; IA metadata years are unreliable; the
  160 `biblicalrepertor*walk` identifiers may all be scans of the
  Walker index volume; PTR vols. 1–9 look thin; vols. 24–27
  (1924–1929) coverage unverified. Text PDFs would be ~1 GB and JP2
  ZIPs ~7–9 GB — avoid both; text-only pull only.
- **What unblocks it:** Jeremiah's go-ahead for the full pull (§3.4),
  then the pull plus per-volume verification against the inventory.
- **Status:** SAMPLE ONLY, by design (Nov 14).

### 2.5 Baptist catechisms — 1695-vs-1764 wording identity
- **What:** whether the staged 1764 Collins printing says the same
  thing as the 1695 printing it stands in for.
- **Blocker:** no 1695 printing was found anywhere (searched Nov 14),
  so there is nothing to compare against. A 1794 IA djvu.txt was
  downloaded and deleted — it was a sermon collection with zero
  mentions of "catechism" (mismatched identifier).
- **What unblocks it:** finding a 1695 printing (WorldCat / HathiTrust
  search outside IA) — or Jeremiah's call to accept the 1764 wording
  as the record and close this item.
- **Status:** DECIDED Nov 17, 2026 — Jeremiah accepted the 1764 wording
  as the record; the 1695 search is closed. Acceptance recorded on the
  source row (rights_basis). The 1764 printing was already ingested in
  Round 4 (114 rows).

### 2.6 Wesley Notes — 2 Samuel 24 gap
- **What:** 2 Samuel 24 has 0 rows in `wesley_notes`. Genuinely absent
  from the staged CCEL pull (the notes subtree ends at ch. 23;
  verified by tracing the CCEL filename scheme). Everything else is
  in: 66 books, 1,188 chapters, 17,872 rows.
- **Blocker:** the CCEL pull has no 2 Samuel 24 to ingest. A fuller
  Wesley source would be needed to fill it.
- **What unblocks it:** Jeremiah's decision (§3.6) on whether to fill
  it from another source, then sourcing that text.
- **Status:** FILLED Nov 17, 2026 — DECIDED "Fill it" Nov 17. CCEL's
  own 2 Sam 24 pages return empty shells (verified live), so the fill
  came from the 1765 IA edition Vol. 2 (per_..._1765_2 djvu.txt),
  cross-checked against the second IA scan of the same edition
  (bim_..._1765_2). 14 rows added (vv. 1, 2, 9, 10, 13, 14, 15, 16,
  17, 18, 21, 22, 23, 24); wesley_notes 17,872 → 17,886; suite 362
  passed, 0 failed. Report: WESLEY-2SAM24-FILL-20261117.md.

### 2.7 Per-hymn PD checks — Watts, Wesley Poetical Works, Winkworth/Neale
- **What:** the 3 hymnal candidates staged Nov 14 — Watts, Psalms and
  Hymns (1719) + Divine and Moral Songs (1715), 1.6 MB; Wesley,
  Poetical Works, 13 vols. (1868–1872), 7.6 MB (CCEL vol. 1 + IA
  vols. 1–13, every "VOL. I–XIII" verified); Winkworth, Lyra Germanica
  + Chorale Book, and Neale, Hymns of the Eastern Church + Mediaeval
  Hymns, 1.9 MB. These are HYMNAL candidates only.
- **Blocker:** no individual hymn has been cleared. Before any hymn
  enters Hymn Desk, each hymn needs words, music, and translation
  each checked as US public domain on its Hymnary page (the standard
  used for the 15 verified Spanish hymns in v53). Extra care for
  Winkworth/Neale: they are translations. CCEL does not carry Neale's
  two hymn books (IA-only). Lyra Germanica Second Series was not
  acquired (IA `lyragermanicasec00winkuoft` exists if wanted later).
- **What unblocks it:** per-hymn Hymnary checks, one hymn at a time,
  recorded in Hymn Desk. Hymnals do NOT go into Phos tables.
- **Status:** IN PROGRESS (Nov 16-17). Master worklist
  `hymn-desk/data/hymn-worklist-20261116.json`: 7,971 hymns, 319 batches
  of 25. Batches 1-51 merged (index 1,304); batches 52-61 merged Nov 17
  (+38 → index 1,342). Wave 1: 38 added, 212 failed (most fails: no
  Hymnary text page). Decisions applied Nov 16: Herbert-adapted hymns
  carry wordsYear 1739/1740 (26 merged entries corrected 1633→1739,
  note `herbert-hamburg-corrections-20261116.md`); HAMBURG tune shipped
  for "The Fifty-Fifth Chapter of Isaiah" (batch 51). The 7 batch-48
  failed hymns stay out (Duke/CPDL path needs Jeremiah's call).
- **Worklist defect (found Nov 17, wave 1):** Wesley vols. 2-8
  (batches 55-114, ~1,519 entries) are contents-only OCR fragments —
  first_line null, titles garbled, kind `hymn_contents_only`. They
  cannot be verified as-is. Rebuild from the IA DJVU body text is
  underway (3 workers: vols. 2-3, 4-5, 6-8; part files + rebuild
  script, master worklist untouched until review). Vols. 4-5 rebuild
  DONE Nov 17 (616 rebuilt, 3 unrecoverable, 26 extra body hymns
  found with no worklist slot — proposed additions, batches not
  renumbered; files `rebuilt-batches-67-91.json`, part files
  `parts/wesley-vol4-body.json` / `wesley-vol5-body.json`; spot-checks
  pass — locations point at the hymn heading, first line follows).
  Verification of rebuilt batches 68-81 + 84-90 dispatched Nov 17
  (82-83 already merged Nov 17, +32 → index 1,374; then +1 more
  Nov 17: batch-082 item 17, the 1749 "Unchangeable, almighty Lord"
  hymn, was skipped by the merge on an id collision with the
  DIFFERENT 1740 hymn of the same first line — the only such
  collision in the whole index (full scan); re-id'd
  `unchangeable-almighty-lord-1749` and added, index now 1,375,
  backup `hymns.json.bak-20261117-unchangeable-1749`).
  Batches 135-144 (Short Hymns vols. 9-13) MERGED Nov 17: +9
  (0/1/1/1/0/0/2/2/0/2) → index 1,384. 241 failed, all no Hymnary
  page. Worklist corrected Nov 17 (backup
  `hymn-worklist-20261116.json.bak-20261117-batch136`): batch 136
  items 8/17/18 were misfiled II Samuel 512/521/522, really
  Deuteronomy 312/321/322 (3/5 OCR confusion, body lines
  5576/5744/5756); the real II Samuel 512 heading ("God smote
  Uzzah", 2SA 6:7) sits at body line 9054 with no verified separate
  text — possible missing hymn, not added. Weak-record add in 144:
  "Naked into the world I came" (PD rests on the 1844 instance's
  "Public Domain" note; cf. batches 53-54 precedent).
  Batches 125-134 (Short Hymns vols. 9-10) MERGED Nov 17: +14
  (0/0/2/1/3/1/1/2/1/3) → index 1,398. 234 failed, all no Hymnary
  page. Second distinct-hymn same-first-line collision found and
  fixed: batch-133 "My God, my God, on Thee I call" 1762 (JDG 16:28)
  vs the 1740 "After a Relapse into Sin" already in the index —
  re-id'd `my-god-my-god-on-thee-i-call-1762`. Batch 128's
  "O my most condescending Lord" skipped as a same-lyrics duplicate
  (worklist double-counts Deuteronomy 322: batch 128 item 19 in its
  proper place, batch 136 item 18 misfiled as 522). HELD OUT of
  batch 133: "At evening to myself I say" (Ruth 2:19, contents 454)
  — line 4 of its 7-line stanza is unreadable OCR garbage (Vol. IX
  p. 147) and two web searches found no full text; stays out until
  a clean scan or one of its 6 Hymnary instances supplies the line.
  Accepted with reasoning: batch-129 "Is it a thing so small"
  (Hymnary PD + exact first-line match + staged Wesley 1762
  attribution; Hymnary's "Unknown" author field does not change the
  PD record, instance 1903 pre-1930). Known shared stanza, not a
  defect: "Oft as I lay me down to rest" ships both as its own hymn
  and as stanza 3 of "Delight in the Word" (batch 127).
  Batches 115-124 (Short Hymns vols. 9) MERGED Nov 17: +33
  (2/2/1/1/7/1/4/6/3/6) → index 1,431. 217 failed: 21 Vol 8
  contents-only (batch 115 items 1-21, no first line), 189 no
  Hymnary page, 4 wrong-hymn/403, 3 decided at extraction against
  earlier tentative ADDs (first-line-sharing distinct texts).
  Tune flags resolved as correctly unshipped: HEREFORD and BOYLSTON
  dominant in instances but no Tune section rendered (B123#12/#17);
  EVAN first-listed but dominance unconfirmed (B124#7). Cento adds
  split correctly into constituent hymns (Benediction / Eternal Sun
  / Lift up Thy countenance, batch 124). Batch 115 items 1-21 (Vol 8
  epitaphs, misc. hymns/poems, Protestant Association cantos)
  sent to the vols. 6-8 rebuild worker Nov 17 as a scope extension
  (part file rebuilt-batch-115-vol8.json); re-verification to follow
  when it lands. New proposed addition: B121#7 unnumbered 4-line
  piece "Know'st Thou not, most righteous God" (2nd stanza of No.
  136 or a separate hymn, not in worklist) — joins the 26 from
  vols. 4-5 awaiting Jeremiah's call.
  Vols. 6-8 rebuild DONE Nov 17 (worker 6/12): 571 rebuilt, 20
  unrecoverable, 6 non-hymn (front matter), 44 part-duplicates
  (worklist double-counts), 44 psalm paraphrases; source batches
  91-115, 597 entries. Batch-115 extension DONE Nov 17: 21/21
  recovered (3 hymns, 18 poems), part file
  `rebuilt-batch-115-vol8.json`, superseding the rebuild's batch-115
  rows (which had wrongly flagged item 20 unrecoverable and item 21
  non-hymn). Assembled `rebuilt-batches-91-115.json` (25 batches,
  621 hymns; batch 91 spliced from vols 4-5 + vols 6-8; spot-checks
  pass — locations point at the heading, first line follows).
  Verification of 91-100 / 101-110 / 111-115 dispatched Nov 17.
  BIG SCOPE FLAG: the vols. 6-8 rebuild found 477 additional body
  hymns with no worklist entry (vol 6: 103, vol 7: 212, vol 8: 162)
  — whole collections the contents parser collapsed (families,
  trinity, psalms, funeral, children). The additions list is RAW
  (OCR-noise first lines, some heading artifacts like "Another." /
  scripture refs as first lines) and NOT ready for verification;
  needs a cleaning pass first, then Jeremiah's call — it would add
  477 hymns to the program. Master-worklist application still waits
  for the vols. 2-3 rebuild (running).
  Vols. 2-3 rebuild DONE Nov 17 (worker 10/15): fresh body
  extraction, 457 body hymns (Vol 2: 186, Vol 3: 271); 444 rebuilt
  entries vs 303 master slots (39 master slots are artifacts with
  no body hymn; ~180 body hymns the master never listed). 8
  already-in-index + 5 cross-book duplicates dropped; 3 unmatched
  body hymns ("An Evening Hymn", "The Sixth Chapter of Isaiah",
  "Hosannau in the highest") included in the rebuilt set. Re-batched
  as supplementary batches 320-337 (444 hymns; 22 spillover excluded
  — 20 Vol 4 batch-67 rows covered by the vols. 4-5 rebuild, 2 Vol 1
  rows already in the index). Verification of 320-329 / 330-337
  dispatched Nov 17. MASTER WORKLIST APPLIED Nov 17 (backups
  `hymn-worklist-20261116.json.bak-20261117-rebuild-apply` and
  `-supersede`; script `apply-rebuilds-to-worklist.py`): vols. 4-5
  spliced into batches 67-91, vols. 6-8 into 91-115, vols. 2-3
  marked (29 unrecoverable, 274 superseded incl. the 11-entry
  collapsed Trinity/Graces slot at contents line 275). Batches
  67-115 now: 1,193 extracted, 24 unrecoverable, 5 non-hymn,
  3 superseded. Batches 55-67: 22 extracted spillover, 29
  unrecoverable, 274 superseded. NOTE on the vols. 2-3 extras: the
  ~180 body hymns the master never listed are verification-ready
  (cleaned rebuilt entries) and are being verified in batches
  320-337 — unlike the vols. 6-8 additions (477, raw, need cleaning
  first). MacLaren tail DONE Nov 16-17 per MEMORY.md (+133 rows,
  61 books; Song of Solomon, Joel, Obadiah, Nahum, Lamentations have
  no MacLaren expositions) — no longer pending.
  Batches 111-115 MERGED Nov 17: +10 (2/2/3/2/1) → index 1,441.
  110 failed, all no Hymnary page (plus 4 unrecoverable, 2 front
  matter, duplicates of failed originals). HELD OUT of batch 112:
  Psalm 84 "How lovely are Thy tents, O Lord" — Hymnary page shows
  no year, contents attributes it to the Arminian Magazine (no
  year); wordsYear null is not shippable, 1743 would be wrong.
  Kept as-is with reasoning: 113/15 "Saviour, whom our hearts
  adore" wordsYear 1781 (Duke/Baker; Hymnary Text Sources says
  1762 — conflict noted, PD unaffected); 114/9 wordsYear 1779 is
  the occasion date (CPDL 1762b entry cannot be this hymn — it
  predates the 1779 execution); 115b/5 wordsYear 1747 is Duke's
  "[1747?]" (Osborn: probably before 1745 — conflict noted).
  113/25 FAILED (three distinct texts share the first line; not
  conflated). 115b merged manually (merge-batch.py takes numeric
  NNN only — note for future letter-suffixed batches).
  Batches 330-337 (supplementary vols. 2-3) MERGED Nov 17: +48
  (11/6/7/7/7/5/3/2) → index 1,489. 141 failed (all no Hymnary
  page), 5 skipped (already in index). Flags resolved: 336 #5
  "Let heaven and earth agree" wordsYear 1740 kept (first
  publication HSP 1740 per Hymnary + staged footnote, though the
  Gloria Patri collection is 1746); 337 #6 BENIFOLD tune null
  (all 10 instances pair it, but no Tune section rendered, so
  first-listed unconfirmed — dominance alone does not ship);
  337 #14 "Blessing to God, for ever blest" accepted (Hymnary
  first line reads plural "Blessings", but the FHB1908 #334
  instance on the same record reads singular, author C. Wesley).
  336 #10 "Hail, holy, holy, holy Lord" correctly failed (Hymnary
  page is the 1767 form; staged 1746 text differs from line 2).
  Batches 320-323 (supplementary vols. 2-3) MERGED Nov 17: +74
  (10/18/22/24) → index 1,563. 26 failed (all no Hymnary page).
  Coordinator fixes before merge: batch 321 lyrics normalized
  (worker wrote "\n\n" after EVERY line; regrouped into stanzas
  on the numbered heads 1..N, verified no line lost or reordered,
  backup `hymn-batch-321.json.bak-20261117-formatfix`); batch 323
  items 5 and 18 wordsYear corrected 1742 → 1741 (Julian: first
  publication 1741 for both; staged text is the HSP 1742
  placement; backup `hymn-batch-323.json.bak-20261117-wordsyear`).
  Tunes shipped: HOUGHTON (323/8, Gauntlett 1861, first-listed AND
  dominant) and AMSTERDAM (323/15, Foundery Collection 1742, only
  tune in the section; composer conflict noted — tune page says
  Johann George Hille, hymnal instances say James Nares; PD either
  way by 1742 publication). Accepted with reasoning: 320/11 and
  320/20 author "Unknown", instances-only ADDs (Hymnary record
  exists, exact first line, 1741 publication + all instances
  pre-1930; "may possibly be Wesley's" caveated in sourceNote);
  322/14 `o-that-i-was-as-heretofore-1742` year-suffixed (plain id
  is a DIFFERENT 1749 hymn in the index; Julian 1749 note describes
  a different 8-stanza-of-6 form, staged 1742 form is 18 stanzas
  of 4 with an HSP 1742 instance); 323/7 tune undecided (HANOVER
  first-listed vs HOUGHTON dominant — none shipped); 323/20
  page-break join "O now let us hear the midnight cry," (9
  syllables vs 8.8.8.8.8.8 meter) kept as the DJVU reading, flagged.
  New proposed addition: "An inward baptism, Lord, of fire" (Luke
  12:50, 8 stanzas, Poetical Works vol. ii p. 196), found inside
  323/21's segment, no Hymnary page, NOT added — needs a later
  supplementary batch. Batches 324-329 dispatched Nov 17 (watch:
  328/9 duplicates 323/18 "Come, let us who in Christ believe" —
  skip the second; 329/25 already in the index as
  `o-thou-eternal-victim-slain` — skip with a verdict note;
  324/21 and 325/2,9,14,15,16,21,24,25 have garbled/epigraph
  first lines).
  Batches 101-110 (vols. 6-8 rebuild: Families, Trinity,
  Preparation for Death) MERGED Nov 17: +35 (9/6/5/1/5/4/2/0/0/3)
  → index 1,598. 204 failed (mostly no Hymnary page; many exist
  only in Duke/UVA/IA/CPDL texts, which do not ship per the
  Hymnary-only rule). 46 ADDED verdicts, 11 part duplicates folded
  into multi-part hymns (101.12/101.22, 102.4/102.8/102.9,
  103.10, 104.7/104.13 cross-batch dups of 101.21/102.2, 105.4/
  105.22, 106.21) — JSON counts verified against the verdicts.
  All Charles Wesley, tune null throughout (106.9 ST. ANNE listed
  in the Tune section but dominance unconfirmed — correctly
  unshipped). Flags resolved at merge by coordinator opening the
  pages: 103.9 `come_thou_all_inspiring_spirit` resolves (rep text
  4 stanzas of 8 lines matching staged, Author Charles Wesley);
  103.17 `full_of_trembling_expectation` resolves (title "In Deep
  Affliction", Author C. Wesley, Scripture Luke 22:44, 58
  hymnals); 110.6 `on-the-margin-of-the-grave` resolves (First Line
  "When on the margin of the grave", Author Charles Wesley,
  Copyright: Public Domain, 2 instances) — instance hymnal names
  were not viewable in the fetched copy, so identity rests on the
  unique phrase (only one Wesley "margin of the grave" text on
  Hymnary) plus authorship; shipped text is the staged 1772
  original. 110.15 "Lo, on the margin of the grave" is a DIFFERENT
  hymn (CPDL 1780a; Duke Arminian Magazine 1779 "An Old Man's
  Prayer") — not conflated with 110.6. New proposed additions:
  106.7 Hymn LX "Holy Ghost, regard our prayers" — Hymnary text
  page EXISTS (1 instance, Songs of the Spirit #d190, 1871) but no
  worklist entry in 101-110; 107.9 "Israel the Father calls His
  son" — found in body text (body line 15233, heading lost in
  OCR), no Hymnary page found yet. Both need a later supplementary
  batch. Worklist corrections noted (do not edit the applied master
  worklist for these): 102.6 is a stanza line and 103.24 a page
  running-head, both mistaken for hymns by the rebuild; 106.4/106.5
  unrecoverable (no first line, no staged location). Failed with
  Watts flags: 101.9/101.11 Duke notes Isaac Watts (1709) as source,
  101.10's stanza is Watts not Wesley (worklist author wrong).
  Slug-held-by-different-hymn warning for future rounds: 104.9
  (Hupton), 104.16 (1746 Whitsunday hymn), 107.21 (Hastings),
  108.5 (doxology) — any future Wesley entry on those first lines
  needs a distinct id (-wesley or -1767).
  Batches 78-81 + 84-90 (vols. 4-5 rebuild: HSP 1749 vol. ii)
  MERGED Nov 17: +100 (7/11/15/10/7/13/9/6/5/9/8) → index 1,698.
  175 failed (all no Hymnary page; many exist only in CPDL/Duke/
  WHS texts, which do not ship per the Hymnary-only rule).
  ADDED verdict lines = JSON counts in every batch (100 total);
  the worker's "hymnary-results.json 274 keys" is a working-file
  quirk only — the verdicts files are the complete record (25
  each). THE BATCH-080 FIX IS DONE: `jesus-was-ever-love-like-
  thine` 1749 ("So strong, and permanent, and pure!") was re-id'd
  to `jesus-was-ever-love-like-thine-1749` BEFORE merging (backup
  `hymn-batch-080.json.bak-20261117-jesus1749`; verdicts noted);
  both hymns are now in the index (1749 suffixed, 1779 plain,
  "Jesus, remember Calvary"). Batch 90 flags resolved: 90.01 uses
  second-line id `father-son-and-holy-ghost-in-solemn-power`
  (first-line stem shared with 89.25 and the 1762 benediction in
  the index — three distinct hymns); 90.09 sourceUrl is the "our"
  slug while the staged first line is "my" (id follows staged,
  105.3 precedent); 90.02 author-block-only ADD accepted (Hymnary-
  confirmed author C. Wesley + HSP 1749 source, same basis as
  80.07/88.07/89.16); 90.25 stub WITH Copyright block ADD accepted
  (Copyright: Public Domain + 2 pre-1930 instances, 89.19
  precedent). 90.12 stays FAILED (instances-only stub, 5 instances
  1808-1874, no author/Copyright) — re-check candidate: confirm its
  HSP 1749 placement and it would qualify under the instances-only
  precedent (79.15 pattern). 90.14 different-hymn trap correctly
  avoided (Hymnary text is "The Voice That Wakes the Dead", not
  the Christian-friends parting hymn). 90.17 duplicate slug with
  86.10 (different hymns — do not reuse). No tune ships in batch
  90; no Herbert adaptations in this wave.
  Batches 68-77 (vols. 4-5 rebuild) MERGED Nov 17: +149
  (24/10/23/15/13/17/15/12/12/8) -> index 1,847. Post-merge
  checks clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633,
  0 empty lyrics. RATE-LIMIT RE-CHECK: batches 71-72 were verified
  under a Hymnary 429, via search instead of direct text-page opens.
  The coordinator re-opened every search-only slug once the limit
  cleared. All 6 search-only ADDED in 71 and all 9 in 72 CONFIRMED
  (71.21's true slug is jesus_we_on_the_words_depend - sourceUrl
  corrected in hymn-batch-071.json). Of the 19 search-only FAILED,
  14 confirmed 404 and 5 were FALSE NEGATIVES, now ADDED: 71.23
  "Jesus, our exalted Head" (instances-only, Songs of the Spirit
  #d227 1871; identity confirmed Wesley, not Anne Steele, by the
  Songs of the Spirit TOC crediting it to Charles Wesley, 1746);
  72.4 "Spirit of Faith, on Thee we call", 72.7 "Spirit of Truth
  descend", 72.9 "Jesus, God of peace and love", 72.13 "Spirit of
  Grace, we bless Thy name" (all four carry explicit Copyright:
  Public Domain + a pre-1930 instance). Lesson: a search-only
  failure is not a 404 - the re-check matters. Tunes shipped in
  68-70 (7, all first-listed AND sole/dominant pairing with PD
  confirmed): 68.12 ASPINWALL, 68.22 MELITA, 69 DUKE STREET, 69
  ASPINWALL, 70 FRANCES, 70 AMSTERDAM, 70 DIADEMATA. AMSTERDAM
  composer inconsistency: the tune page says Johann George Hille,
  hymnal instances say James Nares (batch 323 records Hille, batch
  70 records Nares) - harmonization question for Jeremiah; PD
  unaffected either way (1742 publication). 77.24 identity
  CONFIRMED by direct open: slug o_jesus_full_of_truth_and_grace_
  o_all resolves, "Waiting For the Promise", Author Charles Wesley,
  38 instances - a standalone hymn, not "Weary of wandering".
  Authorship caveats: Whit-Sunday collection authorship unclear
  (John vs Charles per Duke/Baker) in 71-72; Redemption collection
  issued anonymously in 72-73 (Charles took the lead) - all entered
  as Charles Wesley per project convention, flagged in sourceNote.
  90.12 re-check candidate still open.
  Batches 91-97 (vols. 6-7 rebuild) MERGED Nov 17: +51
  (12/10/4/4/8/10/3) -> index 1,898. Post-merge checks clean: 0
  duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0 empty lyrics.
  Coordinator fixes before merge: batch 91 stored lyrics as LISTS
  of stanza strings, not the standard single string - converted
  (backup hymn-batch-091.json.bak-20261117-lyricsfix), content
  unchanged; the merge script would have rejected the batch outright.
  Batch 92: 11 ADDED verdict lines = 10 distinct hymns (items 8-9
  are one hymn, a part-duplicate). Batch 93: TWO same-first-line
  collisions found by the coordinator check (the worker missed
  them) - re-id'd with -1760 before merging (backup
  hymn-batch-093.json.bak-20261117-reid1760; verdicts noted):
  o-lord-our-strength-and-righteousness-1760 (1760 Methodist
  Preachers, "Our base, and head, and corner-stone", vs the 1749
  HSP hymn holding the plain id) and
  shepherd-of-souls-the-great-the-good-1760 (1760 Preachers'
  Prayer for the Flock, vs the 1772 Preparation for Death hymn
  holding the plain id). Fifth and sixth same-first-line collisions
  in the program. Batch 97 flags (worker): 97-19 carries Part I
  only of the four-part Blackwell elegy - decide whether Parts
  II-IV merge under this id later; 97-17 some hymnals attribute to
  John Wesley (Duke says almost certainly Charles); stanza-chunking
  unresolved on 97-13 (171 lines), 97-21 (154 lines), 97-22 (92
  lines); unverified readings on 97-7, 97-15, 97-21, 97-24.
  Batches 98-100 (Hymns for Children, 1763) re-dispatched Nov 17
  after the first 91-100 worker stopped at batch 97; wave 324-329
  still running (324-327 written at last check).
  RESOLVED Nov 17 (was PENDING MERGE FIX): batch 080 contained
  `jesus-was-ever-love-like-thine` 1749 ("So strong, and permanent,
  and pure!") — a DIFFERENT hymn from the 1779 index entry of the
  same first line (batch 114). Re-id'd to
  `jesus-was-ever-love-like-thine-1749` BEFORE merging, and the
  merge added all 15. (Fourth same-first-line collision after
  unchangeable-almighty-lord, my-god-my-god-on-thee-i-call, and
  o-that-i-was-as-heretofore-1742.)
  Master-worklist application waits for the vols. 2-3 and 6-8
  rebuilds so boundary batches 67 and 91 splice cleanly. CORRECTION
  to the earlier note: the contents-only entries ARE verifiable by
  inline body recovery (batches 062/082/083 were completed that way
  before their waves were closed, +32 added); the rebuild-first path
  was chosen for consistency across the remaining ~1,200 entries, not
  because verification was impossible.
  Batches 324-329 (vols. 2-3 supplementary rebuild) MERGED Nov 17:
  +94 (22/23/23/14/7/5) -> index 1,991. Post-merge checks clean: 0
  duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0 empty lyrics.
  WRONG-PAGE VERIFICATION (coordinator catch, new pattern): the
  same-first-line trap struck at the VERIFICATION level, not just the
  id level - 3 workers verified a hymn against the Hymnary page of a
  DIFFERENT hymn sharing its first line. Two failed and were removed
  from their batch JSONs before merging: 326 item 6 "The Same" (1742,
  "O Jesu, full of truth and grace, / O all-atoning Lamb of God") was
  checked against the 1749 "Waiting For the Promise" page (38
  instances, already in the index as batch 77 item 24); the plain slug
  404s (confirmed Nov 17) and no Hymnary text page for the 1742 hymn
  exists (text in Wesley Center Online / Methodist Hymnal 1889 #815
  is NOT Hymnary evidence). 327 item 17 (1741, "If I have sinn'd, in
  Him I trust") was checked against the 1747 "Praying For Faith" page,
  whose Representative Text is the 1747 hymn ("Pity a soul that fain
  would trust") - the worker misread it as "a 2-stanza cento with
  altered readings"; no Hymnary page for the 1741 hymn found (text in
  Duke's 1741 tract only). Both stay out until a Hymnary page is
  found or Jeremiah approves the alternate-evidence path. Third case
  RESOLVED in the new entry's favor: 327 item 18, the 11-stanza
  "Pleading For Restoring Grace" (1741 No. 9), IS the page's hymn
  (Julian note on the page describes exactly it, stanza viii "O God,
  if Thou art love indeed") - ships as
  o-tis-enough-my-god-my-god-1741. The batch-84 4-stanza entry ("On
  the Loss of his Friends", "Thy hand withhold, Thy wrath forbear")
  that shared the page was REMOVED from the index (backup
  hymns.json.bak-20261117-remove-batch84-otis; index 1,898 -> 1,897
  before this merge; batch-84 verdicts annotated) - its 4 stanzas
  appear nowhere in the 11-stanza hymn, so the worker's "shorter HSP
  1749 reprint" assumption was wrong, and its text has no Hymnary
  page found. Fourth collision UNRESOLVED (flagged, not failed):
  325 item 25 (1742, "I act my faith on Thee") vs 97 item 19 (1772
  Blackwell elegy) share god_of_all_power_and_truth_and_love, which
  shows 1 instance and NO rep text - the page can only be one
  hymn's page, and the single instance's hymnal needs identifying in
  a later round to settle ownership; both entries flagged in
  sourceNote, both unambiguously PD (Wesley 1742/1772), so the flag
  is cataloging, not a PD question. Tunes: MELCOMBE (327, Webbe,
  first-listed AND 6-vs-1 dominant; "ascribed to" caveat recorded in
  rights.music) and DUNBAR (328, C. R. Dunbar, first-listed AND 5-vs-3
  dominant; tune page is the authority over the "All tunes" listing's
  "E. W. Dunbar") CONFIRMED and shipped; BRADFORD (325, Handel)
  NULLED - the Tune section never rendered, so first-listed status
  was never established. Full-index same-URL audit Nov 17: 20 groups
  share a sourceUrl with differing lyrics - mostly benign (5 source
  documents: IA DJVU, Duke PDFs, ECP site; 1-stanza scripture
  paraphrase collections sharing one page; Jesu/Jesus spelling
  variants; partial vs full forms of one hymn). The six earlier
  re-id'd collision pairs (unchangeable, my-god-my-god,
  o-that-i-was, jesus-was-ever, shepherd, o-lord-our-strength) also
  share one URL each - known class, NOT reopened in this round; a
  systematic page-ownership audit of those pairs is a future round,
  not a blocker. Wave flags (worker, carried): 324-25 stanza 12/13
  grouping; sense reconstructions 324-3/7/12/23, 327-8 "Thor and
  Woden"; 326-9 meter conflict (Methodist Hymn-Book 8.8.8.8.6.6 vs
  staged 8.8.6.8.8.6), 326-13 Julian 10 stanzas vs staged 20,
  326-21 sometimes ascribed to John Wesley; 327 QUEBEC, HANOVER,
  ST. CATHERINE flagged unshipped (first-listed/header only);
  328-12/17 wordsYear 1741 vs 1742 conflicts, 328-23 Watts
  attribution (coordinator to decide on a Watts entry, wordsYear
  1707, in a later round); 329-15 authorship uncertain, 329-21 MEMORY
  tune unshipped (2/43 instances), 329-24 short-form vs full first
  line. Unlisted hymns recorded for later supplementary batches:
  326 "Say, which of you would see the Lord?" (11 stanzas), 327
  Sardis "O THOU whose eyes run to and fro" (14 stanzas).
  Batches 98-100 (Hymns for Children, 1763) still running
  (re-dispatched Nov 17). Next wave dispatched Nov 17: 145-154.
  Batches 98-100 (Hymns for Children, 1763) MERGED Nov 17: +27
  (4/10/13) -> index 2,018. Post-merge checks clean: 0 duplicate
  ids, 0 null wordsYear, 0 Herbert-1633, 0 empty lyrics. No
  sourceUrl collisions with the index (wrong-page trap did not
  recur); the worker itself caught one: 100-8 FAILED, its Hymnary
  page is Isaac Watts' 1707 hymn sharing only the first line. Tune
  shipped: 100-22 BEATITUDO (Dykes, first-listed AND dominant -
  Used With Tune = BEATITUDO; Cyber Hymnal #1038, Trinity Hymnal
  #323/Rev. ed. #393; RICHMOND second, CHRISTMAS third); rights
  normalized by the coordinator to name the tune (backup
  hymn-batch-100.json.bak-20261117-beatitudo-rights). 100-3 re-id'd
  come-father-son-and-holy-ghost-1763 (Kingswood hymn, "To whom we
  for our children cry", matches neither the 1762 nor the 1749 index
  hymns of that first line). Content-assigned scriptureRefs
  CONFIRMED by the coordinator against the lyrics (all direct
  paraphrase anchors, not thematic guesses): 99-4 MAT 6:10 ("Thy
  will be done"), 99-5 ISA 6:3 (Trisagion, stanza 6), 99-22 PHI 2:5
  ("the mind that was in Christ", closing stanza), 100-5 2CO 3:5
  (first line paraphrases "who is sufficient"), 100-19 PSA 15:1-2
  (stanza 3 = PSA 15:1, stanzas 1-2 = PSA 15:2). 4-line vs 8-line
  meter: printed stanza numbering governed (99-5/22/25, 100-18
  chunk 4-line 7.6.7.6; 99-3/10, 98-24 chunk 8-line
  7.6.7.6.7.7.7.6). Source correction: the staged text is Poetical
  Works Vol. 6, not Vol. 7 (worklist source_file/location numbers
  point to vol 6). Thin fetches (ADDED on Hymnary search record +
  1763 authorship, noted in verdicts): 98-16, 99-5 (8-line
  author-bio stub only); 98-24, 100-3, 100-20, 100-22 (no Copyright
  block; 100-20/100-22 also no Text Information block or meter);
  100-21 (instances view only). 98-1 skipped as already in index
  (index carries the 7-stanza HSP 1749 text; staged has 6 stanzas
  of 8 - coordinator to decide whether the fuller text stands).
  Numbering discrepancies: 99-6 Julian "No. 38" vs Duke Hymn XVIII;
  99-23 Julian "No. 33" vs worklist body_num 35. Tune candidates
  recorded unshipped (first-listed/dominance unconfirmed): 98-15
  DUNDEE, 98-24 WELD, 99-6 ST. GEORGE'S WINDSOR + ST. GEORGE, 99-23
  PASSING AWAY + MARTYRDOM, 100-1 HOUGHTON + LYONS, 100-3
  ST. CATHERINE, 100-4 VALETE + ST. CATHERINE, 100-19 INFANCY,
  100-20 MARTYRDOM + BANGOR, 100-21 GLOUCESTER + SUSSEX CAROL +
  ST PETERSBURG, 100-24 VENETIA + MERIBAH + GANGES, 100-25 DARWALL
  + QUEEN STREET + BURNHAM. Wave 145-154 still running.
  Batches 145-154 (Short Hymns vol. 9, nos. 730-979) MERGED Nov 17:
  +15 (5/2/2/0/1/0/0/1/1/3) -> index 2,033. Post-merge checks
  clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0 empty
  lyrics. 235 failed, all no Hymnary page (plus the coordinator
  fail below). Batch 150 items 1-19 (nos. 855-873) were failed on
  SEARCH-ONLY evidence (direct slug opens timed out 19x) - the
  coordinator re-opened all 19 slugs directly Nov 17 and all 19
  returned genuine 404s, so the fails stand (no false negatives
  this time, unlike batches 71-72). Batch 148 item 9 FAILED by the
  coordinator and removed from the batch JSON (backup
  hymn-batch-148.json.bak-20261117-remove-813; batch 148 now 0
  added): "Appear, great God, appear to me" - its Hymnary page
  shows 2 pre-1930 instances but NO author, rep text, copyright,
  meter, or tune, and a targeted search for the distinctive lines
  found no corroboration; first-line-only linkage does not meet the
  Hymnary-verification standard under the wrong-page lesson.
  Tune shipped: 152 DIX (Kocher, d. 1872) for "Why not now, my God,
  my God?" - sole tune in the Tune section AND first in the
  all-tunes search by matching instances; rep text stanza 1 matches
  staged verbatim (stanza 2 line 1 is a hymnal variant, staged
  kept). 145-738 ships as god-of-all-power-and-truth-and-love-1762
  (2 stanzas, JOB 7:21) - a THIRD distinct hymn on the shared
  god_of_all_power_and_truth_and_love page (plain id = 1772
  Blackwell elegy, -1742 = 1742 hymn); the page still shows 1
  instance and no rep text, so identifying the single instance's
  hymnal is now more pressing; all three entries flagged, all three
  unambiguously PD. Thin-evidence ships KEPT (all flagged in
  sourceNote): 153-935 (author + L.M. meter + instance Scripture
  Ps 56:13 matching staged lines 3-4 + page title matching staged
  line 8); 154-962 (part i only of the 3-part composite "Waiting At
  the Cross", Julian-confirmed; parts ii-iii are vol. ii Nos.
  1178-1179); 154-973 (author + PD + first line, 2 instances);
  154-975 (17 pre-1930 instances; stanza matches verbatim in
  "He wills that I should holy be" and Methodist Hymnal 1889 #408;
  staged line 1 "Jesus, Thy loving Spirit alone" and line 8
  "righteousness" differ from later hymnals' readings, staged
  kept). Wrong-page traps caught and failed: 829 (rep text is the
  Daniel 4:37 hymn 1421), 836 (author William Allen), 842
  (suspected wrong page; 1865 Psalms of David scan may settle it),
  908 (author Job Hupton), 936 (single 1911 Salvation Army
  instance, no author/rep text), 964 (PD, 1 instance 1812, no
  author - the 1812 page scan may settle it), 978 (author Grace W.
  Hinsdale, 1865). Worklist/text notes (failed items, no index
  impact): 824/825 may be one hymn split in the worklist; 930/931/
  932 stanza groups interleaved in the OCR; 968/969 first-line
  assignment is the worker's best reading by order; 938's worklist
  first line was actually 940's; 152 #2/#3 (906/907) share a first
  line and slug; 152 #6 (910) true first line recovered ("Warn'd
  of my dissolution near,"); 153 #1 (930) and #4 (933) share first
  lines with other hymns. Batches 155-164 (Short Hymns vol. 9,
  nos. 980-1229) MERGED Nov 17: +23 (0/1/4/0/5/2/4/2/3/2) ->
  index 2,056. Post-merge checks clean: 0 duplicate ids, 0 null
  wordsYear, 0 Herbert-1633, 0 empty lyrics. 227 failed, all no
  Hymnary page except two pages that exist but failed: 1120 and
  1143 (1 instance each, no author/rep text; targeted searches
  found no Hymnary tie - the 148-813 pattern) and 1196 (page shows
  only a Camp-Meeting Chorister 1844 p.276 scan link; the 1844 scan
  may settle it). No tunes shipped in this wave (all 23 are
  words-only, tune null). Composite-page ships KEPT (154-962
  precedent): 1080 (rep text stanzas 1-2 of the 5-stanza composite
  spanning 1080-1082), 1084 (stanza 1 of the 3-stanza composite
  spanning 1084-1086), 1146 (stanzas 1-2 of the 6-stanza composite
  spanning 1146-1150); each entry ships only its own part's text,
  verified against the rep text. Sibling-page stanza-match ships
  KEPT: 1082 (own page, 17 instances 1831-1872, no author/rep
  text; stanza 2 verbatim as stanza 5 of the 1080 composite rep
  text) and 1148 (own page, PD, 1 instance 1814; stanza 1 verbatim
  as stanza 4 of the 1146 composite rep text). 1081/1085/1086/
  1147/1149 stay OUT - no own Hymnary page, texts appear only as
  stanzas of the composites. Weak-record ships KEPT (53-54
  precedent, author + PD + meter/instances, no rep text): 1018,
  1090, 1096, 1132, 1150, 1161, 1218, 1223. 1106 shipped on a
  Julian-note-only page (note names the 1762 Short Hymn, 4 stanzas
  of 4; staged matches exactly). 1108 shipped staged 4 stanzas
  against a 3-stanza rep text (hymnal drops a stanza). 1150: the
  Julian warning about a different Wesley hymn "Adam, descended
  from above, Thou only canst" was checked - different hymn, not
  this page; stanza 3 also appears (condensed) as stanza 6 of the
  1146 rep text. 1166 is a cento per Julian (Supplement 1830
  No. 694, parts of Short Hymns 1059/1060/1043); its rep text
  stanza 2 is 1162's first stanza (1162 has no own page - 404,
  failed). 1153 UNRESOLVED: slug carries an OCR error ('bhnd' for
  'blind'); the coordinator's direct open of the corrected slug
  father_thou_dost_conduct_the_blind failed with a fetch error (no
  HTTP status), which proves nothing about whether the page
  exists; the item stays FAILED on the OCR-slug 404, pending a
  retry of the corrected slug in a later round. Ref corrections
  found while cleaning heading quotes (all on failed hymns, no
  JSON impact): 980/981 -> PSA 146:2, 982 -> PSA 146:3, 1062 ->
  ISA 2:17, 1069 -> ISA 6:8. Other notes: 1013 only stanzas 4-7
  survive, first line unrecoverable; 1029 no staged text at all;
  1089 is a cento per the Julian note on the 1096 page; 983
  duplicates batch 154 #4 (No. 958) first line; 1130/1131 stanza
  split around the bare 1131 heading in OCR order (worker's best
  reading). Next wave dispatched Nov 17: 165-174.
  Batches 165-174 (Short Hymns vol. 9-10, nos. 1230-1479)
  MERGED Nov 17: +34 (1/5/2/3/1/3/5/8/1/5) -> index 2,090.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 216 failed, almost all no
  Hymnary page. Tunes shipped (5, each sole tune in the Tune
  section AND sole instance pairing, composer PD confirmed):
  1413 + 1414 AMSTERDAM (Hille, Foundery Collection 1742 -
  follows the batch-323 precedent; the index still carries both
  Hille and Nares attributions for AMSTERDAM, harmonization
  question for Jeremiah stands, PD unaffected), 1415 ST. AGNES
  (Dykes, 1866), 1463 VATER UNSER (1539, composer unknown), 1466
  CREATION (Haydn, from The Creation 1798). Wrong-page trap
  caught and failed: 1389 - its slug page is the famous 1740 "A
  Morning Hymn" (Tune RATISBON), a different hymn sharing the
  first line; the Short Hymn 1389 has no own page; the -1762
  re-id is moot. 1328 Watts-vs-Wesley trap resolved as ADDED:
  instance Christ in Song #809 attributes the first line to I.
  Watts, but the rep text was verified at build to match the
  Wesley staged text exactly, author Charles Wesley, PD, 26
  instances; tune null (WINCHESTER OLD first-listed but tied to
  the Watts attribution; EVENING TWILIGHT not in the Tune
  section). Composite ships KEPT: 1268 (stanza 1 only of the
  4-stanza cento; 1270 has no own page, stays out), 1362 (stanza
  1 only; 1354 shipped separately as its own entry), 1394
  (stanzas 1-2 only; 1395/1396 slugs both 404, stay out).
  Weak-record ships KEPT: 1254, 1258, 1267, 1279, 1313, 1363,
  1385, 1448 (author + PD, no rep text); 1307 + 1386 (no author/
  copyright rendered, rep text verified); 1394 (no Copyright
  block rendered); 1464 (no meter/tune/instances rendered, rep
  text verified). 1279's corroboration is instance-level (author
  C. Wesley + Scripture Luke 15:11 + meter in the instance
  records; instance first line = staged stanza 1 lines 1-2);
  the "blood of innocents" stanza sitting after the 1279 heading
  is 1278's text, correctly excluded. 1386 ships STANZA 1 ONLY:
  stanza 2 is incomplete in the DJVU (7 of 8 lines survive, one
  line lost in the page-break gap at lines 3260-3273); the
  Hymnary rep text covers stanza 1 only, so the shipped text
  matches the Hymnary record exactly - stanza 2 needs recovery,
  e.g. from the Google Books copy. 1153 RESOLVED: the 165-174
  worker confirmed the corrected slug
  father_thou_dost_conduct_the_blind returns a genuine 404, so
  the batch-161 fail stands definitively; nothing to recover.
  Other notes: 1364 Julian misprint ("Jer. 1. 5" vs staged
  epigraph Jer. 50:5, staged used); 1280 shipped staged
  8.8.6.8.8.6 (Hymnary 8.6.8.6 is the refrain lineation, refrain
  not shipped); 1299 Jer. 8:9 section treated as one stanza of
  8; 1350 first line recovered by web search but its slug 404'd;
  1292 stanza 1 still lost, stanza 2 confirmed by search, no
  Hymnary page; 1271 does not exist (numbering jumps 1270 to
  1272); 1278/1279 heading displacement; 1457/1459 boundary
  ambiguities; 1341/1342 share one epigraph, split at the "="
  divider; 1431/1432 split (1432 heading lost in a page break);
  1418 Hymnary page title typo ("Bur If Thou Wilt Not Save Us
  Here"), staged form used; 1422 Hymnary Source marked "alt."
  (rep "one short moment" vs staged "a short moment", staged
  kept). Next wave dispatched Nov 17: 175-184.
  Batches 175-184 (Short Hymns vol. 10, nos. 1480-1729)
  MERGED Nov 17: +16 (1/3/2/5/1/2/0/2/0/0) -> index 2,106.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 234 failed, almost all no
  Hymnary page (194 x 404 of 225 unique slugs opened; 31 pages
  exist; no rate-limiting). Tunes shipped (4, each first-listed
  AND sole instance pairing, composer PD confirmed): 1487
  MELITA (Dykes, 1861), 1522 VATER UNSER (1539, composer
  unknown; tuneComposer null, matching the live-index VATER
  UNSER precedent lo-god-is-here-let-us-adore), 1571 + M1
  SAGINA (Thomas Campbell, The Bouquet 1825). 1590 re-id'd
  angel-of-covenanted-grace-1762 (10th same-first-line collision
  pair): plain id is held by the Hos. 12:4 hymn (no. 1448, batch
  173, "The least of Jacob's praying race"); 1590 is a different
  Mal. 3:1 text ("Come to this longing soul of mine!") sharing
  the first line AND the Hymnary page "Praying for Recovery" -
  both 1762, 2 stanzas. Composite ships KEPT: 1574 (stanza 1
  only; 1575 has no own page, stays out - its true first line
  "Need I then, my God, despair" confirmed by the rep text, the
  DJVU OCR "Neep" was wrong), 1576 (staged 2 stanzas of 4; 1577
  has no own page, stays out - rep text confirms the OCR fix
  "clam" -> "claim" in 1577). Weak-record ships KEPT: M62 (author
  + PD + 1 instance, no rep text/meter) and M63 (author + PD +
  meter 8.8.6.8.8.6 + 5 instances, page titled "The Beatitudes")
  - M62/M63 are stanzas v.8/v.9 of one Beatitudes sequence. M8
  ships the staged 1762 line 6 ("And, conscious of the'
  incarnate Word,"); the rep text's modern variant ("breathe the
  true Incarnate Word") is flagged, not shipped; AMSTERDAM
  first-listed but instance pairing unverified, correctly
  unshipped. Meter convention settled (batch-174 precedent):
  Hymnary "8.8.8.8" over 8-line stanzas recorded as "8.8.8.8 D"
  (1544, 1571, M1). 1576 Hymnary meter string "7.6.7.6.7.7.8.7.6"
  (9 numbers) recorded verbatim. Wrong-page traps recorded and
  failed: 1503 (cento "Sanctifying Faith Implored"), 1521 (1745
  Lord's Supper No. 139), 1538 (Fanny Crosby), 1552 (Scott),
  1553 (Christopher M. Idle, b. 1938), 1554 (15-stanza Psalm 110
  paraphrase), 1604 (Anne Steele), M5 (1745 Nativity hymn), M118
  (Thomas Cogswell Upham, 1872). M68 STAYS FAILED, needs a
  LIVE-BROWSER check (text fetch exhausted): page exists, 57
  instances all Charles Wesley, L.M., dates 1808-1933, but the
  fetch returns the instances list only - no Text Information
  block, no copyright row, no rep text (coordinator re-fetch
  Nov 17, same truncation). If the live browser shows
  Copyright: Public Domain, M68 ships as
  ah-lord-with-trembling-i-confess, wordsYear 1762 (conditions
  recorded in batch-182 verdicts). Other live-browser re-check
  candidates (pages exist, fetch truncated or lacked the
  copyright/author block): 1516 (adapter Bridges suggests
  adapted text), M54, M95 (1 instance only), M108 (no author;
  PD + first line + 2 instances). M59-M63 remapping: worklist
  first lines were displaced by one stanza ("My rich inheritance
  possess" is M59's tail, not M60's first line); staged hymn 61
  (Matt. 5:7) has NO worklist item - add to a later wave.
  Staged-text recovery needed (failed items): 1481, M16, M17,
  M98 (incomplete stanzas); 1531/1532 (text lost in DJVU gap
  6127-6139); 1480, 1541, 1545, 1546, 1548, 1549, 1563, 1564,
  M7, M12, M13, M25, M39, M41, M53, M88, M103 (bare headings,
  no text). M18, M24/M26, M36/M37, 1556/M2 all fail (slugs 404),
  so the pending Hymnary/collision questions are moot. M2/M3
  recovered under M4's heading (displacement); M19/M20 epigraph
  swap; M58 "Turvy," -> "Turn," uncertain; M31 "whom Jesus
  know" (possibly "knows"); M21 stanza 2 lost; M51 section
  re-numbered "1"; M102/M103/M104 and M107/M108 assignments
  from bare/displaced headings; M109 staged "holinesses" kept;
  M90 recovered inside M89's block; 1500 heading "vii. ory"
  read as vii.9; 1562 short final stanza; 1565 excluded 4-line
  fragment; 1569 "I Hat" -> "That" uncertain; 1599 "ec
  challenge" -> "and challenge" uncertain; M4 instance meter
  "7's" contradicts staged 8.8.8.8 D; M6 stays out (sibling
  corroboration only); M8 AMSTERDAM pairing unverified
  (unshipped candidate). Next wave dispatched Nov 17: 185-194.
  Batches 185-194 (Short Hymns vol. 10, Matthew M121-M370)
  MERGED Nov 17: +9 (4/3/0/1/0/0/0/0/0/1) -> index 2,115.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 241 failed, almost all no
  Hymnary page (248 slugs opened: 237 x 404, 9 exists-shipped,
  2 exists-but-FAILED; no 429s - batches of 8 with 45-second
  pauses). No tunes shipped in this wave (all 9 words-only).
  M216 AUTHORSHIP DECIDED by the coordinator: Hymnary
  attributes the text to JOHN Wesley, not Charles; shipped with
  author John Wesley (1703-1791) per Hymnary, the verification
  authority. The index already carries 3 John Wesley entries
  (1740/1741), so the value is accepted; PD is unaffected
  either way (John d. 1791, Charles d. 1788). The discrepancy
  (Short Hymns 1762 is Charles's collection) is recorded in the
  sourceNote and verdicts, so a future correction is traceable.
  M216 is also a PARTIAL SHIP (1386 precedent): stanza 1 only
  (6 lines; the 'garment' lines at DJVU 12117-12118 sit under
  the '218.' heading but the rep text proves they complete 216
  stanza 1); stanza 2 is lost in the DJVU (only the numeral '2'
  survives at line 12108) - needs recovery. 218b ("Turn then,
  Thou good Physician turn") has no own page and stays out per
  the composite rule, though its text appears as rep stanzas
  2-3 of the 216 page. M363 weak-record ship KEPT (author + PD
  + first line + meter 8.6.8.6 D + 1 instance, no rep text;
  page titled "Old 44th"). M159 composite ship KEPT (stanza 1
  only; M160 has no own page, stays out); staged readings kept
  over rep variants ("cross, and mind" vs "cross, and name";
  "language of the blind!" vs "language of the Lamb!");
  MARYLAND is the sole instance pairing but correctly
  unshipped (no Tune section rendered, so first-listed status
  cannot be established). M252 STAYS FAILED, live-browser
  re-check candidate (M68 pattern): page exists (Copyright PD
  + first line + 1 instance) but no author, no rep text, no
  meter, no Tune section - does not meet the 53-54 minimum.
  M265 wrong-page trap caught and failed: the slug page is a
  Tate and Brady Psalm 139 paraphrase sharing the first line
  (1389 precedent). M218 first-line correction: true first line
  is "The smallest things, the weakest means," (slug 404); the
  garment lines belong to 216; unnumbered 218b and 218c ("The
  death of sin is but a sleep") both 404. Recovered-heading
  assignments (flagged in verdicts): M138, M158, M163, M170,
  M173, M186, M192, M203, M239, M261, M274, M292, M306; M250's
  stanza 2 sits under the 251 block; M370-M373 sequential
  assignment (371-373 belong to batch 195, recovered here only
  as context for 370). Incomplete staged texts needing
  recovery: M123 (2 lines lost), M125 (line 2 lost), M146
  (stanza 2 partial), M192 (stanzas 1-4 lost, stray "5"), M286,
  M358, M369 (only 4 lines survive each). No staged text (bare
  headings): M140, M191, M193, M217, M251, M313, M314, M344,
  M368. Numbering/structural uncertainties: M150 (long hymn,
  unnumbered stanzas), M190, M205, M253 (two hymns under one
  block), M262, M269 (irregular [6,8,6]), M290/M291 (long messy
  block; 291 tentative; 291b "Wretched in myself, I would"
  404), M309/M312 (irregular structure), M340 (jumbled: 338 4
  lines, 339 tentative, 340 stanzas 6+8+~9). Unnumbered extras
  144b, 195b, 291b, 340b all 404 - flag for coordinator
  numbering. Next wave dispatched Nov 17: 195-204.
  Batches 195-204 (Short Hymns vol. 10, Matthew M371-M620)
  MERGED Nov 17: +1 (0/0/0/1/0/0/0/0/0/0) -> index 2,116.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 249 failed, almost all no
  Hymnary page (245 slugs audited). No tunes shipped (the sole
  add is words-only). M458 "Woe to the man, eternal woe"
  (MAT 18:7): rep text 2 stanzas of 8 matching staged except
  modernized variants; staged 1762 reading shipped, meter
  8.8.8.8 D; sole instance pairs COMPLETE IN THEE, correctly
  unshipped (no Tune section rendered). WORKER SELF-CORRECTION
  (verified by the coordinator): an audit against slug-queue.txt
  caught that 97 results recorded in-session used slugs that
  were NOT the queue slugs (batches covering M502-M607); the
  worker purged all 97, re-opened the 110 correct queue slugs
  in 14 paced batches, and re-audited (0 bad entries, 0
  unchecked slugs). Two findings VOID: the "Sylvia Lee wrong
  page" for M585 (real slug i_ask_not_lord_when_time_shall_end
  404s) and the "instances-only page" for M606
  (jesus_the_lord_of_glory; real slug
  stands_the_promise_of_our_lord 404s). Coordinator verified
  no trace of either voided finding remains in the batch JSON
  or verdicts. M400 STAYS FAILED, live-browser re-check
  candidate (M68 pattern): page exists but the Text Information
  block shows first line + meter only, no author/copyright;
  rep text covers only staged stanza 1 lines 1-4; tune BUCKLEY
  unshipped. M558 STAYS FAILED, live-browser re-check
  candidate: page exists with rep text (6 stanzas) +
  "Paraphraser: Charles Wesley" + 1 instance, but no Text
  Information block, no copyright row, no meter, no Tune
  section; rep verifies staged stanzas 1-4, 7, 8 (modernized);
  staged stanzas 5-6 are omitted from the rep - if the PD row
  is confirmed, stanzas 1-4 + 7-8 are verified and stanzas 5-6
  need a coordinator call. M552: browser.open failed with a
  network error (NOT a 404), not re-opened per instruction, so
  whether a page exists is unknown - live-browser re-check.
  M392 wrong-page trap caught and failed: the slug page is
  Josie D. Heard's "Lord on Thy promise I rely" (Cyber Hymnal
  #8753, 1898), a different hymn sharing the first line. M593
  first line only, recovered from the displaced worklist 393
  entry; NO staged text (blank DJVU gap 19608-19619) and the
  Hymnary slug 404s - unrecoverable from either source, needs
  recovery (e.g. Google Books copy). M387 stanza 3 and M399
  stanza 2 lost in page-break gaps - recovery. M439 stanza may
  be incomplete (7 lines survive, 8th possibly lost); M595
  possibly incomplete (a second stanza may be lost). No staged
  text (bare headings): M411, M479/M480/M481 (text assigned to
  478), M553 (block text is 552 stanza 3), M561/M562 (text
  assigned to 559/560). Unnumbered extras needing numbering:
  373b "Amidst furious winds and raging seas" (xiv.25, 3
  stanzas of 6) and 596b "The Lord to save His chosen care,"
  (xxiv.22, 4 stanzas of 6) - both slugs 404. Recovered-heading
  assignments (flagged per item in the verdicts): M393/M394/
  M395, M396, M401, M408, M415-M417, M420, M424, M435, M437,
  M445 (heading misprinted "448."), M446 (scrambled order),
  M448, M453/M454 (scrambled placement), M478 (heavy flag),
  M493, M496 (heading misprinted "490."), M511-M513, M520,
  M521, M525-M529, M535-M538, M540, M542-M543, M546, M551,
  M559/M560/M563/M564, M599 (heading misprinted "699."),
  M602/M603 (cross-heading), M615 (tentative first line), M616.
  Batches 205-214 (Short Hymns vol. 10, Matthew M621-M870)
  MERGED Nov 17: +2 (1/0/0/1/0/0/0/0/0/0) -> index 2,118.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 248 failed, almost all no
  Hymnary page (242 queue slugs opened, 0 mismatches in the
  final audit). M625 "How dreadful is the sinner's fate"
  (MAT 25:10): composite page, rep stanza 1 = 625 verbatim
  (ships stanza 1 only), rep stanza 2 = 626 (no own page,
  stays out); Text Information first line + Copyright PD +
  Meter CM. Tune MARTYRDOM shipped (first-listed AND sole
  instance pairing, Cyber Hymnal #9857; Hugh Wilson,
  c. 1766-1824, adapted c. 1800, died 1824). M711 "See, the
  sad fruit of sin appears" (MAT 26:75, 3 stanzas of 8):
  weak-record ship KEPT - Copyright PD + first line + 1
  instance (A New Selection of Hymns #484, 1812), no author/
  rep text/meter on the fetched page; authorship rests on the
  staged attribution. Precedent VERIFIED by the coordinator in
  the live index: full-of-unutterable-grace has exactly the
  same record shape (Copyright PD, no author/rep text/meter,
  single instance A New Selection of Hymns #487, 1812). M711's
  number was assigned by order (DJVU heading carries no
  number, epigraph only) - flag for coordinator numbering.
  SLUG-QUEUE AUDIT (required step, second catch): the worker
  found mid-session that 44 results (M758-812) used slugs from
  a shifted source, not the queue; all 44 were purged from
  results.json and the 44 correct queue slugs re-opened (all
  404); 4 more wrong slugs (813-816) caught before recording.
  Final audit: 242 queue slugs, 0 mismatches. M752 wrong-page
  trap caught and failed: the slug page
  jesus_was_ever_love_like_thine is the 1779 prayer "Lord
  Jesus, Receive My Spirit" (already in the index as
  jesus-was-ever-love-like-thine); no rep text on the fetched
  page, so the 1762 Short Hymn text ("Thy life a scene of
  wonder is...") cannot be verified - live-browser re-check
  candidate (instances may include a Short Hymns 1762
  instance). 13 notext items (no recoverable first line/text
  in the DJVU, all FAILED): 637, 645, 647, 712, 738, 745, 753,
  801, 807, 824, 831, 864, 865. Numbering assignments to
  confirm: 668 (unnumbered, in 667's block), 743 (unnumbered,
  in 742's block), 746/746b, 776-779 (headings scrambled by
  page gaps), 794 (epigraph-only heading), 809b, 823b,
  866b/866c. Structure flags: 644 (stanza may be 2 lines
  short), 681 (line 2 truncated mid-line), 752 (4 unnumbered
  stanza groups), 775 (heavily fragmented, stanza counts
  uncertain), 774 ("Hap"/"Had" OCR), plus the 699 true-vs-
  misprint-599 recovery already recorded. Batches 215-224
  (Short Hymns vol. 10-11, Matthew/Mark M871-M1119) MERGED
  Nov 17: +4 (0/0/0/1/1/0/0/1/0/1) -> index 2,122.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear, 0
  Herbert-1633, 0 empty lyrics. 246 failed, almost all no
  Hymnary page (239 x 404, 2 unverifiable, 1 wrong-page, 4
  no-text). No tunes shipped (all 4 words-only). 946 "How dark
  the night which sin hath spread" (MRK 8:21): rep text =
  staged verbatim, 2 stanzas of 6, verified stanza-by-stanza;
  author Charles Wesley, 1 instance (Wesley Hymns #5, 1982,
  meter 8.8.8.8.8.8, no tune suggested); NO Copyright row
  rendered - PD rests on Wesley 1762 + staged source (the
  no-Copyright-block pattern, cf. 1080/1084). 982 "Jesus, kind,
  inviting Lord" (MRK 10:14): weak-record ship KEPT (author +
  PD + first line + meter 7.7.7.7 + 8 instances, no rep text;
  title is the Hymnary display title "Little Ones Brought to
  Jesus" - normal in the index, 1,485 entries carry a title
  differing from the first line). 1055 "How happy is the
  Christian's lot" (MRK 13:7): weak-record ship KEPT (first
  line + PD + 2 instances, NO author/meter/rep text) on the
  M711 precedent chain (full-of-unutterable-grace -> M711 ->
  1055); authorship rests on the staged attribution. 1113
  "Prostrate, with eyes of faith I see" (MRK 15:25): found
  ONLY by the slug-queue audit (first open 404'd on the wrong
  slug how_shall_i_faithful_be; correct queue slug has a live
  page); author + PD + first line + meter + 7 instances, no
  rep text; title "Pleading the Savior's Vicarious
  Sacrifice". FLAG: Hymnary meter 8.8.6.8.8.6 does NOT match
  the staged syllable count (2 stanzas of 6 lines of 8);
  staged meter 8.8.8.8.8.8 recorded - instance-text re-check.
  SLUG-QUEUE AUDIT (third catch): 23 first-pass opens in
  batches 223-224 (Nos. 1090-1119) used non-queue slugs -
  first lines appearing in no file; all 23 purged and
  re-opened on the correct queue slugs (one missed page
  found: M1113; other 22 re-confirmed 404). Because the same
  failure mode could not be ruled out for the pre-compaction
  range, all 151 checks for Nos. 871-1025 were also re-opened
  on the queue slugs and confirmed (the four non-404 pages
  there - 883, 946, 970, 982 - re-confirmed identical).
  Nos. 1026-1089 were opened on correct queue slugs in the
  first pass. Final audit: all 250 recorded slugs match the
  queue, 0 mismatches. 970 wrong-page trap caught and failed:
  the page is Julian's cento from Short Hymns Nos. 299/341/
  1004, none of it Mark 970 (re-confirmed on the queue slug
  in the audit). 883 + 1080 STAY FAILED, live-browser re-check
  candidates (instances-only pages, no text record). 978,
  983, 1006, 1023 - no recoverable text in DJVU (983 stanzas
  4-5 survive; needs Google Books recovery). 1078 first-line
  "If" kept as printed; OCR-uncertain. 1100/1101/1108
  worklist first lines/titles mis-attached; printed numbers
  followed (1100 "Adjudged to die He is by all,", 1101 "The
  saint who of his grace presumes.", 1108 "This figurative
  custom"). Unnumbered extra at vol. 11 line 2042 (Mark 11:2,
  "An image of the Gadarenes/Gentiles see") between 1007 and
  1008 - needs a numbering decision. 1021/1024 displaced
  first lines corrected by meter proof; 1022's stanza-4 tail
  sits at the head of 1024's block. Batches 225-234 (Short
  Hymns vol. 11, Mark tail / Luke M1121-M1370) MERGED Nov 17:
  +5 (1/0/2/0/1/1/0/0/0/0) -> index 2,127. Post-merge checks
  clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0
  empty lyrics. 245 failed, almost all no Hymnary page (246
  slugs opened, 246 match the queue, 0 mismatches). No tunes
  shipped (all 5 words-only). 1145 "While Nature yielding to
  despair" (LUK 1:13): rep text = staged verbatim, 2 stanzas
  of 6, verified stanza-by-stanza; author + meter + PD + 1
  instance; GLADDEN unshipped (no Tune section). 1171 "To us
  a child of royal birth" (LUK 2:11): rep text 4 stanzas of 4
  verified; staged "plenitude" shipped over rep "fulness";
  author + 5 instances (+ 39 pre-1979); NO Copyright row /
  Text Information block - ships per the 946 precedent (rep
  verified + author, no Copyright row); TRURO first-listed
  but instances pair DEVONSHIRE/TRURO/KILLIBEGS with no
  dominant pairing, correctly unshipped. 1172 "Sing, all in
  heaven, at Jesus' birth" (LUK 2:14): weak-record ship KEPT
  (author + PD + first line + 14 instances, no rep text);
  DUPUYTREN first-listed but no instance pairing, correctly
  unshipped. 1221 "The world His abject poverty" (LUK 4:22):
  rep stanza 1 = staged 1221 verbatim (the staged 1762 hymn
  is 1 stanza of 8); rep stanzas 2-3 are the later 1766 MS
  Luke expansion (Author Charles Wesley (1766), Source MS
  Luke, 1766) - NOT shipped (partial-ship / composite
  pattern); NO Copyright row - flagged. 1262 "Forgive my
  foes, it cannot be" (LUK 6:37): rep stanzas 1-3 verified;
  staged 4th stanza ("Root out the wrath...") complete in
  the DJVU, shipped as staged-only (cf. 1108) and flagged;
  Text Information block truncated - PD rests on Wesley 1762
  + staged source. RATE-LIMIT RE-CHECK (coordinator): nos.
  1325-1332 (batch 233) were recorded FAILED on a 429 that
  later cleared but were never re-opened; the coordinator
  re-opened all 8 slugs directly Nov 17 and all 8 returned
  genuine HTTP 404s - no false negatives, the fails stand on
  confirmed 404 evidence (coordinator notes added to the
  batch-233 verdicts). First-line recovery: batches 225-227
  had 19-24 null first lines each; 12 of 16 missing headings
  recovered from garbled headings embedded in the previous
  hymn's block; 4 hymns truly unrecoverable from the DJVU
  (no heading/text at all): 1140 (Mark ends/Luke chapter head
  intervenes), 1209, 1312, 1313 - all FAILED, flagged for
  coordinator recovery from the Google Books copy.
  Slug-queue audit: 246 slugs opened, 246 match, 0
  mismatches; two defects caught and fixed before finalizing
  (1223 first opened on a mistyped slug with an extra "the",
  purged and re-opened, 404 confirmed; 1264's queue slug
  corrected before the audit - stanza-number "1" OCR'd as
  "I"). 1166, 1178, 1366 STAY FAILED, live-browser re-check
  candidates (instances-only / title-and-bio-only pages, no
  text record; 1366 is a cento trap - Julian's note points to
  the 5-stanza cento from Short Hymns 342/343, not the staged
  10-stanza massed No. 1366, cf. 970). 1207's stanza 1 is
  split by the "1208." heading interleaved mid-stanza; 1360
  first line read as "Martha's works in active life" from
  garbled OCR (flagged). Batches 235-244 (Short Hymns vol. 11,
  Luke/John M1371-M1620) MERGED Nov 17: +3 (0/0/0/0/0/0/0/1/0/2)
  -> index 2,130. Post-merge checks clean: 0 duplicate ids, 0
  null wordsYear, 0 Herbert-1633, 0 empty lyrics. 247 failed,
  almost all no Hymnary page (242 x 404, 2 wrong-page, 1
  notext, 1 OCR-uncertain, 1 unverifiable; no 429s, no
  network-error unknowns). 1547 "Father, if Thou willing be"
  (LUK 22:42): weak-record ship KEPT (author + PD + first
  line + 6 instances, no rep text); re-id'd
  father-if-thou-willing-be-1762 (11th same-first-line
  collision pair) - the plain id is held by the 1745 Hymns on
  the Lord's Supper text (4 stanzas of 6, "Then my griefs
  awhile suspend..."), a genuinely different hymn (1762: 2
  stanzas of 8, "Succour and deliverance send..."). Both cite
  the SAME Hymnary page with the same 6 instances; which
  instances belong to which text is not established from the
  page alone (god_of_all_power pattern - ship with the
  collision flagged, both unambiguously PD). Reciprocal
  second-claimant note added to the 1745 entry's sourceNote
  (backup hymns.json.bak-20261117-father-second-claimant);
  the 1762 entry's sourceNote already records the collision.
  1612 "The Word, the uncreated Son" (JHN 1:1 + 1:3): rep
  text = staged verbatim, 2 stanzas of 8; HIGHER GROUND
  unshipped (no Tune section). 1618 "What angel can the
  grace explain" (JHN 1:14): rep text verified
  stanza-by-stanza, 4 stanzas of 6, staged reading shipped
  over 4 rep variants. Tune FRANCES shipped (McGranahan,
  1901, d. 1907) - first-listed AND sole instance pairing
  (batch-70 FRANCES precedent). 1610 STAYS FAILED,
  live-browser re-check candidate (page exists: Copyright PD,
  1 instance, 1835 hymnal, but NO author and NO rep text).
  1509 wrong-page trap caught and failed: the slug page
  holds a different 15-stanza hymn ("Sit Thou, in glory
  sit..."), not the staged 4-stanza Short Hymn. 1617
  wrong-page trap caught and failed: the slug page is the
  tribulation hymn "Glorifying in Tribulation" (Methodist
  Hymn-Book #490, Daniel 3:23), not the staged John 1:12
  hymn. 1518 no heading/text in the DJVU, unrecoverable from
  this source; 1576 first line OCR-garbled beyond recovery
  ("King of the inward y^wj- Thou art,") - both flagged for
  Google Books recovery. Worklist/body.json heading and
  first-line errors in the 1507-1513 region (and several other
  recovered headings) - the master worklist carries wrong
  heading assignments and displaced first lines (e.g.
  worklist 1512/1513 point at John hymns 1812/1813);
  corrections recorded in work-235/entries.json and
  work-235/firstlines.json, the worklist itself NOT edited.
  Slug-queue audit: 249 slugs opened, all match the queue, 0
  mismatches, 0 purges; no. 1518 has no slug (no heading/text)
  and was not opened; one extra probe (1576's alternate slug
  king_of_the_inward_life_thou_art, both 404'd) recorded
  only as a probe, not a verdict slug. Batches 245-254 (Short
  Hymns vol. 11, John M1621-M1870) MERGED Nov 17: +4
  (0/2/1/0/0/1/0/0/0/0) -> index 2,134. Post-merge checks
  clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0
  non-string lyrics. 246 failed (243 x 404, 2 unverifiable,
  1 wrong-page; one 429 incident - slugs 1725-1732 waited
  300s and re-opened, all genuine 404s). No tunes shipped.
  1652 "Jesus' soul and body are" (JHN 2:21): rep text is the
  1764 revised form; staged 1762 text shipped; no copyright
  row rendered, PD rests on Wesley 1762. 1666 "How hath He
  loved us? how?" (JHN 3:16): rep stanzas 1-3 verified; rep
  stanza 4 (John 3:17 material) excluded. 1689 "Jesus, the
  gift Divine I know," (JHN 4:10): rep stanzas 1-2 verified;
  rep stanza 3 (later addition) excluded. 1754 "Thou art that
  Bread of life," (JHN 6:27): weak-record ship KEPT (author +
  PD + first line + 6 instances, no rep text) - coordinator
  re-check of instance text flagged. 1659 "Adam descended
  from above" STAYS FAILED-unverifiable (page exists, author
  + PD + first line, but no rep text/instances; Julian note
  distinguishes two same-first-line hymns, nothing ties the
  page to the staged 1659 rather than the 1044 text already
  in the index). 1765 STAYS FAILED wrong-page (rep text is
  the 4-stanza hymn already in the index). 1819 "Ye thirsty
  for God To Jesus give ear." STAYS FAILED-unverifiable
  (batch-133 precedent): page exists, rep text matches staged
  stanzas 2-4 and stanza 1 lines 1-2, but staged stanza 1
  lines 3-4 as OCR'd are scrambled against the rep text and
  ungrammatical - needs coordinator recovery of the true 1762
  stanza-1 lines 3-4 (e.g. Google Books copy). 1815/1817
  worklist error: worklist entry 1815 points at the 1817
  heading; corrections recorded in work-245/entries.json and
  firstlines.json only, master worklist not edited. True first
  lines: 1815 "Those who will not while they may,", 1817
  "Those who will not seek Him now,". Both 404'd. Slug-queue
  audit: 250 slugs opened, all match the queue, 0 mismatches,
  0 purges, no probe slugs needed. Batches 255-264 (Short
  Hymns vol. 11/12, John M1871-M2120) MERGED Nov 17: +3
  (0/1/0/0/1/0/0/0/1/0) -> index 2,137. Post-merge checks
  clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0
  non-string lyrics. 247 failed (241 x 404, 3 wrong-page, 2
  unverifiable, 1 no-text). No tunes shipped. 1898 "Man made
  of earth by earth He heals!" (JHN 9:6): composite page, rep
  text = staged 1898 stanzas 1+3 + staged 1899 stanzas 1-3;
  shipped staged 1898 only (3 stanzas of 6), stanza 2
  staged-only, rep stanzas 3-5 (1899's text) excluded; 1899's
  own slug 404'd, stays out. 1980 "With faith Thy saying we
  receive," (JHN 11:25-26) and 2074 "CALMER of the troubled
  heart," (JHN 14:1): weak-record ships KEPT (author + PD +
  first line + instances, no rep text) - coordinator re-check
  of instance text flagged for both (1754 precedent). 2074
  flag: three lines scan 7 syllables. 2085 STAYS FAILED, no
  text: heading "2085." followed by a page gap, stanza 1
  lines 1-4 lost, no first line, no slug can be formed -
  needs Google Books recovery. 2012 and 2084 STAY FAILED,
  live-browser re-check candidates (pages exist - 2012:
  first line + PD + 1 instance, 1812 A New Selection of Hymns
  #486, no author, no rep text; 2084: first line attributed
  to Ralph Erskine, no rep text, 3 instances with page
  scans). 2095 STAYS FAILED wrong-page (rep text is the other
  "Be it according to Thy word" hymn already in the index;
  staged 2095 is a distinct single 6-line stanza nowhere on
  the page; the -1762 re-id is moot). Wrong-page traps: 1890
  (Isaac Watts 1707), 2095, 2111 (different "Stupendous
  mystery" incarnation hymn). Slug-queue audit: 249 slugs
  opened, all match the queue, 0 mismatches in final results;
  2 non-queue slugs opened in error during batch 255 (1881,
  1883, both guessed from epigraphs, both 404) were purged
  and re-opened under correct queue slugs (both 404); 4 slugs
  (1958, 1959, 1963, 1965) hit a 429, window cleared, all 4
  re-opened, all 404. Worklist errors (M1895/M1896 text
  displaced across a page break; M2119/M2120 page-order
  scramble; M2117 stanza-2 label lost; ~20 OCR first-line
  fixes) recorded in work-255/entries.json and
  firstlines.json, master worklist not edited. Batches 265-274
  (Short Hymns vol. 12, John M2121-M2349 + Acts M2350-M2370)
  MERGED Nov 17: +3 (1/0/1/1/0/0/0/0/0/0) -> index 2,140.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear,
  0 Herbert-1633, 0 non-string lyrics. 247 failed (223 x 404,
  18 first line lost in DJVU with no slug formable, 6 outcome
  unknown). No tunes shipped. 2142 "THE world, who know not
  God," (JHN 16:3): rep text verified stanza-by-stanza; tune
  candidate GOTTINGEN unshipped (no Tune section rendered).
  2184 "Jesus, was ever love like Thine!" (JHN 17:19):
  weak-record ship KEPT (no rep text); year-suffix re-id
  jesus-was-ever-love-like-thine-1762 - the plain id is held
  by a DIFFERENT 1779 hymn (Prayer for a Murderer, at His
  Execution, April 19, 1779) sharing first line + page; the
  shared-page situation is recorded in the sourceNote (1547
  pattern). 2201 "Taught by our Lord we will not pray" (JHN
  17:15): weak-record ship KEPT; Hymnary title "Sustaining
  Grace Prayed For". 2164 "Away with our fears!" collides
  with the live index's 1745 Nativity hymn, but its slug
  404'd so no re-id was needed. 2309-2314 STAY FAILED, outcome
  unknown - live-browser re-check candidates (fetch errors
  carrying no source HTTP status, not clean 404s; per rule
  NOT re-opened). 18 hymns with first lines lost in DJVU page
  gaps (2170, 2171, 2180, 2191, 2217, 2220, 2227, 2264, 2269,
  2272, 2284, 2285, 2318, 2334, 2344, 2359, 2360, 2361) -
  flagged for Google Books recovery; near-miss: 2179's stanza
  1 is incomplete in the DJVU (3 lines only); 2318 and
  2272/2284 have later stanzas staged but first lines lost.
  Uncertain readings: 2251 first-line word is DJVU "Emetem"
  (not a word) - slug built from the "Victim" reading,
  "Emblem" is the other candidate, needs Google Books to
  settle; 2221 "O micut" read as "O make me" (uncertain).
  Worklist errors (batches 267-270 and 272 carry mostly
  not_extracted/garbage first lines - running heads and
  displaced headings; 2291's heading displaced to DJVU line
  3210 inside 2190's block) recorded in work-265/firstlines.
  json and entries.json, master worklist not edited. Scope
  note: batch 274 nos. M2350-M2370 are Short Hymns on Acts
  (i-ii), not John - the worklist's own book field says ACTS.
  Slug-queue audit: 232 slugs opened, all match the queue, 0
  mismatches, 0 non-queue results shipped; 1 mistyped slug
  caught and fixed in-wave (2367: hyphen typed instead of the
  queue's underscore, purged, re-opened, 404); 1 slug (2296)
  first mis-recorded as notext, then opened under its queue
  slug (404); 4 slugs (2177, 2178, 2179, 2182) hit a 429,
  waited 180s, re-opened, all 404. Batches 275-284 (Short
  Hymns vol. 12, Acts M2371-M2620) MERGED Nov 17: +2
  (0/1/0/0/1/0/0/0/0/0) -> index 2,142. Post-merge checks
  clean: 0 duplicate ids, 0 null wordsYear, 0 Herbert-1633, 0
  non-string lyrics. 248 failed (228 x 404, 10 first line
  lost in DJVU with no slug formable, 10 outcome-unknown on
  first pass, all 10 settled by coordinator re-check below).
  No tunes shipped. 2397 "Who Jesus our Example know," (ACT
  3:1): weak-record ship KEPT (author + PD + first line + 6
  instances, no rep text); meter 8.8.8.8.8.8 by staged
  syllable count (Hymnary gives no meter). 2485 "IN every
  time and place" (ACT 7:3): rep text (Cyber Hymnal #2971)
  verified stanza-by-stanza; staged 1762 reading shipped
  over rep variants; Hymnary title "Strangers and Pilgrims";
  DJVU "sejourner" read "sojourner" per rep text. Rate-limit
  re-check (coordinator, closed): batch 277 nos. 2422, 2423,
  2425, 2426, 2427, 2429, 2431, 2432, 2433, 2434 hit a 429 and
  were recorded outcome-unknown (a runtime guard blocked the
  worker repeating those calls); the coordinator re-opened
  all 10 slugs directly Nov 17 and all 10 returned genuine
  HTTP 404s - no false negatives, the fails stand on
  confirmed 404 evidence (coordinator notes added to the
  batch-277 verdicts; backup
  hymn-batch-277-verdicts.md.bak-20261117-429recheck). 10
  hymns with first lines lost in DJVU page gaps (2375, 2428,
  2430, 2463, 2515, 2519, 2534, 2538, 2550, 2618) - flagged
  for Google Books recovery. Recoveries made this wave:
  2425, 2434, 2491, 2525, 2597, 2409 first lines recovered
  from displaced headings/blocks. Unresolved ambiguities:
  the iv.15/iv.16 hymns inside 2429's block cannot be
  assigned to 2428 vs 2430 from the DJVU alone; 2619's text
  sits after empty 2620/2621 headings, so its numbering vs
  2620/2621 is uncertain; 2526's "Rivat" read "Rival"
  (uncertain); 2463/2464 split (stanza-2 fragment assigned to
  2463, "WE must speak on" to 2464). Worklist errors (many WL
  first lines OCR garbage or running heads) recorded in
  work-275/firstlines.json and entries.json, master worklist
  not edited. Slug-queue audit: 250 queue lines, 240 slugs
  opened, 0 mismatches, 0 non-queue results shipped; 1 slug
  (2424) missed in the first pass, then opened under its
  queue slug (404). Batches 285-294 (Short Hymns vol. 12,
  Acts M2621-M2870) MERGED Nov 17: +3 (1/0/0/0/0/1/1/0/0/0)
  -> index 2,145. Post-merge checks clean: 0 duplicate ids, 0
  null wordsYear, 0 Herbert-1633, 0 non-string lyrics. 247
  failed (206 x 404, 25 no-text-in-DJVU, 16 outcome-unknown
  on first pass, all 16 settled by coordinator re-check
  below). No tunes shipped. 2634 "ADORED by the acclaiming
  crowd," (ACT 12:23): rep text (Cyber Hymnal #9982)
  verified stanza-by-stanza; staged 1762 reading shipped
  over rep variants; instance tune FOLKINGHAM recorded
  unshipped (no Tune section rendered); staged text split
  across the DJVU page break (stanza-1 lines 1-2 under 2634,
  rest under the empty "2635." heading), assembled as one
  hymn under 2634. 2763 "Can we in unbelievers find" (ACT
  17:11-12): rep text is a later reworking (each 8-line stanza
  plus a repeated closing couplet); staged 1762 reading
  shipped without the repeats; staged stanza 4 ("Turn,
  sinners, turn from such away,") ships staged-only (absent
  from rep), flagged. 2781 "Far off we need not rove" (ACT
  17:27-28): weak-record ship KEPT (author + PD + first line
  + meter + 1 instance, no rep text; 2397 precedent);
  Hymnary title "Fulneck". Rate-limit re-check (coordinator,
  closed): 16 slugs hit a 429 (2709-2720 in batch 288; 2860,
  2861, 2862, 2864 in batch 294) and were recorded
  outcome-unknown (runtime guard blocked the worker
  re-opening them); the coordinator re-opened all 16 directly
  Nov 17 and all 16 returned genuine HTTP 404s - no false
  negatives, the fails stand on confirmed 404 evidence
  (coordinator notes added to the batch-288 and batch-294
  verdicts; backups
  hymn-batch-288-verdicts.md.bak-20261117-429recheck and
  hymn-batch-294-verdicts.md.bak-20261117-429recheck). The
  worker's note that hymns.json showed an mtime change during
  the session (13:23 UTC) was the coordinator's own batch-284
  merge write, not a concurrent process - index count
  re-verified 2,142 before this merge. 25 hymns with first
  lines lost in DJVU page gaps (2622, 2635, 2646, 2668, 2669,
  2678, 2691, 2694, 2695, 2696, 2724, 2743, 2758, 2797, 2800,
  2801, 2802, 2803, 2804, 2805, 2806, 2813, 2818, 2829, 2849)
  - flagged for Google Books recovery. 2634/2635 split: the
  further 8-line part "PETER between the soldiers bound"
  (epigraph "And gave up the ghost.-xii. 23.") was NOT
  shipped - not in the rep text and its number attribution
  (2nd part of 2634 vs hymn 2635) is uncertain; needs Google
  Books. Fragmentary staged texts (all 404'd, flag if
  recovery happens): 2681 (stanza 1 survives as 2 lines only,
  stanzas 2-3 lost), 2761 (only 4 lines survive, stanza may
  be incomplete), 2785 (stanza 2 lost in gap). Worklist
  errors (many WL first lines OCR garbage or running heads)
  recorded in work-285/firstlines.json and entries.json,
  master worklist not edited. Slug-queue audit: 225 queue
  slugs / 225 result slugs / 0 mismatches; no alternate/probe
  slugs used; 25 hymns with no slug. Batches 295-304 (Short
  Hymns vols. 12-13, Acts M2871-M3045 + Romans/Corinthians
  M3046-M3120) MERGED Nov 17: +2 (0/0/0/0/0/0/2/0/0/0) ->
  index 2,147. Post-merge checks clean: 0 duplicate ids, 0
  null wordsYear, 0 Herbert-1633, 0 non-string lyrics. 248
  failed (207 x 404, 26 no-text-in-DJVU, 11 outcome-unknown
  on first pass, all 11 settled by coordinator re-check
  below, 4 unverifiable pages). No tunes shipped. 3035
  "Jesus, Thy servants bless," (ACT 28:31): weak-record ship
  KEPT (author + PD + first line + meter + 14 instances, no
  rep text); PARTIAL SHIP stanza 1 only - stanza 2 is OCR
  garbage at the very end of Vol. 12 and is held out for
  coordinator recovery (Google Books). Flag: first instance
  (Methodist Hymn-Book #683) carries Meter S.M. vs staged
  6.6.8.6 D. 3041 "The old congenial man of sin," (ROM 6:6):
  rep text (6 stanzas of 4) verified stanza-by-stanza; staged
  1762 reading shipped over rep variants (incl. rep "flow"
  for staged "slow", rep "AMEN" not shipped); FEDERAL STREET
  first-listed in the Tune section (Henry Kemble Oliver,
  1832) but no instances visible in the fetched page, so no
  dominant pairing can be established - recorded as unshipped
  candidate (TRURO precedent). Rate-limit re-check
  (coordinator, closed): 11 slugs hit a 429 (2990, 2992,
  2993, 2994, 2995, 2996, 2999, 3000, 3001, 3003, 3005) and
  were recorded outcome-unknown (runtime guard blocked the
  worker re-opening them); the coordinator re-opened all 11
  directly Nov 17 and all 11 returned genuine HTTP 404s - no
  false negatives, the fails stand on confirmed 404 evidence
  (coordinator notes added to the batch-299 and batch-300
  verdicts; backups
  hymn-batch-299-verdicts.md.bak-20261117-429recheck and
  hymn-batch-300-verdicts.md.bak-20261117-429recheck). 4
  Hymnary pages exist but are unverifiable, live-browser
  re-check candidates: 2880 (author + PD + first line only,
  no instances), 2921 (PD + first line + 1 instance,
  Methodist Harmonist 1833 #325b with page scan, no author,
  no rep text), 3040 (author + first line + instances header
  only, no Copyright block, no rep text), 3089 (author + PD +
  first line, Julian note - the page is about CENTOS compiled
  from Short Hymns Nos. 554/823/882, not the single M3089
  hymn). 26 hymns with first lines lost in DJVU page gaps
  (2884, 2896, 2898, 2911, 2943, 2947, 2948, 2957, 2974,
  2975, 2998, 3002, 3004, 3006, 3007, 3019, 3029, 3032, 3034,
  3043, 3044, 3045, 3069, 3070, 3114, 3120) - flagged for
  Google Books recovery; the long Romans vii.24-25 block at
  Vol. 13 lines 700-799 sits under the displaced headings of
  3043/3044/3045 and cannot be attributed with confidence.
  Worklist errors (OCR garbage / running heads / displaced
  headings; 3002/3003 swap; 3112 "Cuber") recorded in
  work-295/entries.json and firstlines.json, master worklist
  not edited. Slug-queue audit: 224 slugs opened, all match
  the queue, 0 mismatches, 0 non-queue results shipped, no
  alternate/probe slugs used; 26 hymns with no slug. Batches
  305-314 (Short Hymns vol. 13, II Cor-I Peter M3121-M3370)
  MERGED Nov 17: +14 (0/1/0/3/1/3/2/2/2/0) -> index 2,161.
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear,
  0 Herbert-1633, 0 non-string lyrics. 236 failed (206 x 404,
  25 no-text-in-DJVU, 4 unverifiable pages, 1 wrong-page).
  Zero 429 rate-limit hits in this wave - no outcome-unknown
  slugs. No tunes shipped. 7 added on verified Representative
  Text, 7 on the weak-record basis. Added: 3151 "THE merit of
  Jehovah's Son" (2CO 13:14, weak); 3197 "Come, let us rise
  with Christ our Head," (COL 3:1, rep; stanzas 4-5
  staged-only); 3205 "HE wills, that I should holy be:" (1TH
  4:3, rep; cento, only rep stanzas 1-2 are this hymn); 3207
  "If death my friend and me divide," (1TH 4:13, rep); 3229
  "Stay, thou too happy sinner, stay," (1TI 5:6, rep); 3246
  "INSPIRER of the ancient seers," (2TI 3:16, rep; stanza 2
  staged-only); 3249 "This blessed word be mine," (2TI 4:7,
  rep; stanza 2 staged-only); 3250 "A crown of
  righteousness" (2TI 4:8, weak); 3275 "Thou Man of griefs,
  remember me," (HEB 5:7, rep; stanzas 2-4, 6-10
  staged-only); 3286 "Coming through our great High-priest"
  (HEB 7:25, weak; meter approximate, flagged); 3312 "O that
  I could look to Thee," (HEB 12:2, weak; partial ship,
  stanzas 1-2 only); 3318 "CHASTISED by an indulgent God,"
  (HEB 12:5, weak; partial ship, stanza 1 only); 3331 "O God
  of peace, and pardoning love," (HEB 13:20-21, weak; 12-line
  stanzas); 3336 "FATHER, on me the grace bestow" (JAS 1:27,
  weak; DUNDEE unshipped - sole Tune-section tune but no
  visible instance pairings, and CM vs staged 8.8.8.8.8.8).
  4 unverifiable pages, live-browser re-check candidates:
  3259 (author + nothing else), 3294 (first line + 1
  instance only), 3351 (~64 instances attributing to Charles
  Wesley, meter L.M. in several, but no Text Information
  block/author/Copyright/rep text in the fetch), 3370 (first
  line + Copyright PD + 2 instances, no author, no rep text).
  Wrong-page: 3325 (rep text, Cyber Hymnal #3205, is a
  different hymn sharing only the first line). Google Books
  recovery needed (partial ships + no-text): 3312 (8 further
  stanzas after the displaced "3313:" heading, attribution
  uncertain), 3318 (xii. 6 stanza group "The children's mark
  I surely bear," - 3318 stanza 2 vs separate unnumbered
  hymn), 3205 block, 3304 block, 3369 block, plus all 25
  no-text hymns (3153, 3154, 3161, 3194, 3198, 3206, 3210,
  3213, 3215, 3279, 3280, 3284, 3303, 3304, 3309, 3313,
  3315, 3316, 3326, 3330, 3335, 3348, 3354, 3362, 3368).
  Worklist correction: no. 3197 first line corrected from
  DJVU "CoME let us rise with Christ our Head," (small-cap
  typesetting) to "Come, let us rise with Christ our Head,";
  its epigraph is iii. 1, 2 (not iii. 1). 3298 and 3300 share
  one slug (conscious_of_all_that_i_have_done); both 404'd,
  so no collision arose. Slug-queue audit: queue 250,
  results 250, 0 mismatches, 0 non-queue results, 0
  alternate/probe slugs used, 225 slugs opened, 25 no-slug.
  FINAL WAVE batches 315-319 (Short Hymns vol. 13, I-II
  Peter / I-III John / Jude / Revelation M3371-M3491)
  MERGED Nov 17: +34 (0/0/15/16/3) -> index 2,195. Wave
  totals: 34 ADDED, 80 FAILED, 7 skipped (121 hymns).
  Post-merge checks clean: 0 duplicate ids, 0 null wordsYear,
  0 Herbert-1633, 0 non-string lyrics, 0 empty lyrics.
  Tunes shipped (4, all first-listed AND sole instance
  pairing, all composers PD): ADOWA (3424, Gabriel d. 1932),
  ABERYSTWYTH (3446, Parry d. 1903), ARFON (3449, anon.,
  first pub. 1784), ST. PETERSBURG (3460, Bortnianski d.
  1825). Added (34): 3424 "The living principle of grace"
  (2JN 1:2, ADOWA); 3426 "We only we believe indeed" (2JN
  1:9); 3428 "How can the brethren testify" (3JN 1:3); 3430
  "Jesus, to me the joy impart" (3JN 1:4); 3433 "Jesus, out
  of our hearts remove" (3JN 1:9); 3435 "The caution is not
  vain" (3JN 1:11); 3437 "What then are they who dare
  deride" (3JN 1:11); 3439 "Sinners, attend the dreadful
  word" (JUD 1:14-15); 3440 "See, ye heirs of sure
  salvation" (REV 1:1); 3441 "Come, divine Interpreter" (REV
  1:3); 3442 "Grace, the fountain of all good" (REV 1:4-5);
  3443 "True and faithful Witness, Thee" (REV 1:5); 3444
  "Who can worthily commend" (REV 1:5-6); 3445 "May I
  throughout this day of Thine" (REV 1:10, weak-record, rep
  text blocked); 3446 "Jesus, the First and Last" (REV 1:11)
  and 3446 "What but Thy right hand of power" (REV 1:17,
  ABERYSTWYTH) - note: two distinct hymns share no. 3446 in
  the displaced-heading cluster, both shipped under their own
  ids; 3447 "Happy the man who poor and low" (REV 2:2); 3448
  "Merciful God, vouchsafe to me" (REV 2:7); 3449 "Sinner, in
  thine own esteem" (REV 2:9, ARFON); 3450 "Thou, Lord, on
  whom I still depend," (REV 2:10); 3451 "Jesus, in Thy great
  name I go" (REV 2:11); 3454 "Space to repent without the
  power" (REV 2:21); 3456 "Thou, Lord, who didst our faith
  bestow" (REV 2:25); 3457 "Jesus, Thou art that morning
  star" (REV 2:28); 3458 "What good remains in me" (REV
  3:2); 3459 "Fain would I, Lord, the word receive" (REV
  3:10); 3460 "On this my patient soul I stay" (REV 3:11,
  ST. PETERSBURG); 3462 "Gladly I take Thy love's advice"
  (REV 3:18); 3463 "It is the Lord who doth not grieve" (REV
  3:19); 3464 "Jesus, I fain would find" (REV 3:19); 3467
  "Lamb of God, Thy right we own" (REV 5:9-10); 3479 "Now is
  the saints' salvation come" (REV 12:10); 3482 "Let all the
  sons of light" (REV 16:15); 3487 "A fountain of life and of
  grace" (REV 22:17). 2 live-browser re-check candidates:
  3402 (author + PD + first line, no rep text/instances/
  Tune; Julian cento note does not establish No. 790 =
  M3402), 3483 (author + 34 instances, no rep text/Text
  Information/Copyright/meter). 7 first-line-lost hymns
  flagged for Google Books recovery: 3389, 3406, 3415, 3468,
  3475, 3489, 3490; plus unshipped further hymns under blocks
  with uncertain attribution: 3391 part 2, 3471 part 2 ("What
  doth that silence mean?"), 3476 part 2, and the xxii.20
  hymn "Come, Thou everlasting Son" (3489 vs 3490). 3459
  stanza 3: DJVU shows a lone "Or" fragment before the page
  gap; rep text gives stanza 3 as 6 lines matching the 6
  complete staged lines, so the fragment was dropped as OCR
  garbage - needs Google Books confirmation. 3472: DJVU "that
  beast" read "the beast" per the rep text (probable OCR
  misread), flagged in the sourceNote. Displaced-heading
  cluster 3448-3451: hymns assigned in epigraph order
  (corroborated by the 3447 footnote "Compare No. 3448, v.
  2"); the WL assigns each one number late; attribution
  remains flagged in all four entries. Wrong-page (5): 3422
  (Wesley 1744 "We know, by faith we know"), 3452 (Latta
  1884 "Bright Glory to Come"), 3470 (Montgomery cento),
  3473 (Nystrom 1991 modern song), 3491 (1749 "Jesu, Thou All
  Redeeming Lord" - the 1762 Short Hymn on Rev 22:20 has no
  own page). Slug-queue audit: 114 slugs opened, all match
  the queue, 0 mismatches, 0 non-queue results shipped, no
  probe slugs used. No 429s, no outcome-unknowns, no
  network-error unknowns.
  PROGRAM COMPLETE Nov 17: all batches 1-319 verified and
  merged (index 1,304 at program start -> 2,195 at close,
  +891). Per-batch JSON + verdicts files exist for every
  batch 1-319 EXCEPT 63-67, whose master slots were
  superseded by the vols. 2-3 rebuild and re-batched as
  supplementary batches 320-337 (already verified and
  merged earlier in this program). 333 batch JSONs and 333
  verdicts files on disk (319 + 115b + 320-337, less 63-67).
  Remaining work is Jeremiah's decisions, not verification:
  the live-browser re-check queue, the Google Books recovery
  list (partial ships and first-line-lost hymns), the 477
  vols. 6-8 additions, the 27 proposed extras, the 8 missing
  parent hymns, the matcher range fix, the AMSTERDAM composer
  harmonization, and the alternate-evidence path (Duke/CPDL)
  for the no-Hymnary-page set.
  Supplementary batch 338 (the 8 missing parent hymns) MERGED Nov 17:
  +3 -> index 2,198. ADDED: "In the ending of the year" (In hoc anni
  circulo, 11 stanzas), "Of the glorious body telling" (Pange lingua,
  Aquinas, 6 stanzas), "To the Name that brings Salvation" (Gloriosi
  Salvatoris, 6 stanzas) — each verified on an opened Hymnary text page,
  words-only (no tune shipped). FAILED (no Hymnary text page found, held
  out per the Hymnary-only rule): "O what the blessedness, dwelling
  alone", "Let every faithful heart rejoice", "As the circling year rolls
  on", "As the Gardener, Him addressing", "Storm and terror, grief and
  error" — texts extracted and cross-checked against Collected Hymns
  (1914), ready if the rule is relaxed (batch-45 precedent shipped
  entries on Wikisource/book text). CORRECTION: Pange lingua was added
  as its OWN entry, not grafted onto "Sing, my tongue, the glorious
  battle" — that entry is Fortunatus's Passion hymn, a different hymn
  from Aquinas's Eucharistic Pange lingua; the Fortunatus entry is
  untouched. Files: hymn-batch-338.json, hymn-batch-338-verdicts.md,
  hymn-worklist-parents-20261117.json; backup hymns.json.bak-20261117-batch338.

### 2.8 Trench, Synonyms — section-numbering full check
- **What:** a full check of the Synonyms section numbering (§§ i–cvii)
  against the printed contents.
- **Blocker:** not yet done. Known nits already recorded: § lxvi's
  contents adds "asebeia", which is not a headword in the section
  text (heading followed); § cvii items 6–7 are reconstructions from
  garbled OCR.
- **What unblocks it:** a verification pass over the staged file.
- **Status:** DONE Nov 18, 2026 — PASS. All 107 sections (§§ i–cvii) verified present, in order, no gaps/duplicates, in the body headings and in the live DB (107 rows, live == staging exactly, sha `9f1c274188c2c70d`). Both known nits verified: § lxvi contents adds "asebeia" (10 words in contents, 9 in heading, heading followed); § cvii items 6–7 reconstructions sound (Ammonius/Grotius evidence) but the OCR Greek does not support them letter by letter. New nit: the printed CONTENTS list as OCR'd ends at § xcvii — §§ xcviii–cvii absent from the contents (contents-OCR gap, not a section gap; the 10 sections are verified in the body). § i partial confirmed (printed p. 1 absent, body starts mid-sentence). Report: `TRENCH-SECTION-CHECK-20261118.md`. No fix needed; §4.7 stays ACCEPTED.

---

## 3. Needs a decision from Jeremiah

### 3.1 Owen gap-fill edition
- **Question:** fill vols. XXII/XXIV from the 1980 Baker 4-vol
  reprint, or from 1790/1811 pre-Goold editions? Either mixes
  editions with the staged 1854 Goold vols. Or ingest the 5 staged
  vols. now (§1.2) and leave the gap?
- **Status:** DECIDED Nov 16, 2026 — 1790/1811 pre-Goold editions
  (not Baker). Filled Nov 17 from ONE edition, Williams 1790 vols.
  III–IV (88 rows); the 1811 reprint was downloaded but NOT used.
  Edition mix recorded on the source row. See Completed and report
  `INGEST-OWEN-GAPFILL-20261117.md`.

### 3.2 MacLaren — ingest now (partial) or wait for the tail?
- **Question:** ingest the 15 Gutenberg vols. now (§1.1) with the
  9-book gap recorded, or hold until the IA tail (§2.1) is done?
- **Status:** DECIDED Nov 16, 2026 — ingested now (partial), Round 4.
  The tail (§2.1) remains a separate item. **Tail ingested Nov 16–17,
  2026 (133 rows, MacLaren 61 books); see Completed.**

### 3.3 Abbott-Smith — English-only now or wait for Greek-keyed?
- **Question:** ingest the English text now (§1.4), or hold for the
  TEI path (§2.3)?
- **Status:** DECIDED Nov 16, 2026 — English-only now, Round 4. The
  Greek-keyed path (§2.3) remains a separate item.
- **Update Nov 18, 2026 — GREEK MERGED.** Jeremiah approved the merge
  Nov 18 ("Yes, merge now", decision 1). abbott_smith 5,131 → 5,756
  rows; verified Greek headwords on 4,459 (80.2% of the 5,558 real
  entries); 1,099 old real rows still without Greek; 198 false rows
  kept (deletion is decision 2, still open). Report:
  `ABBOTT-SMITH-MERGE-20261118.md`. Update Nov 18:
  PDF re-extraction was a no-go, but the fresh Greek OCR pilot is a
  GO (Tesseract grc, 91.8% exact) — a full 536-page run now needs
  Jeremiah's go-ahead, not a new sourcing decision.

### 3.4 Princeton journals — do the full pull at all?
- **Question:** run the ~65 MB text-only pull plus per-volume
  verification (§2.4)? It is the largest remaining sourcing job
  (108 vols.), and the journals are a new category (no journals table
  exists yet).
- **Status:** AWAITING DECISION.

### 3.5 Hymnals — start per-hymn checks, or leave as candidates?
- **Question:** proceed with per-hymn Hymnary checks (§2.7) so hymns
  from Watts / Wesley Poetical Works / Winkworth-Neale can enter Hymn
  Desk, or leave the three books as staged candidates?
- **Status:** DECIDED Nov 16, 2026 — verify ALL hymns in all 3 books
  (Jeremiah tapped "Verify all hymns in all 3 books"). Work in
  progress; see §2.7.

### 3.6 Wesley Notes 2 Samuel 24 — fill or leave the gap?
- **Question:** find a fuller Wesley source to fill 2 Samuel 24
  (§2.6), or leave the gap recorded?
- **Status:** DECIDED Nov 17, 2026 — fill it. FILLED Nov 17 from the
  1765 IA edition (see §2.6); 14 rows, suite 362/0.

### 3.7 Baptist catechisms — ingest the 1764 stand-in?
- **Question:** ingest the 1764 Collins printing now (§1.3) with the
  wording-identity caveat, or hold it while the 1695 search (§2.5)
  continues? No 1695 printing has been found anywhere, so this may
  be a hold-forever item.
- **Status:** DECIDED Nov 17, 2026 — accept the 1764 wording as the
  record; 1695 search closed. The 1764 printing was already ingested
  in Round 4 (114 rows).

### 3.8 Jewish-reference shelf — yes or no?
- **Question:** add a Jewish-reference shelf to Phos (Abarbanel,
  Rashi, Midrash Rabbah, Malbim, and similar, 9 rows in the COL
  catalog triage)? Parked at triage as "needs a closer look" — it is
  reference material, not doctrinal commentary, and needs his call
  before any sourcing starts.
- **Status:** DECIDED Nov 17, 2026 — add the shelf, clearly labeled as
  reference. DONE Nov 18: only Rashi on Genesis had an obtainable PD
  English text (Rosenbaum & Silbermann, London 1929, IA); 1,027 rows,
  1,027 of 1,533 Genesis verses (67%), source `rashi_genesis`,
  tradition `jewish`, tradition_label "Jewish reference (not
  Christian doctrinal commentary)", sensitivity `context-only`;
  sources 93 → 94, suite 370/0. The other 8 stay out (no PD English
  translation; Hebrew OCR cannot be verse-keyed at Phos quality);
  Exodus V2 (1930) not ingested — Genesis only. NOT in any Flockpath
  voice rotation or bundle — that needs his approval. Report:
  `JEWISH-REFERENCE-SHELF-20261117.md`.

---

## 4. Quality fixes deferred from ingest rounds

These are recorded defects in rows already in the live DB. None blocks
use; each is a future cleanup pass. "Accepted" means the round
deliberately left it as-is and it needs no fix unless Jeremiah asks.

### 4.1 NPNF / ANF stale work/book labels (content present)
- **What:** a small set of rows carries a stale work or book label
  from the preceding section. NPNF I Vol. IX homilies (incl. Homilies
  on the Statues II–XXI) filed under work "an exhortation to theodore
  after his fall" and book "Book VI" (stale from On the Priesthood);
  "On the Incarnation" sections filed under "Part III" (stale part);
  Confessions books titled just "Book I".."Book XIII" (work label
  missing; 409 chapter rows in Vol. I); ~98 rows with single-part
  titles (mostly legitimate). ANF: Cyprian "Three Books of Testimonies"
  sections filed under work "Exhortation to Martyrdom" (Treatise XII
  title is in the row title; Book I/II/III disambiguate); On the
  Pallium / De Fuga bare-roman rows ("VII", "IX").
- **What unblocks it:** a label-cleanup pass over the `fathers`
  table (content is present and correct; only labels need fixing).
- **Status:** COMPLETED Nov 16–17, 2026 (Phase D) — see Completed.
  5,861 titles fixed, suite 342 passed (coordinator re-run Nov 17; worker
  reported 338 — 342 collected and passing). Report:
  `INGEST-PHASED-20261116.md`.

### 4.2 Expositor's Bible — discourse-level keying, not verse-level
- **What:** one row per discourse (the volume's own chapter), verse
  level only where the volume gives it. 23 refs fell through to
  inferred/prose ranges (mostly page-number artifacts); spot-checked,
  no wrong ranges found. 11 TOPICAL-WHOLE-BOOK rows are genuine
  topical essays, not errors.
- **What unblocks it:** a re-keying pass, if verse-level granularity
  is wanted. Nothing is wrong as it stands.
- **Status:** ACCEPTED (recorded).

### 4.3 Romans 8:28 has no own row (EGT)
- **What:** no "Ver. 28" marker exists for Romans 8; Denney treats
  8:28–30 under "Ver. 29 f." and the (8,29) row discusses 8:28.
  Same 'f' pattern limitation elsewhere in EGT (Matthew 5:18, 7:13,
  9:35, Mark 6:36 likewise uncovered after "Ver. N f." rows).
- **What unblocks it:** a change to 'f' handling in the EGT parser
  (would affect all EGT books); not attempted.
- **Status:** ACCEPTED (recorded).

### 4.4 1 Corinthians 13:4–7 only in the 13:8 row (EGT)
- **What:** Findlay discusses vv. 4–7 in a "Vv. 4–7" section whose
  text folds into the (13,8) row, so a 13:4 lookup returns nothing
  even though the commentary IS in the DB. 1 Cor range coverage is
  239/437 (Findlay groups verses into sections far more than
  Knowling 920/1,007 or Denney 307/433).
- **What unblocks it:** a parser change — extend a new row's start
  verse back to a pending "Vv. A–B" section's start verse when it
  does not overlap the previous row. Changes range semantics for all
  EGT books, so it was deliberately not done in the Vol. II round.
- **Status:** DONE 2026-11-18 (Jeremiah approved "Do the EGT parser
  change" Nov 18; merged same day). Parser change in
  `scripts/parse_direct10_egt.py` and `scripts/parse_egt_vol2.py`
  (pending "Vv. A–B" tracker + `cur_marker_verse` same-verse fix,
  found in staging); merge script `scripts/merge_egt_vv_fix.py`,
  backup `data/study.db.bak-20261118-egt-vv-fix` (sha256-verified).
  egt 5,812 → 5,810 rows (Luke 737 → 735 only, dedupe regrouping);
  377 rows moved start with byte-identical text; pre-dedupe text
  multiset identical (5,914 entries) — no text changed. Coverage
  5,819 → 6,455 verses (+636, 0 lost). 1 Cor 13:4 now returns the
  "Vv. 4-7" text in row (13,4)–(13,8); 13:9 returns the "Vv. 9" row.
  Overlaps 2 → 9, all the same accepted shape as the 2 baseline
  overlaps (section row + verse-note row inside its range). Suite
  384 passed, 0 failed (incl. new `test_egt_vv_rekey_1cor13`).
  Report: `EGT-VV-PARSER-FIX-20261118.md`. Reaches Flockpath only
  with the next bundle build. Known pre-existing artifact left as-is:
  Luke 17's tail is mis-keyed as ch. 18 by an early chapter reset
  and dedupe-merges with real ch. 18 rows.

### 4.5 Poole Psalms is one row (1,150), 1,574,987 chars
- **What:** Psalms has no "CHAP." headings; per-psalm splitting
  would mislabel psalms, so the single row preserves 100% of the
  content. 118 Poole rows span >1 chapter (largest: Revelation
  17–22, Judges 1–5, Nehemiah 1–5). Proverbs 1:1–13 fragments sit in
  the Psalms row's tail (scan interleave).
- **What unblocks it:** nothing — splitting would lose accuracy.
- **Status:** ACCEPTED (recorded).

### 4.6 Simeon — discourses missing from the staged files
- **What:** discourses 655–752 (first-ed. vol. 7) and 1222–1415 are
  not in the staged files; discourses 797–896 exist in BOTH editions
  with different texts (kept as separate rows); discs 1462–1465 are
  skeletons with no body text (correctly absent). Rev 22:18–19
  appears twice as distinct discourses. Vol. 7 is the 1832–1833
  second edition, not first edition as first recorded (corrected in
  rights_basis).
- **What unblocks it:** sourcing the missing discourses (first-ed.
  vol. 7) if full coverage is wanted.
- **Status:** RECORDED (gap in staged files, not a parse error).

### 4.7 Trench, Synonyms — § i partial, Greek OCR noisy
- **What:** § i is partial (printed p. 1 absent from the OCR; the row
  is the surviving remainder). Body Greek stays OCR-noisy. § lxvi's
  contents adds "asebeia" (not a headword in the section text);
  § cvii items 6–7 are reconstructions from garbled OCR.
- **What unblocks it:** a better scan or re-OCR of the Synonyms
  first page; the rest is cosmetic.
- **Status:** ACCEPTED (recorded).

### 4.8 Barnes — Ps 52 / 117 / 118 rows open with the previous psalm's tail
- **What:** two-column OCR interleave; each row opens with a few
  lines of the previous psalm's tail. Each psalm's own material is
  complete, so the bleed was left as-is.
- **What unblocks it:** a cleanup pass on those three rows.
- **Status:** ACCEPTED (recorded).

### 4.9 Ryle — headerless passages fall in the previous row
- **What:** Mt 8:27 and Lk 20:1–8 sit in the previous row; Mt
  18:15–20 accepted on verse tiling (chapter numeral unreadable).
  Lk 1:67–80 has no Notes section in the source itself.
- **What unblocks it:** nothing (source limitation).
- **Status:** ACCEPTED (recorded).

### 4.10 EGT Vol. II — two cosmetic defects
- **What:** the preamble Greek-drop lost one English fragment line
  of the ch. 15 introduction outline; the (16,1) row starts with a
  footnote fragment ("e See vii. 17; for pl. in local use, ver.
  19..."). The rows contain the overview and the "Ver. 1" note.
- **What unblocks it:** a small text cleanup on those two rows.
- **Status:** ACCEPTED (cosmetic).

### 4.11 Wesley Notes — chapter-summary rows and stale navbar titles
- **What:** 10 chapters have chapter-summary rows only; 398
  chapters' first note starts after v1; 13 stale navbar titles.
  (Plus the 2 Samuel 24 gap, §2.6.)
- **What unblocks it:** a cleanup pass; the stale titles are CCEL
  chrome residue.
- **Status:** RECORDED.

### 4.12 Heidelberg — Ursinus Q84/Q85 and Q95 have no separate headers
- **What:** Q84/Q85 sit inside Q83 and Q95 inside Q94; rows are
  titled "Q. 83-85" and "Q. 94-95". Content is present.
- **What unblocks it:** splitting those rows, if wanted.
- **Status:** ACCEPTED (recorded).

### 4.13 Spurgeon — 38 sermon numbers genuinely absent; No. 603 title-less
- **What:** sermon Nos. 1–3563 minus 38 genuinely absent numbers;
  5 duplicate printed markers kept; No. 603 has no title.
  (The 4 swallowed-title defects, Nos. 408/450/483/510, were found
  and FIXED in staging before the merge.)
- **What unblocks it:** nothing — the absences are in the printed
  edition, not the parse.
- **Status:** ACCEPTED (recorded).

### 4.14 Fundamentals — 19 cross-volume duplicate essays kept
- **What:** 19 essays appear in more than one volume and are kept as
  separate (volume, title) rows — faithful to the 1917 reprint, not
  a parse error.
- **What unblocks it:** nothing.
- **Status:** ACCEPTED (recorded).

### 4.15 M'Cheyne — Communion Address inside sermon XXVI; John 5:40 twice
- **What:** the unnumbered Communion Address stays inside sermon
  XXVI; John 5:40 was preached twice as two different sermons (both
  kept).
- **What unblocks it:** nothing.
- **Status:** ACCEPTED (recorded).

---

## 5. Dec 1, 2026 update items

From `~/workspace/scripture-desk/PHOS-UPDATE-NOTE-20261201.md`
(reminder set Nov 2; crons `licensing-rights-review-dec1` 09:09 PT and
`phos-update-dec1` ~10:09 PT). Items 1–3 were done early Nov 2 — see
Completed. Do NOT push, redeploy, change v23 generation, or swap the
Flockpath bundle without Jeremiah's go-ahead on that step.

### 5.1 Re-measure the trimmed Flockpath database
- **What:** the old 398 MB figure predates the Nov 2 dictionary and
  encyclopedia additions and covered only 6 tables. The note says the
  live DB was "about 706 MB" at Nov 2; it is 1,121,316,864 bytes
  after the CCEL-16 merge, with new tables sermons, theology,
  synonyms, fathers, creeds. Re-measure with all tables included and
  confirm bundle output is still identical, before any bundling swap.
- **What unblocks it:** the re-measure itself (Dec 1 work).
- **Status:** PENDING (Dec 1).

### 5.2 PHOS-USE-IN-PACKS.md implementation — each step separately approved
- **What:** the plan in `~/workspace/flockpath/PHOS-USE-IN-PACKS.md`
  (NOT implemented; v23 generation stays locked): (1) bundle v2
  fields (`dictionary`, `encyclopedia`) behind a flag, with the caps
  in the plan; (2) prompt additions for leader background and kid
  name meanings only — adult devotional prompts do NOT gain
  encyclopedia text; (3) review toggles for the background note and
  the optional prayer; (4) PDF leader-page rendering for the
  background note and sources line.
- **What unblocks it:** Jeremiah's approval per step.
- **Status:** PENDING (Dec 1, step by step).

### 5.3 Docs check for stale counts
- **What:** confirm the README and any source lists do not still
  quote the old counts (18,664 dictionaries, no encyclopedias). Fix
  if they do. Counts have moved again since: 89 sources, 309 tests.
- **What unblocks it:** the Dec 1 docs pass.
- **Status:** PENDING (Dec 1).

### 5.4 Cosmetic (optional): encyclopedia_sources rights_basis date
- **What:** the strings say "Fixed 2026-11-03" (UTC date used by the
  merge worker); correct to 2026-11-02 only if touching those rows
  for another reason.
- **What unblocks it:** any other reason to touch those rows.
- **Status:** OPTIONAL, low priority.

### Standing exclusions for Dec 1 (do NOT add)
- No BibleSupport e-Sword module text: license clauses 2 and 3 forbid
  extraction and commercial-package distribution. Jeremiah DECLINED
  the exception request Nov 2, 2026. Do not re-offer unless he asks.
- No Catholic Encyclopedia (excluded by Jeremiah Nov 2, 2026).
- No Thompson 1934 (enters US public domain Jan 1, 2030) and no
  Tyndale 2023 (copyrighted).
- No book introductions (Jeremiah: "Let's not worry about the
  introductions").
- No change to v23 Flockpath generation without a separate approval.
- Catholic boundary, Nov 16 check: exactly 2 Catholic sources exist
  in the DB, both old devotionals (Brother Lawrence, Practice of the
  Presence; Thomas a Kempis, Imitation of Christ), both labeled
  `catholic`. No Catholic works were added in the Nov 14–16 rounds.

---

## 6. Flockpath-side items that depend on Phos

### 6.1 Bundle swap — trimmed Flockpath database
- **What:** Flockpath's bundle still carries the older trimmed DB
  (v23-era, 6 tables, the old 398 MB figure). The Nov 2 dictionaries
  (140,616 rows) and encyclopedias (61,420 rows), plus the Nov 14–16
  additions (sermons, theology, synonyms, fathers, creeds tables),
  are in Phos but NOT in any Flockpath bundle yet.
- **Blocker:** the re-measure (§5.1) and confirmation that bundle
  output is still identical must come first; the swap itself needs
  Jeremiah's approval.
- **Note Nov 17:** the Catholic devotional verse anchors (109 of 134 rows,
  see Completed) are in the live Phos DB but NOT in any Flockpath bundle
  yet — they reach Flockpath only with the next bundle build/swap.
- **Status:** PENDING (Dec 1; swap needs his approval).

### 6.2 Bundle v2 + in-packs implementation (Flockpath code)
- **What:** the Flockpath code changes from §5.2: bundle v2 fields,
  prompt additions (leader background, kid name meanings), review
  toggles, PDF leader-page rendering, plus the sources line on the
  leader page ("Background: Smith, Schaff-Herzog. Word notes:
  Strong's, Hitchcock.") so a pastor can check anything that reads
  odd.
- **Blocker:** Jeremiah's approval per step; v23 generation stays
  locked until then. New sources may only enter a bundle once they
  have a sources-table row with a Public Domain rights basis — all
  newly ingested sources meet that bar.
- **Status:** PENDING (Dec 1, step by step).

### 6.3 Optional collect on the leader page (opt-in, never automatic)
- **What:** from PHOS-USE-IN-PACKS.md — a collect could open or close
  the week's leader page, clearly labeled with its book and year,
  with a review toggle to drop it. Liturgy is denominationally
  marked, so the pastor opts in; the tool never assumes. The
  standalone collect-pool idea (a wider set of collects for Phos)
  was parked: the pool is too thin (4 usable collects) and awaits
  Jeremiah's call.
- **Blocker:** step 3 of §5.2 (review toggles) and his approval.
- **Status:** PENDING (opt-in design; pool idea parked).

---

## Completed

- **Nov 2, 2026 — dictionaries + encyclopedias + tradition labels:**
  dictionaries 140,616 rows across 7 sources; encyclopedias 61,420
  rows across 35 per-volume source_ids (4 works); tradition labels on
  all 66 sources then in the DB; GET /v1/sources; API suite 222 passed.
- **Nov 14 — direct-10 ingest:** 10 works (EGT, Poole, Simeon,
  Barnes OT, Hodge Pauline, Ryle, M'Cheyne, Fundamentals, A. A.
  Hodge, Trench Synonyms), 8,649 rows, sources 66 → 76, new tables
  sermons (2,430), theology (142), synonyms (107); API suite 266.
  Report: `INGEST-DIRECT-10-20261114.md`.
- **Nov 14 — EGT Vol. II:** true Vol. II found on IA
  (`expositorsgreekt02nico`, Princeton scan, 1897), verified by title
  page and md5; 1,463 rows added to the existing `egt` source (Acts
  920, Romans 307, 1 Cor 236); `egt` now 5,812 rows across 27 books;
  API suite 268. The staged "02" file is a duplicate Vol. IV scan
  (IA metadata volume field was wrong) and was NOT ingested. Reports:
  `egt-vol2-find-20261114.md`, `EGT-VOL2-INGEST-20261114.md`.
- **Nov 16 — CCEL permission:** Will Groenendyk (Calvin) replied
  05:58 PT — plain .txt of a public-domain work needs no CCEL
  permission; ThML of PD works in a free, non-commercial service is
  granted. The 16 works are clear (all on disk as plain .txt, 286
  files, zero .xml/.thml). Thanks reply sent to Will Nov 16. This
  resolved the verification log's open question #1.
- **Nov 16 — CCEL-16 ingest:** 13 works (Expositor's Bible, Spurgeon,
  ANF, NPNF, Wesley Notes, Westminster, Heidelberg, Faith's
  Checkbook, Edwards, Hodge Systematic, Whitefield, Trench Seven
  Churches, ancient creeds), 42,675 rows, sources 76 → 89, new
  tables fathers (18,528) and creeds (655), 4 new endpoints (fathers,
  creeds + sources); API suite 309. Report:
  `INGEST-CCEL-16-20261116.md`.
- **Nov 16 — Whitefield verification:** all 7 collections verified
  complete sermon by sermon (126 sermons; Selected 59/59, Eighteen
  18/18, Fifteen 15/15, Nine 9/9, Ten 10/10, Five 5/5, Various
  Subjects 10/10). EEBO-TCP XML retrieved via the TCP GitHub mirror
  (OTA host unreachable); now the preferred machine-readable copy for
  Eighteen Sermons. Report:
  `~/workspace/flockpath/output/whitefield-verification-20261116.md`.
- **Nov 16 — Denomination audit:** all 23 newly ingested sources
  checked; 3 labels fixed (`egt` and `expositor_bible`
  non-denominational → evangelical; `trench_synonyms` anglican →
  non-denominational, "Linguistic tool (author: Anglican)"); 20
  verified as-is; 0 null traditions; suite still 309. Report:
  `~/workspace/flockpath/output/denomination-audit-20261116.md`.
- **Westminster variant choice (decided at ingest, Nov 16):** PCUS
  reading used throughout; 17 paired bracket variants resolved to
  PCUS, 5 standalone UPCUSA passages dropped, 4 standalone PCUS kept;
  PCUS chs. IX–X (1903 additions) excluded; chapters renumbered to
  1647 order; UPCUSA-only Marriage and Divorce section and
  Declaratory Statement excluded.
- **Nov 16 — Round-4 ingest:** 4 works, 6,853 rows, sources 89 → 93.
  MacLaren, Expositions of Holy Scripture (15 Gutenberg vols.,
  1,426 expositions, 52 books) — the missing-books gap is **9 books,
  not 13** (verified against the staged files: 2 Samuel, 1 Kings,
  2 Kings I–VII and 2 Peter ARE covered; truly missing: Song of
  Solomon, 2 Timothy, Titus, Philemon, Hebrews, James, 2 John, 3
  John, Jude, Revelation; Joel, Obadiah, Nahum, Lamentations have no
  expositions anywhere in the 15 vols.; Ruth has one). Owen,
  Exposition of Hebrews (Goold vols. XVIII, XIX, XX, XXI, XXIII,
  182 rows: 34 exercitations + 148 verse rows; vols. XXII and XXIV
  missing, not gap-filled; "A Day of Sacred Rest" excluded; vol.
  XXIII tail verified complete). Baptist catechisms (Collins 1764 +
  Keach 1851, one lineage, 114 questions numbered per Collins;
  Collins Q96 has no Keach counterpart, text from Collins 1764;
  1695-vs-1764 wording caveat recorded; appendix excluded).
  Abbott-Smith, Manual Greek Lexicon 1922 (5,131 headword entries in
  `dictionaries`, NOT `lexicon` — no Strong's numbers; English text
  only, OCR headwords as printed; Appendices A/B excluded; ~3.5%
  English-looking headword noise accepted and documented). API:
  COMMENTARY_SOURCES 16 → 18, CREEDS_SOURCES 3 → 4,
  DICTIONARY_SOURCES 7 → 8; "thirteen" → "eighteen" in app.py;
  openapi.json regenerated. Suite 338 passed (309 + 29 new).
  Live-server check on port 8123 passed, server stopped after.
  Report: `INGEST-ROUND4-20261116.md`.
- **Nov 16–17 — MacLaren tail (§2.1):** IA Scranton 1900 vols. v.15
  (`expositionsofhol151macl`, md5 4342330484a771d409999273a7891ca0)
  and v.17 (`expositionsofhol171macl`, md5
  0af7e56d1c37f8433668b01286a3291f) added **133 expositions** to the
  existing `maclaren` source (no new source; 0 collisions with the
  1,426 existing rows): 2 Timothy 14, Titus 7, Philemon 1, Hebrews
  57, James 10, 1 John ch. 5 5, 2 John 1, 3 John 4, Jude 3,
  Revelation 31. MacLaren now **1,559 rows / 61 books**; total
  commentaries 101,094. Source row updated (15 Gutenberg + 2
  Scranton vols.; rights_basis records the tail and the remaining
  gaps). Still missing: Song of Solomon (no IA MacLaren coverage),
  Joel, Obadiah, Nahum, Lamentations. Backup
  `data/study.db.bak-20261116-maclaren-tail` (sha256
  e906e588eeb766f81bc12c1cc1a53fa73051913cd4d8306a6d81b027222b7b51);
  `PRAGMA integrity_check` ok. Parser
  `scripts/parse_maclaren_tail.py` (136 contents entries, 0
  unmatched, 0 opening-quote audit mismatches); merge
  `scripts/merge_maclaren_tail.py`. Suite 362 passed, 0 failed
  (338 + 10 new tail tests in `api/tests/test_maclaren_tail.py` + 14
  Owen gap-fill tests, landed separately). Live-server check on
  port 8123 passed (Rev 22:1, James 1:4, 1 John 5:4, Philemon 1:19),
  server stopped after. Report:
  `MACLAREN-TAIL-INGEST-20261116.md`.
- **Nov 16–17 — Phase D, NPNF/ANF stale work/book label fix (§4.1):**
  5,861 `fathers` titles corrected in place (labels only; no text,
  ids, or row counts changed). Sources still 93, fathers still
  18,528 rows. Biggest groups: Confessions + Letters 595, Valerius
  split (Marriage / Soul) 750, Socrates + Sozomen 505, Clementine
  Homilies + Recognitions 1,027, Gregory Register 273, Gregory
  Epistles IX–XIV 167, Chrysostom homilies Vols. X–XIV 486, Cyprian
  Testimonies 179. Two groups found beyond the §4 list: the Donatist
  section of NPNF I Vol. IV (3 rows) and Reply to Faustus /
  Concerning the Nature of Good (128 rows, split from the
  Against-the-Epistle title page). Backup
  `data/study.db.bak-20261116-phased` (sha256-verified);
  `PRAGMA integrity_check` on the live DB: ok. API suite 338 passed
  (no test asserted an old label, so no test changed); live-server
  check on port 8123 passed (Confessions, Statues Homily II,
  Recognitions labels confirmed live), server stopped after.
  `api/openapi.json` NOT regenerated (no endpoint/schema change).
  Script: `scripts/fix_phased_labels.py` (147 rules, re-runnable,
  `--force` dry run finds 0 changes); log:
  `scripts/fix_phased_labels.log` (5,861 entries). Process note: a
  first apply was restored from backup and re-applied after a
  `--force` re-run exposed 8 non-idempotent rules (170 wrong
  changes); the guards are in the script and the incident is
  documented in the report. Content gaps found, not fixed (need a
  re-parse): Homily I on the Statues, on Matthew, on John; Galatians
  title page + ch. I; Eutropius Homily I body; Acts Argument;
  1 Cor title page; Donatist Intro Essay ch. I. Report:
  `INGEST-PHASED-20261116.md`.
- **Dec 1 items 1–3 (done early, Nov 2):** tradition labels on all
  sources; `test_dictionary_counts` expected 7 sources then (8 after
  Round 4, Nov 16); live-server check done Nov 2.
- **Nov 17 — Owen Hebrews gap-fill (§2.2, §3.1):** Heb 6:1–7:28 and
  11:1–13:25 filled from ONE pre-Goold edition, Williams 1790 (London:
  T. Pitcher, ed. Edward Williams, "REVISED AND ABRIDGED", vols. III–IV,
  IA `expositionofepis03owen` / `expositionofepis04owen`, md5s verified
  against IA). The 1811 New York reprint was downloaded but NOT used;
  the 1980 Baker reprint was NOT used. **+88 rows** into the existing
  `owen_hebrews` source (182 → 270; commentaries 100,873 → 100,961);
  sources stay 93. Per-chapter rows: Heb 6: 6, Heb 7: 15, Heb 11: 32,
  Heb 12: 20, Heb 13: 15; full verse coverage of all 5 chapters, 0
  embedded verses; overlap chapters (Heb 5, 8, 9, 10) unchanged.
  Edition mix recorded on the source row (title, version,
  rights_basis — the Williams chapters are condensed Owen, an
  abridgment, not the full Goold text). Parser
  `scripts/parse_round4b_owen_gapfill.py`, staging
  `data/staging/round4b_owen_gapfill.db` (md5
  1cdedb57ee4f655f87e18932d3d73e93), merge
  `scripts/merge_round4b_owen_gapfill.py`, backup
  `data/study.db.bak-20261117-owen-gapfill` (sha256-verified). API suite
  362 passed, 0 failed (338 + 14 new `test_round4b.py` + 10 MacLaren
  tail tests from the parallel coordinator); live-server check on port
  8123 passed (each gap ref returns 35 rows: 34 exercitations + 1
  Williams row), server stopped after. Report:
  `INGEST-OWEN-GAPFILL-20261117.md`.
- **Nov 17 — Catholic devotional verse anchors:** Jeremiah decided Nov 16
  to assign verse anchors (not correct the signup message). All 134 rows
  in `practice_presence` (20) and `imitation_christ` (114) had an empty
  `anchor_ref`, so the anchor-based devotional query could never return
  them for any pastor, Catholic included. **109 anchored, 25 flagged**
  (Imitation 103, Practice 6). Every anchor is a single verse in the
  table's format, grounded in the row's own body text (explicit quotation
  first, else the verse the entry clearly expounds); all validated with
  the API's `parse_reference` against KJV bounds before writing. One
  assignment rejected: id 1874 (Bk 1, Ch 24) quotes Wisdom 5:1, which is
  deuterocanonical and does not parse — flagged, not anchored. Only
  `anchor_ref` on these 134 rows changed; backup
  `data/study.db.bak-20261117-catholic-anchors`. Four test assertions that
  expected empty anchors now expect an anchor except on the flagged days
  (`batch3_frag_imitation.py`, `batch3_frag_practice.py`,
  `test_batch3.py` x2). Suite 362 passed, 0 failed. Live-server check on
  port 8123 passed (`/v1/verse-study/John/8/12` returns imitation_christ
  as an exact match, first); server stopped after. The anchors reach
  Flockpath only with the next bundle build — see §6.1. Report:
  `CATHOLIC-ANCHORS-20261117.md`.
- **Nov 18 — Jewish-reference shelf (§3.8):** Jeremiah decided Nov 17
  to add the shelf, clearly labeled as reference. Only Rashi on
  Genesis had an obtainable PD English text: Rosenbaum & Silbermann,
  London 1929 (IA
  `pentateuch-with-rashis-commentary-london-1929-1934-images`, V1
  djvu.txt, md5 `0e05ba187346ee21e3b3535b9aaecd1e`). **1,027 rows**,
  one per verse, Genesis 1–50, 1,027 of 1,533 verses (67%). Source
  `rashi_genesis`, tradition `jewish`, tradition_label "Jewish
  reference (not Christian doctrinal commentary)", sensitivity
  `context-only` (same as the 12 Jewish Encyclopedia volumes, which
  were not relabeled). Sources 93 → 94; commentaries 101,108 →
  102,135. The other 8 triaged works stay out (no PD English
  translation; Hebrew OCR cannot be verse-keyed at Phos quality);
  Exodus V2 (1930) not ingested. Rows cleaned in stages (density
  spans, 12 verse-comment splits, 16 trims, 7 hand fixes); 2 raw rows
  dropped as unrecoverable OCR. `/v1/sources` description updated to
  name the shelf; openapi.json regenerated. 8 new tests
  (`test_jewish_shelf.py`); suite **370 passed, 0 failed**. Live-server
  check on port 8123 passed (`/v1/sources` lists it labeled;
  `/v1/verse-study/Genesis/1/1` returns it); server stopped after.
  NOT in any Flockpath voice rotation or bundle — that needs his
  approval. Backup `data/study.db.bak-20261118-jewish-shelf`. Report:
  `JEWISH-REFERENCE-SHELF-20261117.md`.
