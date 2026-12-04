#!/usr/bin/env python3
"""Fix Schaff-Herzog staging copies (fixed/ only, never originals).

Vol IV:  re-head CHURCH -> EASTERN CHURCH; prepend the article opening
         (head + outline + section I body) sliced from the vol IV raw text
         (lines 10451-10552, up to the "Saints, Relics" line where the
         staged text begins). Staged text otherwise untouched.
Vol V:   replace HIS FAMILY + GENEALOGICAL TABLE rows with one
         HEROD AND HIS FAMILY row sliced from the vol V raw region
         (lines 43232-44122), with the interleaved HERMON mountain
         paragraph and "Herod and His Family" running heads removed.
         (HERMON staged row already holds that paragraph: limestone at
         2550, Mejdel at 2620.)
Vol VIII: append the IBT3 bibliography fragment (minus its false head,
         with the misread year restored as 1873) to the MURATORIAH row;
         drop the IBT3 row.
Vol XI:  fold the TO HIS MAJESTY dedication row into SPAIN just before
         its bibliography (position of "Bibuoorafht"); head corrected
         XHI -> XIII, "Sr,-" -> "Sir,-". Drop the dedication row.
Vol XII: add VENANTIUS FORTUNATUS See-row and the VENATORIUS article
         sliced from vol XII raw (lines 28939-29108); head per the
         HathiTrust-confirmed print head. Appendix Waldensian Aid
         Society article is absent from the raw: left as a gap.
Vol VI:  LITHUANIA exact triplicate -> keep 1. LITTLE groups -> keep
         the lowest-noise version (weird+digit-glued count).
         LITTLEJOHN: keep one small row trimmed to the Littlejohn
         article (cut after the Perry bibliography line "ISaa."),
         re-headed LITTLEJOHN, ABRAM NEWKIRK; drop the other small
         row; split the 47,979-char row at "I. Fundamental Principles"
         into a LITURGY row (its Littlejohn portion is a duplicate).
         Litany-tail trims verified against the LITANY row.
Fragment-head class (citation tails, e.g. IBTS, IKI2, JS1-G4): these
carry real bibliography text whose parent article cannot be identified
with certainty, so they are KEPT as-is and listed as gaps (dropping
them would delete body text). Only IBT3 is re-attached (parent known).
"""
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXED = ROOT / "data" / "staging" / "fixed"
RAW = ROOT / "data" / "raw_v2" / "schaff_herzog_scan"

RUNNING_HEADS = {"Herod and His Family", "EASTERN", "THE NEW SCHAFF-HERZOG"}


def clean_lines(lines):
    out = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s in RUNNING_HEADS:
            continue
        if re.fullmatch(r"\d{1,4}", s):
            continue
        out.append(s)
    return re.sub(r"\s+", " ", " ".join(out))


def raw_lines(fname, start, end):
    with open(RAW / fname, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    return lines[start - 1:end]


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def garble_score(t):
    weird = sum(1 for c in t if ord(c) > 127 or c in "^~`#*_=|\\")
    mixed = len(re.findall(r"\b\w*\d\w*[A-Za-z]\w*\b|\b[A-Za-z]\w*\d\w*\b", t))
    return weird + mixed


def fix_vol4(con):
    row = con.execute(
        "SELECT text FROM rows WHERE term='CHURCH'").fetchone()
    assert row, "CHURCH row missing"
    staged = row[0]
    assert staged.startswith("Saints, Relics, and Images"), staged[:60]
    prefix = clean_lines(raw_lines("newschaffherzogo0004samu_djvu.txt",
                                   10451, 10552))
    assert "Names, Extent" in prefix and "Holy Orthodox" in prefix
    new = prefix + " " + staged
    cur = con.execute(
        "UPDATE rows SET term='EASTERN CHURCH', text=? WHERE term='CHURCH'",
        (new,))
    assert cur.rowcount == 1
    print(f"  vol4 EASTERN CHURCH: {len(staged)} -> {len(new)} chars")


def fix_vol5(con):
    lines = raw_lines("newschaffherzoge0005samu_djvu.txt", 43232, 44122)
    # Drop the HERMON mountain paragraph: from the limestone line until
    # (not including) the standalone "HIS FAMILY." line.
    kept, dropping = [], False
    for ln in lines:
        s = ln.strip()
        if "limestone" in s and "formation of the mountain" in s:
            dropping = True
        if dropping:
            if s == "HIS FAMILY.":
                dropping = False
                kept.append(ln)
            continue
        kept.append(ln)
    assert not dropping, "Hermon paragraph drop ran past HIS FAMILY."
    body = clean_lines(kept)
    assert "Second Period, 27-14" in body, "Family outline missing"
    assert "numbers in parentheses preceding the names" in body
    assert "Gro. W. Gitmore" in body or "Gitmore" in body
    assert "limestone" not in body, "Hermon paragraph survived"
    new = "HEROD AND HIS FAMILY. " + body
    cur = con.execute("DELETE FROM rows WHERE term='HIS FAMILY'")
    assert cur.rowcount == 1
    cur = con.execute(
        "DELETE FROM rows WHERE term='GENEALOGICAL TABLE OF THE HERODIAN FAMILY'")
    assert cur.rowcount == 1
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol5", "HEROD AND HIS FAMILY", new))
    print(f"  vol5 HEROD AND HIS FAMILY: {len(new)} chars "
          f"(replaces HIS FAMILY + TABLE rows)")


def fix_vol8(con):
    frag = con.execute(
        "SELECT text FROM rows WHERE term='IBT3'").fetchone()
    assert frag, "IBT3 missing"
    frag_text = frag[0]
    assert frag_text.startswith("IBT3:"), frag_text[:20]
    tail = frag_text[len("IBT3:"):].strip()
    mura = con.execute(
        "SELECT text FROM rows WHERE term LIKE 'MURATORIAH%'").fetchone()
    assert mura, "MURATORIAH missing"
    assert mura[0].rstrip().endswith("CieneD."), mura[0][-40:]
    new = mura[0] + " 1873. " + tail
    con.execute(
        "UPDATE rows SET text=? WHERE term LIKE 'MURATORIAH%'", (new,))
    cur = con.execute("DELETE FROM rows WHERE term='IBT3'")
    assert cur.rowcount == 1
    print(f"  vol8 IBT3 fragment appended to MURATORIAH "
          f"(+{len(tail)} chars), IBT3 row dropped")


def fix_vol11(con):
    spain = con.execute(
        "SELECT text FROM rows WHERE term='SPAIN'").fetchone()[0]
    bib = spain.find("Bibuoorafht")
    assert bib > 0, "SPAIN bibliography marker not found"
    ded = con.execute(
        "SELECT term, text FROM rows WHERE term LIKE 'TO HIS MAJESTY%'"
    ).fetchone()
    assert ded, "dedication row missing"
    dterm, dtext = ded
    assert dtext.startswith("KING OF SPAIN."), dtext[:40]
    addr_body = dtext[len("KING OF SPAIN."):].strip()
    assert addr_body.startswith("Sr,"), addr_body[:20]
    addr_body = "Sir," + addr_body[len("Sr,"):]
    addr = ("TO HIS MAJESTY DON ALFONSO XIII., KING OF SPAIN. "
            + addr_body)
    new = spain[:bib] + addr + " " + spain[bib:]
    con.execute("UPDATE rows SET text=? WHERE term='SPAIN'", (new,))
    cur = con.execute(
        "DELETE FROM rows WHERE term LIKE 'TO HIS MAJESTY%'")
    assert cur.rowcount == 1
    print(f"  vol11 dedication folded into SPAIN before bibliography "
          f"(+{len(addr)} chars)")


def fix_vol12(con):
    assert con.execute(
        "SELECT COUNT(*) FROM rows WHERE term='VENATORIUS'").fetchone()[0] == 0
    lines = raw_lines("newschaffherzog00jackgoog_djvu.txt", 28939, 29108)
    joined = clean_lines(lines)
    assert "VEHAHTIUS" in joined and "VEHATORmS" in joined
    # Venantius See-row (decoded head/target).
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol12", "VENANTIUS FORTUNATUS",
         "VENANTIUS FORTUNATUS. See FORTUNATUS."))
    # Venatorius body starts at "He seems" (humanistic training).
    idx = joined.find("He seems")
    assert idx > 0, "Venatorius body anchor not found"
    body = joined[idx:]
    head = ("VENATORIUS, vi-n\u00e4-t\u00f6'ri-us (GECHAUF, JAEGER), THOMAS: "
            "German Protestant and humanist; b. at Nuremberg about 1488; "
            "d. there Feb. 4, 1551. ")
    new = head + body
    assert "Nuremberg" in new and "Rothenburg" in new
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol12", "VENATORIUS", new))
    print(f"  vol12 VENANTIUS + VENATORIUS added "
          f"(Venatorius {len(new)} chars)")


def fix_vol6(con):
    # LITHUANIA exact triplicate.
    rows = con.execute(
        "SELECT rowid FROM rows WHERE term='LITHUANIA'").fetchall()
    assert len(rows) == 3
    for (rid,) in rows[1:]:
        con.execute("DELETE FROM rows WHERE rowid=?", (rid,))
    print("  vol6 LITHUANIA: 3 identical -> 1")
    # LITTLE groups: keep lowest-noise version.
    for term in ("LITTLE, CHARLES EUGENE",
                 "LITTLE SISTERS OF THE POOR, THE",
                 "LITTLEDALE, RICHARD FREDERICK"):
        versions = con.execute(
            "SELECT rowid, text FROM rows WHERE term=?", (term,)).fetchall()
        assert len(versions) == 3, (term, len(versions))
        versions.sort(key=lambda r: garble_score(r[1]))
        keep = versions[0]
        for (rid, _) in versions[1:]:
            con.execute("DELETE FROM rows WHERE rowid=?", (rid,))
        print(f"  vol6 {term}: kept lowest-noise "
              f"({len(keep[1])} chars, score {garble_score(keep[1])})")
    # LITTLEJOHN.
    small = con.execute(
        "SELECT rowid, text FROM rows "
        "WHERE term='LITTLEJOHH, ABRAM HEWKIRK'").fetchone()
    small2 = con.execute(
        "SELECT rowid, text FROM rows "
        "WHERE term='LITTLE JOHM, ABRAM BEWKIRK'").fetchone()
    big = con.execute(
        "SELECT rowid, text FROM rows WHERE length(text)>40000 "
        "AND term LIKE 'LITTLE%'").fetchone()
    assert small and small2 and big
    litany = con.execute(
        "SELECT text FROM rows WHERE term='LITANY'").fetchone()[0]
    # Trim small row at the Perry bibliography line ("ISaa." = 1885).
    s_text = small[1]
    cutmark = "ISaa."
    cut = s_text.find(cutmark)
    assert cut > 0, "Littlejohn biblio end not found"
    cut += len(cutmark)
    tail = s_text[cut:]
    probe1 = "tion processions and litanies were retained"
    assert norm(probe1) in norm(litany), "litany tail not in LITANY row"
    trimmed = s_text[:cut]
    assert "Protestant Episcopal bishop of Long Island" in trimmed
    con.execute(
        "UPDATE rows SET term='LITTLEJOHN, ABRAM NEWKIRK', text=? "
        "WHERE rowid=?", (trimmed, small[0]))
    con.execute("DELETE FROM rows WHERE rowid=?", (small2[0],))
    # Split big row at the LITURGY outline.
    b_text = big[1]
    splitmark = "I. Fundamental Principles"
    sp = b_text.find(splitmark)
    assert sp > 0, "LITURGY outline not found in big row"
    assert "Protestant Episcopal bishop of Long Island" in b_text[:sp]
    liturgy = b_text[sp:]
    assert "Liturgy" in liturgy and len(liturgy) > 20000
    con.execute("DELETE FROM rows WHERE rowid=?", (big[0],))
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol6", "LITURGY", liturgy))
    print(f"  vol6 LITTLEJOHN kept trimmed ({len(trimmed)} chars); "
          f"LITURGY split out ({len(liturgy)} chars)")


def main():
    jobs = [
        ("encyc_schaff_herzog_vol4.db", fix_vol4),
        ("encyc_schaff_herzog_vol5.db", fix_vol5),
        ("encyc_schaff_herzog_vol8.db", fix_vol8),
        ("encyc_schaff_herzog_vol11.db", fix_vol11),
        ("encyc_schaff_herzog_vol12.db", fix_vol12),
        ("encyc_schaff_herzog_vol6.db", fix_vol6),
    ]
    only = set(sys.argv[1:])
    for fname, fn in jobs:
        if only and fname not in only:
            continue
        con = sqlite3.connect(FIXED / fname)
        n0 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        fn(con)
        con.commit()
        n1 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        ic = con.execute("PRAGMA integrity_check").fetchone()[0]
        print(f"  {fname}: {n0} -> {n1} rows, integrity {ic}")
        con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
