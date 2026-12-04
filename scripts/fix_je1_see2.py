#!/usr/bin/env python3
"""Second JE vol I See-recovery pass (fixed/ only).

Improvement over fix_je.py: tries EVERY raw occurrence of the head
(the first occurrence is often a mention inside another article, not
the article head) and allows 6 following lines to reach the See line.
Only rows still lacking "See " are touched, so re-running is safe.
"""
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXED = ROOT / "data" / "staging" / "fixed"
RAWJE = ROOT / "data" / "raw_v2" / "jewish_encyclopedia"


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def main():
    raw = None
    for fname in ("je01_djvu.txt", "je01newy_djvu.txt"):
        path = RAWJE / fname
        if path.exists():
            with open(path, encoding="utf-8", errors="replace") as fh:
                raw = [ln.rstrip("\n") for ln in fh]
            break
    assert raw, "no vol I raw"
    raw_norm = [norm(ln) for ln in raw]
    con = sqlite3.connect(FIXED / "encyc_jewish_encyclopedia.db")
    cands = con.execute(
        "SELECT rowid, term, text FROM rows WHERE length(text) < 60"
        " AND text NOT LIKE '%See%' AND length(term) >= 15"
        " ORDER BY rowid").fetchall()
    fixed, gaps = 0, []
    for rid, term, text in cands:
        needle = norm(term)
        done = False
        for i, rn in enumerate(raw_norm):
            if not (rn.startswith(needle)
                    or (len(rn) > 10 and needle.startswith(rn))):
                continue
            acc = [raw[i].strip()]
            for j in range(i + 1, min(i + 7, len(raw))):
                line = raw[j].strip()
                if not line:
                    continue
                if "See " in line:
                    head_tail, _, see_part = line.partition("See ")
                    if head_tail.strip():
                        acc.append(head_tail.strip())
                    head = re.sub(r"\s+", " ", " ".join(acc)).strip()
                    new_text = head + " " + "See " + see_part.strip()
                    con.execute(
                        "UPDATE rows SET term=?, text=? WHERE rowid=?",
                        (head, new_text, rid))
                    fixed += 1
                    done = True
                    break
                acc.append(line)
            if done:
                break
        if not done:
            gaps.append(term)
    con.commit()
    print(f"vol1 See recovery pass 2: {fixed} fixed, {len(gaps)} gaps")
    for term in gaps:
        print(f"  GAP {term}")
    con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
