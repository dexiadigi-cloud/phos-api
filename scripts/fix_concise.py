#!/usr/bin/env python3
"""Fix Concise Cyclopedia staging copy (fixed/ only, never originals).

Fixes (all verified 2026-11-02 against HathiTrust page views + raw scans):
 1. Mozley 972-char row: mis-slice (Mozley head + partial Mozley body, then
    a Muenster-article tail). Split it: Mozley portion dropped as duplicate
    of the 7,084-char row; Muenster tail preserved verbatim as its own row
    under the inferred head "Muenster" (content: 1535 Anabaptist Muenster,
    "See Anabaptists", Theleman citation). Head is inferred, body verbatim;
    see report.
 2. Alphonsus Maria de Liguori: "See Li-" completed to "See Liguori."
 3. Athanasian Creed: new row from the verified 1895 raw opening only.
    The article body is absent from both the 1895 and 1890 OCR (column
    loss); the row is a partial stub, flagged as a gap in the report.
 4. Cattle: new row, verbatim from 1895 raw.
 5. Cavalier, Jean: new row, 1895 raw opening + continuation from the
    Scranton vari scan (same work, different digitization); splice
    documented in the report.
 6. Arcani, Disciplina: new row, verbatim from 1895 raw.
"""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "staging" / "fixed" / "encyc_concise_cyclopedia.db"
SID = "concise_cyclopedia"

CATTLE = (
    "Cattle, as a scriptural term, includes the tame quadrupeds used for "
    "domestic purposes as oxen, horses, camels, goats, etc. "
    "(Gen. xiii. 2; Num. xx. 19; Job. i. 3.) Cattle formed a large part "
    "of the wealth of the Hebrews."
)

CAVALIER = (
    "Cavalier (ka-va-le-a), Jean, the leader of the Camisards; b. at "
    "Ribaute, Languedoc, France, Nov. 28, 1681; d. at Chelsea, London, "
    "May 17, 1740. An ardent Protestant, he espoused the cause of the "
    "Camisards in their uprising in the Cevennes, 1702, and was remarkably "
    "successful in repelling the forces sent against them, until, "
    "overwhelmed by superior numbers, he was defeated near Nages, "
    "April 16, 1704. He served under the Duke of Savoy, 1704-09; was with "
    "the French colony at Portarlington, Ireland, 1709-27; came to England "
    "and was made brigadier-general, 1735; lieutenant-governor of Jersey, "
    "1738; major-general, 1739."
)

ARCANI = (
    'Arcani, Disciplina, "a term applied to the practice, general in the '
    "ancient Church, of excluding all the uninitiated from certain parts "
    "of the divine service, and maintaining a studied reticence, when "
    "speaking in public, about certain sacred objects and proceedings. "
    "The reason for this practice was simply that Christianity was an "
    "'unrecognized religion,' and, as such, exposed to the fury and "
    "persecutions of the pagans. When these circumstances changed, the "
    'practice itself disappeared." \u2014 Zezschwitz. See his art. in '
    'Schaff-Herzog: Amrj.; also art. "Disciplina Arcani" in Smith and '
    "Cheetham: Dictionary Christian Antiquities."
)

CREED_STUB = (
    "Athanasian Creed, the name given to that summary of belief, "
    "respecting the Persons of the Trinity, which embodies"
)


def main():
    con = sqlite3.connect(DB)
    n0 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    log = []

    # 1. Mozley split
    rows = con.execute(
        "SELECT rowid, text FROM rows "
        "WHERE term='Mozley, James Bowling, D. D.' ORDER BY length(text)"
    ).fetchall()
    assert len(rows) == 2, f"expected 2 Mozley rows, got {len(rows)}"
    (short_id, short_text), (long_id, long_text) = rows
    assert len(short_text) == 972, len(short_text)
    assert len(long_text) == 7084, len(long_text)
    marker = "the army at his disposal"
    idx = short_text.find(marker)
    assert idx > 0, "Muenster tail marker not found in short Mozley row"
    tail = short_text[idx:]
    assert "Anabaptists" in tail and "1535" in tail, "tail is not Muenster"
    con.execute("DELETE FROM rows WHERE rowid=?", (short_id,))
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        (SID, "Muenster", tail),
    )
    log.append(f"Mozley: dropped 972-char mis-slice; Muenster tail "
               f"({len(tail)} chars) preserved as its own row")

    # 2. Alphonsus completion
    cur = con.execute(
        "UPDATE rows SET text=? WHERE term='Alphonsus Maria de Liguori'",
        ("Alphonsus Maria de Liguori. See Liguori.",),
    )
    assert cur.rowcount == 1
    log.append("Alphonsus: 'See Li-' completed to 'See Liguori.'")

    # 3-6. New rows
    for term, text in (
        ("Athanasian Creed", CREED_STUB),
        ("Cattle", CATTLE),
        ("Cavalier, Jean", CAVALIER),
        ("Arcani, Disciplina", ARCANI),
    ):
        assert con.execute(
            "SELECT COUNT(*) FROM rows WHERE term=?", (term,)
        ).fetchone()[0] == 0, f"row already exists: {term}"
        con.execute(
            "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
            (SID, term, text),
        )
        log.append(f"added {term} ({len(text)} chars)")

    con.commit()
    n1 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    con.execute("PRAGMA integrity_check").fetchone()
    print(f"concise before={n0} after={n1}")
    for line in log:
        print("  " + line)
    # Verify new rows readable
    for term in ("Athanasian Creed", "Cattle", "Cavalier, Jean",
                 "Arcani, Disciplina", "Muenster"):
        r = con.execute(
            "SELECT substr(text,1,60) FROM rows WHERE term=?", (term,)
        ).fetchone()
        assert r, f"missing after fix: {term}"
        print(f"  spot {term}: {r[0]}")
    con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
