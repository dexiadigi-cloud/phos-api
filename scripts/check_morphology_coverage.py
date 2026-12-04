#!/usr/bin/env python3
"""Coverage check: how many distinct interlinear morphology codes get a
plain-words gloss from the Phase 2 staging tables (read-only)."""
import sqlite3

STAGING = "/home/hatch/workspace/scripture-desk/data/staging/stepbible_phase2_staging.db"
LIVE = "/home/hatch/workspace/scripture-desk/data/study.db"

scon = sqlite3.connect(f"file:{STAGING}?mode=ro", uri=True)
he = {r[0] for r in scon.execute(
    "SELECT code FROM morphology_codes_hebrew WHERE scope='full'")}
he_brief = {r[0] for r in scon.execute(
    "SELECT code FROM morphology_codes_hebrew WHERE scope='brief'")}
gr = {r[0] for r in scon.execute(
    "SELECT code FROM morphology_codes_greek WHERE scope='full'")}
gr_brief = {r[0] for r in scon.execute(
    "SELECT code FROM morphology_codes_greek WHERE scope='brief'")}
scon.close()


import re

STRONG_PREFIX = re.compile(r"^[GH]\d+[A-Z]?=")


def gloss_segments(code, table_full, table_brief, lang):
    segs = code.split("/")
    got = []
    for s in segs:
        for part in s.split(" + "):
            part = STRONG_PREFIX.sub("", part).strip()
            if not part:
                continue
            if part in table_full or part in table_brief:
                got.append(part)
            elif lang == "OT" and ("H" + part) in table_full:
                got.append("H" + part)
            elif lang == "OT" and ("H" + part) in table_brief:
                got.append("H" + part)
            elif lang == "OT" and ("A" + part) in table_full:
                got.append("A" + part)
            elif lang == "OT" and ("A" + part) in table_brief:
                got.append("A" + part)
    return got


def count_parts(code):
    n = 0
    for s in code.split("/"):
        for part in s.split(" + "):
            if STRONG_PREFIX.sub("", part).strip():
                n += 1
    return n


con = sqlite3.connect(f"file:{LIVE}?mode=ro", uri=True)
rows = con.execute(
    "SELECT DISTINCT morphology, testament FROM interlinear_words "
    "WHERE morphology IS NOT NULL AND morphology <> ''").fetchall()
con.close()
total = len(rows)
exact = partial = none = 0
unmatched_examples = []
for code, testament in rows:
    table_full, table_brief = (he, he_brief) if testament == "OT" else (gr, gr_brief)
    nparts = count_parts(code)
    got = gloss_segments(code, table_full, table_brief, testament)
    if len(got) == nparts:
        exact += 1
    elif got:
        partial += 1
        if len(unmatched_examples) < 15:
            unmatched_examples.append((code, testament, got, nparts))
    else:
        none += 1
        if len(unmatched_examples) < 15:
            unmatched_examples.append((code, testament, got, nparts))
print(f"distinct interlinear morphology codes: {total}")
print(f"fully glossed: {exact} ({100.0*exact/total:.1f}%)")
print(f"partially glossed: {partial}")
print(f"no gloss: {none}")
print("examples not fully glossed:")
for e in unmatched_examples:
    print("  ", e)
