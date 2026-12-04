#!/usr/bin/env python3
"""Parse the Ante-Nicene Fathers (English, 10 vols., 1885-1886) from CCEL
plain text into a staging DB with the `fathers` table.

One row per work/chapter/section as the text is structured
(e.g. "City of God" is NPNF; here e.g. "The First Epistle of Clement
to the Corinthians, Chapter I"). Volume in the volume column
("ANF Vol. I" .. "ANF Vol. IX"), work + section heading in the title
column. Front matter (title pages, Contents lists, indexes, volume
prefaces, Introductory Notices/Notes, editor/translator prefaces,
Elucidations, General Notes) and CCEL chrome (nav lines, footer) are
excluded. Footnote blocks are appended to the section they annotate.

ANF Vol. X is index only (28 KB, CCEL "[not reproduced]") -- an index,
not Fathers text -- and is skipped entirely; no content is lost.
See anf-fathers/MANIFEST.md.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccel16_common import RAW_ROOT, STAGING, VolumeParser, write_db  # noqa: E402

SOURCE_ID = "anf"
SOURCE_TITLE = "The Ante-Nicene Fathers, English (10 vols., 1885-1886)"
RIGHTS_BASIS = ("PD by age; CCEL plain-text source, \"Rights: Public Domain\" "
                "in every file header, credit CCEL + source link, text only "
                "(no CCEL introductions/cover art); Vol. X is index only "
                "and was not ingested.")
TRADITION_LABEL = "Early Church (ante-Nicene Fathers)"
OUT = STAGING / "ccel16_anf.db"
LOG = STAGING / "ccel16_anf.log"

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]
FILES = [(f"anf0{i}.txt", f"ANF Vol. {ROMAN[i - 1]}") for i in range(1, 10)]


def main():
    raw = RAW_ROOT / "anf-fathers"
    all_rows = []
    log_lines = []
    for fname, volume in FILES:
        p = VolumeParser(fname, volume, SOURCE_ID)
        rows = p.parse_file(raw / fname)
        print(f"{volume}: {len(rows)} rows (dropped: {dict(p.dropped)})")
        for _, _, t, _ in rows[:3]:
            print(f"    first: {t}")
        for _, _, t, _ in rows[-2:]:
            print(f"    last: {t}")
        log_lines.append(f"{volume} ({fname}): {len(rows)} rows; "
                         f"dropped {dict(p.dropped)}")
        log_lines.extend(p.log)
        all_rows.extend(rows)
    # anf10.txt is index only (CCEL "[not reproduced]"); never read.
    assert (raw / "anf10.txt").stat().st_size < 30000, "anf10 unexpectedly large"
    n = write_db(OUT, SOURCE_ID, SOURCE_TITLE, RIGHTS_BASIS,
                 TRADITION_LABEL, all_rows)
    print(f"WROTE {OUT} : {n} rows")
    LOG.write_text("\n".join(log_lines) + "\n")
    print(f"LOG {LOG}")


if __name__ == "__main__":
    main()
