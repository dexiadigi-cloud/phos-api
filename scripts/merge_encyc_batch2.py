#!/usr/bin/env python3
"""Merge fixed encyclopedia staging DBs into data/study.db (Phos, Nov 2026).

Batch 2: Concise Cyclopedia, Schaff-Herzog scan volumes III-VIII/X-XII,
Jewish Encyclopedia vols I-XII, McClintock vols I-X + supplements 1-2.
Modeled on scripts/merge_encyc_batch1.py: back up study.db first
(data/study.db.bak-encyc-batch2-20261102), refuse if any target source_id
already exists, insert sources + encyclopedia_sources rows (kind
'encyclopedia', rights 'Public Domain'), then verify per-source counts,
PRAGMA integrity_check, and spot lookups.

Reads ONLY data/staging/fixed/ copies. Normalizations: the generic JE
staging DB is Volume I (jewish_encyclopedia -> jewish_encyclopedia_vol1)
and the generic McClintock staging DB is Volume VI
(mcclintock -> mcclintock_vol6). The already-merged CCEL batch
(source_id schaff_herzog) is NOT re-merged.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "study.db"
FIXED = ROOT / "data" / "staging" / "fixed"
BACKUP = ROOT / "data" / "study.db.bak-encyc-batch2-20261102"

# Per-target title + rights_basis (editor names only as stated in the brief;
# Sanford's first name is not asserted - the brief cites "Sanford, ed.").
META = {
    "concise_cyclopedia": (
        "Sanford (ed.), Concise Cyclopedia of Religious Knowledge "
        "(first edition 1890, Charles L. Webster & Co.; staged from the "
        "1895 Funk & Wagnalls scan, cross-checked against the 1890 Emory "
        "and Scranton scans)",
        "First published 1890; pre-1930 US publication. Staged from "
        "Internet Archive scans (1895 edition as base text). Fixed "
        "2026-11-03 from the 1895/1890 scan texts (Mozley, Alphonsus, "
        "Athanasian Creed stub, Cattle, Cavalier, Arcani Disciplina)."),
    "schaff_herzog_vol3": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. III (Chamier-Draendorf)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1909 edition)."),
    "schaff_herzog_vol4": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. IV (Draeseke-Goa)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1909 edition). Fixed "
        "2026-11-03 (CHURCH re-headed to EASTERN CHURCH with opening "
        "recovered from the scan)."),
    "schaff_herzog_vol5": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. V (Goar-Innocent)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1909 edition). Fixed "
        "2026-11-03 (HEROD AND HIS FAMILY assembled from the scan)."),
    "schaff_herzog_vol6": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. VI (Innocents-Liudger)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1910 edition). Fixed "
        "2026-11-03 (L-section dedupe)."),
    "schaff_herzog_vol7": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. VII (Liutprand-Moralities)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1910 edition)."),
    "schaff_herzog_vol8": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. VIII (Morality-Petersen)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text (1910 edition). Fixed "
        "2026-11-03 (IBT3 fragment re-attached to the Muratorian article)."),
    "schaff_herzog_vol10": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. X (Reusch-Son of God)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "schaff_herzog_vol11": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. XI (Son of Man-Tremellius)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 (Spain "
        "dedication address folded back into SPAIN)."),
    "schaff_herzog_vol12": (
        "Samuel Macauley Jackson (ed.), The New Schaff-Herzog Encyclopedia "
        "of Religious Knowledge, Vol. XII (Trench-Zwingli, with appendix)",
        "Funk & Wagnalls edition, 1908-1914 set; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 "
        "(VENATORIUS article and VENANTIUS FORTUNATUS See-row recovered "
        "from the scan)."),
    "jewish_encyclopedia_vol1": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. I (Aach-Apocalyptic)",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 (Alphabet "
        "fragments folded back; See-ref and dropped-body recoveries)."),
    "jewish_encyclopedia_vol2": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. II",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "jewish_encyclopedia_vol3": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. III",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "jewish_encyclopedia_vol4": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. IV",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 (WOKSHIP "
        "body re-attached to CHURCH FATHERS)."),
    "jewish_encyclopedia_vol5": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. V",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "jewish_encyclopedia_vol6": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. VI",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 (IBN MIGAS "
        "re-heads)."),
    "jewish_encyclopedia_vol7": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. VII",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 (PERIODICALS "
        "hyphenation fragments dropped; JERUSALEM re-headed to "
        "JERUSALEM-Ancient)."),
    "jewish_encyclopedia_vol8": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. VIII",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "jewish_encyclopedia_vol9": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. IX",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text. Fixed 2026-11-03 "
        "(PERGAMENTER re-headed; LIST OF PERIODICALS pages merged)."),
    "jewish_encyclopedia_vol10": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. X",
        "Funk & Wagnalls, New York, 1901-1906; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "jewish_encyclopedia_vol11": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. XI",
        "Funk & Wagnalls, New York, 1901-1906; this staging scan is a 1912 "
        "reprint of the 1901-1906 text. Pre-1930 US publication. Staged "
        "from Internet Archive full text."),
    "jewish_encyclopedia_vol12": (
        "Isidore Singer (ed.), The Jewish Encyclopedia, Vol. XII",
        "Funk & Wagnalls, New York, 1901-1906; this staging scan is a KTAV "
        "reprint with no year on the title page, reproducing the 1901-1906 "
        "text. Pre-1930 US publication. Staged from Internet Archive "
        "full text."),
    "mcclintock_vol1": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. I (A-B)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text."),
    "mcclintock_vol2": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. II (C-D)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text."),
    "mcclintock_vol3": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. III (E-F-G)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text. Fixed 2026-11-03 (Egypt + "
        "Further on joined; Christian section re-headed)."),
    "mcclintock_vol4": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. IV (H-I-J)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text. Fixed 2026-11-03 (John re-heads "
        "and patriarch split; Idolatry and Jerusalem joins; Councils/See "
        "re-heads)."),
    "mcclintock_vol5": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. V (K-L-Mc)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text. Fixed 2026-11-03 (MARRIAGE "
        "re-head)."),
    "mcclintock_vol6": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. VI (Mead-Nevis)",
        "Harper & Brothers, 1867-1887; this staging scan is an 1890 "
        "reprint. Pre-1930 US publication. Staged from Internet Archive "
        "full text."),
    "mcclintock_vol7": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. VII (New-Pes)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text."),
    "mcclintock_vol8": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. VIII (Pet-Re)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text. Fixed 2026-11-03 (Peter "
        "re-heads; Mauritius split; Apostle/First/Second Epistle "
        "articles re-sliced from the scan)."),
    "mcclintock_vol9": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. IX (Rh-St)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text."),
    "mcclintock_vol10": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Vol. X (Su-Z)",
        "Harper & Brothers, 1867-1887; pre-1930 US publication. Staged "
        "from Internet Archive full text. Fixed 2026-11-03 (Sympson chunk "
        "split into five articles; Wesley John (2) re-sliced from the "
        "scan; Irish/Australian re-heads; British/French split)."),
    "mcclintock_supp1": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Supplement 1 (= Vol. XI, A-CN)",
        "Harper & Brothers, 1867-1887 set; pre-1930 US publication. "
        "Staged from Internet Archive full text."),
    "mcclintock_supp2": (
        "John McClintock and James Strong, Cyclopaedia of Biblical, "
        "Theological, and Ecclesiastical Literature, Supplement 2 (= Vol. XII, CO-Z)",
        "Harper & Brothers, 1867-1887 set; this staging scan is the 1889 "
        "Harper scan. Pre-1930 US publication. Staged from Internet Archive "
        "full text."),
}

PLAN = [
    ("encyc_concise_cyclopedia.db", None, "concise_cyclopedia"),
    ("encyc_schaff_herzog_vol3.db", None, "schaff_herzog_vol3"),
    ("encyc_schaff_herzog_vol4.db", None, "schaff_herzog_vol4"),
    ("encyc_schaff_herzog_vol5.db", None, "schaff_herzog_vol5"),
    ("encyc_schaff_herzog_vol6.db", None, "schaff_herzog_vol6"),
    ("encyc_schaff_herzog_vol7.db", None, "schaff_herzog_vol7"),
    ("encyc_schaff_herzog_vol8.db", None, "schaff_herzog_vol8"),
    ("encyc_schaff_herzog_vol10.db", None, "schaff_herzog_vol10"),
    ("encyc_schaff_herzog_vol11.db", None, "schaff_herzog_vol11"),
    ("encyc_schaff_herzog_vol12.db", None, "schaff_herzog_vol12"),
    ("encyc_jewish_encyclopedia.db", "jewish_encyclopedia", "jewish_encyclopedia_vol1"),
    ("encyc_jewish_encyclopedia_vol2.db", None, "jewish_encyclopedia_vol2"),
    ("encyc_jewish_encyclopedia_vol3.db", None, "jewish_encyclopedia_vol3"),
    ("encyc_jewish_encyclopedia_vol4.db", None, "jewish_encyclopedia_vol4"),
    ("encyc_jewish_encyclopedia_vol5.db", None, "jewish_encyclopedia_vol5"),
    ("encyc_jewish_encyclopedia_vol6.db", None, "jewish_encyclopedia_vol6"),
    ("encyc_jewish_encyclopedia_vol7.db", None, "jewish_encyclopedia_vol7"),
    ("encyc_jewish_encyclopedia_vol8.db", None, "jewish_encyclopedia_vol8"),
    ("encyc_jewish_encyclopedia_vol9.db", None, "jewish_encyclopedia_vol9"),
    ("encyc_jewish_encyclopedia_vol10.db", None, "jewish_encyclopedia_vol10"),
    ("encyc_jewish_encyclopedia_vol11.db", None, "jewish_encyclopedia_vol11"),
    ("encyc_jewish_encyclopedia_vol12.db", None, "jewish_encyclopedia_vol12"),
    ("encyc_mcclintock_vol1.db", None, "mcclintock_vol1"),
    ("encyc_mcclintock_vol2.db", None, "mcclintock_vol2"),
    ("encyc_mcclintock_vol3.db", None, "mcclintock_vol3"),
    ("encyc_mcclintock_vol4.db", None, "mcclintock_vol4"),
    ("encyc_mcclintock_vol5.db", None, "mcclintock_vol5"),
    ("encyc_mcclintock.db", "mcclintock", "mcclintock_vol6"),
    ("encyc_mcclintock_vol7.db", None, "mcclintock_vol7"),
    ("encyc_mcclintock_vol8.db", None, "mcclintock_vol8"),
    ("encyc_mcclintock_vol9.db", None, "mcclintock_vol9"),
    ("encyc_mcclintock_vol10.db", None, "mcclintock_vol10"),
    ("encyc_mcclintock_supp1.db", None, "mcclintock_supp1"),
    ("encyc_mcclintock_supp2.db", None, "mcclintock_supp2"),
]

# (target source_id, term LIKE pattern) spot checks; each must hit >= 1 row.
SPOTS = [
    ("concise_cyclopedia", "Muenster"),
    ("concise_cyclopedia", "Alphonsus Maria de Liguori"),
    ("concise_cyclopedia", "Athanasian Creed"),
    ("concise_cyclopedia", "Cattle"),
    ("concise_cyclopedia", "Cavalier, Jean"),
    ("concise_cyclopedia", "Arcani, Disciplina"),
    ("schaff_herzog_vol4", "EASTERN CHURCH"),
    ("schaff_herzog_vol5", "HEROD AND HIS FAMILY"),
    ("schaff_herzog_vol8", "MURATORIAH%"),
    ("schaff_herzog_vol11", "SPAIN"),
    ("schaff_herzog_vol12", "VENATORIUS%"),
    ("schaff_herzog_vol6", "LITTLEJOHN%"),
    ("schaff_herzog_vol6", "LITHUANIA"),
    ("jewish_encyclopedia_vol1", "ALPHABET%"),
    ("jewish_encyclopedia_vol4", "CHURCH FATHERS"),
    ("jewish_encyclopedia_vol4", "MANDATORY COMMANDMENTS%"),
    ("jewish_encyclopedia_vol6", "IBN MIGAS, JOSEPH%MEIR HA-LEVI"),
    ("jewish_encyclopedia_vol6", "IBN MIGAS, MEIR"),
    ("jewish_encyclopedia_vol7", "JERUSALEM-Ancient"),
    ("jewish_encyclopedia_vol7", "JERUSALEM"),
    ("jewish_encyclopedia_vol9", "PERGAMENTER, SOLOMON%"),
    ("jewish_encyclopedia_vol9", "LIST OF PERIODICALS"),
    ("mcclintock_vol3", "EGYPT"),
    ("mcclintock_vol3", "EGYPT, Christian"),
    ("mcclintock_vol4", "John"),
    ("mcclintock_vol4", "John (VI, patriarch) of Constantinople"),
    ("mcclintock_vol4", "Idolatry"),
    ("mcclintock_vol4", "JERUSALEM"),
    ("mcclintock_vol4", "JERUSALEM, COUNCILS OF"),
    ("mcclintock_vol5", "MARRIAGE"),
    ("mcclintock_vol8", "PETER"),
    ("mcclintock_vol8", "PETER, First Epistle of"),
    ("mcclintock_vol8", "PETER, Second Epistle of"),
    ("mcclintock_vol8", "Peter Mongus"),
    ("mcclintock_vol10", "SYNAGOGUE"),
    ("mcclintock_vol10", "SYNALLAXIS"),
    ("mcclintock_vol10", "Wesley, John (2)"),
    ("mcclintock_vol10", "WESLEYAN CONFERENCE, Irish"),
    ("mcclintock_vol10", "Wesleyan Conference, Australian"),
]


def main():
    targets = [t for _, _, t in PLAN]
    assert len(targets) == len(set(targets)), "duplicate target source_id"
    assert set(targets) == set(META), (
        f"META/PLAN mismatch: {set(targets) ^ set(META)}")
    assert "schaff_herzog" not in targets, "CCEL batch must not be re-merged"
    con = sqlite3.connect(DB)
    existing = {r[0] for r in con.execute(
        "SELECT DISTINCT source_id FROM encyclopedias")}
    for t in targets:
        if t in existing:
            raise SystemExit(f"Already ingested, refusing: {t}")
    if not BACKUP.exists():
        shutil.copy2(DB, BACKUP)
        print(f"backup: {BACKUP}")
    else:
        print(f"backup already present, reusing: {BACKUP}")
    total = 0
    for fname, expect_sid, target in PLAN:
        path = FIXED / fname
        assert "/fixed/" in str(path), path
        src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = src.execute("SELECT source_id, term, text FROM rows").fetchall()
        sids = {r[0] for r in rows}
        if expect_sid is not None:
            assert sids == {expect_sid}, f"{fname}: source_ids {sids}"
        else:
            assert sids == {target}, f"{fname}: source_ids {sids}"
        src.close()
        remapped = [(target, term, text) for _, term, text in rows]
        con.executemany(
            "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
            remapped)
        title, basis = META[target]
        con.execute(
            """INSERT OR REPLACE INTO sources
               (source_id, kind, title, rights, rights_basis, version, sha256)
               VALUES (?, 'encyclopedia', ?, 'Public Domain', ?, ?, NULL)""",
            (target, title, basis, "staging fixed 2026-11-03"))
        con.execute(
            """INSERT OR REPLACE INTO encyclopedia_sources
               (source_id, title, rights, rights_basis, attribution, retrieved)
               VALUES (?, ?, 'Public Domain', ?, NULL, '2026-11-02')""",
            (target, title, basis))
        n = con.execute(
            "SELECT COUNT(*) FROM encyclopedias WHERE source_id=?",
            (target,)).fetchone()[0]
        assert n == len(rows), f"{target}: merged {n} != staging {len(rows)}"
        print(f"merged {target}: {n}")
        total += n
    con.commit()
    print(f"TOTAL encyclopedia rows added: {total}")
    print("integrity:", con.execute("PRAGMA integrity_check").fetchone()[0])
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    for sid, pat in SPOTS:
        r = con.execute(
            "SELECT term FROM encyclopedias WHERE source_id=? AND term LIKE ? LIMIT 1",
            (sid, pat)).fetchone()
        print(f"spot {sid} / {pat}: {'FOUND ' + r[0] if r else 'MISSING'}")
        assert r, f"spot lookup failed: {sid} / {pat}"
    con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
