#!/usr/bin/env python3
"""Eye-verified corrections to the Abbott-Smith Greek merge (Nov 18, 2026).

Found during merge verification: the full-run DP alignment paired two
segments with the WRONG old rows (the segment belonged to the following
entry, whose headword line the segmenter had missed), and the re-parse
§3.4 gave one recovered row the following entry's headword.

  id 141671 'Seiypa'    : mapping said δειγματίζω (stolen segment);
                          true headword δεῖγμα — scan PDF p. 119
                          (printed p. 99): "*δεῖγμα, -τος, τό
                          (< δείκνυμι); 1. (cl.) a thing shown, a specimen."
  id 144986 'oup-pwvéw' : mapping said συμφωνία (stolen segment);
                          true headword συμ-φωνέω — scan PDF p. 443
                          (printed p. 423): "συμ-φωνέω, -ῶ, [in LXX:
                          Ge 14³ ...] 1. prop., to agree in sound,
                          be in harmony."
  id 146279 'cup-pdvysts': re-parse §3.4 said συμφωνία; true headword
                          συμ-φώνησις — djvu line "-εως, ἡ
                          (< συμφωνέω), concord, agreement: seq. πρός"
                          matches the scan's συμφωνησις entry (p. 423),
                          not the συμφωνία entry that follows it.
  id 144987 'cundevin'  : was NULL (its segment συμφωνία was the one
                          stolen by oup-pwvéw); true headword συμφωνία
                          — scan p. 423: "συμφωνία, -ας, ἡ (< σύμφωνος),
                          [in LXX: Da LXX TH 3⁵,¹⁵, ..."

Net effect on the merge counts: old rows filled 3,833 -> 3,834,
total with Greek 4,458 -> 4,459, NULL 1,298 -> 1,297. Total rows
unchanged (5,756). Idempotent: asserts the pre-fix values first and
refuses to run twice.
"""
import sqlite3
import sys
import unicodedata
from pathlib import Path

BASE = Path.home() / "workspace/scripture-desk"
LIVE = BASE / "data/study.db"


def norm(s: str) -> str:
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn").lower().replace("ς", "σ")


FIXES = [
    (141671, "Seiypa", "δειγματίζω", "δεῖγμα", "corrected"),
    (144986, "oup-pwvéw", "συμφωνία", "συμ-φωνέω", "corrected"),
    (146279, "cup-pdvysts", "συμφωνία", "συμ-φώνησις", "djvu-derived"),
    (144987, "cundevin", None, "συμφωνία", "corrected"),
]


def main():
    con = sqlite3.connect(LIVE)
    try:
        for id_, term, old, new, band in FIXES:
            row = con.execute(
                "SELECT term, greek_term FROM dictionaries "
                "WHERE id=? AND source_id='abbott_smith'", (id_,)
            ).fetchone()
            if not row or row[0] != term or row[1] != old:
                print(f"SKIP id {id_}: already fixed or unexpected state {row}")
                continue
            con.execute(
                "UPDATE dictionaries SET greek_term=?, greek_term_norm=?, "
                "greek_confidence=? WHERE id=?",
                (new, norm(new), band, id_),
            )
            print(f"fixed id {id_} {term!r}: {old!r} -> {new!r} ({band})")
        con.commit()
    finally:
        con.close()


if __name__ == "__main__":
    main()
