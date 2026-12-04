# Phase D — NPNF/ANF stale work/book label fix (Nov 16–17, 2026)

Labels only. The `fathers` table's `title` column was corrected in
place; no `text`, `id`, `source_id`, or `volume` was touched, no other
table was touched, and no row was added or removed.

## Result

- **5,861 titles changed** in `fathers` (18,528 rows before and after).
- **Sources unchanged:** 93. Total rows across all tables: 1,426,862
  before and after.
- **API suite: 338 passed, 0 failed** (full run, 388 s, 3 pre-existing
  Pydantic deprecation warnings). No test asserted an old (stale)
  label, so no test was changed. After a final 86-row follow-up fix,
  the fathers/labels/round-4 test files were re-run: 73 passed.
- **Live-server check on port 8123: passed.** `/health` returned ok;
  `/v1/fathers?q=Confessions` returned "The Confessions of
  St. Augustin" (row 6771); `q=Homilies on the Statues` returned
  "Homilies on the Statues — Homily II" (row 11438);
  `q=Recognitions of Clement` returned "Recognitions of Clement —
  Opening". Server stopped after; port 8123 confirmed down.
- **`api/openapi.json` was NOT regenerated.** No endpoint or schema
  changed; labels alone do not change the spec.
- **Backup:** `data/study.db.bak-20261116-phased`, 1,151,377,408 bytes,
  sha256 `9cb7f16c0265f34320f3a6644b094511ff56db01ecbab5926cc0b026334a0663`
  (matches the live file before the update). `PRAGMA integrity_check`
  on the live DB after the main apply: **ok** (~16 min on this
  storage). The 86-row Banquet follow-up was verified by the script's
  own count assertions plus a full live-DB cross-check (0 mismatches).
- **Fix script:** `scripts/fix_phased_labels.py` (stdlib only,
  147 rules). Re-runnable: refuses to run twice without `--force`;
  a `--force` dry run after applying finds **0 changes**
  (idempotency proven). Full per-row log (old title, new title, row
  id, evidence): `scripts/fix_phased_labels.log` (5,861 entries).
  Applied-state marker: `scripts/fix_phased_labels.applied.json`.
- **Ground truth:** every rule was verified against the raw CCEL
  source text in `data/raw_direct_20261114/anf-fathers/` and
  `.../npnf-fathers/` before it was written.

## What changed, by volume

| Volume | Rows | What was fixed |
| --- | --- | --- |
| NPNF I Vol. I (Augustine) | 595 | 320 "Book I"–"Book XIII" rows are the Confessions (work label added); 273 Letters rows lost stale ", Book XIII"; 2 title pages fixed |
| NPNF I Vol. III (Augustine) | 242 | "The" / "The, Book N" rows are On the Holy Trinity |
| NPNF I Vol. IV (Augustine) | 219 | Manichaean-controversy works re-attributed by id range (Intro Essay, Morals of the Catholic Church / of the Manichaeans, On Two Souls, Fortunatus, Against the Epistle of Manichaeus, Reply to Faustus Books I–XXXIII, Concerning the Nature of Good ch. 1–48, Donatist title page / Intro Essay / Preface) |
| NPNF I Vol. V (Augustine) | 750 | Lowercase treatise titles title-cased (Two Letters of the Pelagians, Proceedings of Pelagius, Perfection in Righteousness); Valerius group split into On Marriage and Concupiscence (Books I–II) and On the Soul and Its Origin (Books I–IV) |
| NPNF I Vol. VI (Augustine) | 306 | Sermons lost stale ", Book IV"; Harmony of the Gospels and Sermon on the Mount title-cased |
| NPNF I Vol. VII (Augustine) | 144 | Tractates I–CXXIV given the work label; 1 John Homilies I–X and Soliloquies split out from the stale "Tractate CXXIV" prefix |
| NPNF I Vol. VIII (Augustine) | 174 | Expositions on the Book of Psalms title-cased |
| NPNF I Vol. IX (Chrysostom) | 61 | Schaff biography, On the Priesthood, Exhortation to Theodore, Letter to a Young Widow, Power of Demons, Matt. xxvi. 19 homily, Paralytic, Not Attended, Publishing Errors, Eutropius, No One Can Harm, Olympias letters, Statues Homilies II–XXI |
| NPNF I Vol. X (Chrysostom) | 85 | Homilies on the Gospel of Saint Matthew |
| NPNF I Vol. XI (Chrysostom) | 89 | Homilies on the Acts of the Apostles (55) and on the Epistle to the Romans (34) |
| NPNF I Vol. XII (Chrysostom) | 74 | Homilies on the First (44) and Second (30) Epistle to the Corinthians |
| NPNF I Vol. XIII (Chrysostom) | 116 | Galatians, Ephesians, Philippians, Colossians, 1/2 Thessalonians, 1/2 Timothy, Titus, Philemon homilies + group title pages |
| NPNF I Vol. XIV (Chrysostom) | 122 | Homilies on the Gospel of St. John (87) and on the Epistle to the Hebrews (35) |
| NPNF II Vol. I (Eusebius) | 320 | "constantine" rows are The Life of Constantine (Books I–IV); two volume-index rows lost stale ", Book IV" |
| NPNF II Vol. II (Socrates/Sozomen) | 505 | Ecclesiastical History of Socrates (256) and of Sozomen (249); stale ", Part IV" dropped everywhere |
| NPNF II Vol. IV (Athanasius) | 57 | On the Incarnation of the Word lost stale ", Part III" (that part belongs to Against the Heathen) |
| NPNF II Vol. VI (Jerome) | 42 | Letter LXXVIII to Fabiola; Life of S. Hilarion; Perpetual Virginity; Against Jovinianus Book II; Against the Pelagians (4); Jerome's Prefaces (34) |
| NPNF II Vol. VII (Cyril) | 28 | Catechetical Lectures of St. Cyril: Procatechesis + Lectures I–XXIII; Greek Creed trailing comma dropped |
| NPNF II Vol. XII (Gregory) | 273 | Register of the Epistles lost stale ", Part IV"; the September/Indiction IX header dropped from Books II–VIII (it belongs to Book I only) |
| NPNF II Vol. XIII (Gregory etc.) | 167 | Bare "Book IX"–"Book XIV" rows are Selected Epistles of Gregory the Great (148); Ephraim (12) and Nisibene Hymns (7) lost stale ", Book XIV" |
| ANF Vol. IV (Tertullian) | 2 | De Fuga in Persecutione (row 2285); On Modesty, Chapter I (row 2246) |
| ANF Vol. V (Cyprian) | 179 | Three Books of Testimonies Against the Jews, Books I–III (header + Heads + 177 rows) |
| ANF Vol. VI (Methodius) | 86 | The Banquet of the Ten Virgins lost its trailing ";" |
| ANF Vol. VII (Lactantius etc.) | 198 | The Divine Institutes (160) and Constitutions of the Holy Apostles (38) title-cased |
| ANF Vol. VIII (Clementines etc.) | 1,027 | Recognitions of Clement Books II–X (433, incl. 10 long titles cut to their real headings); Epistle of Peter to James ch. I–V; Epistle of Clement to James + ch. II–XX; Clementine Homilies I–XX (538 + Homily I ch. I); Arabic Gospel of the Infancy (1); 28 apocryphal works filed under the Narrative of Joseph heading; Excerpts of Theodotus ";" dropped |
| **Total** | **5,861** | |

Two groups found by the audit that were NOT in the §4 list: the
Donatist section of NPNF I Vol. IV (rows 9233–9235: section title
page, Introductory Essay ch. II, Preface — all filed under the
preceding work's title page) and the Reply to Faustus / Concerning
the Nature of Good rows of NPNF I Vol. IV (rows 9105–9232: 128 rows
filed under the Against-the-Epistle title page, split into three
works by id range and section).

Corrections to the §4 list's own claims, found against the live DB:
the Vol. IX homilies were NOT all filed under "an exhortation to
theodore after his fall" + "Book VI" — only 17 miscellaneous rows
carry that prefix; the Statues homilies were filed under "A
TREATISE". There is no On the Pallium Chapter VII row; the "VII"
row is On Modesty's Chapter I opening (row 2246). The "~98
single-part titles" count is 97, and the ones needing fixes are in
the table above.

## Labels left alone (with reasons)

- **Accepted/recorded defects (untouched, as instructed):** Romans
  8:28 has no own row; 1 Cor 13:4–7 text lives in the 13:8 row;
  Poole Psalms single row; Wesley Notes missing 2 Sam 24 rows; all
  other §4.2–4.15 recorded/accepted items.
- **Row 12250 (NPNF II Vol. I):** title "constantine — I. The Life
  of Constantine" but text is "III. The Oration of Eusebius"
  (a contents fragment). Title and text disagree; no correct label
  is determinable. Left alone.
- **Rows 11213–11218 (NPNF I Vol. VII):** Latin citation titles
  (Contra Maximinum, De Sermone Domini in Monte, De Trinitate,
  Collatio cum Maximino, Liber de Correptione et Gratia). Ambiguous
  appendix/reference rows; the correct work label is not
  determinable. Left alone.
- **Row 14629 (NPNF II Vol. VI):** "Treatises" — a legitimate
  section header (intro to the Lives of Paulus, Hilarion, Malchus).
  Left alone.
- **Rows 2406–2413 (ANF Vol. VIII):** "The works of the great
  Adamantinus may be classed under the following divisions:" — the
  introduction to Origen's works; the titles faithfully reproduce
  the source's own headings, so they are not misattributed. Left
  alone.
- **Intro/section rows with no work label that are legitimate
  as-is:** NPNF II Vol. I "Writings" / "Life" / "Character" /
  "Sources and Literature"; bare-roman fragment numberings (e.g.
  Fragments from the Lost Writings of Irenaeus I–LV); division
  headers ("Second Division", "Third Division"); "Letter C" (row
  14578) and "Tractate C" (row 11177) are legitimate Roman numerals
  (100), not defects. The Exhortation to Martyrdom itself (ANF
  Vol. V, rows 3492–3506, sections 1–13) keeps its label; only the
  Testimonies that follow it were re-attributed.
- **Homily XI ch. XIX (row 5841, Clementine Homilies):** the
  chapter number looks out of order (it sits between XXVIII and
  XXX), but the raw file itself numbers it "Chapter XIX"
  (anf08.txt line 26757), so the DB title is faithful to the
  source. Only the work prefix was fixed; the chapter number was
  kept as-is.
- **Single-part titles that are correct as-is:** "Two Epistles
  Concerning Virginity. The First Epistle of the Blessed Clement,
  the Disciple of Peter the Apostle" (13 rows); "Latin Form. Here
  Beginneth the Treatise of the Boyhood of Jesus According to
  Thomas, Part III" (16 rows); "The Narrative of Joseph..."
  chapters 1–5 (rows 6205–6209); "A Treatise Against the Heretic
  Novatian by an Anonymous Bishop" (2 rows); "A Treatise of
  Novatian Concerning the Trinity" (33 rows); "The Life of Malchus,
  the Captive Monk".

## Content gaps found (not label issues — need a re-parse, out of scope)

Recorded here so the next round does not have to rediscover them.
None was fixed; all are missing rows, not wrong labels.

- Homily I on the Statues (NPNF I Vol. IX): absent. Distinctive
  phrases ("Drink a little wine for thy stomach", "Ye have heard
  the Apostolic voice, that trumpet", "spiritual lyre") return
  0 rows; the raw file has Homily I at npnf1-09.txt line 21881.
- Homily I on the Gospel of Saint Matthew (Vol. X): absent; the
  volume's first row is Homily II (id 11458).
- Homily I on the Gospel of St. John (Vol. XIV): absent; the
  volume's first row is Homily II (id 11822).
- Galatians title page + Chapter I (Vol. XIII): absent; the
  volume's first row is Chapter II (id 11706).
- Homily I on Eutropius (Vol. IX): absent as a body row; row 11433
  (299 chars) is the title page only, and row 11434 is Homily II.
- Acts title page + Argument (Vol. XI): absent as separate rows;
  the volume starts at Homily I (id 11543).
- 1 Corinthians title page (Vol. XII): absent; the volume starts
  at Homily I (id 11632).
- Donatist Introductory Essay Chapter I, Bibliography (Vol. IV):
  not a separate row; row 9234 is Chapter II.

## Process note: a bad re-run, caught and undone

The first apply (5,775 changes) was verified good. A subsequent
`--force` re-run then applied **170 further changes that were
wrong**: eight rules were not idempotent — `section_of()`-based
rules re-fired on their own output (dropping "Book I"/"Homily I"
from Faustus, 1 John, and Pelagians titles, and appending a
trailing ", " where a title had no section), whole-title rules
double-prepended the work name (Ephesians, Galatians, Cyril
lectures), and the Letters rule stripped ", Book XIII" from the
Confessions' own Book XIII rows. The damage was caught by the
post-apply stale-pattern sweep (one double em dash on row 12749)
and a per-rule count of the re-run log. The live DB was restored
from the verified backup (sha256 match), the eight rules were given
explicit old-form guards, the Socrates lstrip was fixed to strip
em dashes, row 12749 got its own rule, and the Banquet rule's
volume scope was corrected (ANF Vol. VI, not VIII — found because
its 86 rows did not appear in the first apply). The corrected
script was re-applied (5,775 + 86 = 5,861 changes) and a `--force`
dry run now finds **0 changes**. The marker file and the
regenerated per-row log reflect the final state; the backup was
never overwritten and still matches the pre-fix DB.
