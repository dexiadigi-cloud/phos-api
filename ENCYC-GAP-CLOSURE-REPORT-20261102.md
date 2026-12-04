# Phos Encyclopedia Gap Closure Report - 2026-11-02

Surgical repair pass on `data/study.db`. One script, one transaction,
fully logged. No `api/` changes. No wholesale re-merge.

- Repair script: `scripts/repair_encyc_gaps.py` (one-shot: it asserts the
  61,424-row baseline, so do NOT re-run it against the repaired DB)
- Full run log: `scripts/repair_encyc_gaps.log` (57 entries)
- Backup taken first: `data/study.db.bak-encyc-repair-20261102`
  (705,527,808 bytes, same as pre-repair study.db)
- Result: `PRAGMA integrity_check` = ok. Rows 61,424 -> 61,419 (delta -5:
  +9 rows added, -14 fragment rows dropped).

## Per-source counts, before -> after (all 35 source_ids)

| source_id | before | after | change |
|---|---|---|---|
| concise_cyclopedia | 3814 | 3814 | 0 |
| schaff_herzog (CCEL) | 2386 | 2386 | 0 |
| schaff_herzog_vol3 | 672 | 672 | 0 |
| schaff_herzog_vol4 | 829 | 829 | 0 |
| schaff_herzog_vol5 | 834 | 834 | 0 |
| schaff_herzog_vol6 | 679 | 677 | -2 (+LANIGAN, -IBTS, -IKI2, -JS1-G4) |
| schaff_herzog_vol7 | 557 | 556 | -1 (-HBS-IH7) |
| schaff_herzog_vol8 | 660 | 660 | 0 (+OLIVETAN, -IWW) |
| schaff_herzog_vol10 | 686 | 686 | 0 |
| schaff_herzog_vol11 | 510 | 510 | 0 |
| schaff_herzog_vol12 | 657 | 658 | +1 (+WALDENSTROM) |
| jewish_encyclopedia_vol1 | 1341 | 1332 | -9 (splinters dropped) |
| jewish_encyclopedia_vol2 | 1186 | 1186 | 0 |
| jewish_encyclopedia_vol3 | 1311 | 1311 | 0 |
| jewish_encyclopedia_vol4 | 1012 | 1012 | 0 |
| jewish_encyclopedia_vol5 | 1296 | 1296 | 0 |
| jewish_encyclopedia_vol6 | 1471 | 1471 | 0 |
| jewish_encyclopedia_vol7 | 1247 | 1247 | 0 |
| jewish_encyclopedia_vol8 | 1133 | 1133 | 0 |
| jewish_encyclopedia_vol9 | 1030 | 1030 | 0 |
| jewish_encyclopedia_vol10 | 922 | 922 | 0 |
| jewish_encyclopedia_vol11 | 1084 | 1084 | 0 |
| jewish_encyclopedia_vol12 | 925 | 925 | 0 |
| mcclintock_vol1 | 2174 | 2174 | 0 |
| mcclintock_vol2 | 1459 | 1459 | 0 |
| mcclintock_vol3 | 1670 | 1670 | 0 |
| mcclintock_vol4 | 2055 | 2059 | +4 (John articles) |
| mcclintock_vol5 | 2036 | 2036 | 0 |
| mcclintock_vol6 | 1630 | 1630 | 0 |
| mcclintock_vol7 | 1808 | 1808 | 0 |
| mcclintock_vol8 | 1565 | 1565 | 0 |
| mcclintock_vol9 | 2729 | 2729 | 0 |
| mcclintock_vol10 | 2323 | 2325 | +2 (Wesley rows) |
| mcclintock_supp1 | 8648 | 8648 | 0 |
| mcclintock_supp2 | 7085 | 7085 | 0 |

New work totals: Concise 3,814; Schaff-Herzog 8,468 (2,386 CCEL + 6,082
scan volumes); Jewish Encyclopedia 13,949; McClintock 35,188.
Grand total 61,419.

## Every change (gap by gap)

### CONCISE
- (a) Athanasian Creed: NO CHANGE (see Remaining gaps #1).
- (b) Mozley row: body replaced with the clean Emory 1890 article
  (raw lines 90083-90119, before the Muezzin head). Was 7,084 chars
  interleaved with Mosheim/Mosque/Mourning/Mozarabic fragments; now 975
  chars ending "...Essays, Historical and Theological (New York, 1878),
  2 vols." Running heads (Mue/Mul/(646)) removed, 7 de-hyphenations,
  one logged correction (Wistorical -> Historical). The standalone
  Mosque (2,193), Mourning (3,333), Mozarabic Liturgy (307) rows already
  held the interleaved portions, so nothing was lost.
- (b) Mosheim row: tail completed at the "promise to re|tion" join with
  the Emory raw middle passage. Was 1,597 chars; now 2,125 chars, reading
  "...promise to remain in Helmstadt... died at Gottingen on the 9th of
  September, 1755, shortly after the completion of a new and greatly
  improved edition of his Church History."

### SCHAFF-HERZOG
- (c) MURATORIAH, ma'rfl'to'ri-an, CABOH (vol VIII, 20,057 chars) ->
  MURATORIAN FRAGMENT. Body verified as the Muratorian Fragment/Canon
  article (body itself says "The Muratorian Canon is an early manuscript
  fragment"; Hilgenfeld refs present in OCR form). Body head corrected
  to match. 20,066 chars.
- (d) WALDENSES (vol XII, 97,268 chars) split at the ENSTROEM head
  (position 91,892) into WALDENSES (91,889 chars, kept) plus new
  WALDENSTROM, PAUL PETER (5,371 chars). Body identifies the person
  unambiguously (Swedish theologian/educator, Upsala 1857-62, Gefle,
  Pietisten editor, Missionsvanner movement, atonement sermon signed by
  JOHN O. EVJEN); PETER comes from that identification, logged here,
  not from held OCR. WALDO, PETER head-only row completed to
  "WALDO, PETER. See Waldenses." (vol XII raw line 44108).
- (e) AMERICAN WALDENSIAN AID SOCIETY: NO CHANGE (see Remaining gaps #2).
- (f) IBTS: LANGUET bibliography completed with the raw span
  (vol VI raw 69309-69312, "...Halle. 1873."; IBTS read as 1873); new
  LANIGAN, JOHN article added (raw 69314-69339, 1,177 chars; Irish R.C.,
  Cashel 1758 - Kingstown 1828); IBTS tail row dropped.
- (f) IKI2: Lippe bibliography tail appended ("J. Kniwn... Kirche in
  Lippe. Stuttgart, 1905."); LIPPE row 2,199 -> 2,266 chars; IKI2 dropped.
  (Note: staging Lippe bibliography is longer/different from the raw
  one; the appended entry is genuine per raw lines 81598-81602, next head
  LIPSCOMB confirming the parent.)
- (f) JS1-G4: ISAAC OF AlinOCH re-headed to ISAAC OF ANTIOCH and its
  bibliography completed ("351-364. London, 1864; R. Duval, Litterature
  syriaque, pp. 340-341, Paris, 1900; DCB, iii, 265-266."; the fragment's
  leading token "JS1-G4." read as the page range 351-364); 2,163 ->
  2,261 chars; JS1-G4 dropped.
- (f) HBS-IH7: MARGARET OF NAVARRE bibliography completed with the raw
  span through "Lichtenberger, ESR, viii, 679 sqq." (vol VII raw to line
  31289); 9,725 -> 11,195 chars; HBS-IH7 dropped.
- (f) ISST, IWM, *HE CHURCH, IMS: NO CHANGE (see Remaining gaps #3-#6).
- (f) IWW: OLIVETAN (OLIVIER), PIERRE article added (vol VIII raw
  40417-40456, 1,942 chars; cousin of Calvin, French Bible, Neuchatel
  1535; bibliography ends Silliet 1901: Lichtenberger RE iii 186,
  Vigouroux ii 3363); IWW dropped as a duplicate of that bibliography
  tail.
- (g) SPAIN (vol XI): Canalejas lead-in inserted before the Alfonso XIII
  address ("The following is the text of an address (copied from
  Evangelical Christendom, Nov.-Dec., 1910, p. 190), signed on behalf of
  the British organisation of the Evangelical Alliance by the president,
  chairman, treasurer, and general secretary, which was forwarded to
  Senor Canalejas, the president of the council of ministers, for
  transmission to H. M. the king of Spain:"). 10,479 -> 10,847 chars;
  Canalejas now at position 6,626.

### JEWISH ENCYCLOPEDIA
- (h) Vol I splinters, all resolved:
  - POSEN. completed to "POSEN. See Eger, Akiba, the Younger, of Posen."
    (vol I raw line 55945).
  - AKIBA EGER THE YOUNGER, OF POSEN tail completed ("...the Younger,
    of Posen.").
  - ANTEDILUVIANS, BOOK OF completed to "See Apocrypha."; RYPHA.
    dropped as its detached tail.
  - Dropped (each logged with reason): BEN DOSITAI. (parent ABBA JOSE
    BEN DOSITAI complete), CULTURE. (parent VITI-CULTURE. complete),
    MOSES. (facing-column fragment; no vol I MOSES article belongs here),
    ENDAR. K. (facing-column fragment of a CALENDAR head), SHABRIRI
    (demon-discussion line; belongs under Demonology vol IV),
    IIAM JHX. (facing-column fragment), AC'HK. (facing-column fragment),
    TITUDK OF. (unidentifiable facing-column fragment).
- (i) IBN MIGAS, ABRAHAM BEN ISAAC (vol VI, head-only 28 chars) filled
  from vol VI raw (cu31924091768238, lines 92901-92923): now 824 chars
  (Spanish physician and rabbinical scholar, Constantinople, court
  physician to Sulaiman the Great, "Kebod Elohim" Constantinople 1585,
  bibliography ending "G. M. Sel."). The brief's "no vol VI raw held"
  is superseded: that file IS volume VI.
- (j) LIST OF PERIODICALS (vol IX): 44,926 -> 60,882 chars. Token-overlap
  testing against the raw table region (lines 103067-118637, ending
  before PERIZZITES) proved 7 of 12 headed pages already present
  (82-92% overlap) and 5 chunks absent (0-2% overlap), which were
  appended in raw order: tail of the 105448 page (raw 106200-106986),
  tail of the 112294 page (raw 113700-114166), and full pages 114167,
  115795, 116255. (The 114167 head reads "LIST OP PERIODICALS" in OCR,
  which is why a strict OF search finds only 11 heads; the browser's
  12-page count is confirmed.) Minor residual: the 150-line strip raw
  106050-106199 sits at the present/absent boundary (38% overlap, only
  8 tokens) and was left out to avoid duplication; see Remaining gaps #8.
- (k) Count question: COVERAGE COMPLETE. All 12 volumes' first/last
  heads match the known ranges continuously with no boundary gaps:
  vol I AACH -> APOCALYPTIC LITERATURE, NEO-HEBRAIC; vol II APOCRYPHA ->
  BENASH; vol III BENCEMERO, ISAAC -> CHAZANUTH; vol IV CHAZARS ->
  DREYFUS CASE; vol V DREYFUS-BRISAC -> GOAT; vol VI GOD -> ISTRIA;
  vol VII ITALY -> JERUSALEM; vol VIII LEON (LEAO) -> MORAVIA;
  vol IX MORAWCZYK -> LIST OF PERIODICALS; vol X PHILIPSON, DAVID ->
  SAMOSCZ, DAVID; vol XI SAMSON -> TALMID HAKAM; vol XII TALMUD ->
  ZWEIFEL, PAUL. The "over 15,000" figure counts sub-articles and
  See-references differently; the 13,949 standalone rows cover every
  range. (The JE Guide text is a prose guide, not a per-volume article
  list, so it cannot arbitrate counts directly; the range test is the
  evidence.)

### MCCLINTOCK
- (l) John articles added from vol IV raw (mccl04_djvu.txt), all as
  separate articles in print (not sections of the composite):
  - John the Apostle (raw 163014-163520, 25,288 chars; foot of p. 942)
  - JOHN, SECOND AND THIRD EPISTLES OF (raw 164941-165239, 14,776 chars;
    head OCR "JOHX" normalized to JOHN)
  - John the Baptist (raw 165242-167475, 106,931 chars; p. 955)
  - John of Gischala (raw 167476-167675, 8,935 chars; found while
    bounding the Baptist article; staging had no Gischala row)
  The composite John row (16,499 chars) is intact, as are Gospel
  (16,728) and First Epistle (26,250).
- (m) Vol IV Jerusalem tail (rowid 33313, 296 chars): NO CHANGE
  (see Remaining gaps #7).
- (n) WESLEYAN CONFERENCE, French (vol X): truncated 1,425-char row
  replaced with the full raw slice (160984-161744, 16,754 chars, ending
  before the Irish head at 161745; head OCR "Fkencii" normalized to
  "French"). WESLEYAN CONFERENCE, British completed to
  "WESLEYAN CONFERENCE, British. See WESLEYANS." (raw 160979-160980).
  Irish verified complete (85,454 chars; tail matches raw line 165865
  exactly, "...branding Arminianisra in general. See AnMixiANisii.").
- (o) Wesley year: resolved, NO correction to the 1680 needed in the
  sense the brief feared. The 1680 belongs to Bartholomew
  (great-grandfather of John and Charles). Actions: new Wesley, John (1)
  row added (raw 159016-159037, 1,170 chars; English clergyman,
  grandfather of the founder of Methodism, born about 1636, died about
  1670; "Application was made to bury him in the Church at Preston, but
  permission was refused by the vicar"); Bartholomew paragraph split out
  of the Wesley intro into its own Wesley, Bartholomew row (553 chars,
  ending "He died about 1680."); intro kept as family intro only
  (1,235 -> 679 chars). This supersedes the prior round's claim that
  John (1) was "not separately sliceable (no head)": the head exists at
  raw line 159016.
- (p) Supplement 2 conservative re-head pass: 10 heads fixed, each
  certain from body details plus alphabetical fit among neighbors
  (all verified by reading the body):
  - Abeken, Heinbicr -> Abeken, Heinrich (Osnabruck, Aug. 19, 1809)
  - Aberorombie, Richard Maso.v, D.D. -> Abercrombie, Richard Mason, D.D.
    (Philadelphia 1822, son of Rev. James Abercrombie)
  - Abemethy -> Abernethy, John, D.D. (body variant Abemethie; Scotch
    prelate, Edinburgh, laureated 1587)
  - Adamfl, Mrs, Sarah Flo'v^er -> Adams, Sarah Flower (English
    poetess, daughter of Benjamin Flower, Harlow, Feb. 22, 1805)
  - A^dilis A LBsannA -> Aegidius of Lessines (Dominican, ~1278,
    contemporary of Albertus Magnus and Aquinas)
  - Agathiao -> Agathias (Byzantine historian, Myrina, ~536/537)
  - Agrloola, Ignatius -> Agricola, Ignatius (Jesuit, Zusmarshausen,
    July 31, 1661)
  - Akera, Prrut, D.D. -> Akers, Peter, D.D. (Methodist Episcopal
    minister, Campbell County, Va., Sept. 1, 1790; note: row sits after
    Alton and before Alberti, a pre-existing position jumble)
  - AUine, Hrmrt -> Alline, Henry (Rhode Island 1748, Nova Scotia 1760)
  - ABsemani -> Assemani (Maronite family: Giuseppe Simone, Stefano
    Evodio, Giuseppe Luigi; fits between Asseburg and Athune)
  - Sample verification: 30 stratified supp2 rows sampled across the
    whole supplement; 30/30 terms match their body heads exactly. The
    remaining supp2 garbling is source-OCR garbling faithfully
    transcribed in both term and body, NOT mis-headings; bulk renaming
    would be invention. Heads remaining mangled in that OCR sense:
    ~7,075 of 7,085 (10 fixed). Supplement 1 heads are largely clean
    (sample: Aa, Aacs, Aagaard, Aaron...) and needed no changes.
  - NOT re-headed (uncertain, left as-is): AfKown (biographical match
    to Aschbach too weak in OCR terms); Adamfl^ XSliaha (Elisha? OCR
    mapping not clean); Alberti, Aloysius See-row (target "Albertt,
    Luiot" has no matching row); AjUAosiMB (See-row with no target at
    all, "(q. v.)" only). The file cyclopaediaofbib0011revj_djvu.txt
    appears to be vol 11 (supplement 1) raw but its OCR is poor; it was
    not needed since supp1 heads verified clean.
- (q) Count question: COVERAGE COMPLETE. Per-volume ranges continuous:
  vol I A -> Bzovius; vol II Cab pp -> DyMntezy (C-D); vol III Eachard
  -> EGYPT plus 430 F-terms and 578 G-terms ending Gyrovagi (E-G);
  vol IV Haag -> JERUSALEM plus 958 H-terms (H-J; its 2 stray G-terms
  are Gheterah and God); vol V Kaab -> McVickar (K-M); vol VI Mead ->
  Nevis (M-N); vol VII New -> Pestle (N-P); vol VIII Petach -> PETER,
  Second Epistle of, plus 53 Q-terms (P-Q); vol IX Rhabanus ->
  StymphSlus (R-S); vol X Suada -> Zwingli, 157 Z-terms (SU-Z);
  supp1 Aa -> Canada, Dominion of (A-CN); supp2 Coales... -> Zschokke
  (CO-Z). The "nearly 50,000 entries" figure counts within-article
  sub-entries: e.g. the composite John article holds 8+ Johns in one
  row, the Wesley intro held a family plus Bartholomew, and WESLEYANS
  holds numbered sections. 35,188 standalone rows plus sub-entries is
  consistent with ~50,000. "Mount Moiiah" was NOT treated as an article
  (map-key line, per brief). Penance is intact in vol VII (14,764
  chars), not vol V.

## Spot lookups (post-repair, all verified)
- (a) Athanasian Creed: 113 chars, stub unchanged.
- (b) Mozley 975 chars ending "...2 vols."; Mosheim 2,125 chars, "1755"
  at position 2,009.
- (c) MURATORIAN FRAGMENT 20,066 chars; no MURATORIAH term remains.
- (d) WALDENSES 91,889; WALDENSTROM, PAUL PETER 5,371 starting
  "WALDENSTROM, PAUL PETER. Swedish theologian and educator...";
  WALDO, PETER = "WALDO, PETER. See Waldenses."
- (e) AMERICAN WALDENSIAN AID SOCIETY rows: 0.
- (f) Tails IBTS/IKI2/JS1-G4/HBS-IH7/IWW: 0 rows. ISST (94), IWM (108),
  *HE CHURCH (16), IMS (46) remain as listed. LANGUET ends
  "...Halle. 1873."; LIPPE contains SluttEUl at 2,252; ISAAC OF ANTIOCH
  2,261; MARGARET OF NAVARRE 11,195 containing 679; LANIGAN, JOHN 1,177;
  OLIVETAN (OLIVIER), PIERRE 1,942.
- (g) SPAIN contains Canalejas at 6,626; length 10,847.
- (h) POSEN = "POSEN. See Eger, Akiba, the Younger, of Posen.";
  AKIBA EGER THE YOUNGER = "...the Younger, of Posen.";
  ANTEDILUVIANS, BOOK OF = "ANTEDILUVIANS, BOOK OF. See Apocrypha.";
  splinters remaining: 0.
- (i) IBN MIGAS, ABRAHAM BEN ISAAC 824 chars ending "...G. M. Sel."
- (j) LIST OF PERIODICALS 60,882 chars.
- (l) John the Apostle 25,288; JOHN, SECOND AND THIRD EPISTLES OF
  14,776; John the Baptist 106,931; John of Gischala 8,935.
- (m) Jerusalem tail 296 chars, unchanged.
- (n) French 16,754; British = "WESLEYAN CONFERENCE, British. See
  WESLEYANS."; Irish 85,454 unchanged.
- (o) Wesley, John (1) 1,170 ending "...permission was refused by the
  vicar,"; Wesley, Bartholomew 553 ending "He died about 1680.";
  Wesley intro 679.
- (p) 10 new supp2 heads present; 0 old heads remain.

## Per-work verdicts
- Concise Cyclopedia: GAPS REMAIN (1 item: Creed/Athenagoras, #1 below).
- Schaff-Herzog: GAPS REMAIN (5 items: #2-#6 below).
- Jewish Encyclopedia: GOOD, with one minor note (#8 below: a ~150-line
  LIST boundary strip left out deliberately to avoid duplication).
- McClintock: GAPS REMAIN (1 item: Jerusalem tail, #7 below; supplement
  heads are an OCR-quality note, not missing content).

## Remaining gaps, with the exact source needed for each
1. Concise, Athanasian Creed body + Athenagoras article: the held
   1890/1895 raws carry only the Creed head + opening and an Athenagoras
   tail fragment; no Quicunque text and no ATHENAGORAS head exist in
   either raw. Follow-up: HathiTrust 1902 edition p. 68, item
   pst.000015530332 (Creed as standalone head between Athanasius and
   Atheists), for browser transcription.
2. Schaff-Herzog, AMERICAN WALDENSIAN AID SOCIETY appendix article:
   head verified on vol XII p. 549 (HathiTrust Cornell copy); text
   absent from every held SH raw (the only held vol XII raw,
   newschaffherzog00jackgoog, lacks it). Follow-up: vol XII appendix
   p. 549, browser transcription.
3. Schaff-Herzog, ISST fragment (94 chars, Kuenen citation on Israel):
   parent article in vol VII citing Kuenen's Religion of Israel
   (Haarlem) not identifiable from the vol VII raw (no Kuenen/Haarlem/
   Israel-book match). Follow-up: identify the parent from print
   vol VII, then append.
4. Schaff-Herzog, IWM fragment (108 chars, "Hauck, RE, iv, 29 sqq."
   + RE xv 13-14): parent article in vol VIII not identifiable from
   the vol VIII raw (no KD iv / RE xv 13-14 match). Follow-up: identify
   the parent from print vol VIII, then append.
5. Schaff-Herzog, *HE CHURCH (16 chars, "See Chubch Year."): the head
   is cropped in the scan itself (vol XII raw line 78441 reads
   "*HE CHURCH. See Chubch Year."); the See target CHURCH YEAR exists
   in vol III (5,020 chars), so the row is functional but the full head
   is unproven. Follow-up: print vol XII appendix check for the full
   head.
6. Schaff-Herzog, IMS fragment (46 chars, "SybQ Wabui. Lijt of Mary
   Bakrr Eddy. New York,"): the parent appendix article (EDDY, MARY
   BAKER or SCIENCE, CHRISTIAN) is itself missing from staging, and
   the raw EDDY bibliography does not verifiably contain the line.
   Follow-up: vol XII appendix EDDY / SCIENCE, CHRISTIAN bibliography,
   browser transcription.
7. McClintock, vol IV Jerusalem tail (rowid 33313, 296 chars): a mash
   of a genealogy note (1 Chron. iii, 18, B.C. cir. 588), a Jewish War
   figure (died about A.D. 70, Gratz/Basnage refs, signed J.H.W.), and
   a "Jochanan of Gischala. See John of Gischa-" See-row; no single
   home article identifiable with certainty. Follow-up: identify the
   home article from print vol IV, then re-attach.
8. Jewish Encyclopedia, LIST boundary strip (minor): raw lines
   106050-106199 (~150 lines, 8 tokens, 38% overlap) sit at the
   present/absent boundary of the 105448 page and were left out to
   avoid duplicating present content. The 12 pages themselves are now
   complete.
9. McClintock supplement 2, minor See-row targets (no action, noted):
   Alberti, Aloysius points to "Albertt, Luiot" (no matching row
   exists); AjUAosiMB is a See-row with no target ("(q. v.)" only).
   Both need print supplement 2 checks if ever pursued.
