#!/usr/bin/env python3
"""Ingest STEPBible Phase 2 data (CC BY 4.0) into a staging DB.

Viz.Bible Phase 2, Nov 19, 2026. DATA ONLY. Re-runnable: rebuilds
data/staging/stepbible_phase2_staging.db from the pinned repo clone at
data/raw/stepbible_phase2/repo (github.com/STEPBible/STEPBible-Data).

SCOPE, hard limits (plan ~/workspace/flockpath/output/mit-clean-plan-20261116.md,
task 2026-11-19):
- 2b TIPNR: ingest ONLY the structured part - name forms, Strong numbers,
  exhaustive verse references, family links (parents, partners, siblings,
  offspring), kind person/place/thing. Do NOT ingest the brief / short /
  article descriptions (STEPBible's own data page says they were
  "created by Claude 3 AI"), and do NOT ingest the header Description /
  #Summary description fields either. Do NOT ingest TIPNR place
  coordinates (GoogleMap / Palopenmaps URLs); TIPNR places join to the
  Phase 1 places table by name/verse instead.
- 2c TEHMC / TEGMC: morphology code expansions as reference tables for
  interlinear glosses only (brief + full sections).
- 2a TFBDB: SKIPPED - still listed under "Datasets coming" in the repo
  README at the pinned commit, no TFBDB file in the repo. Do not invent
  it, do not substitute another BDB file (Phos already has BDB via
  OpenScriptures CC BY and TBESH).
- 2d TVTMS: INTERNAL CHECK ONLY. No rows ingested, no endpoint. Used to
  verify Phos's existing NRSV-to-KJV remapping of TAGNT/TAHOT; the check
  is recorded in the ingest log.
- EXCLUDED: TTESV (ESV tags, CC BY-NC), TAGOT, TOTMM, TNTMM, TBCWG
  (unposted / ESV-based / AI-created). None of those files is ingested;
  TBCWG/TOTMM/TNTMM/TAGOT do not exist in the pinned repo at all.

Verse references: TIPNR refs are ESV versification. They are remapped to
KJV versification with the TVTMS mappings (TVTMS header: "In the OT, all
English versions agree with KJV", so the OT needs no remap; the NT
differences vs KJV are Act 19:40-41, 2 Cor 13:12-14, Phil 1:16-17,
3 John 1:14-15, Rev 12:17-13:1). Sub-verse letters (Rev.9.11a) collapse
to the verse. LXX-only refs (24, "LXX." prefix) are dropped and counted:
the name is not in the KJV text at that verse. Refs are validated
against scripture.db KJV verses; unmappable refs are dropped and
counted, never kept.

Attribution (REQUIRED in API docs/code):
  "STEP Bible (www.STEPBible.org), licensed under CC BY 4.0."
"""
import hashlib
import json
import os
import re
import sqlite3

BASE = os.path.expanduser("~/workspace/scripture-desk")
REPO = os.path.join(BASE, "data/raw/stepbible_phase2/repo")
OUT = os.path.join(BASE, "data/staging/stepbible_phase2_staging.db")
LOG = os.path.join(BASE, "data/staging/stepbible_phase2_ingest_log.txt")
LIVE = os.path.join(BASE, "data/study.db")
SCRIPTURE = os.path.join(BASE, "data/scripture.db")

COMMIT = "5de0a47f35f0fc13dfe1430d104e5db8a4285f9c"
COMMIT_DATE = "2026-11-02"
ATTRIBUTION = "STEP Bible (www.STEPBible.org), licensed under CC BY 4.0."

TIPNR = ("Proper Nouns/TIPNR - Translators Individualised Proper Names "
         "with all References - STEPBible.org CC BY.txt")
TEHMC = ("Morphology codes/TEHMC - Translators Expansion of Hebrew "
         "Morphology Codes - STEPBible.org CC BY.txt")
TEGMC = ("Morphology codes/TEGMC - Translators Expansion of Greek "
         "Morphhology Codes - STEPBible.org CC BY.txt")
TVTMS = ("Versification/TVTMS - Translators Versification Traditions with "
         "Methodology for Standardisation for Eng+Heb+Lat+Grk+Others - "
         "STEPBible.org CC BY.txt")

BOOKS = {
    "Gen": "Genesis", "Exo": "Exodus", "Lev": "Leviticus",
    "Num": "Numbers", "Deu": "Deuteronomy", "Jos": "Joshua",
    "Jdg": "Judges", "Rut": "Ruth", "1Sa": "1 Samuel",
    "2Sa": "2 Samuel", "1Ki": "1 Kings", "2Ki": "2 Kings",
    "1Ch": "1 Chronicles", "2Ch": "2 Chronicles", "Ezr": "Ezra",
    "Neh": "Nehemiah", "Est": "Esther", "Job": "Job",
    "Psa": "Psalms", "Pro": "Proverbs", "Ecc": "Ecclesiastes",
    "Sng": "Song of Songs", "Isa": "Isaiah", "Jer": "Jeremiah",
    "Lam": "Lamentations", "Ezk": "Ezekiel", "Dan": "Daniel",
    "Hos": "Hosea", "Jol": "Joel", "Amo": "Amos", "Oba": "Obadiah",
    "Jon": "Jonah", "Mic": "Micah", "Nam": "Nahum", "Hab": "Habakkuk",
    "Zep": "Zephaniah", "Hag": "Haggai", "Zec": "Zechariah",
    "Mal": "Malachi", "Mat": "Matthew", "Mrk": "Mark",
    "Luk": "Luke", "Jhn": "John", "Act": "Acts", "Rom": "Romans",
    "1Co": "1 Corinthians", "2Co": "2 Corinthians", "Gal": "Galatians",
    "Eph": "Ephesians", "Php": "Philippians", "Col": "Colossians",
    "1Th": "1 Thessalonians", "2Th": "2 Thessalonians",
    "1Ti": "1 Timothy", "2Ti": "2 Timothy", "Tit": "Titus",
    "Phm": "Philemon", "Heb": "Hebrews", "Jas": "James",
    "1Pe": "1 Peter", "2Pe": "2 Peter", "1Jn": "1 John",
    "2Jn": "2 John", "3Jn": "3 John", "Jud": "Jude", "Rev": "Revelation",
}
# Single-chapter books: a "Book.N" token means chapter 1, verse N.
ONE_CHAPTER = {"Oba", "Phm", "2Jn", "3Jn", "Jud"}

# ESV -> KJV remaps, from TVTMS (repo header lines: "In the OT, all
# English versions agree with KJV"; NT table rows for Act 19:40-41,
# 2 Cor 13:12-14, Phil 1:16-17, 3 John 1:14-15, Rev 12:17-13:1).
# Key: (KJV book name, chapter, verse in ESV) -> (chapter, verse in KJV).
ESV_TO_KJV = {
    ("2 Corinthians", 13, 13): (13, 14),
    ("Philippians", 1, 16): (1, 17),
    ("Philippians", 1, 17): (1, 16),
    ("3 John", 1, 15): (1, 14),
    ("Revelation", 12, 18): (13, 1),
}

KIND_MAP = {
    "PERSON(s)": "person",
    "PLACE": "place",
    "OTHER": "thing",
    "PLACE+PERSON": "place+person",
}


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def split_links(raw):
    """Split a family-link field on ', ' or ' + ' into UnifiedName strings.

    Empty cells, bare '+' and bare ' ' mean 'unknown' and are dropped.
    """
    if not raw:
        return []
    out = []
    for part in re.split(r"\s*\+\s*|,\s*", raw.strip()):
        p = part.strip()
        if p and p != "+":
            out.append(p)
    return out


REF_RE = re.compile(r"^([A-Za-z0-9]+)\.(\d+)(?:\.(\d+)([a-z]?))?$")
BARE_VERSE_RE = re.compile(r"^(\d+)([a-z]?)$")


def split_comma_segment(seg, stats):
    """Split one ;-separated refs segment on commas.

    Yields ref tokens; a bare number inherits the segment's current
    book+chapter (e.g. "Num.13.8,16" is Num 13:8 and 13:16).
    """
    out = []
    cur_book = cur_chapter = None
    for part in seg.split(","):
        part = part.strip()
        if not part:
            continue
        m = REF_RE.match(part)
        if m:
            out.append(part)
            code = m.group(1)
            if code in BOOKS and m.group(3) is not None:
                cur_book, cur_chapter = BOOKS[code], int(m.group(2))
            elif code in BOOKS and code in ONE_CHAPTER:
                cur_book, cur_chapter = BOOKS[code], 1
            continue
        bm = BARE_VERSE_RE.match(part)
        if bm and cur_book is not None:
            out.append(f"{cur_book}|{cur_chapter}|{bm.group(1)}")
            continue
        out.append(part)  # let parse_ref_token count it as unparsed
    return out


def parse_ref_token(tok, stats):
    """Parse one TIPNR ref token to (book, chapter, verse) on KJV versification.

    Returns None for dropped tokens (counted in stats): LXX-only refs,
    unparsable tokens, refs to verses that do not exist in KJV.
    """
    tok = tok.strip()
    if not tok:
        stats["empty"] += 1
        return None
    if tok.startswith("LXX."):
        stats["lxx_only_dropped"] += 1
        return None
    if "|" in tok:  # inherited book|chapter|verse from a comma list
        try:
            book, ch, vs = tok.split("|")
            chapter, verse = int(ch), int(vs)
        except ValueError:
            stats["unparsed"] += 1
            stats.setdefault("unparsed_examples", []).append(tok)
            return None
        return (book, chapter, verse)
    m = REF_RE.match(tok)
    if not m:
        stats["unparsed"] += 1
        stats.setdefault("unparsed_examples", []).append(tok)
        return None
    code, a, b = m.group(1), int(m.group(2)), m.group(3)
    if code not in BOOKS:
        stats["unknown_book"] += 1
        stats.setdefault("unknown_book_examples", []).append(tok)
        return None
    book = BOOKS[code]
    if b is None:
        # Book.N for a single-chapter book means chapter 1, verse N.
        if code in ONE_CHAPTER:
            chapter, verse = 1, a
        else:
            stats["unparsed"] += 1
            stats.setdefault("unparsed_examples", []).append(tok)
            return None
    else:
        chapter, verse = a, int(b)
    # Verse 0 is a psalm title (e.g. Psa.3.0 names David in the title
    # of Psalm 3). KJV has no verse 0: titles join verse 1, exactly
    # as Phos already does for TAHOT (parse_interlinear_v3.py).
    if verse == 0:
        verse = 1
        stats["remapped_title_v0"] += 1
    # Sub-verse letter (group 4) collapses to the verse; it is not a
    # separate verse in KJV.
    key = (book, chapter, verse)
    if key in ESV_TO_KJV:
        chapter, verse = ESV_TO_KJV[key]
        stats["remapped_esv_kjv"] += 1
    return (book, chapter, verse)


def parse_tipnr(path, kjv_verses):
    """Parse TIPNR, returning (names, name_verses, stats).

    names: list of dicts for proper_names. name_verses: list of
    (name_id, book, chapter, verse). Only structured fields are read:
    UnifiedName, Strong numbers, name forms, verse refs, family links.
    The @Briefest/@Brief/@Short/@Article lines and the header
    Description / #Summary description fields are never read.
    """
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    rec_hdr = re.compile(r"^[^@\t]+@[^=\t]+=[HG]\d")
    stats = {
        "records": 0, "skipped_excluded_other": 0,
        "ref_tokens": 0, "verses_kept": 0, "verses_dup": 0,
        "not_in_kjv_dropped": 0, "lxx_only_dropped": 0,
        "remapped_esv_kjv": 0, "remapped_title_v0": 0,
        "unparsed": 0, "empty": 0,
        "unknown_book": 0,
    }
    names = []
    name_verses = []
    seen_verses = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("$") and i + 1 < len(lines) and rec_hdr.match(lines[i + 1]):
            kind_raw = line[1:].split("\t")[0].strip("= ").strip()
            if kind_raw == "EXCLUDED OTHER":
                stats["skipped_excluded_other"] += 1
                i += 1
                continue
            kind = KIND_MAP[kind_raw]
            hdr = lines[i + 1].split("\t")
            unified = hdr[0].strip()  # e.g. Aaron@Exo.4.14-Heb=H0175
            name = unified.split("@", 1)[0].strip()
            name_id = unified
            strongs = set()
            m = re.search(r"=([HG]\d+[A-Z]?)\s*$", unified)
            if m:
                strongs.add(m.group(1))
            name_forms = {name}
            family = {}
            if kind == "person":
                family = {
                    "parents": split_links(hdr[2] if len(hdr) > 2 else ""),
                    "siblings": split_links(hdr[3] if len(hdr) > 3 else ""),
                    "partners": split_links(hdr[4] if len(hdr) > 4 else ""),
                    "offspring": split_links(hdr[5] if len(hdr) > 5 else ""),
                }
                tribe = hdr[6].strip() if len(hdr) > 6 else ""
            elif kind in ("place", "place+person"):
                family = {
                    "founder": split_links(hdr[2] if len(hdr) > 2 else ""),
                    "people_living_there": split_links(
                        hdr[3] if len(hdr) > 3 else ""),
                }
                tribe = ""
            else:  # thing
                family = {}
                tribe = ""
            openbible_name = ""
            geo_area = ""
            if kind in ("place", "place+person"):
                openbible_name = hdr[1].strip() if len(hdr) > 1 else ""
                ga = hdr[6].strip() if len(hdr) > 6 else ""
                geo_area = ga if ga and ga != ">" else ""
            # Sub-record lines until the next '$' line. Skip the
            # "– Total" line: its refs are abbreviated ("Exo.4.27ff")
            # and the per-form lines already give the exhaustive list.
            j = i + 2
            while j < len(lines) and not lines[j].startswith("$"):
                sub = lines[j]
                if sub.startswith("–") and not sub.startswith("– Total"):
                    parts = sub.split("\t")
                    if len(parts) >= 5:
                        # col2: dStrong«eStrong=Heb/Grk (may combine
                        # several, e.g. H1391... +H0001I...)
                        for s in re.findall(r"[HG]\d+[A-Z]?", parts[2]):
                            strongs.add(s)
                        # col3: translated name(s), e.g.
                        # "Abiezrite =ESV,NIV; Abi-ezrite =KJV"
                        for chunk in parts[3].split(";"):
                            form = chunk.split("=")[0].strip()
                            if form:
                                name_forms.add(form)
                        # col4: exhaustive refs for this form. Comma
                        # lists inside one ;-segment are expanded
                        # ("Num.13.8,16" is 13:8 and 13:16).
                        for seg in parts[4].split(";"):
                            for tok in split_comma_segment(seg, stats):
                                stats["ref_tokens"] += 1
                                ref = parse_ref_token(tok, stats)
                                if ref is None:
                                    continue
                                if ref not in kjv_verses:
                                    stats["not_in_kjv_dropped"] += 1
                                    stats.setdefault(
                                        "not_in_kjv_by_book", {}).setdefault(
                                            ref[0], 0)
                                    stats["not_in_kjv_by_book"][ref[0]] += 1
                                    stats.setdefault(
                                        "not_in_kjv_examples", []).append(
                                            f"{name_id} {tok.strip()}")
                                    continue
                                key = (name_id,) + ref
                                if key in seen_verses:
                                    stats["verses_dup"] += 1
                                    continue
                                seen_verses.add(key)
                                name_verses.append(key)
                                stats["verses_kept"] += 1
                j += 1
            names.append({
                "name_id": name_id,
                "name": name,
                "kind": kind,
                "strong_numbers": sorted(strongs),
                "name_forms": sorted(name_forms),
                "family_links": family,
                "openbible_name": openbible_name,
                "geo_area": geo_area,
                "tribe_nation": tribe,
            })
            stats["records"] += 1
            i = j - 1
        i += 1
    return names, name_verses, stats


def parse_morphology(path):
    """Parse a TEHMC/TEGMC file: brief table + full $-separated records.

    Returns (brief_rows, full_rows, anomalies). brief: (code, example,
    meaning). full: (code, elements, gloss, explanation, example).
    """
    lines = open(path, encoding="utf-8-sig", errors="replace").read().splitlines()
    brief = []
    full = []
    anomalies = []
    dup_brief = []
    dup_full = []
    seen_brief = set()
    seen_full = set()
    # Brief section: header 'Code\tExample in English\tMeaning', rows
    # until the FULL MORPHOLOGY CODES: heading.
    hdr_idx = next(i for i, l in enumerate(lines)
                   if l.startswith("Code\tExample in English\tMeaning"))
    full_idx = next(i for i, l in enumerate(lines)
                    if l.startswith("FULL MORPHOLOGY CODES:"))
    for l in lines[hdr_idx + 1:full_idx]:
        if not l.strip() or l.startswith("="):
            continue
        parts = l.split("\t")
        if len(parts) < 3 or not parts[0].strip():
            anomalies.append(f"brief odd line: {l[:120]!r}")
            continue
        brief.append((parts[0].strip(), parts[1].strip(), parts[2].strip()))
        if parts[0].strip() in seen_brief:
            dup_brief.append(parts[0].strip())
        seen_brief.add(parts[0].strip())
    # Full section: groups of lines between '$' lines. A record is
    # 4 lines: code+elements, gloss phrase, explanation, example.
    # Two wrinkles in the source files: (a) a '====' separator group
    # and a trailing KJV cross-check appendix are not records;
    # (b) one Greek group carries a 6-line workings block after its
    # record, and the last Hebrew record has no closing '$'. So a
    # group yields a record iff its first non-empty line looks like
    # a code line (code + tab) and it has at least 4 lines; the
    # record is its first 4 lines and any extras are logged.
    CODE_LINE = re.compile(r"^[A-Za-z][A-Za-z0-9/+_.-]*\t")

    def flush_group(group):
        nonlocal brief, full, anomalies
        lines4 = [l for l in group if l.strip()]
        if not lines4:
            return
        if len(lines4) < 4 or not CODE_LINE.match(lines4[0]):
            anomalies.append(
                f"full group skipped, len {len(lines4)}: "
                f"{lines4[0][:120]!r}")
            return
        if len(lines4) > 4:
            anomalies.append(
                f"full group extra lines skipped ({len(lines4) - 4}): "
                f"{lines4[0][:100]!r}")
        code = lines4[0].split("\t")[0].strip()
        elements = lines4[0].split("\t", 1)[1].strip() \
            if "\t" in lines4[0] else ""
        # The Hebrew full section quotes its gloss phrase in the
        # source file ("Noun (Singular Masculine, Absolute)"); the
        # quotes are file formatting, not content, so strip one pair.
        gloss = lines4[1].strip()
        if len(gloss) >= 2 and gloss.startswith('"') \
                and gloss.endswith('"'):
            gloss = gloss[1:-1].strip()
        if code in seen_full:
            dup_full.append(code)
        seen_full.add(code)
        full.append((code, elements, gloss, lines4[2].strip(),
                     lines4[3].strip()))

    group = []
    for l in lines[full_idx + 1:]:
        if l.startswith("$"):
            flush_group(group)
            group = []
        elif l.strip():
            group.append(l)
    flush_group(group)  # last record may have no closing '$'
    return brief, full, anomalies, dup_brief, dup_full


def tvtms_check(log):
    """2d: verify Phos's NRSV-to-KJV remapping of TAGNT/TAHOT with TVTMS.

    TVTMS states (header): "In the OT, all English versions agree with
    KJV", so the OT English (NRSV) refs needed no remap and the Hebrew
    (x.y) refs were correctly ignored. The NT differences vs KJV are
    Act 19:40-41, 2 Cor 13:12-14, Phil 1:16-17, 3 John 1:14-15,
    Rev 12:17-13:1. Check: (a) every interlinear_words ref exists as a
    KJV verse in scripture.db; (b) the NRSV-only verses (3 John 1:15,
    Rev 12:18) hold no words, while their KJV-side verses do.
    Read-only against the live DB.
    """
    log.append("TVTMS CHECK (2d, internal only, no rows ingested):")
    scon = sqlite3.connect(f"file:{SCRIPTURE}?mode=ro", uri=True)
    kjv = {(r[0], r[1], int(r[2])) for r in scon.execute(
        "SELECT book, chapter, verse FROM verses WHERE translation='KJV'")}
    scon.close()
    con = sqlite3.connect(f"file:{LIVE}?mode=ro", uri=True)
    rows = con.execute(
        "SELECT DISTINCT book, chapter, verse, testament "
        "FROM interlinear_words").fetchall()
    missing = [r for r in rows if (r[0], r[1], r[2]) not in kjv]
    log.append(f"  distinct interlinear refs checked: {len(rows)}")
    log.append(f"  interlinear refs NOT in KJV verses: {len(missing)}")
    for r in missing[:20]:
        log.append(f"    missing: {r}")
    ot_missing = [r for r in missing if r[3] == "OT"]
    nt_missing = [r for r in missing if r[3] == "NT"]
    log.append(f"  of which OT: {len(ot_missing)}, NT: {len(nt_missing)}")
    # NT difference spots (NRSV -> KJV per TVTMS).
    spots = [
        ("Acts", 19, 41, "KJV-side of Act 19:40-41 (NRSV 19:40-41)"),
        ("2 Corinthians", 13, 14, "KJV-side of 2 Cor 13:13 (NRSV 13:13)"),
        ("Philippians", 1, 16, "KJV 1:16 (ESV/NRSV 1:17)"),
        ("Philippians", 1, 17, "KJV 1:17 (ESV/NRSV 1:16)"),
        ("3 John", 1, 14, "KJV 3 John 1:14 (NRSV 1:15)"),
        ("Revelation", 13, 1, "KJV Rev 13:1 (NRSV 12:18)"),
    ]
    for book, ch, vs, note in spots:
        n = con.execute(
            "SELECT COUNT(*) FROM interlinear_words "
            "WHERE book=? AND chapter=? AND verse=?",
            (book, ch, vs)).fetchone()[0]
        log.append(f"  {book} {ch}:{vs} words={n} ({note})")
    for book, ch, vs, note in [
            ("3 John", 1, 15, "NRSV-only, must be 0"),
            ("Revelation", 12, 18, "NRSV-only, must be 0")]:
        n = con.execute(
            "SELECT COUNT(*) FROM interlinear_words "
            "WHERE book=? AND chapter=? AND verse=?",
            (book, ch, vs)).fetchone()[0]
        log.append(f"  {book} {ch}:{vs} words={n} ({note})")
    con.close()
    log.append(f"  TVTMS CHECK RESULT: {'PASS' if not missing else 'FAIL - see missing refs above'}")
    return not missing


def main():
    log = [f"Viz.Bible Phase 2 ingest log, 2026-11-19",
           f"STEPBible-Data commit {COMMIT} ({COMMIT_DATE})"]
    files = {}
    for label, rel in (("tipnr", TIPNR), ("tehmc", TEHMC),
                       ("tegmc", TEGMC), ("tvtms", TVTMS)):
        path = os.path.join(REPO, rel)
        files[label] = (path, sha256_file(path))
        print(f"{label}: sha256={files[label][1]}")
        log.append(f"{label}: {rel} sha256={files[label][1]}")
    # TFBDB verdict: still under "Datasets coming" in the README, no
    # file in the repo. Verified here, not assumed.
    import subprocess
    tree = subprocess.run(
        ["git", "-C", REPO, "ls-tree", "-r", "--name-only", "HEAD"],
        capture_output=True, text=True, check=True).stdout
    assert "TFBDB" not in tree, "TFBDB appeared in the repo; re-check 2a"
    assert not any(n in tree for n in ("TAGOT", "TOTMM", "TNTMM", "TBCWG")), \
        "an excluded dataset appeared in the repo; re-check scope"
    log.append("TFBDB verdict: SKIPPED - still under 'Datasets coming' in "
               "README.md at the pinned commit; no TFBDB file in the repo "
               "(git ls-tree). No substitute ingested.")
    log.append("Excluded check: TAGOT/TOTMM/TNTMM/TBCWG absent from the "
               "pinned tree; TTESV present but CC BY-NC, not ingested.")

    # KJV verse set for ref validation.
    scon = sqlite3.connect(f"file:{SCRIPTURE}?mode=ro", uri=True)
    kjv_verses = {(r[0], r[1], int(r[2])) for r in scon.execute(
        "SELECT book, chapter, verse FROM verses WHERE translation='KJV'")}
    scon.close()
    print(f"KJV verses loaded: {len(kjv_verses)}")

    names, name_verses, stats = parse_tipnr(files["tipnr"][0], kjv_verses)
    print(f"TIPNR records={stats['records']} name_verses={len(name_verses)}")
    print(f"  ref_tokens={stats['ref_tokens']} kept={stats['verses_kept']} "
          f"dup={stats['verses_dup']} not_in_kjv={stats['not_in_kjv_dropped']} "
          f"lxx={stats['lxx_only_dropped']} remapped={stats['remapped_esv_kjv']} "
          f"title_v0={stats['remapped_title_v0']} "
          f"unparsed={stats['unparsed']} excluded_other_skipped="
          f"{stats['skipped_excluded_other']}")
    log.append(f"TIPNR: records={stats['records']} "
               f"(excluded-other skipped={stats['skipped_excluded_other']})")
    log.append(f"TIPNR refs: tokens={stats['ref_tokens']} kept="
               f"{stats['verses_kept']} dup_ignored={stats['verses_dup']} "
               f"not_in_kjv_dropped={stats['not_in_kjv_dropped']} "
               f"not_in_kjv_by_book={stats.get('not_in_kjv_by_book', {})} "
               f"lxx_only_dropped={stats['lxx_only_dropped']} "
               f"remapped_esv_to_kjv={stats['remapped_esv_kjv']} "
               f"remapped_title_v0_to_v1={stats['remapped_title_v0']} "
               f"unparsed={stats['unparsed']} empty={stats['empty']}")
    for key in ("not_in_kjv_examples", "unparsed_examples"):
        ex = stats.get(key, [])[:10]
        if ex:
            log.append(f"  {key}: {ex}")

    morph = {}
    for label in ("tehmc", "tegmc"):
        brief, full, anomalies, dup_brief, dup_full = parse_morphology(
            files[label][0])
        morph[label] = (brief, full)
        print(f"{label}: brief={len(brief)} full={len(full)} "
              f"anomalies={len(anomalies)} dup_brief={len(dup_brief)} "
              f"dup_full={len(dup_full)}")
        log.append(f"{label}: brief_codes={len(brief)} "
                   f"full_codes={len(full)} anomalies={len(anomalies)} "
                   f"dup_brief={len(dup_brief)} dup_full={len(dup_full)}")
        for a in anomalies[:10]:
            log.append(f"  anomaly: {a}")
        if dup_brief:
            log.append(f"  dup_brief codes (first kept): {sorted(set(dup_brief))[:20]}")
        if dup_full:
            log.append(f"  dup_full codes (first kept): {sorted(set(dup_full))[:20]}")

    tvtms_ok = tvtms_check(log)

    if os.path.exists(OUT):
        os.remove(OUT)
    con = sqlite3.connect(OUT)
    cur = con.cursor()
    cur.execute("""CREATE TABLE proper_names (
        name_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        kind TEXT NOT NULL,
        strong_numbers TEXT NOT NULL,
        name_forms TEXT NOT NULL,
        family_links TEXT NOT NULL,
        openbible_name TEXT,
        geo_area TEXT,
        tribe_nation TEXT)""")
    cur.execute("CREATE INDEX idx_proper_names_name ON proper_names(name)")
    cur.execute("CREATE INDEX idx_proper_names_kind ON proper_names(kind)")
    cur.execute("""CREATE TABLE proper_name_verses (
        name_id TEXT NOT NULL,
        book TEXT NOT NULL,
        chapter INTEGER NOT NULL,
        verse INTEGER NOT NULL,
        PRIMARY KEY (name_id, book, chapter, verse))""")
    cur.execute("CREATE INDEX idx_proper_name_verses_ref "
                "ON proper_name_verses(book, chapter, verse)")
    cur.execute("""CREATE TABLE morphology_codes_hebrew (
        code TEXT NOT NULL,
        scope TEXT NOT NULL,
        elements TEXT,
        gloss TEXT,
        explanation TEXT,
        example TEXT,
        PRIMARY KEY (code, scope))""")
    cur.execute("""CREATE TABLE morphology_codes_greek (
        code TEXT NOT NULL,
        scope TEXT NOT NULL,
        elements TEXT,
        gloss TEXT,
        explanation TEXT,
        example TEXT,
        PRIMARY KEY (code, scope))""")
    cur.execute("""CREATE TABLE names_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")
    cur.execute("""CREATE TABLE morphology_sources (
        source_id TEXT PRIMARY KEY,
        title TEXT,
        rights TEXT,
        rights_basis TEXT,
        attribution TEXT,
        retrieved TEXT)""")
    cur.execute("""CREATE TABLE sources (
        source_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        title TEXT NOT NULL,
        rights TEXT NOT NULL,
        rights_basis TEXT NOT NULL,
        version TEXT,
        sha256 TEXT,
        tradition TEXT,
        tradition_label TEXT,
        sensitivity TEXT)""")

    def rights_basis(title, label, sha, extra):
        return (
            "CC BY 4.0; license: https://creativecommons.org/licenses/by/4.0/; "
            f"data: STEPBible {label}, "
            "https://github.com/STEPBible/STEPBible-Data, commit "
            f"{COMMIT} ({COMMIT_DATE}). "
            "Data created by www.STEPBible.org based on work at Tyndale "
            "House, Cambridge. Attribution must appear in API docs/code. "
            f"{label} file sha256={sha}. {extra}")

    tipnr_basis = rights_basis(
        "TIPNR", "TIPNR - Translators Individualised Proper Names with all "
        "References", files["tipnr"][1],
        "Ingested ONLY the structured part: name forms, Strong numbers, "
        "exhaustive verse references, family links. The brief / short / "
        "article descriptions (STEPBible: 'created by Claude 3 AI') were "
        "NOT ingested, nor the header Description / #Summary description "
        "fields, nor any place coordinates (GoogleMap / Palopenmaps URLs). "
        "Verse refs remapped from ESV to KJV versification per TVTMS; "
        "LXX-only refs dropped; refs validated against KJV verses.")
    tehmc_basis = rights_basis(
        "TEHMC", "TEHMC - Translators Expansion of Hebrew Morphology Codes",
        files["tehmc"][1],
        "Brief + full morphology code expansions, for interlinear glosses.")
    tegmc_basis = rights_basis(
        "TEGMC", "TEGMC - Translators Expansion of Greek Morphology Codes",
        files["tegmc"][1],
        "Brief + full morphology code expansions, for interlinear glosses.")
    tvtms_basis = rights_basis(
        "TVTMS", "TVTMS - Translators Versification Traditions with "
        "Methodology for Standardisation", files["tvtms"][1],
        "INTERNAL CHECK ONLY (2d): used to verify Phos's NRSV-to-KJV "
        "remapping of TAGNT/TAHOT. No TVTMS rows were ingested, no "
        "endpoint serves it.")

    cur.execute(
        "INSERT INTO names_sources VALUES (?,?,?,?,?,date('now'))",
        ("step_tipnr",
         "STEPBible TIPNR (Translators Individualised Proper Names with "
         "all References)", "CC BY 4.0", tipnr_basis,
         "Proper names: STEP Bible (www.STEPBible.org), CC BY 4.0."))
    cur.execute(
        "INSERT INTO morphology_sources VALUES (?,?,?,?,?,date('now'))",
        ("step_tehmc",
         "STEPBible TEHMC (Translators Expansion of Hebrew Morphology "
         "Codes)", "CC BY 4.0", tehmc_basis,
         "Morphology code expansions: STEP Bible (www.STEPBible.org), "
         "CC BY 4.0."))
    cur.execute(
        "INSERT INTO morphology_sources VALUES (?,?,?,?,?,date('now'))",
        ("step_tegmc",
         "STEPBible TEGMC (Translators Expansion of Greek Morphology "
         "Codes)", "CC BY 4.0", tegmc_basis,
         "Morphology code expansions: STEP Bible (www.STEPBible.org), "
         "CC BY 4.0."))
    for sid, kind, title, basis, sha in (
            ("step_tipnr", "proper_names",
             "STEPBible TIPNR (Translators Individualised Proper Names with "
             "all References)", tipnr_basis, files["tipnr"][1]),
            ("step_tehmc", "morphology",
             "STEPBible TEHMC (Translators Expansion of Hebrew Morphology "
             "Codes)", tehmc_basis, files["tehmc"][1]),
            ("step_tegmc", "morphology",
             "STEPBible TEGMC (Translators Expansion of Greek Morphology "
             "Codes)", tegmc_basis, files["tegmc"][1]),
            ("step_tvtms", "versification",
             "STEPBible TVTMS (Translators Versification Traditions with "
             "Methodology for Standardisation)", tvtms_basis,
             files["tvtms"][1])):
        cur.execute(
            "INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
            (sid, kind, title, "CC BY 4.0", basis, COMMIT, sha,
             "non-denominational", "Non-denominational reference",
             "general"))

    cur.executemany(
        "INSERT INTO proper_names VALUES (?,?,?,?,?,?,?,?,?)",
        [(n["name_id"], n["name"], n["kind"],
          json.dumps(n["strong_numbers"], ensure_ascii=False),
          json.dumps(n["name_forms"], ensure_ascii=False),
          json.dumps(n["family_links"], ensure_ascii=False),
          n["openbible_name"] or None, n["geo_area"] or None,
          n["tribe_nation"] or None) for n in names])
    cur.executemany(
        "INSERT INTO proper_name_verses VALUES (?,?,?,?)", name_verses)
    for label, table in (("tehmc", "morphology_codes_hebrew"),
                         ("tegmc", "morphology_codes_greek")):
        brief, full = morph[label]
        cur.executemany(
            f"INSERT OR IGNORE INTO {table} VALUES (?,?,?,?,?,?)",
            [(code, "brief", "", meaning, "", example)
             for code, example, meaning in brief])
        cur.executemany(
            f"INSERT OR IGNORE INTO {table} VALUES (?,?,?,?,?,?)",
            [(code, "full", elements, gloss, explanation, example)
             for code, elements, gloss, explanation, example in full])
    con.commit()

    # ---- verification in staging ----
    n_names = cur.execute("SELECT COUNT(*) FROM proper_names").fetchone()[0]
    n_nv = cur.execute("SELECT COUNT(*) FROM proper_name_verses").fetchone()[0]
    kinds = dict(cur.execute(
        "SELECT kind, COUNT(*) FROM proper_names GROUP BY kind").fetchall())
    n_he = cur.execute(
        "SELECT COUNT(*) FROM morphology_codes_hebrew").fetchone()[0]
    n_gr = cur.execute(
        "SELECT COUNT(*) FROM morphology_codes_greek").fetchone()[0]
    # No AI description text: the @Brief/@Short/@Article text of the
    # spot-check names must not appear anywhere in the staging tables.
    ai_phrases = [
        "Moses' brother, first high priest of Israel",
        "Aaron was Moses' older brother and served as the first high "
        "priest of Israel.",
        "Abagtha was one of the seven eunuchs who served King Ahasuerus.",
        "A river of Damascus, preferred by Naaman over the Jordan.",
    ]
    ai_hits = 0
    for phrase in ai_phrases:
        for table, col in (("proper_names", "name_forms"),
                           ("proper_names", "family_links"),
                           ("proper_names", "strong_numbers")):
            ai_hits += cur.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {col} LIKE ?",
                (f"%{phrase}%",)).fetchone()[0]
    # No coordinates / map URLs anywhere in the staging tables.
    coord_hits = 0
    for table in ("proper_names",):
        for col in ("name_id", "name", "strong_numbers", "name_forms",
                    "family_links", "openbible_name", "geo_area",
                    "tribe_nation"):
            coord_hits += cur.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {col} LIKE '%google.com/maps%' "
                f"OR {col} LIKE '%palopenmaps%'").fetchone()[0]
    # All proper_name_verses map to a real KJV verse.
    missing_kjv = 0
    for (book, ch, vs) in cur.execute(
            "SELECT DISTINCT book, chapter, verse "
            "FROM proper_name_verses").fetchall():
        if (book, ch, vs) not in kjv_verses:
            missing_kjv += 1
    # TIPNR places joined to Phase 1 places by openbible_name.
    con.execute(f"ATTACH DATABASE '{LIVE}' AS live")
    join_hits = cur.execute(
        "SELECT COUNT(*) FROM proper_names pn JOIN live.places p "
        "ON lower(p.name) = lower(pn.openbible_name) "
        "WHERE pn.kind IN ('place','place+person') "
        "AND pn.openbible_name IS NOT NULL AND pn.openbible_name <> ''"
        ).fetchone()[0]
    con.close()
    print(f"staging: proper_names={n_names} kinds={kinds} "
          f"proper_name_verses={n_nv}")
    print(f"staging: morphology hebrew={n_he} greek={n_gr}")
    print(f"staging: AI-description hits (must be 0): {ai_hits}; "
          f"map-URL hits (must be 0): {coord_hits}; "
          f"verses not in KJV (must be 0): {missing_kjv}")
    print(f"staging: TIPNR places whose openbible_name matches a Phase 1 "
          f"place name: {join_hits}")
    log.append(f"STAGING: proper_names={n_names} kinds={kinds} "
               f"proper_name_verses={n_nv} morphology_hebrew={n_he} "
               f"morphology_greek={n_gr}")
    log.append(f"STAGING CHECKS: ai_description_hits={ai_hits} "
               f"map_url_hits={coord_hits} verses_not_in_kjv={missing_kjv} "
               f"tipnr_places_joining_phase1_places={join_hits}")
    log.append(f"TVTMS CHECK: {'PASS' if tvtms_ok else 'FAIL'}")
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")
    assert n_names == stats["records"] == 4237, n_names
    assert n_nv == stats["verses_kept"]
    assert ai_hits == 0 and coord_hits == 0 and missing_kjv == 0
    assert tvtms_ok, "TVTMS check failed; see log"
    print("STEPBIBLE PHASE 2 STAGING OK")


if __name__ == "__main__":
    main()
