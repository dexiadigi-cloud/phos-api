"""Read-only access to the Phos study database (``data/study.db``).

Holds public-domain study resources, separate from the scripture corpus::

    sources(source_id PK, kind, title, rights, rights_basis, version, sha256)
    commentaries(id, source_id, book, book_order, start_chapter, start_verse,
                 end_chapter, end_verse, text)  -- verse 0 = whole chapter
    sermons(id, source_id, book, book_order, start_chapter, start_verse,
            end_chapter, end_verse, title, text)  -- verse 0 = whole chapter
    sermon_sources(source_id PK, title, rights, rights_basis, attribution,
                   retrieved)
    theology(id, source_id, volume, title, text)
    theology_sources(source_id PK, title, rights, rights_basis, attribution,
                     retrieved)
    fathers(id, source_id, volume, title, text)
    fathers_sources(source_id PK, title, rights, rights_basis, attribution,
                    retrieved)
    creeds(id, source_id, volume, title, text)
    creeds_sources(source_id PK, title, rights, rights_basis, attribution,
                   retrieved)
    synonyms(id, source_id, term, text)
    synonym_sources(source_id PK, title, rights, rights_basis, attribution,
                    retrieved)
    crossrefs(book, book_order, chapter, verse,
              ref_book, ref_book_order, ref_chapter, ref_verse)
    devotionals(id, source_id, day 1..366, part, title, anchor_ref, body)
    liturgy_sources(id, edition, title, source_url, retrieved_utc, rights_basis)
    liturgy(id, source_id, office, section, label, seq, speaker, kind,
            text, sidenote)
    lexicon_sources(source_id PK, title, rights, rights_basis, attribution,
                    commit_hash, retrieved, sha256)
    lexicon(id, strongs_number, language, lemma, transliteration, definition,
            gloss, source_id, extra)  -- Strong's/BDB/STEPBible word studies
    places(place_id, name, modern_name, latitude, longitude, confidence,
           score, place_type) -- OpenBible.info geocoding, CC BY 4.0
    place_verses(place_id, book, chapter, verse)
    proper_names(name_id, name, kind, strong_numbers, name_forms,
                 family_links, openbible_name, geo_area, tribe_nation)
                 -- STEPBible TIPNR, CC BY 4.0, structured part only
    proper_name_verses(name_id, book, chapter, verse)
    morphology_codes_hebrew / morphology_codes_greek(code, scope, elements,
                 gloss, explanation, example) -- STEPBible TEHMC/TEGMC,
                 CC BY 4.0
    topics_openbible(topic, verse_ref, book, chapter, verse, end_chapter,
                 end_verse, vote_rank) -- OpenBible.info Topical Bible,
                 CC BY 4.0, curated 77 topics only; vote_rank is an
                 internal ordering field, never served

The database is opened in read-only URI mode and never written to.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import unicodedata
from pathlib import Path

DB_PATH = Path(
    os.environ.get(
        "PHOS_STUDY_DB_PATH",
        Path(__file__).resolve().parent.parent / "data" / "study.db",
    )
)

COMMENTARY_SOURCES = (
    "matthew_henry",
    "jfb",
    "barnes_nt",
    "gill",
    "clarke",
    "calvin",
    "keil_delitzsch",
    "treasury_of_david",
    "egt",
    "poole",
    "barnes_ot",
    "hodge_pauline",
    "ryle",
    "expositor_bible",
    "wesley_notes",
    "trench_seven_churches",
    "maclaren",
    "owen_hebrews",
)
SERMON_SOURCES = ("simeon", "mcheyne", "spurgeon_sermons", "whitefield")
THEOLOGY_SOURCES = ("fundamentals", "aa_hodge", "edwards", "hodge_systematic")
FATHERS_SOURCES = ("anf", "npnf")
CREEDS_SOURCES = ("westminster", "heidelberg", "ancient_creeds",
                    "baptist_catechisms")
SYNONYM_SOURCES = ("trench_synonyms",)
DICTIONARY_SOURCES = (
    "easton",
    "hitchcock",
    "isbe",
    "naves",
    "smith",
    "torrey",
    "webster1913",
    "abbott_smith",
)
DEVOTIONAL_SOURCES = ("spurgeon", "daily_light", "my_utmost",
                      "practice_presence", "imitation_christ",
                      "faiths_checkbook")
PRAYER_EDITIONS = ("1662", "1928")
PRAYER_OFFICES = ("morning", "evening")
LEXICON_SOURCES = (
    "strongs",
    "bdb",
    "step_tbesh",
    "step_tbesg",
    "step_tflsj",
    "step_tflsjx",
)


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _query(sql: str, params: tuple = ()) -> list[dict]:
    with _connect() as con:
        return [dict(row) for row in con.execute(sql, params)]


def get_sources() -> list[dict]:
    """Rights metadata for every ingested study source.

    Includes the tradition label (see scripts/add_tradition_labels.py):
    the author's or editor's church tradition, or the character of the
    work itself for non-doctrinal references.
    """
    return _query(
        "SELECT source_id, kind, title, rights, rights_basis, version, "
        "tradition, tradition_label, sensitivity "
        "FROM sources ORDER BY kind, source_id"
    )


def commentaries_covering(
    book_order: int,
    chapter: int,
    verse: int,
    source_id: str | None = None,
) -> list[dict]:
    """Commentary entries whose range covers one verse key.

    ``start_verse = 0`` means the start of the chapter; ``end_verse = 0``
    means the end of the chapter. Whole-chapter comments (both 0) therefore
    cover every verse of the chapter.
    """
    params: list = [book_order]
    source_filter = ""
    if source_id is not None:
        source_filter = "AND source_id = ?"
        params.append(source_id)
    params += [chapter, chapter, verse, chapter, chapter, verse]
    return _query(
        f"""SELECT id, source_id, book, start_chapter, start_verse,
                   end_chapter, end_verse, text
            FROM commentaries
            WHERE book_order = ? {source_filter}
              AND (start_chapter < ? OR (start_chapter = ? AND start_verse <= ?))
              AND (end_chapter > ?
                   OR (end_chapter = ? AND (end_verse = 0 OR end_verse >= ?)))
            ORDER BY start_chapter, start_verse, id""",
        tuple(params),
    )


def get_sermon_sources() -> list[dict]:
    """Rights metadata plus entry counts for every sermon source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM sermon_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN sermons d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def sermons_covering(
    book_order: int,
    chapter: int,
    verse: int,
    source_id: str | None = None,
) -> list[dict]:
    """Sermon entries whose range covers one verse key.

    Same range semantics as :func:`commentaries_covering`: ``start_verse = 0``
    means the start of the chapter; ``end_verse = 0`` means the end of the
    chapter. Whole-chapter sermons (both 0) therefore cover every verse of
    the chapter.
    """
    params: list = [book_order]
    source_filter = ""
    if source_id is not None:
        source_filter = "AND source_id = ?"
        params.append(source_id)
    params += [chapter, chapter, verse, chapter, chapter, verse]
    return _query(
        f"""SELECT id, source_id, book, title, start_chapter, start_verse,
                   end_chapter, end_verse, text
            FROM sermons
            WHERE book_order = ? {source_filter}
              AND (start_chapter < ? OR (start_chapter = ? AND start_verse <= ?))
              AND (end_chapter > ?
                   OR (end_chapter = ? AND (end_verse = 0 OR end_verse >= ?)))
            ORDER BY start_chapter, start_verse, id""",
        tuple(params),
    )


def get_theology_sources() -> list[dict]:
    """Rights metadata plus entry counts for every theology source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM theology_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN theology d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def lookup_theology(
    query: str,
    source_id: str | None = None,
    volume: str | None = None,
) -> list[dict]:
    """Theology entries whose title matches a query (case-insensitive).

    Matches ``%query%`` against the entry title. ``source_id`` restricts
    to one theology source; ``volume`` restricts to one volume within a
    source (e.g. "1".."12" for fundamentals, "System of Theology" or
    "Commentary on the Confession of Faith" for aa_hodge).
    Returns entries ordered by source, each joined with its source's rights
    metadata.
    """
    source_filter = ""
    volume_filter = ""
    params: list = ["%" + query.strip().lower() + "%"]
    if source_id is not None:
        source_filter = "AND t.source_id = ?"
        params.append(source_id)
    if volume is not None:
        volume_filter = "AND t.volume = ?"
        params.append(volume)
    return _query(
        f"""SELECT t.id, t.source_id, t.volume, t.title, t.text,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM theology t
            JOIN theology_sources s ON s.source_id = t.source_id
            WHERE lower(t.title) LIKE ?
              {source_filter}
              {volume_filter}
            ORDER BY t.source_id, t.id""",
        tuple(params),
    )


def get_synonym_sources() -> list[dict]:
    """Rights metadata plus entry counts for every synonym source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM synonym_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN synonyms d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def lookup_synonyms(term: str, source_id: str | None = None) -> list[dict]:
    """Synonym entries for one term (case-insensitive substring match).

    Trench's entries are headed like "§ xii. agapao / phileo — love", so
    the match is ``%term%`` against the term, not an exact match.
    Returns entries ordered by source, each joined with its source's rights
    metadata.
    """
    source_filter = ""
    params: list = ["%" + term.strip().lower() + "%"]
    if source_id is not None:
        source_filter = "AND d.source_id = ?"
        params.append(source_id)
    return _query(
        f"""SELECT d.term, d.text, d.source_id,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM synonyms d
            JOIN synonym_sources s ON s.source_id = d.source_id
            WHERE lower(d.term) LIKE ?
              {source_filter}
            ORDER BY d.source_id, d.id""",
        tuple(params),
    )


def get_fathers_sources() -> list[dict]:
    """Rights metadata plus entry counts for every fathers source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM fathers_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN fathers d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def lookup_fathers(
    query: str,
    source_id: str | None = None,
    volume: str | None = None,
) -> list[dict]:
    """Fathers entries whose title matches a query (case-insensitive).

    Matches ``%query%`` against the entry title. ``source_id`` restricts
    to one fathers source (anf, npnf); ``volume`` restricts to one volume
    within a source (e.g. "ANF Vol. I", "NPNF Series I, Vol. II").
    Returns entries ordered by source, each joined with its source's rights
    metadata.
    """
    source_filter = ""
    volume_filter = ""
    params: list = ["%" + query.strip().lower() + "%"]
    if source_id is not None:
        source_filter = "AND t.source_id = ?"
        params.append(source_id)
    if volume is not None:
        volume_filter = "AND t.volume = ?"
        params.append(volume)
    return _query(
        f"""SELECT t.id, t.source_id, t.volume, t.title, t.text,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM fathers t
            JOIN fathers_sources s ON s.source_id = t.source_id
            WHERE lower(t.title) LIKE ?
              {source_filter}
              {volume_filter}
            ORDER BY t.source_id, t.id""",
        tuple(params),
    )


def get_creeds_sources() -> list[dict]:
    """Rights metadata plus entry counts for every creeds source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM creeds_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN creeds d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def lookup_creeds(
    query: str,
    source_id: str | None = None,
    volume: str | None = None,
) -> list[dict]:
    """Creeds entries whose title matches a query (case-insensitive).

    Matches ``%query%`` against the entry title. ``source_id`` restricts
    to one creeds source (westminster, heidelberg, ancient_creeds);
    ``volume`` restricts to one volume within a source (e.g.
    "Larger Catechism", "Heidelberg Catechism", "Apostles' Creed").
    Returns entries ordered by source, each joined with its source's rights
    metadata.
    """
    source_filter = ""
    volume_filter = ""
    params: list = ["%" + query.strip().lower() + "%"]
    if source_id is not None:
        source_filter = "AND t.source_id = ?"
        params.append(source_id)
    if volume is not None:
        volume_filter = "AND t.volume = ?"
        params.append(volume)
    return _query(
        f"""SELECT t.id, t.source_id, t.volume, t.title, t.text,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM creeds t
            JOIN creeds_sources s ON s.source_id = t.source_id
            WHERE lower(t.title) LIKE ?
              {source_filter}
              {volume_filter}
            ORDER BY t.source_id, t.id""",
        tuple(params),
    )


def crossrefs_for(
    book_order: int, chapter: int, verse: int
) -> list[dict]:
    """TSK cross-references for one verse key, in canonical order."""
    return _query(
        """SELECT ref_book, ref_chapter, ref_verse
           FROM crossrefs
           WHERE book_order = ? AND chapter = ? AND verse = ?
           ORDER BY ref_book_order, ref_chapter, ref_verse""",
        (book_order, chapter, verse),
    )


def devotional(source_id: str, day: int) -> dict[str, dict | None]:
    """Morning and evening devotional entries for one leap-year day number.

    A source with a single daily entry (part 'daily', e.g. Spurgeon's
    Faith's Checkbook) is served as the morning entry, following the
    My Utmost precedent (morning-only rows, evening null).
    """
    rows = _query(
        """SELECT part, title, anchor_ref, body FROM devotionals
           WHERE source_id = ? AND day = ?""",
        (source_id, day),
    )
    out: dict[str, dict | None] = {"morning": None, "evening": None}
    for r in rows:
        part = r["part"] if r["part"] in ("morning", "evening") else "morning"
        out[part] = {
            "title": r["title"],
            "anchor_ref": r["anchor_ref"],
            "body": r["body"],
        }
    return out


def prayer_office(edition: str, office: str) -> tuple[dict, list[dict]]:
    """One BCP office as ordered liturgy blocks plus its edition metadata.

    ``edition`` is the API-facing "1662"/"1928"; the DB keys editions
    as "bcp1662"/"bcp1928".
    """
    db_edition = f"bcp{edition}"
    meta = _query(
        "SELECT edition, title, rights_basis FROM liturgy_sources WHERE edition = ?",
        (db_edition,),
    )
    blocks = _query(
        """SELECT l.section, l.label, l.speaker, l.kind, l.text, l.sidenote
           FROM liturgy l
           JOIN liturgy_sources s ON s.id = l.source_id
           WHERE s.edition = ? AND l.office = ?
           ORDER BY l.seq""",
        (db_edition, f"{office}_prayer"),
    )
    return (meta[0] if meta else {}), blocks


def get_lexicon_sources() -> list[dict]:
    """Rights metadata plus entry counts for every lexicon source."""
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  COUNT(l.id) AS entries
           FROM lexicon_sources s
           LEFT JOIN lexicon l ON l.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def lookup_word(canonical: str, source_id: str | None = None) -> list[dict]:
    """Lexicon entries for one canonical Strong's number ('G3056').

    Number formats differ per source ('G3056' vs 'G0001'); the comparison
    normalizes both sides to letter + integer. Returns entries ordered by
    source, each joined with its source's rights metadata.
    """
    source_filter = ""
    params: list = [canonical]
    if source_id is not None:
        source_filter = "AND l.source_id = ?"
        params.append(source_id)
    return _query(
        f"""SELECT l.strongs_number, l.language, l.lemma, l.transliteration,
                   l.definition, l.gloss, l.source_id,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM lexicon l
            JOIN lexicon_sources s ON s.source_id = l.source_id
            WHERE substr(l.strongs_number, 1, 1)
                      || CAST(substr(l.strongs_number, 2) AS INTEGER) = ?
              {source_filter}
            ORDER BY l.source_id, l.id""",
        tuple(params),
    )


def get_dictionary_sources() -> list[dict]:
    """Rights metadata plus entry counts for every dictionary source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(d.id) AS entries
           FROM dictionary_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN dictionaries d ON d.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )


def normalize_greek_term(s: str) -> str:
    """Diacritic-stripped, lowercased Greek for accent-insensitive lookup.

    Used by lookup_dictionary against dictionaries.greek_term_norm
    (filled by the Abbott-Smith merge, Nov 18, 2026). Same rule as
    scripts/merge_abbott_smith_greek.py::norm_greek; keep in sync.
    Final sigma folds to sigma so a query ending in ς still matches.
    """
    nfkd = unicodedata.normalize("NFD", s)
    stripped = "".join(c for c in nfkd if unicodedata.category(c) != "Mn")
    return stripped.lower().replace("ς", "σ")


def lookup_dictionary(term: str, source_id: str | None = None) -> list[dict]:
    """Dictionary entries for one term (case-insensitive).

    Matches the garbled/stored term OR, for Abbott-Smith, the
    normalized Greek headword (dictionaries.greek_term_norm), so a
    query in real Greek — with or without accents, any case — finds
    the entry. Returns entries ordered by source, each joined with
    its source's rights metadata.
    """
    source_filter = ""
    params: list = [term.strip().lower(), normalize_greek_term(term.strip())]
    if source_id is not None:
        source_filter = "AND d.source_id = ?"
        params.append(source_id)
    return _query(
        f"""SELECT d.term, d.text, d.source_id, d.greek_term,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM dictionaries d
            JOIN dictionary_sources s ON s.source_id = d.source_id
            WHERE (lower(d.term) = ? OR d.greek_term_norm = ?)
              {source_filter}
            ORDER BY d.source_id, d.id""",
        tuple(params),
    )


ENCYCLOPEDIA_WORKS = (
    "concise_cyclopedia",
    "jewish_encyclopedia",
    "mcclintock",
    "schaff_herzog",
)


def get_encyclopedia_sources() -> list[dict]:
    """Rights metadata plus entry counts for every encyclopedia source.

    One row per per-volume source_id; each row also carries its work
    (concise_cyclopedia, jewish_encyclopedia, mcclintock, schaff_herzog)
    so callers can group volumes under their work.
    """
    rows = _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  COUNT(e.id) AS entries
           FROM encyclopedia_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           LEFT JOIN encyclopedias e ON e.source_id = s.source_id
           GROUP BY s.source_id ORDER BY s.source_id"""
    )
    for r in rows:
        sid = r["source_id"]
        r["work"] = next(
            (w for w in ENCYCLOPEDIA_WORKS if sid == w or sid.startswith(w + "_")),
            sid,
        )
    return rows


def lookup_encyclopedia(term: str, source_id: str | None = None) -> list[dict]:
    """Encyclopedia entries for one term (case-insensitive).

    `source_id` may be a full per-volume source_id or a work name
    (concise_cyclopedia, jewish_encyclopedia, mcclintock, schaff_herzog),
    in which case every volume of that work is searched. Returns entries
    ordered by source, each joined with its source's rights metadata.
    """
    source_filter = ""
    params: list = [term.strip().lower()]
    if source_id is not None:
        if source_id in ENCYCLOPEDIA_WORKS:
            source_filter = "AND d.source_id LIKE ?"
            params.append(source_id + "%")
        else:
            source_filter = "AND d.source_id = ?"
            params.append(source_id)
    return _query(
        f"""SELECT d.term, d.text, d.source_id,
                   s.title AS source_title, s.rights AS source_rights,
                   s.attribution AS source_attribution
            FROM encyclopedias d
            JOIN encyclopedia_sources s ON s.source_id = d.source_id
            WHERE lower(d.term) = ?
              {source_filter}
            ORDER BY d.source_id, d.id""",
        tuple(params),
    )


# --------------------------------------------------------------------------- #
# Places (Viz.Bible Phase 1, Nov 19, 2026): OpenBible.info Bible
# Geocoding Data, CC BY 4.0. Ingested ONLY from ancient.jsonl and
# modern.jsonl (commit 7eb18a5ee62f27b9b93bd6689ea272d76dd23b8f);
# geometry.jsonl, GeoJSON/KML, image.jsonl, source.jsonl and
# linked_data were excluded, so no ODbL geometry is in the DB.
# Each place resolves to its highest-scoring modern association;
# coordinates are kept only when that score is >= 300 (high >= 700,
# medium 300-699); below that the place is confidence "low" with
# NULL coordinates, never a guessed point. Verse links are KJV-only.
# --------------------------------------------------------------------------- #


def get_places_sources() -> list[dict]:
    """Rights metadata plus place count for the OpenBible geocoding source.

    Tradition labels come from the `sources` table, the single source
    of truth for labels (see scripts/add_tradition_labels.py).
    """
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  (SELECT COUNT(*) FROM places) AS entries
           FROM places_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           ORDER BY s.source_id"""
    )


def places_for_verse(book: str, chapter: int, verse: int) -> list[dict]:
    """Places named in one verse, high confidence first, then by name."""
    return _query(
        """SELECT p.place_id, p.name, p.modern_name, p.latitude, p.longitude,
                  p.confidence, p.score, p.place_type
           FROM places p
           JOIN place_verses pv ON pv.place_id = p.place_id
           WHERE pv.book = ? AND pv.chapter = ? AND pv.verse = ?
           ORDER BY CASE p.confidence
                      WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                    p.name""",
        (book, chapter, verse),
    )


def lookup_places(name: str) -> list[dict]:
    """Places whose ancient or modern name contains the query
    (case-insensitive substring). Disambiguated names print as stored
    (e.g. "Bethlehem 1" is the Judean Bethlehem, "Bethlehem 2" the
    Galilean one); callers should prefer ?verse= when the verse is known.
    """
    q = f"%{name.strip().lower()}%"
    return _query(
        """SELECT place_id, name, modern_name, latitude, longitude,
                  confidence, score, place_type
           FROM places
           WHERE lower(name) LIKE ? OR lower(modern_name) LIKE ?
           ORDER BY CASE confidence
                      WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                    name""",
        (q, q),
    )


# --------------------------------------------------------------------------- #
# Proper names (Viz.Bible Phase 2, Nov 19, 2026): STEPBible TIPNR
# (Translators Individualised Proper Names), CC BY 4.0. Ingested ONLY
# the structured part: name forms, Strong numbers, exhaustive verse
# references, family links. The brief / short / article descriptions
# (STEPBible: "created by Claude 3 AI") were NOT ingested, nor the
# header Description / #Summary fields, nor any place coordinates
# (GoogleMap / Palopenmaps URLs). TIPNR places join to the Phase 1
# places table by name: TIPNR stores the OpenBible name (e.g.
# "Bethlehem_1") in proper_names.openbible_name. Verse refs were
# remapped from ESV to KJV versification per TVTMS; psalm-title refs
# (verse 0) map to verse 1, as Phos already does for TAHOT.
# Morphology (same phase, 2c): TEHMC / TEGMC code expansions, served
# as a plain-words gloss on the interlinear endpoints.
# --------------------------------------------------------------------------- #


def get_names_sources() -> list[dict]:
    """Rights metadata plus name count for the STEPBible TIPNR source."""
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  (SELECT COUNT(*) FROM proper_names) AS entries
           FROM names_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           ORDER BY s.source_id"""
    )


def _parse_name_row(row: dict) -> dict:
    row = dict(row)
    for key in ("strong_numbers", "name_forms"):
        try:
            row[key] = json.loads(row[key] or "[]")
        except (TypeError, ValueError):
            row[key] = []
    try:
        row["family_links"] = json.loads(row["family_links"] or "{}")
    except (TypeError, ValueError):
        row["family_links"] = {}
    return row


def names_for_verse(book: str, chapter: int, verse: int) -> list[dict]:
    """Proper names (individual people, places, things) named in one verse."""
    rows = _query(
        """SELECT pn.name_id, pn.name, pn.kind, pn.strong_numbers,
                  pn.name_forms, pn.family_links, pn.openbible_name,
                  pn.geo_area, pn.tribe_nation
           FROM proper_names pn
           JOIN proper_name_verses pv ON pv.name_id = pn.name_id
           WHERE pv.book = ? AND pv.chapter = ? AND pv.verse = ?
           ORDER BY pn.kind, pn.name""",
        (book, chapter, verse),
    )
    return [_parse_name_row(r) for r in rows]


def lookup_names(name: str) -> list[dict]:
    """Proper names whose name, name form, or OpenBible name contains the
    query (case-insensitive substring). Disambiguated individuals print
    as stored (e.g. two Bethlehems are separate rows); callers should
    prefer ?verse= when the verse is known."""
    q = f"%{name.strip().lower()}%"
    rows = _query(
        """SELECT name_id, name, kind, strong_numbers, name_forms,
                  family_links, openbible_name, geo_area, tribe_nation
           FROM proper_names
           WHERE lower(name) LIKE ?
              OR lower(name_forms) LIKE ?
              OR lower(openbible_name) LIKE ?
           ORDER BY kind, name""",
        (q, q, q),
    )
    return [_parse_name_row(r) for r in rows]


# --------------------------------------------------------------------------- #
# OpenBible topical verses (Viz.Bible Phase 3, Nov 19, 2026): OpenBible.info
# Topical Bible, CC BY 4.0, curated 77 topics only (approved by Jeremiah
# Nov 19, 2026; see viz-bible-phase3-topic-list-DRAFT-20261119.md). Topic
# names, verse references, and vote scores only: the score is stored as
# vote_rank, an internal ordering field, and is NEVER served (no vote
# counts or scores in any API response). NO verse text was ingested:
# verse text on openbible.info is ESV (copyrighted, Crossway). Verse
# refs were remapped from ESV to KJV versification per the Phase 2
# TVTMS table (no approved ref hit a remap key; 0 remapped) and
# validated against the KJV verse list. One row per source row: a range
# ref (e.g. Philippians 4:6-7) is one row whose book/chapter/verse is
# the range start and whose end_chapter/end_verse carry the range end.
# --------------------------------------------------------------------------- #


def get_topics_sources() -> list[dict]:
    """Rights metadata plus verse-ref count for the OpenBible topical source."""
    return _query(
        """SELECT s.source_id, s.title, s.rights, s.rights_basis, s.attribution,
                  lab.tradition, lab.tradition_label, lab.sensitivity,
                  (SELECT COUNT(*) FROM topics_openbible) AS entries
           FROM topics_sources s
           LEFT JOIN sources lab ON lab.source_id = s.source_id
           ORDER BY s.source_id"""
    )


def list_openbible_topics() -> list[dict]:
    """The 77 curated OpenBible topics, each with its verse-ref count."""
    return _query(
        """SELECT topic, COUNT(*) AS verses
           FROM topics_openbible GROUP BY topic ORDER BY topic"""
    )


def topics_for_topic(topic: str) -> list[dict]:
    """Verse refs for one curated OpenBible topic, best-voted first.

    Case-insensitive exact match on the topic name. vote_rank is
    internal and is NOT returned: the rows come back in rank order
    and the caller must not expose the rank or any vote count.
    """
    return _query(
        """SELECT topic, verse_ref, book, chapter, verse,
                  end_chapter, end_verse
           FROM topics_openbible
           WHERE lower(topic) = lower(?)
           ORDER BY vote_rank""",
        (topic.strip(),),
    )


_MORPH_STRONG_PREFIX = re.compile(r"^[GH]\d+[A-Z]?=")


def get_morphology_maps(testament: str) -> tuple[dict, dict]:
    """Full + brief code -> gloss maps for one testament's language.

    OT reads morphology_codes_hebrew (TEHMC), NT reads
    morphology_codes_greek (TEGMC). Loaded once per request by the
    interlinear endpoints; the tables hold ~1,000-1,700 rows each.
    """
    table = ("morphology_codes_hebrew" if testament == "OT"
             else "morphology_codes_greek")
    rows = _query(f"SELECT code, scope, gloss FROM {table}")
    full = {r["code"]: r["gloss"] for r in rows if r["scope"] == "full"}
    brief = {r["code"]: r["gloss"] for r in rows if r["scope"] == "brief"}
    return full, brief


def gloss_morphology(
    code: str | None, full: dict, brief: dict, testament: str
) -> str | None:
    """Plain-words gloss for one interlinear morphology code.

    Codes are '/' separated (prefix + stem, e.g. "Hc/Vqw3ms") and may
    join merged words with " + " ("P-1NS + G2532=CONJ"); each part is
    glossed separately and joined with " + ". A part is looked up
    exactly first, then with an "H" prefix (Hebrew bare stems such as
    "Npm" are stored as "HNpm") and then an "A" prefix (Aramaic bare
    stems such as "Ta" are stored as "ATa"). Parts with no expansion
    are skipped; None is returned when nothing glosses. Verified
    against the live interlinear table at ingest time: all 4,247
    distinct morphology codes gloss in full.
    """
    if not code:
        return None
    parts_out = []
    for segment in code.split("/"):
        for part in segment.split(" + "):
            part = _MORPH_STRONG_PREFIX.sub("", part).strip()
            if not part:
                continue
            gloss = full.get(part) or brief.get(part)
            if gloss is None and testament == "OT":
                gloss = full.get("H" + part) or brief.get("H" + part)
            if gloss is None and testament == "OT":
                gloss = full.get("A" + part) or brief.get("A" + part)
            if gloss:
                parts_out.append(gloss)
    return " + ".join(parts_out) if parts_out else None


def all_devotionals() -> list[dict]:
    """Every devotional row, for verse-anchor matching."""
    return _query(
        "SELECT id, source_id, part, title, anchor_ref, body "
        "FROM devotionals ORDER BY id"
    )


INTERLINEAR_SOURCES = ("step_tagnt", "step_tahot")


def get_interlinear(book: str, chapter: int, verse: int) -> dict:
    """Word-by-word interlinear for one KJV verse.

    Returns the selected reading (main) as an ordered word list, plus any
    variant readings grouped by manuscript tradition. Verses absent from the
    critical text (e.g. Mark 16:9-20) have no main reading; their variant
    words are returned with reading='variant'.
    """
    main = _query(
        """SELECT position, word, transliteration, gloss, strongs,
                  morphology, lemma, testament, src_ref
           FROM interlinear_words
           WHERE book = ? AND chapter = ? AND verse = ? AND is_variant = 0
           ORDER BY position""",
        (book, chapter, verse),
    )
    var_rows = _query(
        """SELECT position, word, transliteration, gloss, strongs,
                  morphology, lemma, testament, variant_kind, src_ref
           FROM interlinear_words
           WHERE book = ? AND chapter = ? AND verse = ? AND is_variant = 1
           ORDER BY variant_kind, position""",
        (book, chapter, verse),
    )
    variants: dict[str, list[dict]] = {}
    for r in var_rows:
        variants.setdefault(r["variant_kind"], []).append(r)
    testament = None
    if main:
        testament = main[0]["testament"]
    elif var_rows:
        testament = var_rows[0]["testament"]
    sources = _query(
        """SELECT source_id, title, rights, rights_basis
           FROM sources WHERE source_id IN ('step_tagnt', 'step_tahot')
           ORDER BY source_id"""
    )
    return {
        "book": book,
        "chapter": chapter,
        "verse": verse,
        "testament": testament,
        "reading": "main" if main else ("variant" if var_rows else "none"),
        "words": main,
        "variants": [
            {"kind": kind, "words": rows} for kind, rows in variants.items()
        ],
        "sources": sources,
    }
