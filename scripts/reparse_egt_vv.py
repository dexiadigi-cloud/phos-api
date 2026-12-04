#!/usr/bin/env python3
"""Re-parse ALL of EGT (vols. I-V) by loading the two parser modules
from a given directory and running their parse_book over their FILES.

Usage:
  python3 scripts/reparse_egt_vv.py --src-dir DIR --tag TAG

Writes data/staging/egt_vv_fix/<tag>.db, <tag>_rows.json, <tag>.log.
Stdlib only. Never writes to the live study.db.

The two parser modules (parse_direct10_egt.py for vols. I/III/IV/V
and parse_egt_vol2.py for Vol. II) share the same parse machinery;
this driver runs both so the combined output covers all 27 books and
can be compared against the live `egt` rows (5,812) for reproduction,
and against the baseline for the Vv-extension diff.
"""
import argparse
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parents[1]
RAW_DIR = PROJ / "data" / "raw_direct_20261114" / "expositor-greek-testament"
OUT_DIR = PROJ / "data" / "staging" / "egt_vv_fix"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_module(mod, log):
    """Run one parser module's FILES; return list of entry tuples."""
    all_entries = []
    per_book = {}
    for fname, books in mod.FILES:
        path = RAW_DIR / fname
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        end_all = len(lines)
        last_anchor = books[-1][1]
        for j in range(last_anchor, len(lines)):
            if mod.BACK_MATTER.search(lines[j]):
                end_all = j
                break
        for book, anchor, sec_end in books:
            end = sec_end if sec_end is not None else end_all
            entries = mod.parse_book(lines, book, anchor, end, log)
            per_book[book] = len(entries)
            all_entries.extend(entries)
            print(f"[{fname} :: {book}] {len(entries)} entries", flush=True)
    return all_entries, per_book


def dedupe(all_entries, log):
    merged = {}
    order = []
    n_merged = 0
    for e in all_entries:
        key = (e[0], e[1], e[2])
        if key in merged:
            old = merged[key]
            end = max((old[3], old[4]), (e[3], e[4]))
            merged[key] = (old[0], old[1], old[2], end[0], end[1],
                           old[5] + "\n\n" + e[5], "")
            n_merged += 1
            log.append(f"merged-duplicate {key[0]} {key[1]}:{key[2]} "
                       f"+{len(e[5])} chars")
        else:
            merged[key] = e
            order.append(key)
    print(f"merged {n_merged} duplicate rows", flush=True)
    return [merged[k] for k in order], n_merged


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-dir", required=True)
    ap.add_argument("--tag", required=True)
    args = ap.parse_args()
    src = Path(args.src_dir)
    log = []
    all_entries = []
    per_book = {}
    for modname, fname in (("d10", "parse_direct10_egt.py"),
                           ("v2", "parse_egt_vol2.py")):
        fpath = src / fname
        if not fpath.exists():
            fpath = src / ("orig_" + fname)
        mod = load_module(f"egt_{args.tag}_{modname}", fpath)
        entries, pb = run_module(mod, log)
        all_entries.extend(entries)
        per_book.update(pb)
    all_entries, n_merged = dedupe(all_entries, log)
    db_path = OUT_DIR / f"{args.tag}.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE commentaries (id INTEGER PRIMARY KEY, "
        "source_id TEXT NOT NULL, book TEXT NOT NULL, "
        "book_order INTEGER NOT NULL, start_chapter INTEGER NOT NULL, "
        "start_verse INTEGER NOT NULL, end_chapter INTEGER NOT NULL, "
        "end_verse INTEGER NOT NULL, text TEXT NOT NULL)")
    cur.execute(
        "CREATE INDEX idx_commentaries_lookup ON commentaries"
        "(source_id, book_order, start_chapter, start_verse)")
    # book_order: use the direct10 module's map (covers all 27 books).
    d10_path = src / "parse_direct10_egt.py"
    if not d10_path.exists():
        d10_path = src / "orig_parse_direct10_egt.py"
    d10 = load_module(f"egt_{args.tag}_d10_order", d10_path)
    for (book, sc, sv, ec, ev, text, _h) in all_entries:
        cur.execute(
            "INSERT INTO commentaries (source_id, book, book_order, "
            "start_chapter, start_verse, end_chapter, end_verse, text) "
            "VALUES (?,?,?,?,?,?,?,?)",
            ("egt", book, d10.BOOK_ORDER[book], sc, sv, ec, ev, text))
    conn.commit()
    cur.execute("PRAGMA integrity_check")
    print("integrity_check:", cur.fetchone()[0], flush=True)
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT book) FROM commentaries")
    print("rows, distinct books:", cur.fetchone(), flush=True)
    conn.close()
    print("TOTAL:", len(all_entries), flush=True)
    (OUT_DIR / f"{args.tag}_rows.json").write_text(
        json.dumps(
            [{"book": b, "sc": sc, "sv": sv, "ec": ec, "ev": ev}
             for (b, sc, sv, ec, ev, _t, _h) in all_entries],
            indent=1), encoding="utf-8")
    (OUT_DIR / f"{args.tag}.log").write_text("\n".join(log) + "\n",
                                            encoding="utf-8")
    print(f"log: {args.tag}.log ({len(log)} lines)", flush=True)
    for book, n in per_book.items():
        print(f"  {book}: {n}", flush=True)


if __name__ == "__main__":
    main()
