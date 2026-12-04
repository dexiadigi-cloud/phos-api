"""Add tradition labels to the Phos `sources` table (2026-11-02).

Labels researched Nov 2, 2026; full write-up at
~/workspace/scripture-desk/PHOS-RESOURCES-DENOMINATIONS.md.
One source of truth: the `sources` table only. The dictionary and
encyclopedia API functions LEFT JOIN this table for labels, so those
tables are NOT duplicated here.

Sensitivity values: general, opt-in, context-only, secular.
- opt-in: Catholic devotionals, Anglican liturgy. Offered only when
  the user's setting or a per-pack toggle asks for them.
- context-only: Jewish Encyclopedia. Leader background as labeled
  Jewish scholarship, never a devotional voice, never doctrine.
- secular: Webster 1913. Vocabulary tool only, never doctrinal.
"""
import shutil
import sqlite3
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DB = DATA / "study.db"
BACKUP = DATA / "study.db.bak-tradition-labels-20261102"

GENERAL = "general"


def label(tradition, tradition_label, sensitivity=GENERAL):
    return (tradition, tradition_label, sensitivity)


LABELS = {
    # Commentaries
    "gill": label("baptist", "Baptist (Particular)"),
    "clarke": label("methodist", "Methodist (Wesleyan-Arminian)"),
    "barnes_nt": label("presbyterian", "Presbyterian (New School)"),
    "keil_delitzsch": label("lutheran", "Lutheran (confessional)"),
    "matthew_henry": label("presbyterian", "Presbyterian (English nonconformist)"),
    "calvin": label("reformed", "Reformed (Genevan)"),
    "jfb": label("reformed", "Interdenominational Reformed (Presbyterian + Anglican)"),
    "treasury_of_david": label("baptist", "Baptist (Particular, Spurgeon)"),
    # Cross-references
    "tsk": label("non-denominational", "Non-denominational evangelical reference"),
    # Devotionals
    "spurgeon": label("baptist", "Baptist (Particular, Spurgeon)"),
    "daily_light": label("non-denominational", "Scripture-only, no doctrinal content"),
    "my_utmost": label("evangelical", "Evangelical, interdenominational"),
    "practice_presence": label("catholic", "Roman Catholic (Carmelite)", "opt-in"),
    "imitation_christ": label("catholic", "Roman Catholic (Devotio Moderna)", "opt-in"),
    # Dictionaries
    "easton": label("presbyterian", "Presbyterian (Scottish)"),
    "isbe": label("evangelical", "Evangelical, interdenominational (ed. James Orr)"),
    "naves": label("methodist", "Methodist"),
    "torrey": label("evangelical", "Evangelical, non-denominational"),
    "smith": label("non-denominational", "Non-denominational reference"),
    "hitchcock": label("congregational", "Congregational (New England)"),
    "webster1913": label("secular", "General English, not theological", "secular"),
    # Encyclopedias (per-volume rows inherit the work label)
    "concise_cyclopedia": label("congregational", "Congregational, ecumenical"),
    # Interlinear
    "step_tagnt": label("evangelical", "Academic, evangelical (STEPBible / Tyndale House)"),
    "step_tahot": label("evangelical", "Academic, evangelical (STEPBible / Tyndale House)"),
    # Lexicon (linguistic tools: available in every preset)
    "strongs": label("non-denominational", "Linguistic tool (author: Methodist)"),
    "bdb": label("non-denominational", "Academic lexicon (authors: Presbyterian + Anglican)"),
    "step_tbesg": label("non-denominational", "Academic lexicon (STEPBible)"),
    "step_tbesh": label("non-denominational", "Academic lexicon (STEPBible)"),
    "step_tflsj": label("non-denominational", "Academic lexicon (STEPBible)"),
    "step_tflsjx": label("non-denominational", "Academic lexicon (STEPBible)"),
    # Liturgy
    "bcp1662": label("anglican", "Anglican", "opt-in"),
    "bcp1928": label("anglican", "Anglican", "opt-in"),
}

for n in range(1, 13):
    LABELS[f"jewish_encyclopedia_vol{n}"] = label(
        "jewish", "Jewish scholarship", "context-only"
    )
for n in range(1, 11):
    LABELS[f"mcclintock_vol{n}"] = label("methodist", "Methodist")
LABELS["mcclintock_supp1"] = label("methodist", "Methodist")
LABELS["mcclintock_supp2"] = label("methodist", "Methodist")
LABELS["schaff_herzog"] = label("reformed", "Reformed")
for n in (3, 4, 5, 6, 7, 8, 10, 11, 12):
    LABELS[f"schaff_herzog_vol{n}"] = label("reformed", "Reformed")


def main() -> None:
    if BACKUP.exists():
        print("backup already exists, refusing to run twice")
        sys.exit(1)
    shutil.copyfile(DB, BACKUP)
    print(f"backup: {BACKUP} ({BACKUP.stat().st_size} bytes)")
    con = sqlite3.connect(DB)
    cur = con.cursor()

    cols = {r[1] for r in cur.execute("PRAGMA table_info(sources)")}
    for col in ("tradition", "tradition_label", "sensitivity"):
        if col in cols:
            print(f"column {col} already exists, refusing to run twice")
            sys.exit(1)
    cur.execute("ALTER TABLE sources ADD COLUMN tradition TEXT")
    cur.execute("ALTER TABLE sources ADD COLUMN tradition_label TEXT")
    cur.execute("ALTER TABLE sources ADD COLUMN sensitivity TEXT")

    present = {r[0] for r in cur.execute("SELECT source_id FROM sources")}
    missing = present - set(LABELS)
    extra = set(LABELS) - present
    assert not missing, f"unlabeled sources in DB: {sorted(missing)}"
    assert not extra, f"labels with no DB row: {sorted(extra)}"
    print(f"labeling {len(LABELS)} sources (DB rows: {len(present)})")

    for sid, (tradition, tradition_label, sensitivity) in LABELS.items():
        cur.execute(
            "UPDATE sources SET tradition = ?, tradition_label = ?, "
            "sensitivity = ? WHERE source_id = ?",
            (tradition, tradition_label, sensitivity, sid),
        )
    unlabeled = cur.execute(
        "SELECT COUNT(*) FROM sources WHERE tradition IS NULL"
    ).fetchone()[0]
    assert unlabeled == 0, f"{unlabeled} rows still unlabeled"
    con.commit()
    integ = cur.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"unlabeled: {unlabeled}, integrity: {integ}")
    assert integ == "ok"
    for row in cur.execute(
        "SELECT source_id, tradition, sensitivity FROM sources "
        "WHERE source_id IN ('gill', 'hitchcock', 'practice_presence', "
        "'jewish_encyclopedia_vol1', 'webster1913', 'bcp1662') ORDER BY source_id"
    ):
        print(row)
    con.close()


if __name__ == "__main__":
    main()
