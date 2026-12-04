#!/usr/bin/env python3
"""Ingest batch-2 dictionaries into staging DBs (Phos, Nov 2026).

Sources, all CrossWire SWORD modules whose .conf declares
DistributionLicense=Public Domain (verified from the downloaded zips):
  smith      - Smith's Bible Dictionary, 1884 ed. (RawLD, 6-byte idx records:
               u32 offset + u16 size; dat record = KEY\\r\\n + TEI-ish text)
  hitchcock  - Hitchcock's Bible Names Dictionary, c.1869 (zLD, entryFree
               n="TERM" + <def>)
  webster1913- Webster's Revised Unabridged Dictionary, 1913 (zLD, entryFree
               with <form type="headword"><orth>TERM</orth></form>)

Pattern mirrors scripts/ingest_isbe.py and scripts/parse_easton.py:
clean plain text only (all tags stripped, entities decoded), one staging
DB per source with table rows(source_id, term, text). The merge step is
separate (scripts/merge_dicts_batch2.py) and refuses on existing source_ids.

Raw files: data/raw_v2/{smith,hitchcock,webster1913}/ (downloaded Nov 2, 2026)
Output:    data/staging/dict_{smith,hitchcock,webster1913}.db
"""
import html
import re
import sqlite3
import struct
import sys
import zlib
from pathlib import Path
from zipfile import ZipFile

DESK = Path(__file__).resolve().parent.parent
RAW = DESK / "data" / "raw_v2"
STAGING = DESK / "data" / "staging"

TAG = re.compile(r"<[^>]+>")
WS = re.compile(r"[ \t\xa0\x0b\x0c\r]+")
ORTH = re.compile(r"<orth[^>]*>(.*?)</orth>", re.S)
FORM = re.compile(r"<form[^>]*>.*?</form>", re.S)


def clean(text: str) -> str:
    text = TAG.sub("", text)
    text = html.unescape(text)
    lines = []
    for raw in text.split("\n"):
        line = WS.sub(" ", raw).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def decode_zld(base: Path):
    """Yield (key, entry_xml) for a zLD module, ISBE-style."""
    idx = (base.with_suffix(".idx")).read_bytes() if False else open(str(base) + ".idx", "rb").read()
    dat = open(str(base) + ".dat", "rb").read()
    zdx = open(str(base) + ".zdx", "rb").read()
    zdt = open(str(base) + ".zdt", "rb").read()
    n_keys = len(idx) // 8
    keymap = []
    for i in range(n_keys):
        off, size = struct.unpack("<II", idx[i * 8: i * 8 + 8])
        rec = dat[off: off + size]
        body = rec[:-8]
        assert body.endswith(b"\r\n"), f"bad key record {i}"
        key = html.unescape(body[:-2].decode("utf-8", "replace")).strip()
        chunk, entry = struct.unpack("<II", rec[-8:])
        keymap.append((key, chunk, entry))
    cells = {}
    n_chunks = len(zdx) // 8
    for c in range(n_chunks):
        off, size = struct.unpack("<II", zdx[c * 8: c * 8 + 8])
        blk = zlib.decompress(zdt[off: off + size])
        (count,) = struct.unpack("<I", blk[:4])
        table = struct.unpack("<%dI" % (count * 2), blk[4: 4 + count * 8])
        for e in range(count):
            eo, esz = table[e * 2], table[e * 2 + 1]
            if eo == 0:
                continue
            ent = blk[eo: eo + esz].rstrip(b"\x00")
            cells[(c, e)] = ent.decode("utf-8", "replace")
    out = []
    for key, chunk, entry in keymap:
        if (chunk, entry) not in cells:
            continue
        out.append((key, cells[(chunk, entry)]))
    return out


def smith_entries():
    idx = (RAW / "smith" / "modules" / "lexdict" / "rawld" / "smith" / "smith.idx").read_bytes()
    dat = (RAW / "smith" / "modules" / "lexdict" / "rawld" / "smith" / "smith.dat").read_bytes()
    assert len(idx) % 6 == 0, "smith idx not 6-byte records"
    entries = []
    for i in range(len(idx) // 6):
        off, size = struct.unpack("<IH", idx[i * 6: i * 6 + 6])
        rec = dat[off: off + size].decode("utf-8", "replace")
        if "\r\n" not in rec:
            continue
        term, body = rec.split("\r\n", 1)
        term = term.strip()
        if not term:
            continue
        entries.append((term, clean(body)))
    return entries


def hitchcock_entries():
    base = RAW / "hitchcock" / "modules" / "lexdict" / "zld" / "hitchcock" / "dict"
    entries = []
    for key, xml in decode_zld(base):
        m = re.match(r'<entryFree n="((?:[^"\\]|\\.)*)"', xml)
        term = html.unescape(m.group(1)).strip() if m else key
        entries.append((term, clean(xml)))
    return entries


def webster_entries():
    base = RAW / "webster1913" / "x" / "modules" / "lexdict" / "zld" / "webster1913" / "webster1913"
    entries = []
    for key, xml in decode_zld(base):
        m = ORTH.search(xml)
        term = clean(m.group(1)) if m else key
        body = FORM.sub("", xml, count=1)
        entries.append((term, clean(body)))
    return entries


def write_staging(source_id, entries):
    seen = set()
    rows = []
    for term, text in entries:
        if not text:
            continue
        if (term, text) in seen:
            continue
        seen.add((term, text))
        rows.append((source_id, term, text))
    out = STAGING / f"dict_{source_id}.db"
    if out.exists():
        out.unlink()
    con = sqlite3.connect(out)
    con.execute("CREATE TABLE rows(source_id TEXT NOT NULL, term TEXT NOT NULL, text TEXT NOT NULL)")
    con.executemany("INSERT INTO rows(source_id, term, text) VALUES (?,?,?)", rows)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    chk = con.execute("PRAGMA integrity_check").fetchone()[0]
    con.close()
    print(f"{source_id}: raw={len(entries)} staged={n} integrity={chk} -> {out}")
    assert chk == "ok"
    return n


def main():
    STAGING.mkdir(parents=True, exist_ok=True)
    write_staging("smith", smith_entries())
    write_staging("hitchcock", hitchcock_entries())
    write_staging("webster1913", webster_entries())
    print("OK: staging DBs written")


if __name__ == "__main__":
    sys.exit(main())
