#!/usr/bin/env python3
"""Merge Abbott-Smith Greek headwords into the live Phos DB (Nov 18, 2026).

Jeremiah approved Nov 18 ("Yes, merge now", decision 1): the merge
proposal in ABBOTT-SMITH-DJVU-REPARSE-20261118.md §6, nothing more.

What it does, in one transaction on data/study.db (backup
data/study.db.bak-20261118-abbott-merge must already exist and match):
  1. Add nullable dictionaries.greek_term / greek_term_norm /
     greek_confidence. Garbled `term` stays the stable key.
  2. Fill Greek for the 3,833 old real rows with clean Greek
     (full-run mapping verdicts aligned / recovered / corrected,
     minus the 47 false rows' pairings). Confidence 'clean'.
  3. Add the 625 recovered rows as NEW rows (garbled term as key,
     English text from the re-parse staging DB, Greek from the
     unused-segment pairing, confidence band recorded):
     622 detector recoveries (bands strong 341 / middling 140 /
     weak 141 by unused-segment sim) + 3 manual recoveries
     (πιάζω 'manual'; Καπερναούμ and δέκα-οκτώ 'djvu-derived').
     The 12 rows in re-parse §3.4 take djvu-derived Greek (table
     below), NOT their segment Greek; a 13th row, body 24807
     ('6é8m'), has no segment pairing at all and takes eye-confirmed
     djvu-derived Greek ῥέδη (scan PDF p. 417). Bands stay the
     segment-sim bands so the 141 weak rows remain identifiable.
  4. The 1,100 old real rows (691 uncertain + 409 missing) keep
     Greek NULL.
  5. The 198 false rows are NOT deleted (separate decision, not
     made); the merge skips them and they keep Greek NULL.

Counts are verified BEFORE any write; any mismatch aborts with no
changes. Run with --dry-run first, then without it to apply.
"""
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

BASE = Path.home() / "workspace/scripture-desk"
LIVE = BASE / "data/study.db"
BACKUP = BASE / "data/study.db.bak-20261118-abbott-merge"
MAPPING = BASE / "data/staging/abbott_smith_full_run/mapping.json"
REPARSE_DB = BASE / "data/staging/abbott_smith_reparse/reparse.db"
RECOVERED = BASE / "data/staging/abbott_smith_reparse/recovered_accepted_with_greek.json"
FALSE_IDS = BASE / "data/staging/abbott_smith_reparse/false_entry_ids_final.json"
DJVU = BASE / "data/raw_direct_20261114/abbott-smith-lexicon/abbott-smith-1922-ia-djvu.txt"
BODY_START = 876  # reparse.py: body = lines[BODY_START:BODY_END], 0-based

# Re-parse report §3.4: segment Greek CONTRADICTS the definition for
# these 12 recovered rows; Greek comes from the djvu line + definition.
DJVU_DERIVED_GREEK = {
    "SerypatiLw": "δειγματίζω",
    "2€-.cydw": "ἐξισχύω",
    "Muppa": "μύρρα",
    "Nayos": "πάγος",
    "odpavd0ev": "οὐρανόθεν",
    "maduvyeveoia": "παλιγγενεσία",
    "otkov": "οἴκοι",
    "Spordtw": "ὁμοιόω",
    "dpetpopar": "ὀλοθρευτής",
    "cup-pdvysts": "συμφωνία",
    "pdx": "ψάω",
    "épa": "εἶπα",
    # 13th djvu-derived row, NOT in §3.4: body 24807, headword '6é8m',
    # has NO segment pairing at all (unused_best_sim 0.0, greek None) —
    # the re-parse report's "every recovery has a segment pairing" is
    # wrong for this one row (621 of 622 have one). Greek ῥέδη read
    # from the definition "(a Gallic word), a chariot: Re 18:13" and
    # EYE-CONFIRMED on the rendered scan, PDF p. 417 (printed p. 397):
    # "*† ῥέδη (v. WH, App., 151), -ης, ἡ (a Gallic word), a chariot:
    # Re 18:13.†" (render /tmp/rheda-check-417.png at merge time).
    # Band stays 'weak' (sim 0.0) so the 141 weak rows stay identifiable.
    "6é8m": "ῥέδη",
}

# Re-parse report §3.2: manual recoveries (no principled detector rule).
# term = garbled headword as printed; body_line_idx = file_line - 877.
MANUAL = [
    {"term": "mdtw", "greek": "πιάζω", "band": "manual", "body": 22501},
    {"term": "LAC Vier", "greek": "Καπερναούμ", "band": "djvu-derived", "body": 14350},
    {"term": "8exa-oxtd", "greek": "δέκα-οκτώ", "band": "djvu-derived", "body": 6211},
]

CLEAN_VERDICTS = {"aligned", "recovered", "corrected"}


def norm_greek(s: str) -> str:
    """Diacritic-stripped, lowercased Greek for accent-insensitive lookup.
    Same rule as study.normalize_greek_term; keep in sync."""
    nfkd = unicodedata.normalize("NFD", s)
    stripped = "".join(c for c in nfkd if unicodedata.category(c) != "Mn")
    return stripped.lower().replace("ς", "σ")


def band_of(sim: float) -> str:
    return "strong" if sim >= 0.55 else ("middling" if sim >= 0.45 else "weak")


def is_furniture(s: str) -> bool:
    t = s.strip()
    if not t:
        return False
    if "MANUAL GREEK LEXICON" in t:
        return True
    if re.match(r"^\(\d+\)\s*$", t):
        return True
    if re.match(r"^\d+\s*$", t):
        return True
    if re.match(r"^[A-Z]\s*$", t):
        return True
    return False


def reflow(lines):
    out_paras, cur = [], []
    for line in lines:
        s = line.rstrip()
        if s.strip() == "":
            if cur:
                out_paras.append(" ".join(cur))
                cur = []
            continue
        s = s.strip()
        if cur and cur[-1].endswith("-") and s[:1].islower():
            cur[-1] = cur[-1][:-1] + s
        else:
            cur.append(s)
    if cur:
        out_paras.append(" ".join(cur))
    return "\n\n".join(out_paras)


def fail(msg):
    print(f"ABORT: {msg}", file=sys.stderr)
    sys.exit(1)


def main(dry_run: bool):
    import hashlib

    if not BACKUP.exists():
        fail(f"backup {BACKUP} missing; back up the live DB first")
    h_live = hashlib.sha256(LIVE.read_bytes()).hexdigest()
    h_bak = hashlib.sha256(BACKUP.read_bytes()).hexdigest()
    if h_live != h_bak:
        fail("backup sha256 does not match live DB; do not proceed")

    mapping = json.load(open(MAPPING))["mapping"]
    false_ids = set(json.load(open(FALSE_IDS)))
    recovered = json.load(open(RECOVERED))
    if len(false_ids) != 198:
        fail(f"false list has {len(false_ids)} ids, expected 198")
    if len(recovered) != 622:
        fail(f"recovered list has {len(recovered)} rows, expected 622")

    live = sqlite3.connect(f"file:{LIVE}?mode=ro", uri=True)
    live.row_factory = sqlite3.Row
    live_rows = {
        r["id"]: dict(r)
        for r in live.execute(
            "SELECT id, term, text FROM dictionaries WHERE source_id='abbott_smith'"
        )
    }
    if len(live_rows) != 5131:
        fail(f"live abbott_smith has {len(live_rows)} rows, expected 5131")
    if not false_ids <= set(live_rows):
        fail("false ids not all present in live DB")
    live.close()

    # --- old rows: clean Greek fill set -------------------------------
    fill = {}  # db_id -> (greek, band)
    false_paired = 0
    for m in mapping:
        if m["verdict"] in CLEAN_VERDICTS:
            if m["db_id"] in false_ids:
                false_paired += 1
                continue
            if not m.get("ocr_greek"):
                fail(f"clean mapping entry {m['db_id']} has no Greek")
            if m["db_id"] not in live_rows:
                fail(f"mapping db_id {m['db_id']} not in live DB")
            if live_rows[m["db_id"]]["term"] != m["db_term"]:
                fail(f"term mismatch for db_id {m['db_id']}")
            fill[m["db_id"]] = (m["ocr_greek"], "clean")
    if len(fill) != 3833:
        fail(f"clean fill set has {len(fill)} rows, expected 3833")
    if false_paired != 47:
        fail(f"false rows with clean pairings: {false_paired}, expected 47")
    null_old = [
        m for m in mapping
        if m["verdict"] in ("uncertain", "missing") and m["db_id"] not in false_ids
    ]
    if len(null_old) != 1100:
        fail(f"old real rows staying NULL: {len(null_old)}, expected 1100")
    # every mapping db_id accounted for exactly once
    accounted = len(fill) + len(null_old) + len(false_ids)
    if accounted != 5131:
        fail(f"accounted old rows {accounted}, expected 5131")

    # --- recovered rows: English from reparse.db ----------------------
    rep = sqlite3.connect(f"file:{REPARSE_DB}?mode=ro", uri=True)
    rep.row_factory = sqlite3.Row
    rep_rows = {r["body_line_idx"]: dict(r) for r in rep.execute(
        "SELECT id, term, text, body_line_idx FROM dictionaries")}
    if len(rep_rows) != 5764:
        fail(f"reparse.db has {len(rep_rows)} rows, expected 5764")
    old_body_set = {r["body_line_idx"] for r in json.load(
        open(BASE / "data/staging/abbott_smith_reparse/old_starts_with_signal.json"))}
    if len(old_body_set) != 5131:
        fail(f"old starts file has {len(old_body_set)} starts, expected 5131")
    new_rows = []  # (term, text, greek, band)
    bands = {"strong": 0, "middling": 0, "weak": 0}
    for r in recovered:
        body = r["body_line_idx"]
        if body in old_body_set:
            fail(f"recovered body {body} is an old start")
        rr = rep_rows.get(body)
        if rr is None:
            fail(f"recovered body {body} missing from reparse.db")
        if rr["term"] != r["headword"]:
            fail(f"term mismatch at body {body}: {rr['term']} vs {r['headword']}")
        if not rr["text"].strip():
            fail(f"empty English text at body {body}")
        greek = DJVU_DERIVED_GREEK.get(r["headword"], r["unused_best_greek"])
        if not greek:
            fail(f"no Greek for recovered body {body}")
        band = band_of(r["unused_best_sim"])
        bands[band] += 1
        new_rows.append((rr["term"], rr["text"], greek, band))
    if bands != {"strong": 341, "middling": 140, "weak": 141}:
        fail(f"recovered bands {bands}, expected 341/140/141")
    if len({b for b in DJVU_DERIVED_GREEK}) != 13:
        fail("djvu-derived override table must have 13 entries (12 §3.4 + ῥέδη)")
    overridden = [r for r in recovered if r["headword"] in DJVU_DERIVED_GREEK]
    if len(overridden) != 13:
        fail(f"djvu-derived overrides matched {len(overridden)} recovered rows, expected 13")

    # --- manual recoveries: English text from djvu, to next start -----
    djvu_lines = open(DJVU, encoding="utf-8", errors="replace").read().split("\n")
    all_starts = sorted(old_body_set | {r["body_line_idx"] for r in recovered})
    import bisect
    for man in MANUAL:
        body = man["body"]
        if body in all_starts:
            fail(f"manual body {body} already a start")
        nxt = all_starts[bisect.bisect_right(all_starts, body)]
        seg = djvu_lines[BODY_START + body: BODY_START + nxt]
        text = reflow([ln for ln in seg if not is_furniture(ln)]).strip()
        if not text:
            fail(f"empty manual text at body {body}")
        if man["term"] not in text.split("\n")[0][:40] and man["term"] not in seg[0]:
            fail(f"manual term {man['term']!r} not in its djvu line: {seg[0][:80]!r}")
        new_rows.append((man["term"], text, man["greek"], man["band"]))
    if len(new_rows) != 625:
        fail(f"new rows total {len(new_rows)}, expected 625")
    # term collisions with live terms (lookup would return both rows)
    live_terms = {r["term"] for r in live_rows.values()}
    collisions = [t for t, _, _, _ in new_rows if t in live_terms]
    print(f"new-row term collisions with live terms: {len(collisions)} {collisions[:10]}")

    print("DRY-RUN VERIFICATION PASSED" if dry_run else "VERIFICATION PASSED")
    print(f"  backup sha256 matches live: {h_live[:16]}...")
    print(f"  old rows filled with clean Greek: {len(fill)}")
    print(f"  old real rows staying NULL: {len(null_old)}")
    print(f"  false rows skipped (kept, Greek NULL): {len(false_ids)}")
    print(f"  new recovered rows: {len(new_rows)} "
          f"(bands strong {bands['strong']} / middling {bands['middling']} / "
          f"weak {bands['weak']} / manual 1 / djvu-derived 2; "
          f"13 of the 622 take djvu-derived Greek: 12 §3.4 + ῥέδη, "
          f"eye-confirmed on PDF p. 417)")
    print(f"  total abbott_smith after merge: {5131 + 625}")
    print(f"  total with Greek after merge: {len(fill) + 625}")
    if dry_run:
        return

    # --- apply ---------------------------------------------------------
    con = sqlite3.connect(LIVE)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(dictionaries)")}
        if "greek_term" in cols:
            fail("dictionaries.greek_term already exists; refusing to re-run")
        con.execute("ALTER TABLE dictionaries ADD COLUMN greek_term TEXT")
        con.execute("ALTER TABLE dictionaries ADD COLUMN greek_term_norm TEXT")
        con.execute("ALTER TABLE dictionaries ADD COLUMN greek_confidence TEXT")
        for db_id, (greek, band) in fill.items():
            con.execute(
                "UPDATE dictionaries SET greek_term=?, greek_term_norm=?, "
                "greek_confidence=? WHERE id=? AND source_id='abbott_smith'",
                (greek, norm_greek(greek), band, db_id),
            )
        max_id = con.execute("SELECT MAX(id) FROM dictionaries").fetchone()[0]
        nid = max_id + 1
        for term, text, greek, band in new_rows:
            con.execute(
                "INSERT INTO dictionaries (id, source_id, term, text, "
                "greek_term, greek_term_norm, greek_confidence) "
                "VALUES (?, 'abbott_smith', ?, ?, ?, ?, ?)",
                (nid, term, text, greek, norm_greek(greek), band),
            )
            nid += 1
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    # --- verify in the live DB -----------------------------------------
    v = sqlite3.connect(f"file:{LIVE}?mode=ro", uri=True)
    n_total = v.execute("SELECT COUNT(*) FROM dictionaries WHERE source_id='abbott_smith'").fetchone()[0]
    n_greek = v.execute("SELECT COUNT(*) FROM dictionaries WHERE source_id='abbott_smith' AND greek_term IS NOT NULL").fetchone()[0]
    n_null = v.execute("SELECT COUNT(*) FROM dictionaries WHERE source_id='abbott_smith' AND greek_term IS NULL").fetchone()[0]
    n_old_filled = v.execute("SELECT COUNT(*) FROM dictionaries WHERE source_id='abbott_smith' AND greek_term IS NOT NULL AND id < ?", (max_id + 1,)).fetchone()[0]
    n_false_greek = v.execute(
        f"SELECT COUNT(*) FROM dictionaries WHERE id IN ({','.join('?' * len(false_ids))}) AND greek_term IS NOT NULL",
        tuple(sorted(false_ids))).fetchone()[0]
    integrity = v.execute("PRAGMA integrity_check").fetchone()[0]
    v.close()
    print(f"  AFTER: abbott_smith={n_total} greek={n_greek} null={n_null} "
          f"old_filled={n_old_filled} false_with_greek={n_false_greek} integrity={integrity}")
    assert n_total == 5756, n_total
    assert n_greek == 4458, n_greek
    assert n_null == 1298, n_null  # 1100 old real + 198 false
    assert n_old_filled == 3833, n_old_filled
    assert n_false_greek == 0, n_false_greek
    assert integrity == "ok", integrity
    print("MERGE APPLIED AND VERIFIED")


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
