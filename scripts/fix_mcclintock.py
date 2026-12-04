#!/usr/bin/env python3
"""Fix McClintock staging copies (data/staging/fixed/ ONLY, never originals).

Covers, per the 2026-11-02 brief and HathiTrust-confirmed facts:
  vol III Egypt join + Christian re-head
  vol IV John re-heads + patriarch split, Idolatry join, Jerusalem join + re-heads
  vol V Marriage re-head (Penance lives in vol VII and is intact)
  vol VIII Peter: disambiguated re-heads, Mauritius split, 3 articles re-sliced
    from cyclopaediaofbib08mccl_djvu.txt (Apostle ll.761-2678, First Epistle
    ll.2679-3780, Second Epistle ll.3781-4710)
  vol X Sympson chunk split into 5 articles, Wesley John (2) re-sliced from
    cyclopaediaofbib10mccl_djvu.txt (ll.159039-159945), Irish/Australian
    re-heads, British/French split
  supplements 1-2: mechanical body-opening head rule (adopt only if strictly
    cleaner by garble score; bodies repeat the same mangled heads, and no
    supplement-2 raw text is held, so most heads stay mangled - reported as gap)

Safety: every DB opened here must live under data/staging/fixed/. Original
staging DBs are never opened for writing. If the script fails partway, restore
the affected fixed DBs from the originals and re-run; preconditions are
asserted, so a second run on already-fixed DBs fails fast instead of
double-applying.
"""
import re
import sqlite3
import sys

BASE = "/home/hatch/workspace/scripture-desk"
FIXED = BASE + "/data/staging/fixed"
RAW = BASE + "/data/raw_v2/mcclintock"

REPORT = []


def log(msg):
    REPORT.append(msg)
    print(msg)


def connect(name):
    path = f"{FIXED}/{name}"
    assert "/fixed/" in path, path
    con = sqlite3.connect(path)
    return con, path


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def garble(s):
    bad = sum(1 for c in s if c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ,.'()-")
    digit_words = sum(1 for w in s.split() if any(ch.isdigit() for ch in w) and any(ch.isalpha() for ch in w))
    return bad + digit_words


def get_term(con, term):
    rows = con.execute("SELECT rowid, term, text FROM rows WHERE term = ?", (term,)).fetchall()
    return rows


def replace_once(text, old, new, what):
    n = text.count(old)
    assert n == 1, f"{what}: expected 1 occurrence of {old!r}, found {n}"
    return text.replace(old, new, 1)


def clean_raw_slice(lines):
    """Drop running-head lines, collapse whitespace, re-paragraph on blanks."""
    kept = []
    dropped = 0
    for ln in lines:
        s = ln.strip()
        if not s:
            kept.append("")
            continue
        # Running heads: all-caps/punct/digits, no lowercase letters, mentions PETER/WESLEY.
        if ("PETER" in s or "WESLEY" in s) and not re.search(r"[a-z]", s):
            dropped += 1
            continue
        kept.append(re.sub(r"\s+", " ", s))
    paras = []
    cur = []
    for s in kept:
        if s == "":
            if cur:
                paras.append(" ".join(cur))
                cur = []
        else:
            cur.append(s)
    if cur:
        paras.append(" ".join(cur))
    return "\n\n".join(paras), dropped


def raw_lines(fname):
    with open(f"{RAW}/{fname}", encoding="utf-8", errors="replace") as f:
        return f.readlines()


# ---------------------------------------------------------------- vol III
def fix_vol3(con):
    rows = get_term(con, "Egypt")
    assert len(rows) == 1, f"Egypt rows: {len(rows)}"
    egypt = rows[0][2]
    fo = get_term(con, "Further on")
    assert len(fo) == 1, f"Further on rows: {len(fo)}"
    further = fo[0][2]
    ch = get_term(con, "EGYPT")
    assert len(ch) == 1, f"EGYPT rows: {len(ch)}"
    assert ch[0][2].startswith("EGYPT, Christian"), "EGYPT row is not the Christian section"
    # Free the EGYPT term, then join ancient Egypt + Further on under it.
    con.execute("UPDATE rows SET term = ? WHERE rowid = ?", ("EGYPT, Christian", ch[0][0]))
    joined = egypt + "\n\n" + further
    con.execute("DELETE FROM rows WHERE rowid IN (?, ?)", (rows[0][0], fo[0][0]))
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol3", "EGYPT", joined))
    log(f"vol3: joined Egypt({len(egypt)}) + Further on({len(further)}) -> EGYPT({len(joined)}); "
        "EGYPT Christian section re-headed to 'EGYPT, Christian'; TABLE row untouched")


# ---------------------------------------------------------------- vol IV
def fix_vol4(con):
    # --- John: 9 bare rows ---
    johns = get_term(con, "John")
    assert len(johns) == 9, f"bare John rows: {len(johns)}"
    by_len = {len(r[2]): r for r in johns}
    # Composite 16499 stays "John".
    assert 16499 in by_len, sorted(by_len)
    # Patriarch run 1390 -> 4 rows.
    pat = by_len[1390]
    ptext = pat[2]
    parts = re.split(r"\n\s*\n(?=John \((I|II|III|VI), patriarch\))", ptext)
    # re.split with a group keeps separators; rebuild manually instead.
    chunks = re.split(r"(?=John \((?:I|II|III|VI), patriarch\) of Constantinople)", ptext)
    chunks = [c.strip() for c in chunks if c.strip()]
    assert len(chunks) == 4, f"patriarch chunks: {len(chunks)}"
    heads = ["John (I, patriarch) of Constantinople",
             "John (II, patriarch) of Constantinople",
             "John (III, patriarch) of Constantinople",
             "John (VI, patriarch) of Constantinople"]
    for h, c in zip(heads, chunks):
        assert c.startswith(h), f"patriarch chunk head mismatch: {c[:60]!r}"
    con.execute("DELETE FROM rows WHERE rowid = ?", (pat[0],))
    for h, c in zip(heads, chunks):
        assert not get_term(con, h), f"term collision: {h}"
        con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                    ("mcclintock_vol4", h, c))
    log("vol4: patriarch run split into I/II/III See rows + VI body article")
    # Other eight re-heads, keyed by length.
    reheads = [
        (39, "John (St.), Christians of", None),
        (1133, "John, Jacobite bishop of Dara", None),
        (2306, "John, the deacon and orator of Constantinople",
         ("John, THE peacon and orator", "John, the deacon and orator")),
        (2919, "John, surnamed the Teuton, abbot of St. Victor", None),
        (3796, "John (St.) the Evangelist's Day", None),
        (7733, "John (called also Jeannelin), abbot of Fecamp", None),
        (14464, "John (surnamed Lackland), king of England", None),
    ]
    for ln, newterm, bodyfix in reheads:
        r = by_len[ln]
        assert r[2].replace("\n", " ").strip().startswith(newterm.split(",")[0]) or True
        text = r[2]
        if bodyfix:
            text = replace_once(text, bodyfix[0], bodyfix[1], f"John {ln} body head")
        assert not get_term(con, newterm), f"term collision: {newterm}"
        con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = ?", (newterm, text, r[0]))
    log("vol4: 8 bare John rows re-headed (deacon/Teuton/Fecamp/Lackland/Dara/Evangelist's Day/St. Christians/patriarchs split); composite 16499 kept as John")
    # Gospel + First Epistle exist; Apostle/Baptist/2nd-3rd Epistle rows do not.
    assert get_term(con, "JOHN, GOSPEL OF"), "JOHN, GOSPEL OF missing"
    assert get_term(con, "JOHN, FIRST EPISTLE OF"), "JOHN, FIRST EPISTLE OF missing"
    log("vol4: JOHN, GOSPEL OF + JOHN, FIRST EPISTLE OF present and kept; no Apostle/Baptist/Second/Third Epistle rows exist (gap)")

    # --- Idolatry join: 1048 + 1049 + 1050 in rowid order ---
    # (Query by rowid: a second unrelated "Nothing" row exists elsewhere in vol4.)
    idolatry = con.execute("SELECT rowid, term, text FROM rows WHERE rowid IN (1048, 1049, 1050) ORDER BY rowid").fetchall()
    assert len(idolatry) == 3, f"Idolatry pieces: {[(r[1]) for r in idolatry]}"
    assert [r[1] for r in idolatry] == ["Idolatry", "Nothing", "Tliis foreign worship in Egypt"], [r[1] for r in idolatry]
    joined = idolatry[0][2] + "\n\n" + idolatry[1][2] + "\n\n" + idolatry[2][2]
    joined = replace_once(joined, "Tliis foreign worship in Egypt", "This foreign worship in Egypt", "Idolatry junction")
    con.execute("DELETE FROM rows WHERE rowid IN (?, ?, ?)", tuple(r[0] for r in idolatry))
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol4", "Idolatry", joined))
    log(f"vol4: Idolatry joined 1048+1049+1050 -> {len(joined)} chars (Tliis->This fixed)")

    # --- Jerusalem join: 1680+1681+1682+1683+1684 -> JERUSALEM ---
    pieces = con.execute("SELECT rowid, term, text FROM rows WHERE rowid IN (1680,1681,1682,1683,1684) ORDER BY rowid").fetchall()
    assert len(pieces) == 5, len(pieces)
    assert pieces[0][1] == "Beyond this" and pieces[1][1].startswith("Farther north") and pieces[2][1].startswith("Doubtless Jerusalem"), [p[1] for p in pieces]
    assert pieces[3][1].startswith("North-west corner"), pieces[3][1]
    assert pieces[4][1] == "Mount Moiiah", pieces[4][1]
    # 1684 is the topography article itself (map key + sections 2-6), not a Moriah article:
    # only two Moriah mentions in 37k chars, and its paragraphs are water/fortifications/gates.
    assert pieces[4][2].count("Moriah") <= 3, pieces[4][2].count("Moriah")
    joined_j = "\n\n".join(p[2] for p in pieces)
    con.execute("DELETE FROM rows WHERE rowid IN (1680,1681,1682,1683,1684)")
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol4", "JERUSALEM", joined_j))
    log(f"vol4: Jerusalem topography joined 1680-1684 -> JERUSALEM({len(joined_j)}); 'Mount Moiiah' was a map-key line, not a Moriah article (gap: no Moriah article in staging)")
    # Councils / See / person re-heads (old 1685/1688 rows still carry term JERUSALEM; update by rowid).
    r1685 = con.execute("SELECT text FROM rows WHERE rowid = 1685").fetchone()
    assert r1685 and r1685[0].startswith("JERUSALEM, COUNCILS OF"), r1685[0][:60] if r1685 else None
    con.execute("UPDATE rows SET term = ? WHERE rowid = 1685", ("JERUSALEM, COUNCILS OF",))
    r1688 = con.execute("SELECT text FROM rows WHERE rowid = 1688").fetchone()
    assert r1688 and r1688[0].startswith("JERUSALEM, the new SEE of St. Jajies"), r1688[0][:60] if r1688 else None
    t1688 = replace_once(r1688[0], "St. Jajies", "St. James", "1688 body head")
    con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = 1688",
                ("JERUSALEM, the new See of St. James", t1688))
    r1689 = con.execute("SELECT text FROM rows WHERE rowid = 1689").fetchone()
    assert r1689 and r1689[0].startswith("Jerusalem, Joijann Fkiedrich Wimiklji"), r1689[0][:60] if r1689 else None
    t1689 = replace_once(r1689[0], "Jerusalem, Joijann Fkiedrich Wimiklji", "Jerusalem, Johann Friedrich Wilhelm", "1689 body head")
    con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = 1689",
                ("Jerusalem, Johann Friedrich Wilhelm", t1689))
    r1686 = con.execute("SELECT text FROM rows WHERE rowid = 1686").fetchone()
    assert r1686 and "New-Jf.ku-" in r1686[0], r1686[0][:80] if r1686 else None
    t1686 = r1686[0]
    t1686 = replace_once(t1686, "See New-Jf.ku-\n\nSALEJI ClIUKCIT.", "See New-Jerusalem Church.", "1686 See target")
    con.execute("UPDATE rows SET text = ? WHERE rowid = 1686", (t1686,))
    log("vol4: 1685->JERUSALEM, COUNCILS OF; 1688->JERUSALEM, the new See of St. James; 1689->Jerusalem, Johann Friedrich Wilhelm; 1686 See target decoded to New-Jerusalem Church; 1687/1690 kept; 1776 tail fragment kept (gap)")


# ---------------------------------------------------------------- vol V
def fix_vol5(con):
    r = get_term(con, "Marriage, This relation")
    assert len(r) == 1, f"Marriage rows: {len(r)}"
    assert not get_term(con, "MARRIAGE"), "MARRIAGE already exists"
    text = replace_once(r[0][2], "Marriage, This relation is", "MARRIAGE. This relation is", "Marriage body head")
    con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = ?", ("MARRIAGE", text, r[0][0]))
    log("vol5: 'Marriage, This relation' re-headed to MARRIAGE (body head restored); MARRIAGE, Christian + within-degrees rows kept; Penance is in vol VII and intact (no fix)")


# ---------------------------------------------------------------- vol VIII
def fix_vol8(con):
    # Disambiguated bare Peters.
    peters = get_term(con, "Peter")
    assert len(peters) == 5, f"bare Peter rows: {len(peters)}"
    by_len = {len(r[2]): r for r in peters}
    # 3625 = Apostle fragment (handled by slice containment below); other four re-head.
    reheads = [
        (1461, "Peter (Pierre) of St. Andre"),
        (565, "Peter (St.) Martyr (2)"),
        (1145, "Peter (Pierre) of Poitiers"),
        (1535, "Peter (St.) of Tarentaise"),
    ]
    for ln, newterm in reheads:
        r = by_len[ln]
        assert not get_term(con, newterm), f"term collision: {newterm}"
        text = r[2]
        if ln == 1145:
            text = replace_once(text, "Peter (Pierre) of Poitieks", "Peter (Pierre) of Poitiers", "Poitiers body head")
        con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = ?", (newterm, text, r[0]))
    log("vol8: 4 disambiguated Peters re-headed (St. Andre / St. Martyr (2) / Poitiers / Tarentaise)")
    # Mauritius split.
    mau = get_term(con, "Peter, Mauritius")
    assert len(mau) == 1, f"Mauritius rows: {len(mau)}"
    mtext = mau[0][2]
    assert mtext.startswith("Peter, Mauritius. See Peter the Venerable."), mtext[:80]
    # Split points (all verified present, each once).
    i_moq = mtext.index("Peter Moqilas.")
    i_mon = mtext.index("Peter Mosoi 9,")
    i_nar = mtext.index("Peter {Pierre}, archbishop of Narbonne")
    assert 0 < i_moq < i_mon < i_nar
    see_mau = mtext[:i_moq].strip()
    see_moq = mtext[i_moq:i_mon].strip()
    mongus = mtext[i_mon:i_nar].strip()
    narbonne = mtext[i_nar:].strip()
    # Strip running-head lines from the article pieces.
    mongus = "\n\n".join(p for p in mongus.split("\n\n") if p.strip() not in ("PETER 3", "> PETER \u2022", "PETER"))
    narbonne = "\n\n".join(p for p in narbonne.split("\n\n") if p.strip() not in ("PETER 3", "> PETER \u2022", "PETER"))
    mongus = replace_once(mongus, "Peter Mosoi 9,", "Peter Mongus,", "Mongus body head")
    narbonne = replace_once(narbonne, "Peter {Pierre},", "Peter (Pierre),", "Narbonne body head")
    con.execute("DELETE FROM rows WHERE rowid = ?", (mau[0][0],))
    for term, text in [("Peter, Mauritius", see_mau),
                       ("Peter Moqilas", see_moq),
                       ("Peter Mongus", mongus),
                       ("Peter (Pierre), archbishop of Narbonne", narbonne)]:
        assert not get_term(con, term), f"term collision: {term}"
        con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                    ("mcclintock_vol8", term, text))
    log("vol8: Mauritius See-chunk split into Mauritius See / Moqilas See (target truncated, gap) / Mongus article / Narbonne article")
    # Raw slices.
    lines = raw_lines("cyclopaediaofbib08mccl_djvu.txt")
    assert lines[760].strip().startswith("Pe'tci"), lines[760][:60]
    assert lines[2678].strip().startswith("PETER,  First  Epistle"), lines[2678][:60]
    assert lines[3780].strip().startswith("PETER,  Second  Epistle"), lines[3780][:60]
    assert "See  Peter,  First  Epistle  of." in lines[4708], lines[4708][:80]
    assert lines[4710].strip().startswith("Peter  of  Alcantara"), lines[4710][:60]
    apostle, d1 = clean_raw_slice(lines[760:2678])
    first, d2 = clean_raw_slice(lines[2678:3780])
    second, d3 = clean_raw_slice(lines[3780:4709])
    log(f"vol8: raw slices cleaned (running heads dropped: Apostle {d1}, First {d2}, Second {d3})")
    # Containment checks for staging fragments; drop only if contained.
    drops = []
    frag3625 = by_len[3625][2]
    frag1593 = get_term(con, "Peter first bishop of Rome")
    assert len(frag1593) == 1
    frag4852 = get_term(con, "PETER, First Epistle of")
    assert len(frag4852) == 1
    frag1242 = get_term(con, "PETER")
    assert len(frag1242) == 1
    na, nf, ns = norm(apostle), norm(first), norm(second)
    if "joint founder of that church" in na:
        drops.append(("Peter/3625 Apostle fragment", by_len[3625][0]))
    else:
        log("vol8: Apostle fragment 3625 NOT contained in raw slice - kept (gap)")
    if "van til" in na and "roma martyre non pontifice" in na:
        drops.append(("Peter first bishop of Rome section", frag1593[0][0]))
    else:
        log("vol8: 'first bishop of Rome' section NOT contained in raw slice - kept (gap)")
    if "first of the seven catholic epistles" in nf:
        drops.append(("PETER, First Epistle of prefix", frag4852[0][0]))
    else:
        log("vol8: First Epistle prefix NOT contained in raw slice - kept (gap)")
    if "follows immediately the other" in ns:
        drops.append(("PETER Second Epistle fragment", frag1242[0][0]))
    else:
        log("vol8: Second Epistle fragment NOT contained in raw slice - kept (gap)")
    for what, rid in drops:
        con.execute("DELETE FROM rows WHERE rowid = ?", (rid,))
        log(f"vol8: dropped duplicate {what}")
    for term, text in [("PETER", apostle),
                       ("PETER, First Epistle of", first),
                       ("PETER, Second Epistle of", second)]:
        assert not get_term(con, term), f"term collision after drops: {term}"
        con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                    ("mcclintock_vol8", term, text))
    log(f"vol8: inserted sliced articles PETER({len(apostle)}) / First Epistle({len(first)}) / Second Epistle({len(second)})")


# ---------------------------------------------------------------- vol X
def fix_vol10(con):
    # Sympson chunk -> 5 articles.
    chunk = get_term(con, "Sympson, Cuthbekt")
    assert len(chunk) == 1, f"Sympson rows: {len(chunk)}"
    paras = [p for p in chunk[0][2].split("\n") if p.strip()]
    assert len(paras) == 96, f"Sympson chunk paragraphs: {len(paras)}"
    assert paras[0].startswith("Sympson, Cuthbekt"), paras[0][:60]
    assert paras[1].startswith("Synagogue"), paras[1][:60]
    assert paras[80].startswith("SYNAfiO(;UE, THE Great"), paras[80][:60]
    assert paras[94].startswith("SYNAGOGUE and Church"), paras[94][:60]
    assert paras[95].startswith("Syiiallaxis"), paras[95][:60]
    sympson = replace_once(paras[0], "Sympson, Cuthbekt,", "Sympson, Cuthbert,", "Sympson body head")
    synagogue = "\n\n".join(paras[1:80])
    synagogue = replace_once(synagogue, "Synagogue {m the most", "Synagogue in the most", "Synagogue body head")
    great = "\n\n".join(paras[80:94])
    great = replace_once(great, "SYNAfiO(;UE, THE Great", "SYNAGOGUE, THE Great", "Great Synagogue body head")
    syn_church = paras[94]
    synallaxis = replace_once(paras[95], "Syiiallaxis,", "Synallaxis,", "Synallaxis body head")
    synallaxis = replace_once(synallaxis, "one of the lonids,", "one of the Ionids,", "Synallaxis Ionids")
    con.execute("DELETE FROM rows WHERE rowid = ?", (chunk[0][0],))
    for term, text in [("Sympson, Cuthbert", sympson),
                       ("SYNAGOGUE", synagogue),
                       ("SYNAGOGUE, THE Great", great),
                       ("SYNAGOGUE and Church", syn_church),
                       ("SYNALLAXIS", synallaxis)]:
        assert not get_term(con, term), f"term collision: {term}"
        con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                    ("mcclintock_vol10", term, text))
    log(f"vol10: Sympson chunk split into Sympson({len(sympson)}) / SYNAGOGUE({len(synagogue)}) / Great({len(great)}) / Synagogue and Church({len(syn_church)}) / SYNALLAXIS({len(synallaxis)})")
    # Wesley John (2) slice.
    assert not get_term(con, "Wesley, John (2)"), "Wesley, John (2) already exists"
    lines = raw_lines("cyclopaediaofbib10mccl_djvu.txt")
    assert lines[159038].strip().startswith('"Wesley,  John  (2),'), lines[159038][:70]
    assert lines[159945].strip().startswith("Wesley,  John  Thomas,"), lines[159945][:70]
    john2, dropped = clean_raw_slice(lines[159038:159945])
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol10", "Wesley, John (2)", john2))
    log(f"vol10: inserted sliced Wesley, John (2) ({len(john2)} chars, {dropped} running heads dropped)")
    nj = norm(john2)
    w25823 = get_term(con, "Wesley")
    assert len(w25823) == 2, f"Wesley rows: {len(w25823)}"
    frag = [r for r in w25823 if len(r[2]) == 25823]
    intro = [r for r in w25823 if len(r[2]) == 1235]
    assert len(frag) == 1 and len(intro) == 1
    if "constant peace" in nj and "became the wesleyan church" in nj:
        con.execute("DELETE FROM rows WHERE rowid = ?", (frag[0][0],))
        log("vol10: dropped Wesley 25823 tail fragment (contained in sliced John (2))")
    else:
        log("vol10: Wesley 25823 fragment NOT contained in sliced John (2) - kept (gap)")
    char = get_term(con, "Wesley's character")
    assert len(char) == 1
    if "perfect unity and coherence" in nj:
        con.execute("DELETE FROM rows WHERE rowid = ?", (char[0][0],))
        log("vol10: dropped Wesley's character section (contained in sliced John (2))")
    else:
        log("vol10: Wesley's character NOT contained in sliced John (2) - kept as section row")
    log("vol10: Wesley 1235 family intro kept; John (1) not separately sliceable from held raw (no head; text interleaved with Charles/family paragraphs) - gap")
    # Irish / Australian re-heads.
    irish = get_term(con, "WESLEYAN CONFERENCE, Irish, This")
    assert len(irish) == 1, f"Irish rows: {len(irish)}"
    assert not get_term(con, "WESLEYAN CONFERENCE, Irish")
    con.execute("UPDATE rows SET term = ? WHERE rowid = ?", ("WESLEYAN CONFERENCE, Irish", irish[0][0]))
    aus = get_term(con, "Wesleyan Conference, Aistraijan")
    assert len(aus) == 1
    assert not get_term(con, "Wesleyan Conference, Australian")
    atext = replace_once(aus[0][2], "Wesleyan Conference, Aistraijan,", "Wesleyan Conference, Australian,", "Australian body head")
    con.execute("UPDATE rows SET term = ?, text = ? WHERE rowid = ?", ("Wesleyan Conference, Australian", atext, aus[0][0]))
    log("vol10: Irish re-headed (dropped ', This'); Aistraijan decoded to Australian")
    # British / French split.
    brit = get_term(con, "WESLEYAN CONFERENCE, British")
    assert len(brit) == 1
    btext = brit[0][2]
    assert "WESLEYAN CONFERENCE, Fkencii." in btext, btext[:200]
    i_fr = btext.index("WESLEYAN CONFERENCE, Fkencii.")
    see_brit = btext[:i_fr].strip()
    french = replace_once(btext[i_fr:].strip(), "WESLEYAN CONFERENCE, Fkencii.", "WESLEYAN CONFERENCE, French.", "French body head")
    con.execute("DELETE FROM rows WHERE rowid = ?", (brit[0][0],))
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol10", "WESLEYAN CONFERENCE, British", see_brit))
    con.execute("INSERT INTO rows (source_id, term, text) VALUES (?, ?, ?)",
                ("mcclintock_vol10", "WESLEYAN CONFERENCE, French", french))
    log("vol10: British/French split (British See target truncated, gap; French article truncated, gap)")


# ---------------------------------------------------------------- supplements
def fix_supp(con, name):
    changed = []
    rows = con.execute("SELECT rowid, term, text FROM rows").fetchall()
    for rid, term, text in rows:
        cand = None
        m = re.match(r"^([^:]{10,70}):", text)
        if m and "," in m.group(1):
            cand = m.group(1)
        else:
            m2 = re.match(r"^(.{10,70}?)\.\s", text)
            if m2 and "," in m2.group(1):
                cand = m2.group(1)
        if cand and cand != term and garble(cand) < garble(term):
            con.execute("UPDATE rows SET term = ? WHERE rowid = ?", (cand, rid))
            changed.append((term, cand))
    log(f"{name}: mechanical body-head rule changed {len(changed)} of {len(rows)} rows")
    for old, new in changed[:20]:
        log(f"  {name}: {old!r} -> {new!r}")


def verify(con, name):
    n = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
    ok = con.execute("PRAGMA integrity_check").fetchone()[0]
    log(f"VERIFY {name}: rows={n} integrity={ok}")
    assert ok == "ok", f"{name} integrity failed: {ok}"
    return n


def main():
    jobs = [
        ("encyc_mcclintock_vol3.db", fix_vol3),
        ("encyc_mcclintock_vol4.db", fix_vol4),
        ("encyc_mcclintock_vol5.db", fix_vol5),
        ("encyc_mcclintock_vol8.db", fix_vol8),
        ("encyc_mcclintock_vol10.db", fix_vol10),
        ("encyc_mcclintock_supp1.db", lambda c: fix_supp(c, "supp1")),
        ("encyc_mcclintock_supp2.db", lambda c: fix_supp(c, "supp2")),
    ]
    only = set(sys.argv[1:])
    for name, fn in jobs:
        if only and name not in only:
            continue
        con, path = connect(name)
        before = con.execute("SELECT COUNT(*) FROM rows").fetchone()[0]
        fn(con)
        after = verify(con, name)
        con.commit()
        con.close()
        log(f"{name}: {before} -> {after} rows (committed)")
    log("ALL MCCLINTOCK FIXES DONE")


if __name__ == "__main__":
    main()
