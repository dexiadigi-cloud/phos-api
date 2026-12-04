"""Apply second HathiTrust transcription round (2026-11-02) to study.db.

Backup first, then:
1. Append JO'BAB entry 5 (print-verified, MC vol IV p. 938) to the Jo'bab
   row, which currently ends at entry 3.
2. Add the Jochanan of Gischala See-row (MC vol IV p. 939).
3. Add the full EDDY, MARY BAKER article (SH vol XII appendix pp. 550-551,
   print-verified) and drop the IMS duplicate tail row, whose Wilbur line
   is now correctly represented in the EDDY bibliography.
The mashed MC vol IV "Jerusalem" row (JO'BAB entry 5 + Ben-Zachai closing
+ Gischala See-row) is KEPT until the full Ben-Zachai article lands: entry
5 goes to Jo'bab (step 1) and the See-row is added (step 2), but dropping
the mash now would delete the verified Ben-Zachai closing passage from
the database before its article exists.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DB = DATA / "study.db"
BACKUP = DATA / "study.db.bak-encyc-transcribe2-20261102"

JOBAB_ENTRY5 = (
    '\n\n5. One of the "sons" of Elpaal, a chief of Benjamin, at Jerusalem '
    "(1 Chron. viii, 18), B.C. probably cir. 588."
)

GISCHALA_SEE = "Jochanan of Gischala. See John of Gischala."

EDDY = (
    "EDDY, MARY BAKER: Discoverer and founder of Christian Science (see "
    "SCIENCE, CHRISTIAN); b. at Bow, N. H., July 16, 1821; d. at Newton, "
    "Mass., Dec. 3, 1910. Her parents were Mark and Abigail Ambrose Baker, "
    "and she numbered among her ancestors a member of the Provincial "
    "Congress and soldiers in the War of the Revolution. She was educated "
    "at an academy at Tilton, N. H., and by private tutors, among whom was "
    "her brother, Albert Baker, a graduate of Dartmouth and a member of "
    "the New Hampshire legislature. As a young woman, Mrs. Eddy was "
    "delicate and markedly individual. During her middle life she was a "
    "confirmed invalid, until the healing incident occurred which ushered "
    "her to the threshold of Christian Science. In 1843 she married Major "
    "George W. Glover, a contractor, of Charleston, S. C., and removed "
    "with him to that city, where she was left a widow in June, 1844. She "
    "returned to New Hampshire, where her only child, George Washington "
    "Glover, was born. In 1853 she married Daniel Patterson, from whom "
    "she was divorced in 1873, on the ground of desertion. In her search "
    "for health Mrs. Eddy went in 1863 to Portland, Me., to consult P. P. "
    "Quimby, a magnetic healer. Mrs. Eddy was temporarily benefited, but "
    "later had a relapse. In 1866 she recovered from an accident, which "
    "was the immediate cause of her discovery of Christian Science. A fall "
    "on the ice resulted in severe internal injuries. In her extremity "
    "Mrs. Eddy turned to her Bible and was healed. In 1877 she married "
    "Dr. Asa G. Eddy, one of her early students in Christian Science, who "
    "died in 1882. The text-book of Christian Science, Science and Health "
    "with Key to the Scriptures, was published by Mrs. Eddy at Boston in "
    "1875. In 1881 Mrs. Eddy chartered the Massachusetts Metaphysical "
    "College in Boston. The charter for the First Christian Science Church "
    "was obtained in June, 1879; and in that year Mrs. Eddy was called to "
    "become its pastor. Mrs. Eddy founded, and for a long time edited, "
    "The Christian Science Journal, a monthly magazine. Mrs. Eddy's "
    "principal works are: People's Idea of God (1886); Christian Healing "
    "(1886); Unity of Good (1887); Retrospection and Introspection "
    "(1891); No and Yes (1891); Christ and Christmas (1893); Pulpit and "
    "Press (1895); Church Manual (1895); Miscellaneous Writings (1897); "
    "Christian Science versus Pantheism (1898); and Message to the Mother "
    "Church (1900-02). EUGENE R. Cox.\n\n"
    "BIBLIOGRAPHY: A. Brisbane, Mary Baker G. Eddy, Boston, 1908; Sybil "
    "Wilbur, Life of Mary Baker Eddy, New York, 1908."
)


def main() -> None:
    if BACKUP.exists():
        print("backup already exists, refusing to run twice")
        sys.exit(1)
    shutil.copyfile(DB, BACKUP)
    print(f"backup: {BACKUP} ({BACKUP.stat().st_size} bytes)")
    con = sqlite3.connect(DB)
    cur = con.cursor()

    def get(term, source):
        return cur.execute(
            "SELECT id, text FROM encyclopedias WHERE term = ? AND source_id = ?",
            (term, source),
        ).fetchone()

    # 1. Jo'bab entry 5.
    jobab = get("Jo'bab", "mcclintock_vol4")
    assert jobab and "Elpaal" not in jobab[1], "Jo'bab already has entry 5"
    cur.execute(
        "UPDATE encyclopedias SET text = text || ? WHERE id = ?",
        (JOBAB_ENTRY5, jobab[0]),
    )
    print(f"Jo'bab entry 5 appended ({len(jobab[1])} -> {len(jobab[1]) + len(JOBAB_ENTRY5)})")

    # 2. Gischala See-row.
    assert get("Jochanan of Gischala", "mcclintock_vol4") is None
    cur.execute(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        ("mcclintock_vol4", "Jochanan of Gischala", GISCHALA_SEE),
    )
    print("Jochanan of Gischala See-row added")

    # 3. EDDY add + IMS drop.
    assert get("EDDY, MARY BAKER", "schaff_herzog_vol12") is None
    cur.execute(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        ("schaff_herzog_vol12", "EDDY, MARY BAKER", EDDY),
    )
    ims = get("IMS", "schaff_herzog_vol12")
    assert ims, "IMS row missing"
    cur.execute("DELETE FROM encyclopedias WHERE id = ?", (ims[0],))
    print(f"EDDY, MARY BAKER added ({len(EDDY)} chars); IMS dropped")

    # 4. The mashed Jerusalem row is KEPT for now, not dropped: two of its
    # three parts are placed above, but its Ben-Zachai closing passage
    # ("He died about A.D. 70...") must not be lost before the full
    # Ben-Zachai article lands. It will be dropped once that article,
    # which ends with the same closing passage, is added.
    mash = get("Jerusalem", "mcclintock_vol4")
    assert mash and len(mash[1]) == 296, f"unexpected mash row: {mash}"
    print("Mashed Jerusalem row KEPT pending Ben-Zachai article (296 chars)")

    con.commit()
    total = cur.execute("SELECT COUNT(*) FROM encyclopedias").fetchone()[0]
    integ = cur.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"total: {total}, integrity: {integ}")
    assert integ == "ok"
    con.close()


if __name__ == "__main__":
    main()
