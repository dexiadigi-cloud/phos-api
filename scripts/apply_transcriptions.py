"""Apply HathiTrust-verified transcriptions (2026-11-02) to study.db.

Backup first, then:
1. Add Athenagoras (Concise, 1902 p. 68, complete). Creed row already holds
   the exact printed sentence (print itself truncates mid-sentence), so the
   Creed row is left unchanged and the print-defect gap is closed as proven.
2. Add AMERICAN WALDENSIAN AID SOCIETY (SH vol XII appendix p. 549).
3. Complete MOON bibliography (SH vol VII) with the print-verified
   continuation from Kuenen onward; drop the ISST duplicate tail row.
4. Complete PATRONAGE bibliography (SH vol VIII) with the print-verified
   ending; drop the IWM duplicate tail row.
5. Re-head *HE CHURCH to YEAR, THE CHURCH (Michigan vol XII copy proves
   the full head) and fix its See text.
IMS is NOT touched here: it awaits the full EDDY article transcription.
Jerusalem tail (MC vol IV) is NOT touched here: it awaits the print-page
identification retry.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DB = DATA / "study.db"
BACKUP = DATA / "study.db.bak-encyc-transcribe-20261102"

ATHENAGORAS = (
    "Athenagoras, an early Christian philosopher and apologist. Little is "
    "known of his life but by tradition. Two of his works are still in "
    "existence. His Apology, addressed to the Emperors Marcus Aurelius and "
    "Lucius Aurelius Commodus, is placed in the period between 176 and 178. "
    "He also wrote a Treatise on the Resurrection."
)

WALDENSIAN = (
    "AMERICAN WALDENSIAN AID SOCIETY: This organization, having its "
    "headquarters at 213 West Seventy-sixth Street, New York City, was "
    "incorporated under the laws of the State of New York May, 1906, "
    '"To collect funds and apply the same to the aid of the Waldensian '
    "Church in Italy and elsewhere, in its evangelistic, institutional, and "
    "educational work,... and to arouse and maintain interest throughout "
    "the United States in the work of said Church and otherwise to aid the "
    'said Waldensian Church." It is governed by a board of twenty-four '
    "directors, twelve of whom are chosen from New York City and vicinity "
    "and twelve from the various sections where branches are located.\n\n"
    "The organization has now twenty-five branch societies in the various "
    "cities of the United States and Canada, affiliated with it, and "
    "twenty-two circles throughout the country, which are aiding in the "
    "work and will become legalized branches of the national organization.\n\n"
    "The funds raised by the society pay the salaries of many of the "
    "Protestant pastors in Italy and aid in the construction of churches "
    "and schoolhouses. The primary training of the Italian in the ways and "
    "customs of this country has a very beneficial influence on the Italian "
    "immigrants coming to our shores. Through the Waldenses about 100 "
    "Protestant Italian churches have been founded in America. The American "
    "Waldensian Aid Society is helping to support this reflex mission, and "
    "a bureau to care for the religious welfare of the incoming and "
    "outgoing Italian Protestants is now in contemplation as a department "
    "of this organization.\n\n"
    "In Great Britain there is a similar organization with like purposes, "
    "which publishes as its organ A Voice from Italy, a periodical under "
    "the editorship of Rev. James Gibson."
)

MOON_CONTINUATION = (
    "A. Kuenen, De Godsdienst van Israel, Haarlem, 1889, Eng. transl., "
    "The Religion of Israel, London, 1897; P. de Lagarde, in GGA, xxxv "
    "(1889), 46; P. Jensen, Die Kosmologie der Babylonier, pp. 101-108, "
    "Strasburg, 1890; W. H. Roscher, Ueber Selene und Verwandtes, Leipsic, "
    "1890; E. Sachau, in Sitzungsberichte der Berliner Akademie, 1895, pp. "
    "119-122; F. X. Kugler, Die babylonische Mondrechnung, Freiburg, 1900; "
    "E. Maass, Die Tagesgötter in Rom und den Provinzen, Berlin, 1902; "
    "W. St. C. Boscawen, First of Empires, pp. 31, 80-81, 306, London, 1906; "
    "J. G. Frazer, Adonis, Attis, Osiris, pp. 295 sqq., London, 1906 (for "
    "ethnic notions regarding the moon); Schrader, KAT, pp. 361-367; "
    "Benzinger, Archäologie, passim; Nowack, Archäologie, ii. 138-144; DB, "
    "iii. 433-435, 521-523; EB, iii. 3192-97, 3401-04; JE, viii. 678-679, ix. "
    "243-244."
)

PATRONAGE_ENDING = (
    " KL, ix. 1620-29; Hauck, KD, iv. 29 sqq. A large literature is "
    "indicated in Hauck-Herzog, RE, xv. 13-14."
)


def main() -> None:
    if BACKUP.exists():
        print("backup already exists, refusing to run twice")
        sys.exit(1)
    shutil.copyfile(DB, BACKUP)
    print(f"backup: {BACKUP} ({BACKUP.stat().st_size} bytes)")
    con = sqlite3.connect(DB)
    cur = con.cursor()

    def get(term, source=None):
        q = "SELECT id, text FROM encyclopedias WHERE term = ?"
        args = [term]
        if source:
            q += " AND source_id = ?"
            args.append(source)
        row = cur.execute(q, args).fetchone()
        return row

    # 0. Creed already exact as printed; assert, do not touch.
    creed = get("Athanasian Creed", "concise_cyclopedia")
    assert creed and creed[1].endswith("which embodies"), creed
    print(f"Creed verified as-printed, {len(creed[1])} chars, untouched")

    # 1. Athenagoras add (refuse if present).
    assert get("Athenagoras", "concise_cyclopedia") is None
    cur.execute(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        ("concise_cyclopedia", "Athenagoras", ATHENAGORAS),
    )
    print(f"Athenagoras added, {len(ATHENAGORAS)} chars")

    # 2. Waldensian Aid add (refuse if present).
    assert get("AMERICAN WALDENSIAN AID SOCIETY", "schaff_herzog_vol12") is None
    cur.execute(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol12", "AMERICAN WALDENSIAN AID SOCIETY", WALDENSIAN),
    )
    print(f"Waldensian Aid added, {len(WALDENSIAN)} chars")

    # 3. MOON completion + ISST drop.
    moon = get("MOON, HEBREW CONCEPTIONS OF THE")
    assert moon and "Kuenen" not in moon[1], "MOON already has Kuenen"
    cur.execute(
        "UPDATE encyclopedias SET text = text || ? WHERE id = ?",
        ("\n\n" + MOON_CONTINUATION, moon[0]),
    )
    isst = get("ISST", "schaff_herzog_vol7")
    assert isst, "ISST row missing"
    cur.execute("DELETE FROM encyclopedias WHERE id = ?", (isst[0],))
    print(f"MOON completed ({len(moon[1])} -> {len(moon[1]) + len(MOON_CONTINUATION) + 2}); ISST dropped")

    # 4. PATRONAGE completion + IWM drop.
    patr = get("PATRONAGE")
    assert patr and "Hauck, KD" not in patr[1], "PATRONAGE already has Hauck"
    cur.execute(
        "UPDATE encyclopedias SET text = text || ? WHERE id = ?",
        (PATRONAGE_ENDING, patr[0]),
    )
    iwm = get("IWM", "schaff_herzog_vol8")
    assert iwm, "IWM row missing"
    cur.execute("DELETE FROM encyclopedias WHERE id = ?", (iwm[0],))
    print(f"PATRONAGE completed; IWM dropped")

    # 5. *HE CHURCH re-head + text fix.
    he = get("*HE CHURCH", "schaff_herzog_vol12")
    assert he, "*HE CHURCH row missing"
    cur.execute(
        "UPDATE encyclopedias SET term = ?, text = ? WHERE id = ?",
        ("YEAR, THE CHURCH", "See CHURCH YEAR.", he[0]),
    )
    print("YEAR, THE CHURCH re-headed")

    con.commit()
    total = cur.execute("SELECT COUNT(*) FROM encyclopedias").fetchone()[0]
    integ = cur.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"total: {total}, integrity: {integ}")
    assert integ == "ok"
    con.close()


if __name__ == "__main__":
    main()
