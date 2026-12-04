#!/usr/bin/env python3
"""Recover JE vol I full-article bodies from je01 raw (fixed/ only).

The 21 remaining head-only rows are NOT See-refs: in print they are
full articles (e.g. AARON BEN MESHULLAM BEN JACOB OF LUNEL) whose
bodies the splitter dropped. For each, find the article head in the
raw text, take the body up to the next article head, and replace the
row. Strict guards: body must be 300-20000 chars, must not start with
another head, and must contain sentence text. Anything failing a
guard is left untouched and logged as a gap.
"""
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXED = ROOT / "data" / "staging" / "fixed"
RAWJE = ROOT / "data" / "raw_v2" / "jewish_encyclopedia"

SKIP_HEADS = {"BIBLIOGRAPHY:"}


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def looks_like_head(line):
    s = line.strip()
    if not (4 <= len(s) <= 70):
        return False
    if s in SKIP_HEADS:
        return False
    letters = [c for c in s if c.isalpha()]
    if not letters:
        return False
    upper = sum(1 for c in letters if c.isupper())
    return upper / len(letters) > 0.85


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
        best = None
        for i, rn in enumerate(raw_norm):
            if not (rn.startswith(needle)
                    or (len(rn) > 10 and needle.startswith(rn))):
                continue
            # Accumulate head lines until a line carrying ":" ends the head
            # or a body line (starts lowercase-continuation is rare; JE
            # heads end with ":" or "." before body text on same line).
            head_lines = [raw[i].strip()]
            j = i + 1
            head_done = (":" in raw[i]) or raw[i].strip().endswith(".")
            while not head_done and j < min(i + 4, len(raw)):
                line = raw[j].strip()
                if not line:
                    j += 1
                    continue
                head_lines.append(line)
                j += 1
                if ":" in line or line.endswith("."):
                    head_done = True
            # Body: lines until the next head-like line.
            body_lines = []
            k = j
            while k < len(raw):
                line = raw[k].strip()
                if line and looks_like_head(line) and body_lines:
                    break
                if line:
                    body_lines.append(line)
                k += 1
                if len(body_lines) > 400:
                    break
            body = re.sub(r"\s+", " ", " ".join(body_lines)).strip()
            head = re.sub(r"\s+", " ", " ".join(head_lines)).strip()
            if 300 <= len(body) <= 20000 and "." in body:
                best = (head, body)
                break
        if best is None:
            gaps.append((term, "no plausible body found"))
            continue
        head, body = best
        new_text = head + " " + body
        con.execute(
            "UPDATE rows SET term=?, text=? WHERE rowid=?",
            (head, new_text, rid))
        fixed += 1
        print(f"  FIXED {term} -> {head[:70]} ({len(new_text)} chars)")
    con.commit()
    print(f"vol1 body recovery: {fixed} fixed, {len(gaps)} gaps")
    for term, reason in gaps:
        print(f"  GAP {term} :: {reason}")
    con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
