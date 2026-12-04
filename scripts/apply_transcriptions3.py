"""Apply final HathiTrust transcription (2026-11-02) to study.db.

Backup first, then:
1. Add the full Jochanan Ben-Zachai article (MC vol IV pp. 938-939,
   print-verified; page-break sentence joined: "He died about A.D. 70.").
2. Drop the mashed MC vol IV "Jerusalem" row, now fully placed: its
   JO'BAB entry 5 is in the Jo'bab row, its Gischala See-row is its own
   row, and its Ben-Zachai closing passage is in the Ben-Zachai article
   added here.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DB = DATA / "study.db"
BACKUP = DATA / "study.db.bak-encyc-transcribe3-20261102"

BEN_ZACHAI = (
    "Jochanan Ben-Zachai, a Jewish rabbi of some note, and contemporary "
    "of the celebrated Gamaliel II, whom he succeeded in the patriarchal "
    "dignity, was born about B.C. 50. But little is known of his personal "
    "history. He is said to have been a decided peace man, and to have "
    "greatly discouraged any revolutionary efforts of his suffering "
    "countrymen. This may account for the esteem in which he was held at "
    "the court of Vespasian, who was always found ready to oblige his "
    "Jewish friend. Jochanan Ben-Zachai is regarded as the restorer of "
    "Jewish learning and scholastic habits after the destruction of the "
    "Temple, by the founding of a school at Jabneh, and a new sanhedrim, "
    "of which he was the first president, thus presenting to the "
    "unfortunate and dispersed race another centre in place of the "
    "lately-destroyed capital. How long he served his people at Jabneh is "
    "not well known: Grätz inclines to put it at about ten years (comp. "
    "Frankel, Monatsschrift [1852, p. 201 sq.]). He died about A.D. 70. "
    "For details, see Grätz, Gesch. der Juden, iv, ch. i; Basnage, Hist. "
    "des Juifs, v, 15 sq.; ix, 95 sq. (J. H. W.)"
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

    assert get("Jochanan Ben-Zachai", "mcclintock_vol4") is None
    cur.execute(
        "INSERT INTO encyclopedias (source_id, term, text) VALUES (?, ?, ?)",
        ("mcclintock_vol4", "Jochanan Ben-Zachai", BEN_ZACHAI),
    )
    print(f"Jochanan Ben-Zachai added ({len(BEN_ZACHAI)} chars)")

    mash = get("Jerusalem", "mcclintock_vol4")
    assert mash and len(mash[1]) == 296, f"unexpected mash row: {mash}"
    cur.execute("DELETE FROM encyclopedias WHERE id = ?", (mash[0],))
    print("Mashed Jerusalem row dropped (all three parts now placed)")

    con.commit()
    total = cur.execute("SELECT COUNT(*) FROM encyclopedias").fetchone()[0]
    integ = cur.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"total: {total}, integrity: {integ}")
    assert integ == "ok"
    # Final spot checks.
    for term, source in [
        ("Jochanan Ben-Zachai", "mcclintock_vol4"),
        ("Jochanan of Gischala", "mcclintock_vol4"),
        ("EDDY, MARY BAKER", "schaff_herzog_vol12"),
        ("Athenagoras", "concise_cyclopedia"),
        ("AMERICAN WALDENSIAN AID SOCIETY", "schaff_herzog_vol12"),
        ("YEAR, THE CHURCH", "schaff_herzog_vol12"),
    ]:
        row = get(term, source)
        assert row, f"missing {term} ({source})"
        print(f"OK {term} ({source}): {len(row[1])} chars")
    for term, source in [
        ("Jerusalem", "mcclintock_vol4"),
        ("IMS", "schaff_herzog_vol12"),
        ("ISST", "schaff_herzog_vol7"),
        ("IWM", "schaff_herzog_vol8"),
        ("*HE CHURCH", "schaff_herzog_vol12"),
    ]:
        assert get(term, source) is None, f"stale row remains: {term}"
    print("All fragment rows gone; all placed rows present.")
    con.close()


if __name__ == "__main__":
    main()
