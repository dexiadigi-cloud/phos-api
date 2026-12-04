#!/usr/bin/env python3
"""Repair JE vol I rows that the first body-recovery pass got wrong
(fixed/ only). Re-extracts four articles from known raw line numbers
with an improved stop rule, fixes two See-ref overruns, completes two
split heads, merges the 1845 Publication Society split, and dedupes
the BEN SIMEON duplicate.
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


def head_like(line):
    s = line.strip()
    if not s or s == "BIBLIOGRAPHY:":
        return False
    if 4 <= len(s) <= 70:
        letters = [c for c in s if c.isalpha()]
        if letters and sum(1 for c in letters if c.isupper()) / len(letters) > 0.85:
            return True
    m = re.match(r"^([A-Z][A-Z '\-,\(\)]{3,70}):\s", s)
    return bool(m)


def extract_article(raw, start_idx):
    """start_idx is 0-based. Returns (head, body)."""
    head_parts = []
    j = start_idx
    body_start = None
    while j < len(raw):
        line = raw[j].strip()
        j += 1
        if not line:
            continue
        # Head ends at the first ": " (or "): ") in a head line.
        m = re.search(r"\):\s", line)
        if m:
            head_parts.append(line[:m.start() + 1])
            body_start = line[m.end():].strip()
            break
        m = re.search(r":\s", line)
        if m and len(" ".join(head_parts + [line[:m.start()]])) < 120:
            head_parts.append(line[:m.start()])
            body_start = line[m.end():].strip()
            break
        head_parts.append(line)
        if j - start_idx > 4:
            break
    assert body_start is not None, "head end not found"
    head = re.sub(r"\s+", " ", " ".join(head_parts)).strip()
    body_lines = [body_start] if body_start else []
    while j < len(raw):
        line = raw[j].strip()
        j += 1
        if line and head_like(line):
            break
        if line:
            body_lines.append(line)
    body = re.sub(r"\s+", " ", " ".join(body_lines)).strip()
    return head, body


def main():
    raw = None
    for fname in ("je01_djvu.txt", "je01newy_djvu.txt"):
        path = RAWJE / fname
        if path.exists():
            with open(path, encoding="utf-8", errors="replace") as fh:
                raw = [ln.rstrip("\n") for ln in fh]
            break
    assert raw
    con = sqlite3.connect(FIXED / "encyc_jewish_encyclopedia.db")

    # 1. Re-extract four articles from known raw positions (1-based lines).
    reextract = [
        ("Abraham ha-Levi the beginning of the nineteenth century. He wrote",
         23373, "ABRAHAM HA-LEVI BEN ELIEZER"),
        ("Akiba Baer ben Joseph Akiba ben Joseph",
         55871, "AKIBA BAER BEN JOSEPH"),
        ("AFENDOPOLO, CALEB B. ELIJAH B.",
         42409, "AFENDOPOLO, CALEB"),
        ("AL-HARIZI, JUDAH B. SOLOMON B.",
         71067, "AL-HARIZI, JUDAH"),
    ]
    for marker, lineno, label in reextract:
        rows = con.execute(
            "SELECT rowid, term FROM rows WHERE term=?", (marker,)).fetchall()
        assert len(rows) == 1, (label, rows)
        rid = rows[0][0]
        head, body = extract_article(raw, lineno - 1)
        assert 300 <= len(body) <= 20000, (label, len(body))
        new_text = head + " " + body
        con.execute(
            "UPDATE rows SET term=?, text=? WHERE rowid=?",
            (head, new_text, rid))
        print(f"  re-extracted {label} -> {head[:60]} ({len(new_text)} chars)")

    # 2. Truncate two See-ref overruns to the See line only.
    con.execute(
        "UPDATE rows SET text='ANTON DE MORTORO ROPERO. "
        "See Ropero, Anton de Mortoro.'"
        " WHERE term='ANTON DE MORTORO ROPERO. See Rorrro, ANTON DE MortToro.'")
    print("  ANTON truncated to See line")
    row = con.execute(
        "SELECT rowid, text FROM rows WHERE term LIKE '%KATZENELLENBOGEN. See%'"
        " AND term LIKE '%BEN JOEL%'").fetchone()
    assert row, "KATZENELLENBOGEN row missing"
    see = ("ABRAHAM (JACOB JOSEPH) BEN JOEL ASHKENAZI KATZENELLENBOGEN. "
           "See KATZENELLENBOGEN, ABRAHAM.")
    assert row[1].startswith(see), row[1][:120]
    con.execute("UPDATE rows SET text=? WHERE rowid=?", (see, row[0]))
    print("  KATZENELLENBOGEN truncated to See line")

    # 3. Complete two split heads.
    con.execute(
        "UPDATE rows SET term=REPLACE(term, 'BARON D\u2019', 'BARON D\u2019AGUILAR')"
        " WHERE term LIKE '%BARON D%'")
    con.execute(
        "UPDATE rows SET term=REPLACE(term, 'ST. GIL- LES', 'ST. GILLES'),"
        " text=REPLACE(text, 'ST. GIL- LES', 'ST. GILLES')"
        " WHERE term LIKE '%GIL- LES%'")
    print("  AGUILAR + ABBA MARI split heads completed")

    # 4. 1845 Publication Society: merge row 1137 body into row 1136.
    r1136 = con.execute(
        "SELECT term FROM rows WHERE rowid=1136").fetchone()
    r1137 = con.execute(
        "SELECT text FROM rows WHERE rowid=1137").fetchone()
    assert r1137 and r1137[0].startswith("SOCIETY"), r1137
    full = "AMERICAN JEWISH PUBLICATION " + r1137[0]
    con.execute(
        "UPDATE rows SET term='AMERICAN JEWISH PUBLICATION SOCIETY',"
        " text=? WHERE rowid=1136", (full,))
    con.execute("DELETE FROM rows WHERE rowid=1137")
    print("  1845 Publication Society merged (1136 + 1137)")

    # 5. BEN SIMEON dedupe: keep one row under the print head.
    mine = con.execute(
        "SELECT rowid, text FROM rows WHERE term LIKE "
        "'%BEN SIMEON BEN JUDAH BEN SIMEON OF WORMS%'").fetchone()
    orig = con.execute(
        "SELECT rowid, text FROM rows WHERE term='BEN SIMEON OF WORMS'"
    ).fetchone()
    assert mine and orig, (mine, orig)
    if norm(orig[1]) in norm(mine[1]):
        con.execute("DELETE FROM rows WHERE rowid=?", (orig[0],))
        con.execute(
            "UPDATE rows SET term='BEN SIMEON OF WORMS' WHERE rowid=?",
            (mine[0],))
        print("  BEN SIMEON: kept longer row, re-headed to print head")
    else:
        con.execute("DELETE FROM rows WHERE rowid=?", (mine[0],))
        print("  BEN SIMEON: kept original row, deleted duplicate")

    con.commit()
    n = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    ic = con.execute("PRAGMA integrity_check").fetchone()[0]
    print(f"  vol1: {n} rows, integrity {ic}")
    con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
