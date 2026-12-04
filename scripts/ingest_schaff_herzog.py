#!/usr/bin/env python3
"""Ingest New Schaff-Herzog Encyclopedia (CCEL ThML) into a staging DB.

Scope note (Nov 2026): CCEL's text editions exist only for Vols I, II and
IX; Vols III-VIII and X-XII are "Images Only" on CCEL (page scans, no
article text), and Vol XIII is the alphabetical index (term -> page refs,
not articles). This script ingests exactly the three text volumes, and
says so in its output; it does not pretend to cover the whole set.

Article split: ThML <glossary> blocks, each <term type="Encyclopedia">
followed by its <def>. Cleaning mirrors the dictionary ingests: all tags
stripped, entities decoded, scripRef inner text kept, whitespace
normalized. Headword comes from <term>, never from body text.

Raw files: data/raw_v2/schaff_herzog/encyc{01,02,09}.xml
  (CCEL header in each file: Rights: Public Domain; print basis Baker
  Book House 1951/1952/1953 reprints of the 1908-1914 New edition)
Output:    data/staging/encyc_schaff_herzog.db
           (table rows(source_id, term, text))
"""
import html
import re
import sqlite3
import sys
from pathlib import Path

DESK = Path(__file__).resolve().parent.parent
RAW = DESK / "data" / "raw_v2" / "schaff_herzog"
OUT = DESK / "data" / "staging" / "encyc_schaff_herzog.db"
SOURCE_ID = "schaff_herzog"

TERM_DEF = re.compile(
    r'<term[^>]*type="Encyclopedia"[^>]*>(.*?)</term>\s*<def[^>]*>(.*?)</def>',
    re.S)
TAG = re.compile(r"<[^>]+>")
WS = re.compile(r"[ \t\xa0\x0b\x0c\r]+")


def clean(text: str) -> str:
    text = TAG.sub("", text)
    text = html.unescape(text)
    lines = []
    for raw in text.split("\n"):
        line = WS.sub(" ", raw).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def main():
    rows = []
    for vol in ("01", "02", "09"):
        path = RAW / f"encyc{vol}.xml"
        xml = path.read_text(encoding="utf-8", errors="replace")
        assert "Rights: Public Domain" in xml or "Public Domain" in xml[:3000], \
            f"{vol}: no Public Domain header"
        pairs = TERM_DEF.findall(xml)
        print(f"vol {vol}: {len(pairs)} term/def pairs")
        n_before = len(rows)
        for term_raw, def_raw in pairs:
            term = clean(term_raw)
            text = clean(def_raw)
            if not term or not text:
                continue
            rows.append((SOURCE_ID, term, text))
        print(f"  kept {len(rows) - n_before}")
    seen = set()
    uniq = []
    for r in rows:
        if r not in seen:
            seen.add(r)
            uniq.append(r)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE rows(source_id TEXT NOT NULL, term TEXT NOT NULL, text TEXT NOT NULL)")
    con.executemany("INSERT INTO rows(source_id, term, text) VALUES (?,?,?)", uniq)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    chk = con.execute("PRAGMA integrity_check").fetchone()[0]
    leak = con.execute("SELECT COUNT(*) FROM rows WHERE text LIKE '%<%'").fetchone()[0]
    con.close()
    print(f"staged={n} exact_dupes_dropped={len(rows)-len(uniq)} markup_leak_rows={leak} integrity={chk} -> {OUT}")
    assert chk == "ok" and leak == 0


if __name__ == "__main__":
    sys.exit(main())
