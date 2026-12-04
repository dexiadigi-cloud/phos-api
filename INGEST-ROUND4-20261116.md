# Ingest Round 4 — MacLaren, Owen Hebrews, Baptist Catechisms, Abbott-Smith

**Date:** Nov 16, 2026 (evening)
**Authorization:** Jeremiah, Nov 16, 2026 ("do what work needs to be done to add hymn books and anything pending"). The 4 works are §1 of `PHOS-PENDING-ADDITIONS.md`.
**Result:** 4 sources ingested, **6,853 rows**, sources **89 → 93**. API suite **338 passed, 0 failed** (309 before + 29 new Round-4 tests). Live-server check passed on port 8123; server stopped after.

## Summary

| Work | source_id | Table | Rows | Kind / tradition |
|---|---|---|---|---|
| MacLaren, Expositions of Holy Scripture (15 Gutenberg vols.) | `maclaren` | commentaries | 1,426 | commentary / baptist — "Baptist (MacLaren)" |
| Owen, Exposition of Hebrews (Goold vols. XVIII, XIX, XX, XXI, XXIII) | `owen_hebrews` | commentaries | 182 | commentary / congregational — "Congregational (Puritan, Owen)" |
| Baptist catechisms (Collins 1764 + Keach 1851, one lineage) | `baptist_catechisms` | creeds | 114 | creeds / baptist — "Baptist (Collins/Keach catechisms)" |
| Abbott-Smith, Manual Greek Lexicon (1922), English text only | `abbott_smith` | dictionaries | 5,131 | dictionary / non-denominational — "Linguistic tool (author: Abbott-Smith)" |

Live DB after merge: sources 93, commentaries 100,873, creeds 769, dictionaries 145,747. DB size 1,121,316,864 → 1,151,377,408 bytes. Backup `data/study.db.bak-20261116-round4` (sha256 f49b840ed599f39d80287a67f5d109b8ec821fd62610b226358d6e057dd867ed, identical to live before merge).

## MacLaren — 1,426 rows

- Parser: `scripts/parse_round4_maclaren.py`; staging `data/staging/round4_maclaren.db` + log.
- Sources: the 15 Gutenberg ebooks staged Nov 14 (`maclaren-expositions/`, pg13601, pg15836, pg21190, pg24674, pg7069, pg7351, pg7883, pg7925, pg8068, pg8069, pg8070, pg8071, pg8200, pg8381, pg8397). Per-file rows: 93, 109, 87, 88, 129, 83, 112, 82, 113, 120, 80, 81, 101, 45, 103.
- Run stats: contents entries 1,450 (7 unmatched group headings), body headings 1,426, 98 body headings with no contents entry, 51 refs from attribution, 53 inherited refs, 0 unparsed refs, 0 rows skipped. 52 books covered.
- Verified key rows: LIKE PRECIOUS FAITH 2 Peter 1:1; THE MESSAGE AND ITS PRACTICAL RESULTS 1 John 1:5–2:6; THE DOVE OF GOD Matthew 3:16; THE KINSMAN-REDEEMER Jeremiah 50:34; 'AS SODOM' Jeremiah 52:1–11; THE ROYAL JUBILEE 2 Samuel 23:3–4; THE DYING KING'S LAST VISION AND PSALM 2 Samuel 23:1–7.
- Opening-quote audit: 923 rows checked via attribution, 33 mismatches, 13 non-overlapping; all verified by hand — the contents refs were confirmed correct in every case (e.g. GOODNESS IN A DUNGEON Gen 40:1–15, SIN AND FORGIVENESS Ex 34:7, 'IS IT I?' Matthew 26:22–25 and Mark 14:19). One hand-verified correction in the parser: pg8069 RIGHTEOUSNESS NEAR AND A SWIFT SALVATION → Isaiah 46:12–13 (contents says xlv; opening quote is Isaiah 46:12–13).
- **The 9-book gap (correction to the Nov 14 manifest).** The missing-books gap is **9 books, not 13**. Verified personally against the staged files Nov 16: 2 Samuel, 1 Kings, and 2 Kings I–VII ARE in staged Gutenberg #8068 (second section; 2 Samuel 20, 1 Kings 24, 2 Kings 22 expositions), and 2 Peter IS in staged #24674 (8 expositions, pp. 170–234). Truly missing: **Song of Solomon, 2 Timothy, Titus, Philemon, Hebrews, James, 2 John, 3 John, Jude, Revelation**. In addition, Joel, Obadiah, Nahum, and Lamentations have NO expositions anywhere in the 15 staged volumes (verified by contents lists and full-text search); Ruth has a single exposition (Ruth 1:16–22). Recorded in the `maclaren` rights_basis.
- IA Scranton 1900 items `expositionsofhol151macl` (v.15, 2 Tim–James) and `expositionsofhol171macl` (v.17, John V–Revelation) cover 8 of the 9 in inventory only — **not pulled**; Song of Solomon has no IA coverage. Gutenberg #8070 is John Vol. I only (title page claims Vols. I and II); #8381 is the real Vol. II.
- Tradition: baptist. The staged front matter carries no denominational statement (files mention only "John the Baptist"); per the brief, baptist is used unless the sources say otherwise, and they do not contradict. Recorded here as the basis.

## Owen — 182 rows (34 exercitations + 148 verse rows)

- Parser: `scripts/parse_round4_owen.py`; staging `data/staging/round4_owen.db` + log.
- Sources: `owen-hebrews/` — Works vols. XVIII (1,730,199 B), XIX (1,626,755 B), XX (1,753,391 B), XXI (1,854,884 B), XXIII (1,766,054 B). License: Owen d. 1683, editor Goold d. 1897, Goold ed. 1850–1855 (Hebrews vols. 1855), pre-1923 US public domain.
- Exercitations: XVIII has 24 headings (I–XXIV; II's heading carries a leading "/" page artifact; III printed "IIL", XXXIII printed "XXXIIT" — ordinal position used, not the printed numeral); XIX has 10 (XXV–XXXIV). The editor's "SUBSIDIARY NOTE ON EXERCITATION N." follows each exercitation's body and is included in that exercitation's row. Range: whole epistle Hebrews 1:1–13:25. Header: "Exercitation N. &lt;Title&gt; [Works Vol. XVIII]".
- Vol. XIX also contains the separate treatise "A Day of Sacred Rest" (own Exercitations I–VI on the Sabbath) — **excluded** (not Hebrews exposition); cutoff at its title page. Verified the Sacred Rest part holds 6 EXERCITATION headings (excluded).
- Verse volumes: XX (Heb 1:1–3:6), XXI (Heb 3:7–5:14), XXIII (Heb 8:1–10:39). Chapter headings are the unique full-word `CHAPTER I./II./III.` lines. Verse sections marked `Ver. N`; adjacent same-range markers merge into one row (merge window 300 lines; widest genuine Greek/English pair gap observed 266 lines, narrowest non-pair same-range gap 1,627 lines). A same-range marker AFTER other distinct markers is a separate row (a revisit), not a merge.
- OCR digit confusion 3↔8 in verse numbers, repaired by rule (4 repairs, all logged): "Ver. 8." (x2, vol. XX ch. 1) is verse 3 (quoted text is Heb 1:3); "Ver. 8-6." (vol. XX ch. 3) is "Ver. 3-6."; "Ver. 18." (vol. XXIII ch. 9) is verse 13. Repair rule: a marker is suspect when its v1 jumps forward past the next uncovered verse AND the next distinct marker's v1 is lower than it; repaired by the 8→3 digit substitution if that yields a plausible verse. A forward jump whose next marker goes UP is a genuine gap, not a misread.
- Per-chapter rows and gaps: Heb 1: 10 rows (missing 10, 11, 12); Heb 2: 19, none missing; Heb 3: 19 (6 in vol. XX, 13 in vol. XXI); Heb 4: 18 (missing 14); Heb 5: 12, none missing; Heb 8: 8 (missing 7, 8, 10, 11, 13); Heb 9: 28, none missing; Heb 10: 34 (missing 3, 4, 32). Verses with no separate Ver. section (exposition embedded in a neighbouring section, verified by content search): Heb 1:10–12 (inside Ver. 8–9), Heb 4:14 (inside the Ver. 13/15 span), Heb 8:7–8, 10–11, 13 (inside Ver. 6/9/12), Heb 10:3–4 (inside Ver. 2), Heb 10:32 (inside Ver. 30–31/33). All recorded in rights_basis.
- Vol. XXIII tail: complete ("END OF VOL, VI." / "END OF VOL, XXIII." present; last Ver. marker is Heb 10:39) — the manifest's "heavily garbled" note holds only for the last ~1,000 bytes of OCR noise after the END markers.
- Missing vols. XXII (Heb 6:1–7:28) and XXIV (Heb 11:1–13:25) — no IA items exist under any searched pattern; **do NOT gap-fill**; recorded in rights_basis. Vol. XXII exists in print (Biblia.com LLS:WORKSOWEN22). Possible later gap-fill (NOT this round): 1980 Baker 4-volume reprint or 1790/1811 pre-Goold editions — either would mix editions.
- Stats: exercitations 34, verse rows 148, repairs 4, merged pairs 40, clamps 0, dropped 0, warns 0.
- Tradition: congregational. The staged front matter carries no denominational statement; per the brief, congregational is used unless the sources say otherwise, and they do not contradict. Recorded here as the basis.

## Baptist catechisms — 114 rows

- Parser: `scripts/parse_round4_baptist.py`; staging `data/staging/round4_baptist_catechisms.db` + log.
- Sources: `baptist-catechisms/` — `keachs-catechism-1851-ia-djvu.txt` (35,121 B, 1,430 lines, clean, primary text) and `baptist-catechism-1764-collins-ia-djvu.txt` (88,919 B, 3,714 lines, rough OCR, long-s).
- **Dedup (verified Nov 16): one lineage, one-question numbering difference.** Keach 1851 has 113 questions (Q1–Q113); Collins 1764 has 114. Alignment 1:1 through Q94; Keach Q95 = Collins Q95; **Collins Q96 ("How do Baptism and the Lord's Supper become effectual means of Salvation?") has NO Keach counterpart** (verified by reading the Q94–Q97 spans in both files); Keach Q96 ("What is Baptism?") = Collins Q97, through Keach Q113 (Conclusion) = Collins Q114.
- Row plan: 114 rows, numbered per Collins (Q1–Q114). Q96's text from Collins 1764 (rough OCR, long-s normalized ſ→s); all other rows from Keach 1851 (clean). Q1 wording differs (Keach "first and best of beings" vs Collins "first and chiefest Being") — rows use Keach wording; variant recorded in rights_basis. The 1695-vs-1764 wording-identity caveat is recorded in rights_basis (no 1695 printing was found anywhere; 1764 stands in).
- Keach marker quirks (handled by ordinal position, not the printed number): Q50 misread as "Q. 5." (the "0" dropped; the ONLY printed-vs-ordinal mismatch in 113 markers), Q19 reads "Q. 19." (space before the period), Q105 has no period ("Q. 105"). Q27's answer line reads ". A. Christ executes..." (stray leading period — tolerated). Appendix after Q113 (Lord's Prayer text, hymns, Ten Commandments) EXCLUDED — Q113's row ends at the "THE LORD'S PRAYER." heading. Running heads stripped.
- Collins cross-check: loose marker pattern (up to 6 chars may precede "Q.", question text must follow) — 56 unique valid loose markers recovered; cross-check vs aligned Keach questions (fuzzy word overlap): **54 agree, 2 disagree**. The 2 disagreements are OCR artifacts, not real mismatches: Collins Q31 "Whertin conffteth Chrisps Fxaltation?" = Keach Q31 "Wherein consists Christ's exaltation?"; Collins Q36 "Nhat ts Tut:fication?" = Keach Q36 "What is justification?". Anchors verified: Collins Q94 = Keach Q94, Collins Q95 = Keach Q95, Collins Q97 = Keach Q96.
- Collins Q96: marker line is the only line with a standalone "96" between the Q94 and Q97 markers — "(). 96, How do Baptiſm and the Lord's Supper *" at 0-based line 2909. Q96 span is lines 2909–2954; question lines as printed are badly garbled ("become effectual" largely lost to OCR). Title uses the reconstructed question — every word attested in the staged Collins file itself (the answer's first line reads "Baptiſm and the Lord's Supper become effectual means of Salvation"). Reconstruction logged, not silently substituted. 3 single-char OCR-noise lines dropped from the Q96 answer ('"4', 'd', 'f'). Q96 answer proof texts: 1 Cor. 3:7, 1 Pet. 3:21, 1 Cor. 3:6, 1 Cor. 12:13.
- Row design: `creeds` table (id, source_id, volume, title, text); volume "Baptist Catechism"; title "Q. N: &lt;question text&gt;"; text = question + answer including proof texts, reflowed. Keach OCR noise kept as printed in rows (e.g. Q50 title "W hich is the First commandment?") — prior rounds kept OCR noise.
- Tradition: baptist, label "Baptist (Collins/Keach catechisms)".

## Abbott-Smith — 5,131 rows (in `dictionaries`, NOT `lexicon`)

- Parser: `scripts/parse_round4_abbott_smith.py`; staging `data/staging/round4_abbott_smith.db` + log.
- Source: `abbott-smith-lexicon/abbott-smith-1922-ia-djvu.txt` (1,466,579 bytes; 34,602 lines). ONLY the 1922 first edition is cleared (manifest caution flag: do not substitute a 1923/1937 edition). Author G. Abbott-Smith d. 1925; 1922 first publication, US public domain by age.
- **Table choice (decided Nov 16): `dictionaries`, NOT `lexicon`.** The `lexicon` table requires `strongs_number NOT NULL`, and `api/study.py:lookup_word` normalizes Strong's numbers. Abbott-Smith entries have no Strong's numbers (alphabetical by Greek headword, not Strong's-keyed); inventing numbers would corrupt `/v1/word` lookups. The `dictionaries` table (id, source_id, term, text) fits cleanly: term = OCR headword as printed, text = entry (English definition, with morphology). Kind = dictionary; `abbott_smith` added to `DICTIONARY_SOURCES` (7 → 8). No new table, no new endpoint. A test asserts `abbott_smith` is absent from `lexicon`.
- Entry-start detection is LINE-LEVEL (paragraph splitting fails: long entries span several paragraphs; page breaks often fall at entry boundaries). A line starts an entry when it matches `^[""'' ]*[*+]{0,3} &lt;headword&gt; [(etymology)] [, &lt;morphology&gt;]` and a morphology signal is found in the first ~200 chars from the comma that ends the headword: ", -&lt;form&gt;", "indecl.", "V.S.", "(&lt;", "WH,", "Rec.", ", 6,", ", 7,", ", ro", ", to", "—", "[in LXX", "prop.", "imperat.", "adv.", "subst.", "adj.", "prep.".
- **Parenthetical entries (found during this round's verification).** The headword is often followed by a parenthetical (a Hebrew original or an etymology) before the comma: `"Aapdy (Heb. 7I79N), indecl.`, `kaBaipw (&lt;(xaGapds), [in LXX...`. Omitting the parenthetical form loses ~650 entries, mostly proper names (Aaron, Abel, Abia, Hagar). A first run without it produced 4,517 rows; adding the parenthetical form brought it to 5,148.
- **Multi-line parentheticals (found during this round's verification).** The parenthetical can wrap across lines: `"ABadiav (Heb. fitax, destruction; LXX, drodea, only in / Wisdom Lit., ...), indecl.` — the close is found in the next few lines. Without this, ~40 more real entries are missed, including Abaddon ("ABadiav"). The parser joins the headword line with the next 3 lines to find the closing paren + comma + signal.
- **Digit-fragment guard (found during this round's verification).** A headword that is just digits (optionally one trailing letter: "1", "310", "71y") is a citation/page fragment, never a Greek word, and is rejected — this removes 58 false positives. Real digit-led headwords ("4dixnpa", "4-8.d-Kpitos") are longer and pass.
- Final count: **5,131 rows** (5,148 single-line minus 58 digit-fragment false positives, plus 41 multi-line-parenthetical entries). 5,052 distinct terms; 61 duplicate headwords (140 rows — mostly English-word false positives like 'trans' x7 plus genuine homographs like 'éx' x5, 'A' x3). Duplicates allowed in `dictionaries` (no unique constraint on term).
- Signal distribution (first match): ", -" 3,068; "[in LXX" 1,010; ", to" 334; "V.S." 159; "indecl." 158; "(&lt;" 92; "adv." 68; "WH," 67; "Rec." 36; ", 6," 32; "prep." 26; ", ro" 19; "prop." 18; "subst." 16; ", 7," 13; "—" 6; "adj." 5; "imperat." 4.
- Body: 0-based lines 876–31650 (1-based 877–31651); "A" divider at 1-based 878; Appendix A at 1-based 31653, Appendix B at 1-based 32279 — both EXCLUDED (verb-form indexes, not headword definitions). Page furniture dropped (headers "MANUAL GREEK LEXICON", page numbers, single-letter section dividers). The Alpha entry ("A, a, adda (q.v.), 76, indecl., ...") is a real entry, not a divider.
- Greek headwords are OCR-garbled (zero Greek characters in the file; e.g. "kaBaipw", "xaGapds", "Aapdy" = Aaron, "ABadiav" = Abaddon). Ingest English text only, keyed by the OCR headword as printed (a Latin-lookalike transliteration). The three "A" rows are Alpha, Delta, and Lambda — the Greek letters Δ and Λ both read as "A" in the OCR; all three are distinct entries and are kept.
- Known limitation (recorded not fixed): ~3.5% of admitted entry starts have an English-looking headword — a continuation fragment whose first word + comma mimics an entry (e.g. "water, to spring up", "dread, strange)"). The ", to" signal is the worst offender (82 English-word headwords of 287 in the earlier prototype). A "greekish" headword filter was tested and REJECTED as too aggressive (drops real entries whose headwords are clean words: 'ywe', 'Awrilw', 'Apdp', 'Jerusalem', 'ava', 'pvnpeiov', 'py'). A MacLaren-vocabulary English-word oracle was also tested and rejected (wrongly flags real entries whose OCR headwords happen to be English words: "dye" = deute, "pods" = podos, "crate" = hagiazo). Decision: keep all signals, accept the ~3.5% noise, document it.
- Tradition: non-denominational, label "Linguistic tool (author: Abbott-Smith)" — following the `trench_synonyms` pattern. The title page states his posts (Montreal Diocesan Theological College, McGill) but not his denomination, so no denominational claim is made.

## Merge

- Script: `scripts/merge_round4.py` (follows `merge_ccel16.py`). Refuses if a target source already exists; requires the backup; asserts expected row counts and mandated kind/tradition/label per source; commit before each DETACH.
- Backup: `data/study.db.bak-20261116-round4`, sha256 f49b840ed599f39d80287a67f5d109b8ec821fd62610b226358d6e057dd867ed (identical to live before merge). Note: the backup's own `PRAGMA integrity_check` was started but killed after ~14 minutes — the 1.1 GB DB reads at ~7 MB/s on this shared storage and the check had already read 5.6 GB without finishing. The backup is verified by the sha256 match (byte-identical to the live DB, which passed integrity_check in the CCEL-16 round). The merge script's post-merge integrity check on the live DB DID complete and returned "ok".
- Merge output: before sources 89, commentaries 99,265, creeds 655, dictionaries 140,616; maclaren 1,426; owen_hebrews 182; baptist_catechisms 114; abbott_smith 5,131; after sources 93, commentaries 100,873, creeds 769, dictionaries 145,747. MERGE OK.
- Verification in the merge: integrity ok; 0 null traditions; 0 empty text in any new row; spot lookups passed (maclaren 2 Peter 1:1, 2 Samuel 23:3; owen_hebrews Hebrews 1:3, 10:39; baptist Q. 96 and Q. 1; abbott_smith ABadiav, Aapdy, kaBaipw); documented gaps hold in live (maclaren: 0 rows for the 9 missing books; owen_hebrews: 0 rows for Hebrews ch. 6, 7, 11, 12, 13).
- No new tables (commentaries, creeds, dictionaries all exist in live). `commentary_sources` rows not merged — the live DB has no `commentary_sources` table (same as direct-10 and CCEL-16); the staging copies remain the record. `creeds_sources` (baptist) and `dictionary_sources` (abbott_smith) rows merged.

## API changes

- `api/study.py`: `COMMENTARY_SOURCES` += `maclaren`, `owen_hebrews` (16 → 18); `CREEDS_SOURCES` += `baptist_catechisms` (3 → 4); `DICTIONARY_SOURCES` += `abbott_smith` (7 → 8).
- `api/app.py`: "thirteen" → "eighteen" in 3 places (lines 1277, 1348, 2586).
- `api/README.md`: no change — the endpoint table lists no per-source names or counts, and no new endpoints were added (the 4 sources flow through the existing `/v1/commentary`, `/v1/creeds`, `/v1/dictionary` endpoints).
- `api/openapi.json` regenerated via `gen_openapi.py` (3.1.0). "eighteen" appears in 3 descriptions; "thirteen" is gone. (Note: `gen_openapi.py` needs the venv — system `python`/`python3` has no fastapi; use `../.venv/bin/python`.)

## Tests

- New file `api/tests/test_round4.py` (29 tests): sources registered with labels (93 total), commentary sources (18), commentary counts, book orders canonical, MacLaren 52 books, the 9-book gap, the corrected books present (2 Samuel 20, 1 Kings 24, 2 Kings 22, 2 Peter 8), Owen exercitations (34), Owen chapters present/missing, Sacred Rest excluded, commentary endpoints (MacLaren 2 Peter 1:1 and 2 Samuel 23:3, Owen Heb 1:3 and 10:39), creeds sources (4), creeds counts, Baptist Q96 Collins-only, Baptist numbering (114 distinct titles), creeds sources endpoint, creeds endpoints (Q1, Q96), dictionary sources (8), dictionary counts, Abbott-Smith not in lexicon, key entries (Aapdy/Aaron, ABadiav/Abaddon, kaBaipw), dictionary sources endpoint, dictionary lookups (Aapdy, ABadiav, lowercase).
- Updated count assertions: `test_sources_labels.py` (89 → 93; dictionary sources 7 → 8), `test_direct10.py` (89 → 93; COMMENTARY_SOURCES 16 → 18; `test_dictionary_sources_still_seven` renamed `test_dictionary_sources_eight_no_trench`, 7 → 8; docstring updated), `test_ccel16.py` (89 → 93; COMMENTARY_SOURCES 16 → 18; `test_ccel16_creeds_sources_registered` changed to subset — Round 4 adds a 4th creeds source — and `test_ccel16_creeds_counts` scoped to the 3 CCEL-16 sources), `test_commentaries_dictionaries.py` (EXPECTED_DICT_COUNTS += abbott_smith 5,131).
- Full suite: **338 passed, 0 failed** (309 before + 29 new). First full run after the count updates showed 336 passed / 2 failed — both in `test_ccel16.py` (the creeds set-equality and unscoped counts above); fixed as described, then the full suite went green.

## Live-server check (port 8123, uvicorn, stopped after)

- `/health`: status ok, verse_count 490,335.
- `/v1/sources`: 93 total; all 4 round-4 sources present with correct kind/tradition.
- `/v1/commentary?ref=2 Peter 1:1&source=maclaren`: 1 row, "LIKE PRECIOUS FAITH (2 Peter 1:1)".
- `/v1/commentary?ref=Hebrews 1:3&source=owen_hebrews`: 35 rows.
- `/v1/creeds?q=effectual means of Salvation&source=baptist_catechisms`: 1 entry, "Q. 96: How do Baptism and the Lord's Supper become effectual means of Salvation?".
- `/v1/dictionary?term=Aapdy&source=abbott_smith`: 1 entry, Aaron text.
- `/v1/dictionary/sources`: 8 sources; abbott_smith 5,131 entries, "Public Domain", non-denominational, "Linguistic tool (author: Abbott-Smith)".
- `/v1/creeds/sources`: 4 sources; baptist_catechisms 114 entries.
- Server stopped after the check; port 8123 confirmed down, no uvicorn process running. (Note: the first curls in the check returned empty because the server was still starting after 6 seconds; re-run after it was up, all passed.)

## What was NOT done

- The 3 hymnals (Watts, Wesley Poetical Works, Winkworth/Neale) and the Princeton journals were NOT ingested — they are separate items (hymnals need per-hymn PD checks; Princeton needs a full pull + per-volume verification).
- The `fathers` table was NOT touched (a label-cleanup pass runs separately after this round).
- Flockpath app code and the Flockpath stack (port 3210) were NOT touched.
- No push, deploy, or bundle swap. No Dec 1 items.
- The MacLaren Scranton 1900 items and the Owen gap-fill editions were NOT pulled — inventory only, per the brief.
- The Abbott-Smith Greek-keyed path (First1KGreek TEI) was NOT pursued — separate item (§2.3).

## Files

- Parsers: `scripts/parse_round4_maclaren.py`, `scripts/parse_round4_owen.py`, `scripts/parse_round4_baptist.py`, `scripts/parse_round4_abbott_smith.py`
- Merge: `scripts/merge_round4.py`
- Staging: `data/staging/round4_maclaren.db` (+ log), `data/staging/round4_owen.db` (+ log), `data/staging/round4_baptist_catechisms.db` (+ log), `data/staging/round4_abbott_smith.db` (+ log)
- Backup: `data/study.db.bak-20261116-round4`
- Tests: `api/tests/test_round4.py` (new); count updates in `test_sources_labels.py`, `test_direct10.py`, `test_ccel16.py`, `test_commentaries_dictionaries.py`
- API: `api/study.py`, `api/app.py`, `api/openapi.json` (regenerated)
- Tracker: `PHOS-PENDING-ADDITIONS.md` — §1.1–1.4 moved to Completed; header state updated (93 sources, suite 338, 4 entries remain: Princeton journals + 3 hymnals); §2.1 corrected from 13 to 9 missing books.
