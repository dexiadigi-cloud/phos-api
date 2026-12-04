#!/usr/bin/env python3
"""Parse Trench, Synonyms of the New Testament (1901 IA djvu.txt OCR)
into a staging DB with a `synonyms` table (one row per numbered section)
plus a `synonym_sources` row.

Source (ONE file only):
  ~/workspace/scripture-desk/data/raw_direct_20261114/trench-synonyms/
      trench-synonyms-1901-ia-djvu.txt
  (IA item synonymsofnewtes0000tren; 1901 new edition)

The companion file trench-seven-churches-ccel.* in the same folder is
NOT read and NOT ingested (CCEL-sourced, waits on CCEL's reply).

Output:
  ~/workspace/scripture-desk/data/staging/direct10_trench_synonyms.db
  (staging only; the live study.db is never touched)

Structure found by inspection (2026-11-14):
  - Lines 0-1189: front matter (title page, prefaces, contents). Excluded.
  - Body: printed pp. 2-368. Printed p. 1 (opening of section i) is
    ABSENT from the OCR: the file's body text starts mid-section-i at
    line 1190 (0-based) with the p. 2 running header. Section i is
    therefore partial (starts mid-sentence).
  - Sections i-cvii (107 sections). Every section heading was located
    by hand; OCR renders the section mark variously as §, $, S, or
    with the roman numeral garbled (e.g. "§ xl." for xi, "§ 1." for l,
    "§ xxxiil." for xxxii, "§ lx." for lxi/lxiii). HEADINGS below pins
    each section to its verified heading line.
  - Line 18154: "SOME ETYMOLOGICAL NOTES" (Mayhew appendix, back
    matter). Everything from there to EOF (indexes) is excluded.

Term scheme (recorded for the coordinator):
  term = "§ <roman>. <greek words transliterated, ' / '-separated>
          — <short English gloss>"
  e.g. "§ xii. agapao / phileo — love".
  - Greek is transliterated into plain ASCII (no macrons), because the
    IA OCR garbles Greek letters variably (e.g. "ayardw, piréw" for
    agapao, phileo); the transliteration was fixed against the
    section's own text and the printed Contents list, not copied
    from the raw OCR.
  - The English gloss is a short label for the words' shared meaning,
    taken from the section's own opening discussion (the print has
    Greek headwords only; no English headwords are printed).
  - Parenthetical headwords printed in the heading are kept in
    parentheses, e.g. iv "(aitia, elegchos)".
  - One exception to plain ASCII: § v keeps a macron, "anathēma /
    anathema", because without it the two headwords would be
    spelled identically (the distinction is the section's point).
  - § cvii has no headwords in its heading: it is a concluding
    miscellany of 17 numbered notes; its term lists all 17 pairs.
  - § lxvi: the heading lists 9 sin-words; the Contents list adds
    "asebeia", which is not a headword in the section and is not
    discussed there, so it is NOT in the term.
  - § xciii: heading OCR "adtdadys, didavtos" = authades / philautos
    (the section text confirms authades, "self-pleasing").
  - § cvii item 6: "anamnesis / hypomnesis" (Ammonius on recollection
    vs being reminded); item 7: "phoros / telos" (Grotius on tribute
    vs toll, Rom 13:7).

Text cleanup (conservative, OCR-noise only):
  - Drop each section's heading line(s) and all running-header lines
    ("SYNONYMS OF THE NEW TESTAMENT" + page number, in OCR variants).
  - Drop standalone page-number lines.
  - Remove stray "<", ">", "\\" characters (OCR artefacts of Greek;
    never markup in this file).
  - Reflow hyphenated line-breaks (line ends "-", next line starts
    lowercase) and join lines into paragraphs (blank-line separated).
  - Drop junk paragraphs that contain at most 2 letters or no
    alphanumeric characters at all (scan fragments such as "Cc",
    "02", "¥").
  Footnote text is kept inline (it is part of the section content);
  cross-references such as "see § lx." are kept.
"""

import os
import re
import sqlite3
import sys

SRC = os.path.expanduser(
    "~/workspace/scripture-desk/data/raw_direct_20261114/trench-synonyms/"
    "trench-synonyms-1901-ia-djvu.txt"
)
OUT = os.path.expanduser(
    "~/workspace/scripture-desk/data/staging/direct10_trench_synonyms.db"
)

SOURCE_ID = "trench_synonyms"
TITLE = "Richard Chenevix Trench, Synonyms of the New Testament (1901)"
RIGHTS = "Public Domain"
RIGHTS_BASIS = (
    "Richard Chenevix Trench, Synonyms of the New Testament, new edition, "
    "London: Kegan Paul, Trench, Trübner & Co., 1901 (with etymological "
    "notes by A. L. Mayhew); author d. 1886; pre-1930 US publication. "
    "Digital edition: Internet Archive item synonymsofnewtes0000tren, "
    "_djvu.txt OCR. Retrieved 2026-11-14."
)
ATTRIBUTION = "Richard Chenevix Trench; etymological notes by A. L. Mayhew"
RETRIEVED = "2026-11-14"

BODY_END = 18154  # 0-based line of "SOME ETYMOLOGICAL NOTES" (excluded)

# (roman, heading_start_line_0based, heading_end_line_exclusive)
# § i has no heading in the OCR (printed p. 1 missing); its text starts
# at line 1190 (the p. 2 running header, dropped by the header rule).
HEADINGS = [
    ("i", 1190, 1190),
    ("ii", 1458, 1459),
    ("iii", 1590, 1591),
    ("iv", 1681, 1682),
    ("v", 1800, 1801),
    ("vi", 2004, 2005),
    ("vii", 2203, 2204),
    ("viii", 2296, 2297),
    ("ix", 2465, 2466),
    ("x", 2665, 2666),
    ("xi", 2793, 2794),
    ("xii", 2938, 2939),
    ("xiii", 3107, 3108),
    ("xiv", 3210, 3211),
    ("xv", 3316, 3317),
    ("xvi", 3503, 3504),
    ("xvii", 3686, 3687),
    ("xviii", 3783, 3784),
    ("xix", 4030, 4031),
    ("xx", 4174, 4175),
    ("xxi", 4275, 4276),
    ("xxii", 4400, 4401),
    ("xxiii", 4601, 4602),
    ("xxiv", 4749, 4750),
    ("xxv", 4881, 4882),
    ("xxvi", 4978, 4979),
    ("xxvii", 5163, 5164),
    ("xxviii", 5375, 5376),
    ("xxix", 5506, 5507),
    ("xxx", 5829, 5830),
    ("xxxi", 6031, 6032),
    ("xxxii", 6079, 6080),
    ("xxxiii", 6235, 6236),
    ("xxxiv", 6446, 6447),
    ("xxxv", 6671, 6672),
    ("xxxvi", 6785, 6786),
    ("xxxvii", 6896, 6897),
    ("xxxviii", 7096, 7097),
    ("xxxix", 7195, 7196),
    ("xl", 7455, 7456),
    ("xli", 7576, 7577),
    ("xlii", 7670, 7671),
    ("xliii", 7905, 7906),
    ("xliv", 8075, 8076),
    ("xlv", 8198, 8199),
    ("xlvi", 8323, 8324),
    ("xlvii", 8465, 8466),
    ("xlviii", 8674, 8675),
    ("xlix", 9021, 9022),
    ("l", 9176, 9177),
    ("li", 9337, 9339),
    ("lii", 9545, 9546),
    ("liii", 9652, 9653),
    ("liv", 9854, 9855),
    ("lv", 9944, 9945),
    ("lvi", 10021, 10022),
    ("lvii", 10260, 10261),
    ("lviii", 10399, 10400),
    ("lix", 10437, 10438),
    ("lx", 10663, 10664),
    ("lxi", 10948, 10949),
    ("lxii", 11073, 11074),
    ("lxiii", 11238, 11239),
    ("lxiv", 11400, 11401),
    ("lxv", 11483, 11484),
    ("lxvi", 11568, 11570),
    ("lxvii", 11999, 12000),
    ("lxviii", 12157, 12158),
    ("lxix", 12253, 12254),
    ("lxx", 12501, 12502),
    ("lxxi", 12750, 12751),
    ("lxxii", 12932, 12933),
    ("lxxiii", 13059, 13060),
    ("lxxiv", 13192, 13193),
    ("lxxv", 13332, 13333),
    ("lxxvi", 13529, 13530),
    ("lxxvii", 13665, 13666),
    ("lxxviii", 13939, 13940),
    ("lxxix", 14188, 14189),
    ("lxxx", 14324, 14325),
    ("lxxxi", 14476, 14477),
    ("lxxxii", 14585, 14586),
    ("lxxxiii", 14682, 14683),
    ("lxxxiv", 14756, 14757),
    ("lxxxv", 14937, 14938),
    ("lxxxvi", 15070, 15071),
    ("lxxxvii", 15128, 15129),
    ("lxxxviii", 15268, 15269),
    ("lxxxix", 15575, 15576),
    ("xc", 15699, 15700),
    ("xci", 15818, 15820),
    ("xcii", 16048, 16049),
    ("xciii", 16243, 16244),
    ("xciv", 16415, 16416),
    ("xcv", 16580, 16581),
    ("xcvi", 16739, 16740),
    ("xcvii", 16876, 16877),
    ("xcviii", 16987, 16988),
    ("xcix", 17076, 17077),
    ("c", 17204, 17205),
    ("ci", 17307, 17308),
    ("cii", 17410, 17411),
    ("ciii", 17486, 17487),
    ("civ", 17616, 17617),
    ("cv", 17726, 17727),
    ("cvi", 17827, 17828),
    ("cvii", 17943, 17944),
]

# roman -> (transliterated Greek headwords, English gloss)
TERMS = {
    "i": ("ekklesia / synagoge / panegyris", "church / assembly"),
    "ii": ("theotes / theiotes", "deity"),
    "iii": ("hieron / naos", "temple"),
    "iv": ("epitimao / elegcho (aitia, elegchos)", "rebuke / conviction"),
    "v": ("anathēma / anathema", "devoted offering / accursed thing"),
    "vi": ("propheteuo / manteuomai", "prophesying / divination"),
    "vii": ("timoria / kolasis", "punishment"),
    "viii": ("alethes / alethinos", "true"),
    "ix": ("therapon / doulos / diakonos / oiketes / hyperetes", "servant"),
    "x": ("deilia / phobos / eulabeia", "fear"),
    "xi": ("kakia / kakoetheia", "evil / malignity"),
    "xii": ("agapao / phileo", "love"),
    "xiii": ("thalassa / pelagos", "sea"),
    "xiv": ("skleros / austeros", "hard / severe"),
    "xv": ("eikon / homoiosis / homoioma", "image / likeness"),
    "xvi": ("asotia / aselgeia", "excess / licentiousness"),
    "xvii": ("thiggano / haptomai / pselaphao", "touch"),
    "xviii": ("palingenesia / anakainosis", "regeneration / renewal"),
    "xix": ("aischyne / aidos / entrope", "shame / reverence"),
    "xx": ("aidos / sophrosyne", "reverence / sobriety"),
    "xxi": ("syro / helko", "drag / draw"),
    "xxii": ("holokleros / teleios / artios", "complete / perfect"),
    "xxiii": ("stephanos / diadema", "crown / diadem"),
    "xxiv": ("pleonexia / philargyria", "covetousness / love of money"),
    "xxv": ("bosko / poimaino", "feed"),
    "xxvi": ("zelos / phthonos", "zeal / envy"),
    "xxvii": ("zoe / bios", "life"),
    "xxviii": ("kyrios / despotes", "lord / master"),
    "xxix": ("alazon / hyperephanos / hybristes", "boaster / proud / insolent"),
    "xxx": ("antichristos / pseudochristos", "antichrist / false christ"),
    "xxxi": ("molyno / miaino", "defile / stain"),
    "xxxii": ("paideia / nouthesia", "discipline / admonition"),
    "xxxiii": ("aphesis / paresis", "forgiveness / remission"),
    "xxxiv": ("bomologia / aischrologia / eutrapelia", "foul speech / jesting"),
    "xxxv": ("latreuo / leitourgeo", "worship / service"),
    "xxxvi": ("menis / thymos", "anger"),
    "xxxvii": ("thymos / orge / parorgismos", "anger / wrath"),
    "xxxviii": ("elaion / myron (chrio, aleipho)", "oil / ointment"),
    "xxxix": ("Hebraios / Ioudaios / Israelites", "Hebrew / Jew / Israelite"),
    "xl": ("aiteo / erotao", "ask"),
    "xli": ("anapausis / anesis", "rest / relief"),
    "xlii": ("tapeinophrosyne / praotes", "humility / meekness"),
    "xliii": ("praotes / epieikeia", "meekness / gentleness"),
    "xliv": ("kleptes / lestes", "thief / robber"),
    "xlv": ("plyno / nipto / louo", "wash"),
    "xlvi": ("phos / phengos / phoster / lychnos / lampas", "light / lamp"),
    "xlvii": ("charis / eleos", "grace / mercy"),
    "xlviii": ("theosebes / eusebes / eulabes / threskos / deisidaimon",
              "godly / devout"),
    "xlix": ("kenos / mataios", "vain / empty"),
    "l": ("himation / chiton / himatismos / chlamys / stole / poderes",
          "garment"),
    "li": ("euche / proseuche / deesis / enteuxis / eucharistia / aitema / hiketeria",
          "prayer"),
    "lii": ("asynthetos / aspondos", "covenant-breaking / implacable"),
    "liii": ("makrothymia / hypomone / anoche", "patience / endurance"),
    "liv": ("streniao / trypheo / spatalao", "luxurious living"),
    "lv": ("thlipsis / stenochoria", "affliction / distress"),
    "lvi": ("haplous / akeraios / akakos / adolos", "simple / guileless"),
    "lvii": ("chronos / kairos", "time"),
    "lviii": ("phero / phoreo", "bear / carry"),
    "lix": ("kosmos / aion", "world / age"),
    "lx": ("neos / kainos", "new"),
    "lxi": ("methe / paroinia / oinophlygia / komos / kraipale",
            "drunkenness / revelry"),
    "lxii": ("kapeleuo / doloo", "corrupt / falsify"),
    "lxiii": ("agathosyne / chrestotes", "goodness / kindness"),
    "lxiv": ("diktyon / amphiblestron / sagene", "net"),
    "lxv": ("lypeo / pentheo / threneo / koptomai", "grief / lament"),
    "lxvi": ("hamartia / hamartema / parakoe / anomia / paranomia / parabasis / paraptoma / agnoema / hettema",
            "sin"),
    "lxvii": ("archaios / palaios", "old / ancient"),
    "lxviii": ("aphthartos / athanatos / amarantinos", "incorruptible / immortal"),
    "lxix": ("metanoeo / metamelomai", "repentance"),
    "lxx": ("morphe / schema / idea", "form / fashion"),
    "lxxi": ("psychikos / sarkikos", "natural / fleshly"),
    "lxxii": ("sarkikos / sarkinos", "fleshly / of flesh"),
    "lxxiii": ("nous / pneuma / anemos / lailaps / thyella", "mind / spirit / wind"),
    "lxxiv": ("dokimazo / peirazo", "prove / tempt"),
    "lxxv": ("sophia / phronesis / gnosis / epignosis", "wisdom / knowledge"),
    "lxxvi": ("laleo / lego (lalia, logos)", "speak / say"),
    "lxxvii": ("apolytrosis / katallage / hilasmos", "redemption / reconciliation"),
    "lxxviii": ("makarios / hymnos / ode", "blessed / hymn / song"),
    "lxxix": ("agrammatos / idiotes", "unlearned / unlettered"),
    "lxxx": ("dokeo / phainomai", "seem / appear"),
    "lxxxi": ("zoon / therion", "living creature / beast"),
    "lxxxii": ("aer / aither", "air"),
    "lxxxiii": ("phoneus / anthropoktonos / sykophantes", "murderer / manslayer"),
    "lxxxiv": ("kakos / poneros / phaulos", "evil / wicked"),
    "lxxxv": ("eilikrines / katharos", "sincere / pure"),
    "lxxxvi": ("polemos / mache", "war / battle"),
    "lxxxvii": ("pathos / epithymia / hedone / orexis", "passion / desire"),
    "lxxxviii": ("hieros / hosios / hagios / hagnos", "holy / sacred"),
    "lxxxix": ("phone / logos", "voice / word"),
    "xc": ("logos / mythos", "word / fable"),
    "xci": ("teras / semeion / dynamis / megaleion / endoxon / paradoxon / thaumasion",
           "miracle"),
    "xcii": ("kosmios / semnos / hieroprepes", "modest / grave / reverent"),
    "xciii": ("authades / philautos", "self-pleasing / self-love"),
    "xciv": ("apokalypsis / epiphaneia / phanerosis", "revelation / manifestation"),
    "xcv": ("allos / heteros", "other / another"),
    "xcvi": ("poieo / prasso", "do / practise"),
    "xcvii": ("bomos / thysiasterion", "altar"),
    "xcviii": ("laos / ethnos / demos / ochlos", "people / nation"),
    "xcix": ("baptistes / baptisma", "baptist / baptism"),
    "c": ("skotos / gnophos / zophos (achlys)", "darkness"),
    "ci": ("bebelos / koinos", "profane / common"),
    "cii": ("mochthos / ponos / kopos", "labour / toil"),
    "ciii": ("amomos / amemptos / anegkletos / anepileptos", "blameless / unblemished"),
    "civ": ("bradys / nothros / argos", "slow / dull"),
    "cv": ("demiourgos / technites", "maker / craftsman"),
    "cvi": ("asteios / horaios / kalos", "fair / beautiful"),
    "cvii": ("concluding notes — elpis / pistis; presbytes / geron; phrear / pege; "
            "schisma / hairesis; makrothymia / praotes; anamnesis / hypomnesis; "
            "phoros / telos; typos / allegoroumenon; loidoreo / blasphemeo; "
            "opheilo / dei; praus / hesychios; tethemeliomenoi / hedraioi; "
            "thnetos / nekros; eleos / oiktirmos; psithyristes / katalalos; "
            "achrestos / achreios; nomikos / nomodidaskalos / grammateus",
            "miscellaneous"),
}

HEADER_RE = re.compile(r"SYN\w*NYM", re.I)
TAG_RE = re.compile(r"<[A-Za-z/][^>]{0,80}>")


def roman_to_int(s):
    vals = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
    total = 0
    prev = 0
    for ch in reversed(s.lower()):
        v = vals[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


def is_running_header(line):
    """Running headers read e.g. '§xvit SYMVONYMS OF THE NEW TESTAMENT 61'.

    The OCR garbles the SYNONYMS spelling many ways (SYMVONYMS,
    SYWONYMS, SVVONVMS, SVNONYMS, SYNMONVMS, SYWVON YAS, SVNONVYMS)
    and sometimes the word TESTAMENT (VESTAMENT), so match on
    structure, not spelling: a mostly-uppercase line naming the
    TESTAMENT/VESTAMENT, or a mostly-uppercase short line containing
    a SYN*NYM token. Body prose mentioning "the New Testament" or
    "synonyms" is mixed-case and fails the uppercase-ratio test.
    """
    letters = [c for c in line if c.isalpha()]
    if not letters:
        return False
    ratio = sum(1 for c in letters if c.isupper()) / len(letters)
    up = line.upper()
    if ("TESTAMENT" in up or "VESTAMENT" in up) and ratio >= 0.5:
        return True
    if HEADER_RE.search(line) and ratio >= 0.6 and len(line.strip()) < 90:
        return True
    return False


def clean_lines(raw_lines):
    """Drop headers/page numbers, strip OCR-noise chars, reflow paragraphs."""
    kept = []
    for line in raw_lines:
        if is_running_header(line):
            continue
        s = line.strip()
        if re.fullmatch(r"\d{1,3}", s):  # standalone page number
            continue
        s = s.replace("<", "").replace(">", "").replace("\\", "")
        kept.append(s)
    # Reflow into paragraphs (blank-line separated).
    paras = []
    buf = []
    for s in kept:
        if s == "":
            if buf:
                paras.append(buf)
                buf = []
        else:
            buf.append(s)
    if buf:
        paras.append(buf)
    out = []
    for lines in paras:
        text = lines[0]
        for nxt in lines[1:]:
            if text.endswith("-") and nxt[:1].islower():
                text = text[:-1] + nxt  # dehyphenate word split
            else:
                text = text + " " + nxt
        text = re.sub(r"\s+", " ", text).strip()
        letters = sum(1 for c in text if c.isalpha())
        alnum = sum(1 for c in text if c.isalnum())
        if letters <= 2 or alnum == 0:
            continue  # scan fragment / junk paragraph
        tokens = re.findall(r"[A-Za-z0-9']+", text)
        if tokens and max(len(t) for t in tokens) <= 3:
            continue  # junk paragraph of only tiny fragments
        out.append(text)
    return "\n\n".join(out)


def build_term(roman):
    greek, gloss = TERMS[roman]
    if roman == "cvii":
        return "§ cvii. " + greek
    return "§ %s. %s — %s" % (roman, greek, gloss)


def main():
    with open(SRC, encoding="utf-8", errors="replace") as f:
        lines = f.read().split("\n")

    assert len(HEADINGS) == 107, "expected 107 sections, got %d" % len(HEADINGS)
    for idx, (roman, _s, _e) in enumerate(HEADINGS, start=1):
        assert roman_to_int(roman) == idx, "section order broken at %s" % roman
        assert roman in TERMS, "no term for %s" % roman
    assert lines[BODY_END].strip().startswith("SOME ETYMOLOGICAL NOTES"), (
        "BODY_END moved: %r" % lines[BODY_END][:80])
    # § i sanity: body starts mid-section on printed p. 2.
    assert lines[1190].strip().startswith("2 SYNONYMS"), lines[1190][:80]

    rows = []
    for n, (roman, start, hend) in enumerate(HEADINGS):
        end = HEADINGS[n + 1][1] if n + 1 < len(HEADINGS) else BODY_END
        chunk = lines[hend:end]
        text = clean_lines(chunk)
        term = build_term(roman)
        assert term.strip(), roman
        assert text.strip(), "empty text for § %s" % roman
        assert not TAG_RE.search(text), "HTML-like tag in § %s" % roman
        rows.append((SOURCE_ID, term, text))

    assert len(rows) == 107

    if os.path.exists(OUT):
        os.remove(OUT)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    con = sqlite3.connect(OUT)
    try:
        con.execute(
            "CREATE TABLE synonyms "
            "(id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
            "term TEXT NOT NULL, text TEXT NOT NULL)"
        )
        con.execute(
            "CREATE INDEX idx_synonyms_lookup ON synonyms(source_id, term)"
        )
        con.execute(
            "CREATE TABLE synonym_sources "
            "(source_id TEXT PRIMARY KEY, title TEXT, rights TEXT, "
            "rights_basis TEXT, attribution TEXT, retrieved TEXT)"
        )
        con.execute(
            "INSERT INTO synonym_sources "
            "(source_id, title, rights, rights_basis, attribution, retrieved) "
            "VALUES (?,?,?,?,?,?)",
            (SOURCE_ID, TITLE, RIGHTS, RIGHTS_BASIS, ATTRIBUTION, RETRIEVED),
        )
        con.executemany(
            "INSERT INTO synonyms (source_id, term, text) VALUES (?,?,?)", rows
        )
        con.commit()
    finally:
        con.close()

    # Verification report.
    con = sqlite3.connect(OUT)
    try:
        (count,) = con.execute("SELECT COUNT(*) FROM synonyms").fetchone()
        (empty,) = con.execute(
            "SELECT COUNT(*) FROM synonyms "
            "WHERE term IS NULL OR TRIM(term)='' OR text IS NULL OR TRIM(text)=''"
        ).fetchone()
        (with_tag,) = con.execute(
            "SELECT COUNT(*) FROM synonyms WHERE text LIKE '%<%' OR text LIKE '%>%'"
        ).fetchone()
        lens = con.execute(
            "SELECT term, LENGTH(text) FROM synonyms ORDER BY id"
        ).fetchall()
        src = con.execute("SELECT * FROM synonym_sources").fetchall()
        tables = con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    finally:
        con.close()
    print("rows: %d (expected 107)" % count)
    print("empty term/text rows: %d" % empty)
    print("rows containing < or >: %d" % with_tag)
    print("tables: %s" % [t[0] for t in tables])
    print("synonym_sources: %s" % (src,))
    print("shortest: %s (%d chars)" % (min(lens, key=lambda x: x[1])))
    print("longest: %s (%d chars)" % (max(lens, key=lambda x: x[1])))
    print("total chars: %d" % sum(n for _, n in lens))
    for term, n in lens:
        print("  %-28s %6d chars" % (term[:28], n))


if __name__ == "__main__":
    main()
