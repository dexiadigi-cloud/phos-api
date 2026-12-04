#!/usr/bin/env python3
"""Parse the ancient creeds (CCEL HTML) into a staging DB with the
`creeds` table.

One row per creed article:
  - "Apostles' Creed"          : 12 articles (numbered in source)
  - "Nicene Creed"             : 5 articles (the 5 paragraphs; the
                                 source numbers none)
  - "Athanasian Creed"         : 44 articles (numbered in source)
  - "Chalcedonian Definition"  : 1 article (the Definition proper)

CHALCEDON: no standalone CCEL page exists; the text comes from Schaff's
Creeds of Christendom Vol. II on CCEL, a two-column Greek/English table
with Schaff's footnotes embedded inline. Only the English column of the
definition paragraph is taken (the `<p id="iv.i.iii-p14">` cell plus its
continuation cell, ending "...has handed down to us."). Footnote spans
(class "mnote") and footnote-number superscripts (class "Note") are
dropped with a real parser (nested spans handled by an ancestor stack).
The Greek column, the Nicene re-affirmation that precedes the definition
in the full conciliar document, and Schaff's surrounding history prose
are excluded; the manifest records that only the definition paragraph is
the "Chalcedonian Definition" proper.

SOURCE DEFECTS (kept, logged, not silently fixed):
  * Apostles' Creed article 11 is printed "1l." (lowercase L) in the
    source; normalised to 11 (sequence is unambiguous).
  * Nicene Creed keeps the bracketed "[and the Son]" (filioque) as
    printed in the source.
"""
import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path

RAW = Path.home() / "workspace/scripture-desk/data/raw_direct_20261114/ancient-creeds"
OUT = Path.home() / "workspace/scripture-desk/data/staging/ccel16_ancient_creeds.db"
LOG = Path.home() / "workspace/scripture-desk/data/staging/ccel16_ancient_creeds.log"

SOURCE_ID = "ancient_creeds"
SOURCE_TITLE = ("The Ancient Creeds: Apostles', Nicene (381), Athanasian, "
                "Chalcedonian (451)")
RIGHTS_BASIS = ("PD by age; CCEL pages source, credit CCEL + source link, "
                "text only; Chalcedon taken from Schaff's Creeds of "
                "Christendom Vol. II on CCEL (no standalone CCEL page).")
ATTRIBUTION = ("Christian Classics Ethereal Library (CCEL); "
               "Philip Schaff, Creeds of Christendom")

LOG_LINES = []


def log(msg):
    print(msg)
    LOG_LINES.append(msg)


def clean_text(s):
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    return s


# ------------------------------------------------------------ small creeds
class ParagraphParser(HTMLParser):
    """Collect the text of each <p> in <body>, in order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paras = []
        self.cur = None
        self.in_body = False

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.in_body = True
        if self.in_body and tag == "p":
            if self.cur is not None:
                self.paras.append(" ".join(self.cur))
            self.cur = []

    def handle_endtag(self, tag):
        if tag == "body":
            if self.cur is not None:
                self.paras.append(" ".join(self.cur))
                self.cur = None
            self.in_body = False

    def handle_data(self, data):
        if self.cur is not None:
            self.cur.append(data)


def parse_numbered(fname, volume, expect, first_start, last_start):
    raw = (RAW / fname).read_text(encoding="utf-8", errors="replace")
    p = ParagraphParser()
    p.feed(raw)
    paras = [clean_text(x) for x in p.paras if clean_text(x)]
    assert len(paras) == expect, \
        f"{volume}: got {len(paras)} paragraphs, expected {expect}"
    rows = []
    for i, para in enumerate(paras):
        n = i + 1
        m = re.match(r"^1l\.\s+(.*)$", para)
        if m and n == 11:
            log(f"  NOTE: {volume} article 11 printed as '1l.' in source; "
                f"normalised to 11")
            body = m.group(1)
        else:
            m = re.match(rf"^{n}\.\s+(.*)$", para)
            assert m, f"{volume} article {n}: no leading number in {para[:60]!r}"
            body = m.group(1)
        assert body, f"{volume} article {n}: empty body"
        rows.append((volume, f"Article {n}", body))
    assert rows[0][2].startswith(first_start), \
        f"{volume} art 1 starts {rows[0][2][:60]!r}"
    assert rows[-1][2].startswith(last_start), \
        f"{volume} art {expect} starts {rows[-1][2][:60]!r}"
    log(f"  {volume}: {len(rows)} articles")
    return rows


def parse_nicene():
    raw = (RAW / "nicene-creed-ccel.html").read_text(
        encoding="utf-8", errors="replace")
    p = ParagraphParser()
    p.feed(raw)
    paras = [clean_text(x) for x in p.paras if clean_text(x)]
    assert len(paras) == 5, f"Nicene: got {len(paras)} paragraphs, expected 5"
    assert paras[0].startswith("I believe in one God, the Father Almighty")
    assert paras[-1].endswith("the life of the world to come. Amen.")
    assert "[and the Son]" in paras[3], "Nicene filioque bracket missing"
    rows = [( "Nicene Creed", f"Article {i + 1}", para)
            for i, para in enumerate(paras)]
    log("  Nicene Creed: 5 articles (paragraphs; source numbers none)")
    log("  NOTE: Nicene keeps the bracketed '[and the Son]' (filioque) "
        "as printed in the source (381 form).")
    return rows


# -------------------------------------------------------------- Chalcedon
class CellParser(HTMLParser):
    """Collect the text of each <td>, dropping mnote footnote spans and
    sup.Note footnote numbers (nested spans via an ancestor stack)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = []
        self.cur = None
        self.stack = []

    @staticmethod
    def _drop_root(tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        return (tag == "span" and "mnote" in cls) or \
               (tag == "sup" and "Note" in cls)

    def handle_starttag(self, tag, attrs):
        if tag == "td" and self.cur is None:
            self.cur = []
            self.stack = []
            return
        if self.cur is not None:
            parent = self.stack[-1] if self.stack else False
            self.stack.append(parent or self._drop_root(tag, attrs))

    def handle_endtag(self, tag):
        if tag == "td" and self.cur is not None and not self.stack:
            self.cells.append(" ".join(self.cur))
            self.cur = None
            return
        if self.cur is not None and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if self.cur is not None and not (self.stack and self.stack[-1]):
            self.cur.append(data)


def parse_chalcedon():
    raw = (RAW / "chalcedon-definition-schaff-creeds2-ccel.html").read_text(
        encoding="utf-8", errors="replace")
    p = CellParser()
    p.feed(raw)
    cells = [clean_text(c) for c in p.cells]
    main = next(c for c in cells
                if c.startswith("We, then, following the holy Fathers"))
    cont = next(c for c in cells
                if c.startswith("the prophets from the beginning"))
    text = clean_text(main + " " + cont)
    assert text.startswith("We, then, following the holy Fathers"), text[:60]
    assert text.endswith("has handed down to us."), text[-80:]
    assert not re.search(r"[\u0370-\u03ff\u1f00-\u1fff]", text), \
        "Greek characters leaked into Chalcedon English text"
    assert "Apollinaris" not in text, "Schaff footnote leaked into text"
    words = len(text.split())
    log(f"  Chalcedonian Definition: 1 article, {words} words "
        f"(English definition paragraph only; Greek column, footnotes, "
        f"and Schaff's surrounding prose excluded)")
    assert 190 <= words <= 230, f"unexpected Chalcedon word count {words}"
    return [("Chalcedonian Definition", "Article 1: The Definition of Faith",
             text)]


def main():
    rows = []
    rows += parse_numbered(
        "apostles-creed-ccel.html", "Apostles' Creed", 12,
        "I believe in God the Father, Almighty",
        "And the life everlasting. Amen.")
    rows += parse_nicene()
    rows += parse_numbered(
        "athanasian-creed-ccel.html", "Athanasian Creed", 44,
        "Whosoever will be saved, before all things",
        "This is the catholic faith, which except a man believe")
    rows += parse_chalcedon()
    assert len(rows) == 12 + 5 + 44 + 1, len(rows)
    for _v, t, tx in rows:
        assert t and tx and tx.strip()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.execute("CREATE TABLE creeds (id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, "
                "volume TEXT, title TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE INDEX idx_creeds_lookup ON creeds(source_id, volume, title)")
    con.execute("CREATE TABLE creeds_sources (source_id TEXT PRIMARY KEY, title TEXT, "
                "rights TEXT, rights_basis TEXT, attribution TEXT, retrieved TEXT)")
    con.execute("CREATE TABLE sources (source_id TEXT PRIMARY KEY, kind TEXT NOT NULL, "
                "title TEXT NOT NULL, rights TEXT NOT NULL, rights_basis TEXT NOT NULL, "
                "version TEXT, sha256 TEXT, tradition TEXT, tradition_label TEXT, "
                "sensitivity TEXT)")
    con.execute("INSERT INTO creeds_sources VALUES (?,?,?,?,?,?)",
                (SOURCE_ID, SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 ATTRIBUTION, "2026-11-14"))
    con.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?,?,?)",
                (SOURCE_ID, "creeds", SOURCE_TITLE, "Public Domain", RIGHTS_BASIS,
                 "CCEL HTML", None, "non-denominational",
                 "Early Church (ancient creeds)", "general"))
    con.executemany("INSERT INTO creeds (source_id, volume, title, text) VALUES (?,?,?,?)",
                    [(SOURCE_ID, v, t, x) for v, t, x in rows])
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM creeds").fetchone()[0]
    log(f"WROTE {OUT} : {n} rows")
    con.close()
    LOG.write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
