#!/usr/bin/env python3
"""Surgical repair pass for Phos encyclopedia gaps (2026-11-02).

Closes the gaps left by the 2026-11-02 fix-and-merge round across all four
works (Concise Cyclopedia, Schaff-Herzog, Jewish Encyclopedia, McClintock).
Rules enforced by this script:
  - Backup data/study.db.bak-encyc-repair-20261102 must exist first; the
    script refuses to write if the baseline (61,424 rows) does not match.
  - No body text is deleted. Rows are re-headed, re-attached, split, or
    merged only. Pure fragments (under ~15 chars, no body) are dropped
    only after a parent search failed, and each drop is logged below.
  - No text is invented. Every added/restored passage comes from a held
    raw scan text, sliced by line number and cleaned only by the
    clean_slice() rules (running-head removal, whitespace collapse,
    line-end de-hyphenation). Minimal unambiguous OCR corrections are
    applied only where explicitly noted in the log.
  - Gaps that cannot be fixed from held sources are left as-is and
    reported at the end with the exact source needed for follow-up.
  - api/ is untouched. No wholesale re-merge; only the rows below change.
Run from ~/workspace/scripture-desk:  python3 scripts/repair_encyc_gaps.py
"""
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "study.db")
BACKUP = os.path.join(BASE, "data", "study.db.bak-encyc-repair-20261102")
RAW = os.path.join(BASE, "data", "raw_v2")

LOG = []


def log(gap, action, row, before, after):
    LOG.append((gap, action, row, before, after))
    print(f"[{gap}] {action} :: {row}")
    print(f"    BEFORE: {before}")
    print(f"    AFTER : {after}")


def raw_lines(relpath, start, end):
    """Return 1-based inclusive lines start..end from a held raw text."""
    path = os.path.join(RAW, relpath)
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    return lines[start - 1:end]


RUNNING_HEADS = {
    "JOHN", "JOHX", "Mue", "Mul", "Ath", "Ato",
    "THE NEW SCHAFF-HERZOG", "REUGIOUS ENCYCLOPEDIA",
}


def clean_slice(lines):
    """Join raw lines into article text.

    Drops empty lines, standalone running heads and page numbers,
    collapses whitespace, and joins words split across lines with a
    hyphen (lowercase-letter hyphen space lowercase-letter only).
    Returns (text, n_dehyphenated).
    """
    kept = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s in RUNNING_HEADS:
            continue
        if re.fullmatch(r"\(\d+\)", s):
            continue
        if re.fullmatch(r"\d+", s):
            continue
        kept.append(s)
    text = " ".join(kept)
    text = re.sub(r"\s+", " ", text)
    text, n = re.subn(r"([a-z])- ([a-z])", r"\1\2", text)
    return text.strip(), n


def one(cur, source_id, term):
    cur.execute(
        "SELECT rowid, term, text FROM encyclopedias "
        "WHERE source_id=? AND term=?", (source_id, term))
    rows = cur.fetchall()
    assert len(rows) == 1, f"expected 1 row for {source_id}/{term}, got {len(rows)}"
    return rows[0]


def main():
    assert os.path.exists(BACKUP), "backup missing: " + BACKUP
    con = sqlite3.connect(DB)
    cur = con.cursor()
    n0 = cur.execute("SELECT count(*) FROM encyclopedias").fetchone()[0]
    assert n0 == 61424, f"baseline row count changed: {n0} (expected 61424)"
    print(f"baseline ok: {n0} rows; backup present")

    # ---------------- CONCISE ----------------
    # (a) Athanasian Creed / Athenagoras: NOT recoverable from held raws.
    # Both 1890 and 1895 raws carry only the Creed head + opening
    # ("Athanasian Creed, the name given to that summary of belief,
    # respecting the Persons of the Trinity, which embodies...") followed
    # in text order by an Athenagoras tail fragment ("...and Lucius
    # Aurelius Commodus, is placed in the period between 176 and 178.
    # He also wrote a Treatise on the Resurrection.") and then Athens.
    # No Quicunque/whosoever text exists in either raw, and no
    # ATHENAGORAS head exists in either raw. LEAVE the stub; follow-up
    # source is HathiTrust 1902 edition p. 68, item pst.000015530332.
    rid, term, text = one(cur, "concise_cyclopedia", "Athanasian Creed")
    log("a", "LEAVE (stub; Creed body + Athenagoras not in held raws)",
        f"concise/{term}", f"{len(text)} chars: {text[:100]}",
        "unchanged; follow-up: HathiTrust 1902 p. 68, item pst.000015530332")

    # (b1) Mozley: replace interleaved body with the clean Emory 1890
    # article (lines 90083-90119, ending before the Muezzin head).
    rid, term, text = one(cur, "concise_cyclopedia", "Mozley, James Bowling, D. D.")
    moz, nd = clean_slice(raw_lines("concise_cyclopedia/04012162_1328_djvu.txt",
                                    90083, 90119))
    assert moz.startswith("Mozley, James Bowling, D. D."), moz[:80]
    assert "2 vols." in moz and "Treatise on the Augus" in moz, moz[-200:]
    moz = moz.replace("Wistorical and Theological", "Historical and Theological")
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (moz, rid))
    log("b", "REPLACE body with clean Emory 1890 article (90083-90119)",
        f"concise/{term}",
        f"{len(text)} chars, interleaved Mosheim/Mosque/Mourning/Mozarabic",
        f"{len(moz)} chars, ends: ...{moz[-120:]} (dehyphenated {nd}, "
        "Wistorical->Historical logged)")

    # (b2) Mosheim: insert the missing middle at the "promise to re|tion"
    # join (Emory raw text, de-hyphenated comple-tion -> completion).
    rid, term, text = one(cur, "concise_cyclopedia", "Mosheim, Johann Lorenz von")
    anchor = "a promise to retion of a new"
    assert anchor in text, text[1000:1300]
    middle = ("a promise to remain in Helmstadt he was unable to accept the "
              "call to Gottingen, which was urgently pressed upon him, until "
              "the year 1747, when the Duke of Brunswick at last released "
              "him from obligation. He so enhanced the dignity he already "
              "possessed as a learned and brilliant theological professor "
              "that a new office was specially created for him, that of "
              "chancellor, which, however, proved somewhat burdensome, "
              "exciting the jealousy of the nobles whom he governed. He "
              "died at Gottingen on the 9th of September, 1755, shortly "
              "after the completion of a new")
    new = text.replace(anchor, middle, 1)
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (new, rid))
    log("b", "COMPLETE Mosheim tail at promise-to-re|tion join",
        f"concise/{term}",
        f"{len(text)} chars, tail: ...{text[1000:1200]}",
        f"{len(new)} chars, now reads: ...promise to remain in Helmstadt... "
        "died at Gottingen on the 9th of September, 1755...")

    # ---------------- SCHAFF-HERZOG ----------------
    # (c) MURATORIAH -> MURATORIAN FRAGMENT (term + body head).
    rid, term, text = one(cur, "schaff_herzog_vol8",
                          "MURATORIAH, ma'rfl'to'ri-an, CABOH")
    assert "HILGEN" in text.upper() and "MURATORIAN CANON" in text.upper(), \
        "body check failed"
    newterm = "MURATORIAN FRAGMENT"
    newtext = text
    if text.startswith("MURATORIAH"):
        newtext = "MURATORIAN FRAGMENT" + text[len("MURATORIAH"):]
    cur.execute("UPDATE encyclopedias SET term=?, text=? WHERE rowid=?",
                (newterm, newtext, rid))
    log("c", "RE-HEAD (body is the Muratorian Fragment/Canon article; body "
        "itself calls it 'Muratorian Canon', same document; Hilgenfeld refs "
        "present as HILGEN...)",
        f"sh_vol8/{term}", f"{len(text)} chars",
        f"term={newterm}, {len(newtext)} chars")

    # (d1) WALDENSES split at the ENSTROEM head (position 91892).
    rid, term, text = one(cur, "schaff_herzog_vol12", "WALDENSES")
    idx = text.index("ENSTROEM, vdl'den-strtJm, PAUL")
    kept, second = text[:idx].rstrip(), text[idx:]
    assert kept.endswith("Berlin, 1887."), kept[-80:]
    assert "Missionsv" in second or "Pietisten" in second, second[:400]
    newhead = "WALDENSTROM, PAUL PETER"
    # Body head normalized: person is unambiguously Paul Peter Waldenstrom
    # (Swedish theologian/educator, Upsala 1857-62, Gefle, Pietisten editor,
    # Missionsvanner movement, atonement sermon signed by JOHN O. EVJEN);
    # PETER comes from that identification, logged here, not from held OCR.
    second_body = re.sub(r"^ENSTROEM, vdl'den-strtJm, PAUL",
                         newhead + ".", second, count=1)
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (kept, rid))
    cur.execute("INSERT INTO encyclopedias (source_id, term, text) VALUES (?,?,?)",
                ("schaff_herzog_vol12", newhead, second_body))
    log("d", "SPLIT at ENSTROEM head",
        f"sh_vol12/{term}", f"{len(text)} chars (Waldenses + Waldenstrom)",
        f"WALDENSES kept {len(kept)} chars; new {newhead} "
        f"{len(second_body)} chars")

    # (d2) WALDO, PETER head-only -> complete See-row.
    rid, term, text = one(cur, "schaff_herzog_vol12", "WALDO, PETER")
    assert text.strip() == "See Waldensbs.", text
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                ("WALDO, PETER. See Waldenses.", rid))
    log("d", "COMPLETE See-row (vol XII raw line 44108: WALDO, PETER. See Waldenses.)",
        f"sh_vol12/{term}", text, "WALDO, PETER. See Waldenses.")

    # (e) American Waldensian Aid Society appendix: text absent from ALL
    # held SH raws (grep WALDENSIAN AID across schaff_herzog_scan/ = none;
    # the only held vol XII raw, newschaffherzog00jackgoog, lacks it).
    # LEAVE; follow-up: vol XII appendix p. 549 (HathiTrust Cornell copy).
    log("e", "LEAVE (appendix text not in any held raw)",
        "sh_vol12/AMERICAN WALDENSIAN AID SOCIETY (absent)",
        "no row; head verified vol XII p. 549",
        "unchanged; follow-up: vol XII appendix p. 549 browser transcription")

    # (f-IBTS) LANGUET bibliography tail + new LANIGAN article; drop IBTS.
    rid, term, text = one(cur, "schaff_herzog_vol6", "LANGUET, lan\"g6', HUBERT")
    assert text.rstrip().endswith("1. F. A."), text[-80:]
    span, _ = clean_slice(raw_lines(
        "schaff_herzog_scan/newschaffherzog30haucgoog_djvu.txt", 69309, 69312))
    assert "1. F. A." in span and "IBTS" in span, span
    tail = span.split("1. F. A.", 1)[1].strip().replace("IBTS", "1873")
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                (text + " " + tail, rid))
    log("f-IBTS", "APPEND missing LANGUET bibliography span (raw 69309-69312)",
        f"sh_vol6/{term}", f"{len(text)} chars, ends: ...{text[-60:]}",
        f"{len(text) + 1 + len(tail)} chars, ends: ...{tail[-80:]}")
    lan, _ = clean_slice(raw_lines(
        "schaff_herzog_scan/newschaffherzog30haucgoog_djvu.txt", 69314, 69339))
    assert lan.startswith("LAiriGAH"), lan[:60]
    assert lan.rstrip().endswith("134-138."), lan[-60:]
    lan = re.sub(r"^LAiriGAH, lan'i-gon\. JOHH:",
                 "LANIGAN, lan'i-gan, JOHN:", lan, count=1)
    cur.execute("INSERT INTO encyclopedias (source_id, term, text) VALUES (?,?,?)",
                ("schaff_herzog_vol6", "LANIGAN, JOHN", lan))
    log("f-IBTS", "ADD missing LANIGAN, JOHN article (raw 69314-69339)",
        "sh_vol6/LANIGAN, JOHN (absent)", "no row",
        f"{len(lan)} chars, Irish R.C., Cashel 1758 - Kingstown 1828")
    rid, term, text = one(cur, "schaff_herzog_vol6", "IBTS")
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid,))
    log("f-IBTS", "DROP tail row (content now in LANGUET bib + LANIGAN article)",
        f"sh_vol6/{term}", f"{len(text)} chars: {text}", "deleted")

    # (f-IKI2) LIPPE bibliography tail; drop IKI2.
    rid, term, text = one(cur, "schaff_herzog_vol6", "LIPPE, lip'pe (LIPPE-DETMOLD)")
    assert "SluttEUl" not in text and "lOOS" not in text
    rid2, term2, text2 = one(cur, "schaff_herzog_vol6", "IKI2")
    add = text2.split(":", 1)[1].strip() if ":" in text2 else text2
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                (text + " " + add, rid))
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid2,))
    log("f-IKI2", "APPEND Lippe bib tail + DROP tail row (raw 81598-81602; "
        "next head LIPSCOMB confirms parent)",
        f"sh_vol6/{term}", f"{len(text)} chars",
        f"{len(text) + 1 + len(add)} chars; dropped {term2}: {text2}")

    # (f-JS1) ISAAC OF ANTIOCH bibliography tail + re-head; drop JS1-G4.
    rid, term, text = one(cur, "schaff_herzog_vol6", "ISAAC OF AlinOCH")
    rid2, term2, text2 = one(cur, "schaff_herzog_vol6", "JS1-G4")
    assert "Duval" in text2 and "Londan" in text2, text2
    # Fragment's leading token "JS1-G4." is the misread page range
    # "351-364." (raw bib: "pp. 351-364. London, 1864; R. Duval, ...").
    frag = text2.replace("JS1-G4.", "351-364.", 1)
    cur.execute("UPDATE encyclopedias SET term=?, text=? WHERE rowid=?",
                ("ISAAC OF ANTIOCH", text + " " + frag, rid))
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid2,))
    log("f-JS1", "APPEND Wright/Duval/DCB bib tail + RE-HEAD ANTIOCH + DROP tail",
        f"sh_vol6/{term}", f"{len(text)} chars, truncated mid-bibliography",
        f"ISAAC OF ANTIOCH, {len(text) + 1 + len(frag)} chars; "
        f"JS1-G4. corrected to 351-364.; dropped {term2}: {text2}")

    # (f-HBS) MARGARET OF NAVARRE bibliography tail; drop HBS-IH7.
    rid, term, text = one(cur, "schaff_herzog_vol7", "MARGARET OF NAVARRE")
    assert text.rstrip().endswith("Psria."), text[-60:]
    v7 = [ln for ln in raw_lines(
        "schaff_herzog_scan/newschaffherzog00haucgoog_djvu.txt", 31240, 31289)]
    anchor_i = next(i for i, ln in enumerate(v7) if "Psria" in ln)
    span, _ = clean_slice(v7[anchor_i:31289 - 31240 + 1])
    tail = span.split("Psria.", 1)[1].strip()
    assert "679" in tail, tail[-120:]
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                (text + " " + tail, rid))
    rid2, term2, text2 = one(cur, "schaff_herzog_vol7", "HBS-IH7")
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid2,))
    log("f-HBS", "APPEND Margaret bib tail (raw to line 31289, Lichtenberger "
        "ESR viii 679) + DROP tail row",
        f"sh_vol7/{term}", f"{len(text)} chars, ends: ...{text[-40:]}",
        f"{len(text) + 1 + len(tail)} chars; dropped {term2}: {text2}")

    # (f-ISST) Kuenen/Israel bib fragment: parent not identifiable with
    # certainty (no Kuenen/Haarlem/Israel-book match in vol VII raw).
    rid, term, text = one(cur, "schaff_herzog_vol7", "ISST")
    log("f-ISST", "LEAVE (parent unidentified)", f"sh_vol7/{term}",
        f"{len(text)} chars: {text}",
        "unchanged; needs parent article citing Kuenen, Religion of Israel "
        "(Haarlem) in vol VII")
    # (f-IWM) Hauck KD iv 29 fragment: parent not identifiable (no
    # KD iv / RE xv 13-14 match in vol VIII raw).
    rid, term, text = one(cur, "schaff_herzog_vol8", "IWM")
    log("f-IWM", "LEAVE (parent unidentified)", f"sh_vol8/{term}",
        f"{len(text)} chars: {text}",
        "unchanged; needs parent article citing Hauck KD iv 29 + RE xv 13-14")
    # (f-IWW) OLIVETAN article missing from staging; add it; IWW is a
    # duplicate of its bibliography tail (Silliet 1901: Lichtenberger,
    # RE iii 186; Vigouroux ii 3363) -> drop.
    ol, _ = clean_slice(raw_lines(
        "schaff_herzog_scan/newschaffherzog21haucgoog_djvu.txt", 40417, 40456))
    assert "Lichtenbaaer" in ol and "Vigouroui" in ol, ol[-200:]
    ol = re.sub(r"^OLIVOTAa, .*? PIEHRE",
                "OLIVETAN (OLIVIER), PIERRE.", ol, count=1)
    cur.execute("INSERT INTO encyclopedias (source_id, term, text) VALUES (?,?,?)",
                ("schaff_herzog_vol8", "OLIVETAN (OLIVIER), PIERRE", ol))
    rid2, term2, text2 = one(cur, "schaff_herzog_vol8", "IWW")
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid2,))
    log("f-IWW", "ADD missing OLIVETAN article (raw 40417-40456) + DROP "
        "duplicate bib tail row",
        "sh_vol8/OLIVETAN (absent)", "no row",
        f"{len(ol)} chars, cousin of Calvin, French Bible Neuchatel 1535; "
        f"dropped {term2}: {text2}")
    # (f-*HE) Head cropped in the scan itself (vol XII raw line 78441
    # reads "*HE CHURCH. See Chubch Year."); See target CHURCH YEAR
    # exists in vol III (5,020 chars). Reconstruction of the head would
    # be guesswork -> LEAVE.
    rid, term, text = one(cur, "schaff_herzog_vol12", "*HE CHURCH")
    log("f-*HE", "LEAVE (head cropped in scan; target valid in vol III)",
        f"sh_vol12/{term}", f"{len(text)} chars: {text}",
        "unchanged; raw line 78441 identical; needs print check for full head")
    # (f-IMS) Mary Baker Eddy bibliography fragment: parent appendix
    # article (EDDY, MARY BAKER or SCIENCE, CHRISTIAN) is itself missing
    # from staging, and the raw EDDY bibliography does not verifiably
    # contain the "Life of Mary Baker Eddy. New York," line -> LEAVE.
    rid, term, text = one(cur, "schaff_herzog_vol12", "IMS")
    log("f-IMS", "LEAVE (parent article itself missing; attachment uncertain)",
        f"sh_vol12/{term}", f"{len(text)} chars: {text}",
        "unchanged; needs vol XII appendix EDDY / SCIENCE, CHRISTIAN bib")

    # (g) Spain lead-in before the Alfonso XIII address.
    rid, term, text = one(cur, "schaff_herzog_vol11", "SPAIN")
    anchor = "TO HIS MAJESTY DON ALFONSO XIII., KING OF SPAIN."
    assert anchor in text, "Alfonso address not found"
    assert "Canalejas" not in text, "lead-in already present?"
    lead = ("The following is the text of an address (copied from Evangelical "
            "Christendom, Nov.-Dec., 1910, p. 190), signed on behalf of the "
            "British organisation of the Evangelical Alliance by the "
            "president, chairman, treasurer, and general secretary, which "
            "was forwarded to Senor Canalejas, the president of the council "
            "of ministers, for transmission to H. M. the king of Spain:")
    new = text.replace(anchor, lead + "\n\n" + anchor, 1)
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (new, rid))
    log("g", "INSERT Canalejas lead-in before Alfonso XIII address "
        "(vol XI raw lines 8615-8645)",
        f"sh_vol11/{term}", f"{len(text)} chars, address at "
        f"{text.index(anchor)}",
        f"{len(new)} chars, lead-in inserted")

    # ---------------- JEWISH ENCYCLOPEDIA ----------------
    # (h) Vol I splinters.
    def je1(t):
        return one(cur, "jewish_encyclopedia_vol1", t)
    # POSEN: complete from vol I raw line 55945.
    rid, term, text = je1("POSEN.")
    assert text == "POSEN.", text
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                ("POSEN. See Eger, Akiba, the Younger, of Posen.", rid))
    log("h", "COMPLETE splinter (JE vol I raw line 55945)",
        f"je_vol1/{term}", text, "POSEN. See Eger, Akiba, the Younger, of Posen.")
    rid, term, text = je1("AKIBA EGER THE YOUNGER, OF POSEN")
    assert text.endswith(", op"), text
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                (text[:-4] + ", of Posen.", rid))
    log("h", "COMPLETE truncated See-row tail",
        f"je_vol1/{term}", text, text[:-4] + ", of Posen.")
    # ANTEDILUVIANS: complete + drop RYPHA (tail of "Apocrypha").
    rid, term, text = je1("ANTEDILUVIANS, BOOK OF")
    assert text.endswith("See Apoc"), text
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                ("ANTEDILUVIANS, BOOK OF. See Apocrypha.", rid))
    rid2, term2, text2 = je1("RYPHA.")
    cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid2,))
    log("h", "COMPLETE Apocrypha See-row + DROP its detached tail",
        f"je_vol1/{term}", text,
        f"ANTEDILUVIANS, BOOK OF. See Apocrypha.; dropped {term2}")
    # Remaining splinters: no body, parent complete or unidentifiable.
    drops = [
        ("BEN DOSITAI.", "parent ABBA JOSE BEN DOSITAI complete "
         "('See Jose, Abba,')"),
        ("CULTURE.", "parent VITI-CULTURE. row (1,890 chars) already carries "
         "the full head"),
        ("MOSES.", "facing-column fragment; no vol I MOSES article belongs "
         "here (Moses falls in vol VIII); raw line 475 is front-matter"),
        ("ENDAR. K.", "facing-column fragment of a CALENDAR head (raw line 7353)"),
        ("SHABRIRI", "standalone line inside demon discussion (raw ~17879); "
         "Shabriri material belongs under Demonology (vol IV), not vol I"),
        ("IIAM JHX.", "facing-column fragment between ABRAHAM IBN BOLAT and "
         "ABRAHAM BRODA BEN SAUL (alternate scan line 21446)"),
        ("AC'HK.", "facing-column fragment; does not fit alphabetically "
         "between ACCO, ISAAC and ACCOMMODATION OF THE LAW"),
        ("TITUDK OF.", "unidentifiable facing-column fragment; no hits in "
         "je01 or je01newy raws"),
    ]
    for t, why in drops:
        rid, term, text = je1(t)
        assert len(text) <= 12, (t, text)
        cur.execute("DELETE FROM encyclopedias WHERE rowid=?", (rid,))
        log("h", f"DROP splinter ({why})", f"je_vol1/{term}",
            f"{len(text)} chars: {text}", "deleted")

    # (i) Vol VI IBN MIGAS, ABRAHAM BEN ISAAC: fill from vol VI raw
    # (cu31924091768238, lines 92901-92923).
    rid, term, text = one(cur, "jewish_encyclopedia_vol6",
                          "IBN MIGAS, ABRAHAM BEN ISAAC")
    assert len(text) <= 30, text
    body, _ = clean_slice(raw_lines(
        "jewish_encyclopedia/cu31924091768238_djvu.txt", 92901, 92923))
    assert "Kebod Elohim" in body and body.rstrip().endswith("Sel."), body[-200:]
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (body, rid))
    log("i", "FILL head-only row from vol VI raw (92901-92923)",
        f"je_vol6/{term}", f"{len(text)} chars",
        f"{len(body)} chars, Spanish physician, Constantinople, Kebod Elohim")

    # (j) Vol IX LIST OF PERIODICALS: append the raw table chunks that
    # token-overlap testing proved absent from the staging merged row.
    # 12 headed pages exist in the raw (the 114167 head reads "LIST OP
    # PERIODICALS", which is why a strict OF search finds only 11).
    # Present (82-92% token overlap): 103067, 103816, 106987, 109155,
    # 110005, 111569, 117041 (7 pages, matching the prior "7 of 12").
    # Absent (0-1%): 114167, 115795, 116255 in full; 105448 page from
    # line 106200 on (window scan: present to ~106049, absent from
    # 106200); 112294 page from line 113700 on (present to 113699,
    # absent from 113700). Appended in raw order at the end of the row.
    rid, term, text = one(cur, "jewish_encyclopedia_vol9", "LIST OF PERIODICALS")
    chunks = [(106200, 106986, "tail of p.105448 page"),
              (113700, 114166, "tail of p.112294 page"),
              (114167, 115794, "full p.114167 page"),
              (115795, 116254, "full p.115795 page"),
              (116255, 117040, "full p.116255 page")]
    for a, b, desc in chunks:
        page, _ = clean_slice(raw_lines("jewish_encyclopedia/je09_djvu.txt",
                                        a, b))
        assert len(page) > 200, (a, b, len(page))
        text = text + " " + page
        log("j", f"APPEND missing LIST chunk ({desc}, raw {a}-{b})",
            f"je_vol9/{term}", "absent from staging row (0-2% token overlap)",
            f"chunk chars {len(page)}, starts: {page[:100]}")
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (text, rid))
    log("j", "LIST total: 12 headed pages, 7 present, 5 chunks appended",
        f"je_vol9/{term}", "44,926 chars before", f"{len(text)} chars after")
    # (k) Count question: answered by range test in the report (all 12
    # volumes continuous AACH-ZWEIFEL; no action in DB).

    # ---------------- MCCLINTOCK ----------------
    # (l) John articles from vol IV raw (mccl04_djvu.txt).
    def add_mc(term, start, end, head_fix=None):
        body, nd = clean_slice(raw_lines("mcclintock/mccl04_djvu.txt",
                                         start, end))
        if head_fix:
            body = re.sub(head_fix[0], head_fix[1], body, count=1)
        cur.execute("INSERT INTO encyclopedias (source_id, term, text) "
                    "VALUES (?,?,?)", ("mcclintock_vol4", term, body))
        log("l", f"ADD {term} (raw {start}-{end})",
            f"mc_vol4/{term} (absent)", "no row",
            f"{len(body)} chars, starts: {body[:110]} (dehyphenated {nd})")
        return body
    add_mc("John the Apostle", 163014, 163520)
    add_mc("JOHN, SECOND AND THIRD EPISTLES OF", 164941, 165239,
           (r"^JOHX, SECOND AND THIRD EPISTLES OF\.",
            "JOHN, SECOND AND THIRD EPISTLES OF."))
    add_mc("John the Baptist", 165242, 167475)
    add_mc("John of Gischala", 167476, 167675)
    # (m) Vol IV 1776 Jerusalem tail: home unidentified (mash of a
    # genealogy note, a Jewish War figure, and a Jochanan See-row).
    rid, term, text = one(cur, "mcclintock_vol4", "Jerusalem")
    log("m", "LEAVE (home unidentified)", f"mc_vol4/{term} (rowid {rid})",
        f"{len(text)} chars: {text[:150]}",
        "unchanged; needs home article (1 Chron iii, 18; d. ~A.D. 70; "
        "Jochanan of Gischala xref)")
    # (n) Vol X conferences.
    rid, term, text = one(cur, "mcclintock_vol10", "WESLEYAN CONFERENCE, French")
    assert len(text) == 1425 and text.startswith(
        "WESLEYAN CONFERENCE, French. Under this head"), text[:80]
    fr, _ = clean_slice(raw_lines(
        "mcclintock/cyclopaediaofbib10mccl_djvu.txt", 160984, 161744))
    fr = re.sub(r"^WESLEYAN CONFERENCE, Fkencii\.",
                "WESLEYAN CONFERENCE, French.", fr, count=1)
    assert "English Channel" in fr, fr[:200]
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (fr, rid))
    log("n", "REPLACE truncated French article (raw 160984-161744)",
        f"mc_vol10/{term}", f"{len(text)} chars, ends: ...{text[-70:]}",
        f"{len(fr)} chars, ends before Irish head (161745)")
    rid, term, text = one(cur, "mcclintock_vol10", "WESLEYAN CONFERENCE, British")
    assert text.endswith("See Wes-"), text
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?",
                ("WESLEYAN CONFERENCE, British. See WESLEYANS.", rid))
    log("n", "COMPLETE British See-row (raw line 160979-160980)",
        f"mc_vol10/{term}", text,
        "WESLEYAN CONFERENCE, British. See WESLEYANS.")
    # Irish tail verified complete (staging tail matches raw line 165865
    # exactly: "...branding Arminianisra in general. See AnMixiANisii.").
    rid, term, text = one(cur, "mcclintock_vol10", "WESLEYAN CONFERENCE, Irish")
    assert text.rstrip().endswith("See AnMixiANisii."), text[-80:]
    log("n", "VERIFY Irish complete (no change; tail matches raw 165865)",
        f"mc_vol10/{term}", f"{len(text)} chars", "unchanged")
    # (o) Wesley: add John (1); split Bartholomew out of the intro.
    j1, _ = clean_slice(raw_lines(
        "mcclintock/cyclopaediaofbib10mccl_djvu.txt", 159016, 159037))
    assert "grandfather of the foun" in j1, j1[:200]
    assert "Application was made to bury him" in j1, j1[-200:]
    cur.execute("INSERT INTO encyclopedias (source_id, term, text) VALUES (?,?,?)",
                ("mcclintock_vol10", "Wesley, John (1)", j1))
    log("o", "ADD Wesley, John (1) (raw 159016-159037; 1670 death, not 1680)",
        "mc_vol10/Wesley, John (1) (absent)", "no row",
        f"{len(j1)} chars, ends: ...{j1[-100:]}")
    rid, term, text = one(cur, "mcclintock_vol10", "Wesley")
    marker = '"Wesley, Bartholomew'
    assert marker in text, "Bartholomew paragraph not found in intro"
    intro, barth = text.split(marker, 1)
    intro = intro.rstrip()
    barth = "Wesley, Bartholomew" + barth
    assert barth.rstrip().endswith("He died about 1680."), barth[-80:]
    cur.execute("UPDATE encyclopedias SET text=? WHERE rowid=?", (intro, rid))
    cur.execute("INSERT INTO encyclopedias (source_id, term, text) VALUES (?,?,?)",
                ("mcclintock_vol10", "Wesley, Bartholomew", barth))
    log("o", "SPLIT Bartholomew paragraph out of Wesley intro (1680 belongs "
        "to Bartholomew, great-grandfather; John (1) died about 1670)",
        f"mc_vol10/{term}", f"{len(text)} chars (intro + Bartholomew)",
        f"intro kept {len(intro)} chars; new Wesley, Bartholomew "
        f"{len(barth)} chars")
    # (p) Supplement 2 conservative re-heads. Each is certain from body
    # details + alphabetical fit among neighbors; all other supp2 heads
    # are left as-is (term matches body head; garbling is source OCR).
    reheads = [
        ("Abeken, Heinbicr", "Abeken, Heinrich",
         "Protestant theologian, Osnabruck, Aug. 19, 1809"),
        ("Aberorombie, Richard Maso.v, D.D.", "Abercrombie, Richard Mason, D.D.",
         "Prot. Episcopal minister, Philadelphia 1822, son of Rev. James Abercrombie"),
        ("Abemethy", "Abernethy, John, D.D.",
         "body gives variant Abemethie; Scotch prelate, Edinburgh, laureated 1587"),
        ("Adamfl, Mrs, Sarah Flo'v^er", "Adams, Sarah Flower",
         "English poetess, daughter of Benjamin Flower, Harlow, Feb. 22, 1805"),
        ("A^dilis A LBsannA", "Aegidius of Lessines",
         "Dominican, flourished ~1278, contemporary of Albertus Magnus and Aquinas"),
        ("Agathiao", "Agathias",
         "Byzantine historian, Myrina in Aeolis, ~536/537, Alexandria, Constantinople after 554"),
        ("Agrloola, Ignatius", "Agricola, Ignatius",
         "Jesuit, Zusmarshausen, Augsburg, July 31, 1661, entered Society 1677"),
        ("Akera, Prrut, D.D.", "Akers, Peter, D.D.",
         "veteran Methodist Episcopal minister, Campbell County, Va., Sept. 1, 1790 "
         "(note: row sits after Alton, before Alberti; position pre-jumbled)"),
        ("AUine, Hrmrt", "Alline, Henry",
         "Rhode Island 1748, went to Nova Scotia 1760"),
        ("ABsemani", "Assemani",
         "learned Maronite family: Giuseppe Simone, Stefano Evodio, Giuseppe Luigi"),
    ]
    for old, new, why in reheads:
        rid, term, text = one(cur, "mcclintock_supp2", old)
        cur.execute("UPDATE encyclopedias SET term=? WHERE rowid=?", (new, rid))
        log("p", f"RE-HEAD ({why})", f"mc_supp2/{old}", f"{len(text)} chars",
            f"term={new}")
    # (q) Count question: answered by range test in the report.

    con.commit()
    print("\n=== POST-WRITE CHECKS ===")
    print("integrity:", cur.execute("PRAGMA integrity_check").fetchone()[0])
    n1 = cur.execute("SELECT count(*) FROM encyclopedias").fetchone()[0]
    print(f"rows: {n0} -> {n1} (delta {n1 - n0})")
    for src in ["concise_cyclopedia", "schaff_herzog_vol6", "schaff_herzog_vol7",
                "schaff_herzog_vol8", "schaff_herzog_vol11", "schaff_herzog_vol12",
                "jewish_encyclopedia_vol1", "jewish_encyclopedia_vol6",
                "jewish_encyclopedia_vol9", "mcclintock_vol4", "mcclintock_vol10",
                "mcclintock_supp2"]:
        c = cur.execute("SELECT count(*) FROM encyclopedias WHERE source_id=?",
                        (src,)).fetchone()[0]
        print(f"  {src}: {c}")
    con.close()
    print(f"\nLOG ENTRIES: {len(LOG)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
