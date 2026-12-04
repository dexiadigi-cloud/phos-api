#!/usr/bin/env python3
"""Fix Jewish Encyclopedia staging copies (fixed/ only, never originals).

Vol IX: PERGAMENTER re-head (HT-confirmed head) + head restored in text;
        7 LIST OF PERIODICALS table-page rows merged into one row.
Vol IV: WOKSHIP row appended to CHURCH FATHERS (its preceding row; the
        WOKSHIP head line is dropped as a page artifact) and the WOKSHIP
        row dropped. MANDATORY COMMANDMENTS untouched (real section).
Vol VI: JEHOSEF MEIB. -> MEIR, MEIK. -> MEIR (heads + in-text heads).
        ABRAHAM BEN ISAAC stays head-only: no vol VI raw exists in
        data/raw_v2 (gap).
Vol VII: ICALS. x2 + ODICALS. dropped (hyphenation fragments; the real
        SCHOOLFELLOW / VOLKSZEITUNG See-rows stand, with their targets
        corrected to Periodicals); JERUSALEM 77122 re-headed
        JERUSALEM-Ancient; empty JERUSALEM row dropped; See-row
        "Periodicars" corrected to "Periodicals".
Vol I:  ALPHABET fragments (rowids 1061-1070) folded back into the
        ALPHABET, THE HEBREW row (verified NOT already contained there).
        Head-only rows: See-reference recovery from je01 raw (fallback
        je01newy). Only high-confidence recoveries are applied (a "See "
        line within 4 raw lines of the head); the rest are logged as gaps.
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


def fix_vol9(con):
    row = con.execute(
        "SELECT text FROM rows WHERE term LIKE '%PERGAMENTER%'").fetchone()
    assert row, "PERGAMENTER missing"
    text = row[0]
    assert text.startswith("OF BRtiNN"), text[:40]
    body = text[len("OF BRtiNN"):].lstrip(" :")
    new_text = ("PERGAMENTER, SOLOMON B. SHALOM, OF BR\u00dcNN: " + body)
    con.execute(
        "UPDATE rows SET term='PERGAMENTER, SOLOMON B. SHALOM, OF BR\u00dcNN',"
        " text=? WHERE term LIKE '%PERGAMENTER%'", (new_text,))
    print("  vol9 PERGAMENTER re-headed, head restored in text")
    rows = con.execute(
        "SELECT rowid, text FROM rows WHERE term LIKE 'LIST OF PERIODICALS%'"
        " ORDER BY rowid").fetchall()
    assert len(rows) == 7, f"expected 7 LIST rows, got {len(rows)}"
    merged = "\n\n".join(t for _, t in rows)
    for (rid, _) in rows:
        con.execute("DELETE FROM rows WHERE rowid=?", (rid,))
    con.execute(
        "INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
        ("jewish_encyclopedia_vol9", "LIST OF PERIODICALS", merged))
    print(f"  vol9 LIST OF PERIODICALS: 7 rows merged "
          f"({len(merged)} chars)")


def fix_vol4(con):
    w = con.execute(
        "SELECT text FROM rows WHERE term='WOKSHIP).'").fetchone()
    assert w, "WOKSHIP missing"
    assert w[0].startswith("WOKSHIP)."), w[0][:30]
    body = w[0].split("\n", 1)[1].lstrip() if "\n" in w[0] else ""
    # Body may start after a blank line; strip leading blank lines.
    body = body.lstrip("\n").strip()
    assert body.startswith("Among the Greek Church Fathers"), body[:60]
    cf = con.execute(
        "SELECT text FROM rows WHERE term='CHURCH FATHERS'").fetchone()[0]
    new = cf + " " + body
    con.execute("UPDATE rows SET text=? WHERE term='CHURCH FATHERS'", (new,))
    cur = con.execute("DELETE FROM rows WHERE term='WOKSHIP).'")
    assert cur.rowcount == 1
    print(f"  vol4 WOKSHIP appended to CHURCH FATHERS "
          f"({len(cf)} + {len(body)} chars)")


def fix_vol6(con):
    cur = con.execute(
        "UPDATE rows SET term='IBN MIGAS, JOSEPH (JEHOSEF) BEN MEIR HA-LEVI'"
        " WHERE term='IBN MIGAS, JOSEPH (JEHOSEF) BEN MEIB. HA-LEVI'")
    assert cur.rowcount == 1
    cur = con.execute(
        "UPDATE rows SET term='IBN MIGAS, MEIR'"
        " WHERE term='IBN MIGAS, MEIK.'")
    assert cur.rowcount == 1
    con.execute(
        "UPDATE rows SET text=REPLACE(text, 'IBN MIGAS, MEIK.',"
        " 'IBN MIGAS, MEIR') WHERE term='IBN MIGAS, MEIR'")
    print("  vol6 MEIB. -> MEIR, MEIK. -> MEIR; ABRAHAM BEN ISAAC left "
          "head-only (no vol VI raw)")


def fix_vol7(con):
    for term in ("ICALS.", "ODICALS."):
        cur = con.execute("DELETE FROM rows WHERE term=?", (term,))
        print(f"  vol7 dropped {term} x{cur.rowcount}")
    cur = con.execute(
        "UPDATE rows SET term='JERUSALEM-Ancient' WHERE term='JERUSALEM'"
        " AND length(text)>1000")
    assert cur.rowcount == 1
    cur = con.execute(
        "DELETE FROM rows WHERE term='JERUSALEM' AND length(text)<60")
    print(f"  vol7 JERUSALEM re-headed; empty row dropped x{cur.rowcount}")
    cur = con.execute(
        "UPDATE rows SET text=REPLACE(text, 'Periodicars', 'Periodicals')"
        " WHERE term='JERUSALEM' AND text LIKE '%Periodicars%'")
    print(f"  vol7 See-row Periodicars fixed x{cur.rowcount}")
    cur = con.execute(
        "UPDATE rows SET text=REPLACE(text, 'Pekiodicals', 'Periodicals')"
        " WHERE term='JEWISH SCHOOLFELLOW'")
    assert cur.rowcount == 1
    row = con.execute(
        "SELECT text FROM rows WHERE term='JUDISCHE VOLKSZEITUNG'"
    ).fetchone()[0]
    assert row.endswith("See Period"), row
    con.execute(
        "UPDATE rows SET text=? WHERE term='JUDISCHE VOLKSZEITUNG'",
        (row + "icals.",))
    print("  vol7 SCHOOLFELLOW/VOLKSZEITUNG See targets corrected")


def load_raw():
    for fname in ("je01_djvu.txt", "je01newy_djvu.txt"):
        path = RAWJE / fname
        if path.exists():
            with open(path, encoding="utf-8", errors="replace") as fh:
                return [ln.rstrip("\n") for ln in fh]
    raise SystemExit("no vol I raw found")


def fix_vol1(con):
    # ALPHABET fold-back.
    alpha = con.execute(
        "SELECT text FROM rows WHERE term='ALPHABET, THE HEBREW'"
    ).fetchone()[0]
    frags = con.execute(
        "SELECT rowid, term, text FROM rows WHERE rowid BETWEEN 1061 AND 1070"
        " ORDER BY rowid").fetchall()
    assert len(frags) == 10, len(frags)
    new_alpha = alpha + "\n\n" + "\n\n".join(t for _, _, t in frags)
    con.execute(
        "UPDATE rows SET text=? WHERE term='ALPHABET, THE HEBREW'",
        (new_alpha,))
    for (rid, _, _) in frags:
        con.execute("DELETE FROM rows WHERE rowid=?", (rid,))
    print(f"  vol1 ALPHABET fragments folded back "
          f"(+{len(new_alpha) - len(alpha)} chars, 10 rows dropped)")
    # Head-only See recovery.
    raw = load_raw()
    raw_norm = [norm(ln) for ln in raw]
    cands = con.execute(
        "SELECT rowid, term, text FROM rows WHERE length(text) < 60"
        " AND text NOT LIKE '%See%' AND length(term) >= 15"
        " ORDER BY rowid").fetchall()
    fixed, gaps = 0, []
    for rid, term, text in cands:
        if norm(text) != norm(term):
            gaps.append((term, "text is not bare term"))
            continue
        needle = norm(term)
        hit = None
        for i, rn in enumerate(raw_norm):
            if rn.startswith(needle) or needle.startswith(rn) and len(rn) > 10:
                hit = i
                break
        if hit is None:
            gaps.append((term, "head not found in raw"))
            continue
        # Accumulate lines until a "See " line (max 4 further lines).
        acc = [raw[hit].strip()]
        see_line, see_idx = None, None
        for j in range(hit + 1, min(hit + 5, len(raw))):
            line = raw[j].strip()
            if not line:
                continue
            if "See " in line:
                head_tail, _, see_part = line.partition("See ")
                if head_tail.strip():
                    acc.append(head_tail.strip())
                see_line = "See " + see_part.strip()
                see_idx = j
                break
            acc.append(line)
        if see_line is None:
            gaps.append((term, "no See line near head"))
            continue
        head = re.sub(r"\s+", " ", " ".join(acc)).strip()
        new_term = head
        new_text = head + " " + see_line
        con.execute(
            "UPDATE rows SET term=?, text=? WHERE rowid=?",
            (new_term, new_text, rid))
        fixed += 1
    print(f"  vol1 See recovery: {fixed} fixed, {len(gaps)} gaps")
    for term, reason in gaps:
        print(f"    GAP {term} :: {reason}")


def main():
    jobs = [
        ("encyc_jewish_encyclopedia_vol9.db", fix_vol9),
        ("encyc_jewish_encyclopedia_vol4.db", fix_vol4),
        ("encyc_jewish_encyclopedia_vol6.db", fix_vol6),
        ("encyc_jewish_encyclopedia_vol7.db", fix_vol7),
        ("encyc_jewish_encyclopedia.db", fix_vol1),
    ]
    for fname, fn in jobs:
        con = sqlite3.connect(FIXED / fname)
        n0 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        fn(con)
        con.commit()
        n1 = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        ic = con.execute("PRAGMA integrity_check").fetchone()[0]
        print(f"  {fname}: {n0} -> {n1} rows, integrity {ic}")
        con.close()
    print("OK")


if __name__ == "__main__":
    sys.exit(main())
