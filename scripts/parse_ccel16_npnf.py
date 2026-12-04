#!/usr/bin/env python3
"""Parse the Nicene and Post-Nicene Fathers (English, Series I and II,
28 vols., 1886-1900) from CCEL plain text into a staging DB with the
`fathers` table.

One row per work/chapter/section as the text is structured
(e.g. "City of God, Book I, Chapter 1"). Volume in the volume column
("NPNF Series I, Vol. II"), work + section heading in the title
column. Front matter (title pages, Contents lists, indexes, volume
prefaces, Introductory Essays/Notes, Prolegomena, editor/translator
prefaces, Elucidations, General Notes) and CCEL chrome (nav lines,
footer) are excluded. Footnote blocks are appended to the section they
annotate.

NPNF Series I Vol. II is the FULL English City of God (not Latin-only).
See npnf-fathers/MANIFEST.md.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ccel16_common import RAW_ROOT, STAGING, VolumeParser, write_db  # noqa: E402

SOURCE_ID = "npnf"
SOURCE_TITLE = ("The Nicene and Post-Nicene Fathers, English, Series I and II "
                "(28 vols., 1886-1900)")
RIGHTS_BASIS = ("PD by age; CCEL plain-text source, \"Rights: Public Domain\" "
                "in all 28 headers, credit CCEL + source link, text only "
                "(no CCEL introductions/cover art); NPNF I Vol. II is the "
                "full English City of God.")
TRADITION_LABEL = "Early Church (Nicene and post-Nicene Fathers)"
OUT = STAGING / "ccel16_npnf.db"
LOG = STAGING / "ccel16_npnf.log"

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
         "XI", "XII", "XIII", "XIV"]
FILES = ([(f"npnf1-{i:02d}.txt", f"NPNF Series I, Vol. {ROMAN[i - 1]}")
          for i in range(1, 15)] +
         [(f"npnf2-{i:02d}.txt", f"NPNF Series II, Vol. {ROMAN[i - 1]}")
          for i in range(1, 15)])


def main():
    raw = RAW_ROOT / "npnf-fathers"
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
    n = write_db(OUT, SOURCE_ID, SOURCE_TITLE, RIGHTS_BASIS,
                 TRADITION_LABEL, all_rows)
    print(f"WROTE {OUT} : {n} rows")
    LOG.write_text("\n".join(log_lines) + "\n")
    print(f"LOG {LOG}")


if __name__ == "__main__":
    main()
