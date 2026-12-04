#!/usr/bin/env python3
"""Phase D label fix for Phos: stale NPNF/ANF work/book labels in `fathers`.

Labels only: updates `title` only, never `text`, `id`, `source_id`, or
`volume`, and never any other table. Every rule was verified against the
raw CCEL source text in data/raw_direct_20261114/ before being written.

Usage:
    python3 scripts/fix_phased_labels.py            # dry run (default)
    python3 scripts/fix_phased_labels.py --apply    # apply to live DB
    python3 scripts/fix_phased_labels.py --apply --force  # re-run after applied

Safety:
  * Refuses to run twice without --force (marker file).
  * In --apply mode, re-reads the DB, verifies every target row still has
    its expected OLD title, applies in one transaction, and asserts the
    fathers row count (18,528) and every table's row count are unchanged.
  * Writes a full change log to scripts/fix_phased_labels.log.
"""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "data", "study.db")
MARKER = os.path.join(HERE, "fix_phased_labels.applied.json")
LOG = os.path.join(HERE, "fix_phased_labels.log")

SEP = " \u2014 "  # space, em dash, space (the title separator used in the DB)

# ---------------------------------------------------------------- helpers

def section_of(title):
    """Part of a title after the first ' — ' separator, or '' if none."""
    if SEP in title:
        return title.split(SEP, 1)[1]
    return ""


def rest_after(title, prefix):
    """Title with `prefix` removed; '' if it does not start with it."""
    if title.startswith(prefix):
        return title[len(prefix):]
    return None


# Each rule: (rule_id, evidence, matcher)
# matcher(row) -> new title or None. row = (id, source_id, volume, title).
# Rules are evaluated in order; the first match wins. A row matching two
# rules is an error (the script aborts in dry-run so the overlap is fixed).
RULES = []

def rule(rule_id, evidence):
    def deco(fn):
        RULES.append((rule_id, evidence, fn))
        return fn
    return deco


# ================================================================ NPNF I Vol I
# Raw: npnf1-01.txt line 201 "II. The Confessions of St. Augustin:".

@rule("npnf1-01-titlepage-confessions",
      "npnf1-01.txt: title page of the Confessions (row text is the title page)")
def _(r):
    if r[0] == 6771:
        return "The Confessions of St. Augustin"
    return None


@rule("npnf1-01-titlepage-retractations",
      "npnf1-01.txt: 'The Opinion of St. Augustin Concerning His Confessions, "
      "as Embodied in His Retractations, II. 6' (row text)")
def _(r):
    if r[0] == 6772:
        return "The Opinion of St. Augustin Concerning His Confessions"
    return None


@rule("npnf1-01-confessions-books",
      "npnf1-01.txt: Books I-XIII are the Confessions; Letters start at id 7093")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. I" and re.match(r"^Book [IVX]+", title):
        return "The Confessions of St. Augustin, " + title
    return None


@rule("npnf1-01-letters-drop-book13",
      "npnf1-01.txt: only one 'Book XIII.' exists (Confessions, line 18236); "
      "letter headings are bare 'Letter N.' (the Confessions' own Book XIII "
      "rows keep their ', Book XIII')")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. I" and ", Book XIII" in title and not \
            title.startswith("The Confessions of St. Augustin, Book XIII"):
        return title.replace(", Book XIII", "")
    return None


# ================================================================ NPNF I Vol III
# Raw: npnf1-03.txt line 146 "On the Holy Trinity".

@rule("npnf1-03-trinity-the",
      "npnf1-03.txt line 146: work is 'On the Holy Trinity'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. III" and title.startswith("The" + SEP):
        return "On the Holy Trinity" + title[3:]
    return None


@rule("npnf1-03-trinity-the-book",
      "npnf1-03.txt line 146: work is 'On the Holy Trinity'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. III" and title.startswith("The, Book "):
        return "On the Holy Trinity, Book " + title[len("The, Book "):]
    return None


# ================================================================ NPNF I Vol IV
# Raw: npnf1-04.txt. 'w r I t I n g s...' is the garbled spaced small-caps
# section heading for the Manichaean-controversy writings; 'One Book' is
# the format note of the work that follows each title page.

def _vol4_section(r, new_work):
    sec = section_of(r[3])
    return new_work if not sec else new_work + SEP + sec


@rule("npnf1-04-intro-essay",
      "npnf1-04.txt: 'Introductory Essay on the Manich\u00e6an Heresy', ch. II-X")
def _(r):
    if 9017 <= r[0] <= 9025:
        return _vol4_section(r, "Introductory Essay on the Manich\u00e6an Heresy")
    return None


@rule("npnf1-04-morals-catholic-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: on the morals of the catholic church'")
def _(r):
    if r[0] == 9026:
        return "On the Morals of the Catholic Church"
    return None


@rule("npnf1-04-morals-catholic-opening",
      "npnf1-04.txt: opening section 'Of the Morals of the Catholic Church'")
def _(r):
    if r[0] == 9027:
        return "On the Morals of the Catholic Church"
    return None


@rule("npnf1-04-morals-catholic-chapters",
      "npnf1-04.txt: 'On the Morals of the Catholic Church', chapters 1-35")
def _(r):
    if 9028 <= r[0] <= 9062:
        return _vol4_section(r, "On the Morals of the Catholic Church")
    return None


@rule("npnf1-04-morals-manichaeans-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: on the morals of the manich\u00e6ans'")
def _(r):
    if r[0] == 9063:
        return "On the Morals of the Manich\u00e6ans"
    return None


@rule("npnf1-04-morals-manichaeans",
      "npnf1-04.txt: 'On the Morals of the Manich\u00e6ans', chapters 1-20")
def _(r):
    if 9064 <= r[0] <= 9084:
        sec = section_of(r[3])
        if sec == "On the Morals of the Manich\u00e6ans":
            return "On the Morals of the Manich\u00e6ans"
        return _vol4_section(r, "On the Morals of the Manich\u00e6ans")
    return None


@rule("npnf1-04-two-souls-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: on two souls, against the manich\u00e6ans'")
def _(r):
    if r[0] == 9085:
        return "On Two Souls, Against the Manich\u00e6ans"
    return None


@rule("npnf1-04-two-souls-chapters",
      "npnf1-04.txt: 'On Two Souls, Against the Manich\u00e6ans', chapters 1-15")
def _(r):
    if 9086 <= r[0] <= 9100:
        return _vol4_section(r, "On Two Souls, Against the Manich\u00e6ans")
    return None


@rule("npnf1-04-fortunatus-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: acts or disputation against fortunatus'")
def _(r):
    if r[0] == 9101:
        return "Acts or Disputation Against Fortunatus"
    return None


@rule("npnf1-04-fortunatus-first-day",
      "row text: 'Disputation of the First Day.' (a.d. 392)")
def _(r):
    if r[0] == 9102:
        return "Acts or Disputation Against Fortunatus" + SEP + "Disputation of the First Day"
    return None


@rule("npnf1-04-fortunatus-second-day",
      "npnf1-04.txt: 'Disputation of the Second Day'")
def _(r):
    if r[0] == 9103:
        return "Acts or Disputation Against Fortunatus" + SEP + "Disputation of the Second Day"
    return None


@rule("npnf1-04-epistle-manichaeus-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: against the epistle of manich\u00e6us, called fundamental'")
def _(r):
    if r[0] == 9104:
        return "Against the Epistle of Manich\u00e6us Called Fundamental"
    return None


@rule("npnf1-04-epistle-manichaeus-chapters",
      "npnf1-04.txt: 'Against the Epistle of Manich\u00e6us Called Fundamental', "
      "chapters 1-43 (the long prefix is the title page, incl. Latin subtitle "
      "and date, not the work's chapter label)")
def _(r):
    if 9105 <= r[0] <= 9147:
        return "Against the Epistle of Manich\u00e6us Called Fundamental" + SEP + section_of(r[3])
    return None


@rule("npnf1-04-faustus-titlepage",
      "npnf1-04.txt line 10520: title page 'Reply to Faustus the Manich\u00e6an. "
      "[Contra Faustum Manich\u00e6um.] a.d. 400'")
def _(r):
    if r[0] in (9148, 9149):
        return "Reply to Faustus the Manich\u00e6an"
    return None


@rule("npnf1-04-faustus-books",
      "npnf1-04.txt: 'Reply to Faustus the Manich\u00e6an', Book I-XXXIII "
      "(each row is one book; the 'Book XXXIII' in the old prefix is the "
      "Faustus book number, leaked from the last book)")
def _(r):
    if 9150 <= r[0] <= 9182 and r[3].startswith(
            "Against the Epistle of Manich\u00e6us Called Fundamental. [Contra"):
        return "Reply to Faustus the Manich\u00e6an, " + section_of(r[3])
    return None


@rule("npnf1-04-nature-good-titlepage",
      "npnf1-04.txt: title page 'St. AUGUSTIN: concerning the nature of good, "
      "against the manich\u00e6ans. [de natura boni contra manich\u00e6os]. circa A.D. 495' (row text)")
def _(r):
    if r[0] in (9183, 9184):
        return "Concerning the Nature of Good, Against the Manich\u00e6ans"
    return None


@rule("npnf1-04-nature-good-chapters",
      "npnf1-04.txt: 'Concerning the Nature of Good, Against the Manich\u00e6ans', "
      "chapters 1-48")
def _(r):
    if 9185 <= r[0] <= 9232:
        return "Concerning the Nature of Good, Against the Manich\u00e6ans" + SEP + section_of(r[3])
    return None


@rule("npnf1-04-donatist-titlepage",
      "npnf1-04.txt line 28119: section title page 'w r I t I n g s in connection "
      "with the donatist controversy' (garbled spaced small-caps)")
def _(r):
    if r[0] == 9233:
        return "Writings in Connection with the Donatist Controversy"
    return None


@rule("npnf1-04-donatist-intro-essay",
      "npnf1-04.txt line 28139: 'Introductory Essay. By Rev. Chester D. Hartranft, "
      "D.D.', Chapter II (Chapter I, Bibliography, is not a separate row)")
def _(r):
    if r[0] == 9234:
        return "Introductory Essay on the Donatist Controversy" + SEP + "Chapter II" + SEP + \
            "An Analysis of Augustin's Writings Against the Donatists"
    return None


@rule("npnf1-04-donatist-preface",
      "npnf1-04.txt: Preface to the Donatist writings ('The schism of the "
      "Donatists, with which the treatises in the present volume are concerned...')")
def _(r):
    if r[0] == 9235:
        return "Writings in Connection with the Donatist Controversy" + SEP + "Preface"
    return None


# ================================================================ NPNF I Vol V
# Raw: npnf1-05.txt. Lowercase work labels are title-cased; the Valerius
# group (10199-10426) is two works: On Marriage and Concupiscence
# (10199-10302) and On the Soul and Its Origin (10303-10426).

@rule("npnf1-05-two-letters-pelagians",
      "npnf1-05.txt: 'A Treatise Against Two Letters of the Pelagians', Books I-IV")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. V" and title.startswith(
            "a treatise against two letters of the pelagians"):
        return "A Treatise Against Two Letters of the Pelagians" + \
            title[len("a treatise against two letters of the pelagians"):]
    return None


@rule("npnf1-05-proceedings-pelagius",
      "npnf1-05.txt: 'A Work on the Proceedings of Pelagius', Books I-II")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. V" and title.startswith(
            "a work on the proceedings of pelagius"):
        return "A Work on the Proceedings of Pelagius" + \
            title[len("a work on the proceedings of pelagius"):]
    return None


@rule("npnf1-05-perfection-righteousness",
      "npnf1-05.txt: title page 'In One Book, addressed to eutropius and paulus' "
      "(row text) of 'A Treatise Concerning Man's Perfection in Righteousness'")
def _(r):
    if r[0] == 9977:
        return "A Treatise Concerning Man's Perfection in Righteousness"
    return None


@rule("npnf1-05-marriage-retractations-extract",
      "npnf1-05.txt: 'Book II. Chap. 53, On the Following Treatise, "
      "De nuptiis et concupiscentia' (row text)")
def _(r):
    if r[0] == 10198:
        return "On Marriage and Concupiscence" + SEP + \
            "Extract from Augustin's \"Retractations,\""
    return None


@rule("npnf1-05-marriage-letter-valerius",
      "npnf1-05.txt: prefatory letter to the Count Valerius of "
      "'On Marriage and Concupiscence'")
def _(r):
    if r[0] == 10199:
        return "On Marriage and Concupiscence" + SEP + \
            "A Letter Addressed to the Count Valerius"
    return None


@rule("npnf1-05-marriage-titlepage",
      "npnf1-05.txt: title page 'on marriage and concupiscence, In Two Books'")
def _(r):
    if r[0] == 10200:
        return "On Marriage and Concupiscence"
    return None


@rule("npnf1-05-marriage-book1",
      "npnf1-05.txt: 'On Marriage and Concupiscence', Book I, chapters 1-40")
def _(r):
    if 10201 <= r[0] <= 10240:
        return "On Marriage and Concupiscence, Book I" + SEP + section_of(r[3])
    return None


@rule("npnf1-05-marriage-book2-notes",
      "npnf1-05.txt: 'preliminary notes on the second book' of "
      "'On Marriage and Concupiscence'")
def _(r):
    if r[0] == 10241:
        return "On Marriage and Concupiscence, Book II" + SEP + \
            "Preliminary Notes on the Second Book"
    return None


@rule("npnf1-05-marriage-book2",
      "npnf1-05.txt: 'On Marriage and Concupiscence', Book II, chapters 1-60")
def _(r):
    if 10242 <= r[0] <= 10301:
        return "On Marriage and Concupiscence, Book II" + SEP + section_of(r[3])
    return None


@rule("npnf1-05-marriage-book2-extract",
      "npnf1-05.txt: Retractations extract closing 'On Marriage and Concupiscence'")
def _(r):
    if r[0] == 10302:
        return "On Marriage and Concupiscence" + SEP + \
            "Extract from Augustin's \"Retractations,\""
    return None


@rule("npnf1-05-soul-titlepage",
      "npnf1-05.txt: title page 'A Treatise on the soul and its origin, "
      "by aurelius augustin, bishop of hippo'")
def _(r):
    if r[0] == 10303:
        return "On the Soul and Its Origin"
    return None


@rule("npnf1-05-soul-book1",
      "npnf1-05.txt: 'On the Soul and Its Origin', Book I, chapters 1-35")
def _(r):
    if 10304 <= r[0] <= 10338:
        return "On the Soul and Its Origin, Book I" + SEP + section_of(r[3])
    return None


@rule("npnf1-05-soul-book2-letter",
      "npnf1-05.txt: Book II intro, 'In the Shape of a Letter Addressed to "
      "the Presbyter Peter'")
def _(r):
    if r[0] == 10339:
        return "On the Soul and Its Origin, Book II" + SEP + \
            "In the Shape of a Letter Addressed to the Presbyter Peter"
    return None


@rule("npnf1-05-soul-book2",
      "npnf1-05.txt: 'On the Soul and Its Origin', Book II, chapters 1-23")
def _(r):
    if 10340 <= r[0] <= 10362:
        return "On the Soul and Its Origin, Book II" + SEP + section_of(r[3])
    return None


@rule("npnf1-05-soul-book3-letter",
      "npnf1-05.txt: Book III intro, 'Addressed to Vincentius Victor'")
def _(r):
    if r[0] == 10363:
        return "On the Soul and Its Origin, Book III" + SEP + \
            "Addressed to Vincentius Victor"
    return None


@rule("npnf1-05-soul-book3",
      "npnf1-05.txt: 'On the Soul and Its Origin', Book III, chapters 1-23")
def _(r):
    if 10364 <= r[0] <= 10386:
        return "On the Soul and Its Origin, Book III" + SEP + section_of(r[3])
    return None


@rule("npnf1-05-soul-book4-letter",
      "npnf1-05.txt: Book IV intro, 'Addressed to Vincentius Victor'")
def _(r):
    if r[0] == 10387:
        return "On the Soul and Its Origin, Book IV" + SEP + \
            "Addressed to Vincentius Victor"
    return None


@rule("npnf1-05-soul-book4",
      "npnf1-05.txt: 'On the Soul and Its Origin', Book IV, chapters 1-39")
def _(r):
    if 10388 <= r[0] <= 10426:
        return "On the Soul and Its Origin, Book IV" + SEP + section_of(r[3])
    return None


# ================================================================ NPNF I Vol VI
# Raw: npnf1-06.txt. 'Book IV' leaked from The Harmony of the Gospels
# Book IV into the sermon titles; the other two works are lowercase.

@rule("npnf1-06-sermons-drop-book4",
      "npnf1-06.txt: sermons are numbered LI-C (Benedictine); 'Book IV' belongs "
      "to The Harmony of the Gospels, not to the sermons")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VI" and title.startswith(
            "sermons on selected lessons of the new testament, Book IV"):
        return "Sermons on Selected Lessons of the New Testament" + \
            title[len("sermons on selected lessons of the new testament, Book IV"):]
    return None


@rule("npnf1-06-harmony-titlecase",
      "npnf1-06.txt: 'The Harmony of the Gospels', Books I-IV")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VI" and title.startswith("the harmony of the gospels"):
        return "The Harmony of the Gospels" + title[len("the harmony of the gospels"):]
    return None


@rule("npnf1-06-sermon-mount-titlecase",
      "npnf1-06.txt: 'Our Lord's Sermon on the Mount', Books I-II")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VI" and title.startswith("our lord's sermon on the mount"):
        return "Our Lord's Sermon on the Mount" + title[len("our lord's sermon on the mount"):]
    return None


# ================================================================ NPNF I Vol VII
# Raw: npnf1-07.txt line 82 "I. The Homilies or Tractates on the Gospel of John".
# Rows 11202-11220 carry a stale 'Tractate CXXIV' prefix from the last
# Tractate row; 11221-11222 are lowercase 'two books of soliloquies'.

@rule("npnf1-07-1john-titlepage",
      "npnf1-07.txt: title page 'St. AUGUSTIN: ten homilies on the first epistle of john'")
def _(r):
    if r[0] == 11202:
        return "Homilies on the First Epistle of John"
    return None


@rule("npnf1-07-1john-homilies",
      "npnf1-07.txt: 'Homilies on the First Epistle of John', Homily I-X")
def _(r):
    if 11203 <= r[0] <= 11212 and r[3].startswith("Tractate CXXIV"):
        return "Homilies on the First Epistle of John, " + section_of(r[3])
    return None


@rule("npnf1-07-soliloquies-titlepage",
      "npnf1-07.txt: title page 'St. AUGUSTIN: two books of soliloquies'")
def _(r):
    if r[0] == 11219:
        return "Two Books of Soliloquies"
    return None


@rule("npnf1-07-soliloquies-preface",
      "npnf1-07.txt: 'Preface to Soliloquies'")
def _(r):
    if r[0] == 11220:
        return "Two Books of Soliloquies" + SEP + "Preface to Soliloquies"
    return None


@rule("npnf1-07-soliloquies-books",
      "npnf1-07.txt: 'Two Books of Soliloquies', Book I-II")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VII" and title.startswith("two books of soliloquies"):
        return "Two Books of Soliloquies" + title[len("two books of soliloquies"):]
    return None


@rule("npnf1-07-tractates",
      "npnf1-07.txt line 82: 'The Homilies or Tractates on the Gospel of John', "
      "Tractate I-CXXIV (ids 11202-11212 and 11219-11220 are the 1 John homilies "
      "and Soliloquies, handled by their own rules)")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VII" and title.startswith("Tractate ") \
            and not (11202 <= _id <= 11212 or 11219 <= _id <= 11220):
        return "Tractates on the Gospel of John, " + title
    return None


# ================================================================ NPNF I Vol VIII

@rule("npnf1-08-psalms-titlecase",
      "npnf1-08.txt: 'Expositions on the Book of Psalms' (whole volume)")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. VIII" and title.startswith(
            "expositions on the book of psalms"):
        return "Expositions on the Book of Psalms" + \
            title[len("expositions on the book of psalms"):]
    return None


# ================================================================ NPNF I Vol IX
# Raw: npnf1-09.txt. Ids 11397-11457 are the Schaff biography, On the
# Priesthood, and the miscellaneous Chrysostom treatises/homilies, all
# filed under stale prefixes.

@rule("npnf1-09-biography",
      "npnf1-09.txt: 'The Life and Work of St. John Chrysostom' (Schaff), Opening + ch. II-XIV")
def _(r):
    if 11397 <= r[0] <= 11410:
        return "The Life and Work of St. John Chrysostom" + SEP + section_of(r[3])
    return None


@rule("npnf1-09-priesthood-titlepage",
      "npnf1-09.txt: title page 'St. Chrysostom: treatise concerning the christian priesthood'")
def _(r):
    if r[0] == 11411:
        return "On the Priesthood"
    return None


@rule("npnf1-09-priesthood-books",
      "npnf1-09.txt: 'On the Priesthood', Book I-VI")
def _(r):
    if 11412 <= r[0] <= 11417:
        return "On the Priesthood" + SEP + section_of(r[3])
    return None


@rule("npnf1-09-theodore-titlepage",
      "npnf1-09.txt: title page 'An Exhortation to Theodore After His Fall'")
def _(r):
    if r[0] == 11418:
        return "An Exhortation to Theodore After His Fall"
    return None


@rule("npnf1-09-theodore-letters",
      "npnf1-09.txt: 'An Exhortation to Theodore After His Fall', Letter I-II")
def _(r):
    if 11419 <= r[0] <= 11420:
        return "An Exhortation to Theodore After His Fall" + SEP + section_of(r[3])
    return None


@rule("npnf1-09-young-widow",
      "npnf1-09.txt: title page 'St. Chrysostom: letter to a young widow'")
def _(r):
    if r[0] == 11421:
        return "Letter to a Young Widow"
    return None


@rule("npnf1-09-demons-homilies",
      "npnf1-09.txt line 11728: 'Three Homilies Concerning the Power of Demons'")
def _(r):
    if 11422 <= r[0] <= 11424:
        return "Three Homilies Concerning the Power of Demons" + SEP + section_of(r[3])
    return None


_MATT26 = ("Homily on the Passage (Matt. xxvi. 19), \"Father, if it be possible "
           "let this cup pass from me,\" etc., and Against Marcionists and Manich\u00e6ans")


@rule("npnf1-09-matt26-homily",
      "npnf1-09.txt line 13438: 'Homily on the passage (Matt. xxvi. 19), "
      "\"father if it be possible let this cup pass from me,\" etc., and against "
      "marcionists and manich\u00e6ans'")
def _(r):
    if r[0] in (11425, 11426):
        return _MATT26
    return None


@rule("npnf1-09-paralytic",
      "npnf1-09.txt: 'Homily on the Paralytic Let Down Through the Roof'")
def _(r):
    if r[0] in (11427, 11428):
        return "Homily on the Paralytic Let Down Through the Roof"
    return None


@rule("npnf1-09-not-attended",
      "npnf1-09.txt: 'Homily to Those Who Had Not Attended the Assembly'")
def _(r):
    if r[0] in (11429, 11430):
        return "Homily to Those Who Had Not Attended the Assembly"
    return None


@rule("npnf1-09-publishing-errors",
      "npnf1-09.txt: 'Homily Against Publishing the Errors of the Brethren'")
def _(r):
    if r[0] in (11431, 11432):
        return "Homily Against Publishing the Errors of the Brethren"
    return None


@rule("npnf1-09-eutropius-titlepage",
      "npnf1-09.txt: title page 'St. Chrysostom: two Homilies on eutropius'")
def _(r):
    if r[0] == 11433:
        return "Two Homilies on Eutropius"
    return None


@rule("npnf1-09-eutropius-homily2",
      "npnf1-09.txt: 'Two Homilies on Eutropius', Homily II")
def _(r):
    if r[0] == 11434:
        return "Two Homilies on Eutropius" + SEP + section_of(r[3])
    return None


@rule("npnf1-09-no-one-can-harm",
      "npnf1-09.txt: 'A Treatise to Prove That No One Can Harm the Man Who "
      "Does Not Injure Himself'")
def _(r):
    if r[0] in (11435, 11436):
        return "To Prove That No One Can Harm the Man Who Does Not Injure Himself"
    return None


@rule("npnf1-09-olympias",
      "npnf1-09.txt: title page 'Letters of St. Chrysostom to Olympias'")
def _(r):
    if r[0] == 11437:
        return "Letters of St. Chrysostom to Olympias"
    return None


@rule("npnf1-09-statues",
      "npnf1-09.txt: 'Homilies on the Statues', Homily II-XXI "
      "(Homily I is absent from the DB: content gap, not a label)")
def _(r):
    if 11438 <= r[0] <= 11457:
        return "Homilies on the Statues" + SEP + section_of(r[3])
    return None


# ================================================================ NPNF I Vol X
# Raw: npnf1-10.txt title "St. Chrysostom: Homilies on the Gospel of Saint Matthew".

@rule("npnf1-10-matthew-homilies",
      "npnf1-10.txt title: 'Homilies on the Gospel of Saint Matthew', Homily I-XC")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. X" and title.startswith("Homily "):
        return "Homilies on the Gospel of Saint Matthew, " + title
    return None


# ================================================================ NPNF I Vol XI
# Raw: npnf1-11.txt title "Saint Chrysostom: Homilies on the Acts of the Apostles".

@rule("npnf1-11-romans-titlepage",
      "npnf1-11.txt: Romans title page 'the homilies of st. john chrysostom, "
      "archbishop of constantinople, on the epistle of st. paul the apostle to the romans'")
def _(r):
    if r[0] == 11598:
        return "Homilies on the Epistle to the Romans"
    return None


@rule("npnf1-11-romans-argument",
      "npnf1-11.txt: Romans title page + Argument (row text is the Argument)")
def _(r):
    if r[0] == 11599:
        return "Homilies on the Epistle to the Romans" + SEP + "The Argument"
    return None


@rule("npnf1-11-romans-homily18",
      "npnf1-11.txt: Romans Homily XVIII on Rom. X. 14, 15 (row text)")
def _(r):
    if r[0] == 11617:
        return "Homilies on the Epistle to the Romans, Homily XVIII" + SEP + "Rom. X. 14, 15"
    return None


@rule("npnf1-11-acts-homilies",
      "npnf1-11.txt title: 'Homilies on the Acts of the Apostles'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XI" and title.startswith("Homily ") and "Acts " in title:
        return "Homilies on the Acts of the Apostles, " + title
    return None


@rule("npnf1-11-romans-homilies",
      "npnf1-11.txt: 'Homilies on the Epistle to the Romans'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XI" and title.startswith("Homily ") and "Rom. " in title:
        return "Homilies on the Epistle to the Romans, " + title
    return None


# ================================================================ NPNF I Vol XII

@rule("npnf1-12-2cor-titlepage-homily1",
      "npnf1-12.txt: 2 Corinthians title page + Homily I (row text, 31,468 chars)")
def _(r):
    if r[0] == 11676:
        return "Homilies on the Second Epistle to the Corinthians, Homily I" + SEP + \
            "2 Cor. i. 1, 4"
    return None


@rule("npnf1-12-1cor-homilies",
      "npnf1-12.txt: 'Homilies on the First Epistle to the Corinthians'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XII" and title.startswith("Homily ") and "1 Cor." in title:
        return "Homilies on the First Epistle to the Corinthians, " + title
    return None


@rule("npnf1-12-2cor-homilies",
      "npnf1-12.txt: 'Homilies on the Second Epistle to the Corinthians'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XII" and title.startswith("Homily ") and "2 Cor." in title:
        return "Homilies on the Second Epistle to the Corinthians, " + title
    return None


# ================================================================ NPNF I Vol XIII
# Raw: npnf1-13.txt title "Homilies on Galatians, Ephesians, Philippians,
# Colossians, Thessalonians, Timothy, Titus, and Philemon".

@rule("npnf1-13-galatians-chapters",
      "npnf1-13.txt: 'Homilies on Galatians', Chapter II-VI "
      "(Chapter I and the Galatians title page are absent: content gap)")
def _(r):
    if 11706 <= r[0] <= 11710 and not r[3].startswith(
            "Homilies on the Epistle to the Galatians, "):
        return "Homilies on the Epistle to the Galatians, " + r[3]
    return None


@rule("npnf1-13-ephesians-argument",
      "npnf1-13.txt: Ephesians title page + Argument (row text)")
def _(r):
    if r[0] == 11711:
        return "Homilies on the Epistle to the Ephesians" + SEP + "The Argument"
    return None


@rule("npnf1-13-ephesians",
      "npnf1-13.txt: 'Homilies on the Epistle to the Ephesians', chapters + Homily I-XXIV")
def _(r):
    if 11712 <= r[0] <= 11736 and not r[3].startswith(
            "Homilies on the Epistle to the Ephesians, "):
        return "Homilies on the Epistle to the Ephesians, " + r[3]
    return None


@rule("npnf1-13-phil-col-thess-group",
      "npnf1-13.txt: group title page 'Homilies on the Epistles to the "
      "Philippians, Colossians, and Thessalonians'")
def _(r):
    if r[0] == 11737:
        return "Homilies on the Epistles to the Philippians, Colossians, and Thessalonians"
    return None


@rule("npnf1-13-philippians-intro",
      "npnf1-13.txt: Philippians 'Introductory Discourse'")
def _(r):
    if r[0] == 11738:
        return "Homilies on the Epistle to the Philippians" + SEP + "Introductory Discourse"
    return None


@rule("npnf1-13-colossians-homily1",
      "npnf1-13.txt: Colossians Homily I on Colossians i. 1, 2")
def _(r):
    if r[0] == 11754:
        return "Homilies on the Epistle to the Colossians, Homily I" + SEP + "Colossians i. 1, 2"
    return None


@rule("npnf1-13-1thess-homily1",
      "npnf1-13.txt: 1 Thessalonians Homily I on 1 Thessalonians i. 1-3")
def _(r):
    if r[0] == 11766:
        return "Homilies on the First Epistle to the Thessalonians, Homily I" + SEP + \
            "1 Thessalonians i. 1-3"
    return None


@rule("npnf1-13-2thess-homily1",
      "npnf1-13.txt: 2 Thessalonians Homily I, Argument")
def _(r):
    if r[0] == 11777:
        return "Homilies on the Second Epistle to the Thessalonians, Homily I" + SEP + "Argument"
    return None


@rule("npnf1-13-tim-tit-philem-group",
      "npnf1-13.txt: group title page 'Homilies on the Epistles to Timothy, "
      "Titus, and Philemon'")
def _(r):
    if r[0] == 11782:
        return "Homilies on the Epistles to Timothy, Titus, and Philemon"
    return None


@rule("npnf1-13-1tim-argument",
      "npnf1-13.txt: 1 Timothy, Argument")
def _(r):
    if r[0] == 11783:
        return "Homilies on the First Epistle to Timothy" + SEP + "Argument"
    return None


@rule("npnf1-13-2tim-homily1",
      "npnf1-13.txt: 2 Timothy Homily I on 2 Timothy i. 1, 2")
def _(r):
    if r[0] == 11802:
        return "Homilies on the Second Epistle to Timothy, Homily I" + SEP + "2 Timothy i. 1, 2"
    return None


@rule("npnf1-13-titus-homily1",
      "npnf1-13.txt: Titus Homily I on Titus i. 1-4")
def _(r):
    if r[0] == 11812:
        return "Homilies on the Epistle to Titus, Homily I" + SEP + "Titus i. 1-4"
    return None


@rule("npnf1-13-philemon-argument",
      "npnf1-13.txt: Philemon, Argument")
def _(r):
    if r[0] == 11818:
        return "Homilies on the Epistle to Philemon" + SEP + "Argument"
    return None


def _vol13_ref(r, ref, work):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XIII" and title.startswith("Homily ") and ref in title:
        return work + ", " + title
    return None


@rule("npnf1-13-philippians-homilies", "npnf1-13.txt: 'Homilies on the Epistle to the Philippians'")
def _(r):
    return _vol13_ref(r, "Philippians", "Homilies on the Epistle to the Philippians")


@rule("npnf1-13-colossians-homilies", "npnf1-13.txt: 'Homilies on the Epistle to the Colossians'")
def _(r):
    return _vol13_ref(r, "Colossians", "Homilies on the Epistle to the Colossians")


@rule("npnf1-13-1thess-homilies", "npnf1-13.txt: 'Homilies on the First Epistle to the Thessalonians'")
def _(r):
    return _vol13_ref(r, "1 Thessalonians", "Homilies on the First Epistle to the Thessalonians")


@rule("npnf1-13-2thess-homilies", "npnf1-13.txt: 'Homilies on the Second Epistle to the Thessalonians'")
def _(r):
    return _vol13_ref(r, "2 Thessalonians", "Homilies on the Second Epistle to the Thessalonians")


@rule("npnf1-13-1tim-homilies", "npnf1-13.txt: 'Homilies on the First Epistle to Timothy'")
def _(r):
    return _vol13_ref(r, "1 Timothy", "Homilies on the First Epistle to Timothy")


@rule("npnf1-13-2tim-homilies", "npnf1-13.txt: 'Homilies on the Second Epistle to Timothy'")
def _(r):
    return _vol13_ref(r, "2 Timothy", "Homilies on the Second Epistle to Timothy")


@rule("npnf1-13-titus-homilies", "npnf1-13.txt: 'Homilies on the Epistle to Titus'")
def _(r):
    return _vol13_ref(r, "Titus", "Homilies on the Epistle to Titus")


@rule("npnf1-13-philemon-homilies", "npnf1-13.txt: 'Homilies on the Epistle to Philemon'")
def _(r):
    return _vol13_ref(r, "Philemon", "Homilies on the Epistle to Philemon")


# ================================================================ NPNF I Vol XIV
# Raw: npnf1-14.txt title "Homilies on the Gospel of St. John and the
# Epistle to the Hebrews". Homily I on John is absent: content gap.

@rule("npnf1-14-hebrews-titlepage",
      "npnf1-14.txt: Hebrews title page 'the homilies of St. john Chrysostom "
      "archbishop of constantinople, on the epistle to the hebrews'")
def _(r):
    if r[0] == 11909:
        return "Homilies on the Epistle to the Hebrews"
    return None


@rule("npnf1-14-john-homilies",
      "npnf1-14.txt title: 'Homilies on the Gospel of St. John'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XIV" and title.startswith("Homily ") and "John " in title:
        return "Homilies on the Gospel of St. John, " + title
    return None


@rule("npnf1-14-hebrews-homilies",
      "npnf1-14.txt title: 'Homilies on the Epistle to the Hebrews'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series I, Vol. XIV" and title.startswith("Homily ") and "Hebrews " in title:
        return "Homilies on the Epistle to the Hebrews, " + title
    return None


# ================================================================ NPNF II Vol I
# Raw: npnf2-01.txt. 'constantine' rows are The Life of Constantine.
# Row 12250 is left alone (title/text mismatch, label not determinable).

@rule("npnf2-01-constantine-book1-ch1",
      "npnf2-01.txt: title page + Book I Chapter I (Preface) of The Life of Constantine")
def _(r):
    if r[0] == 12251:
        return "The Life of Constantine, Book I" + SEP + "Chapter I"
    return None


@rule("npnf2-01-constantine-index-subjects",
      "npnf2-01.txt: volume index, not Book IV of Constantine")
def _(r):
    if r[0] == 12569:
        return "The Life of Constantine" + SEP + "THE CHURCH HISTORY OF EUSEBIUS"
    return None


@rule("npnf2-01-constantine-index-general",
      "npnf2-01.txt: volume general index, not Book IV of Constantine")
def _(r):
    if r[0] == 12570:
        return "The Life of Constantine" + SEP + "EUSEBIUS: CONSTANTINE"
    return None


@rule("npnf2-01-constantine",
      "npnf2-01.txt: 'The Life of Constantine', Books I-IV (12250 left alone: "
      "title/text mismatch; 12251/12569/12570 have their own rules)")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. I" and title.startswith("constantine") \
            and _id not in (12250, 12251, 12569, 12570):
        return "The Life of Constantine" + title[len("constantine"):]
    return None


# ================================================================ NPNF II Vol II
# Raw: npnf2-02.txt. Socrates and Sozomen ecclesiastical histories.
# ', Part IV' is stale (the only 'Part IV' in the raw file is line 21678,
# 'Part IV.--Conclusion' of the Prolegomena).

@rule("npnf2-02-socrates-book5-intro",
      "npnf2-02.txt: Socrates Book V Introduction")
def _(r):
    if r[0] == 12722:
        return "The Ecclesiastical History of Socrates" + SEP + "Book V" + SEP + "Introduction"
    return None


@rule("npnf2-02-socrates-book6-intro",
      "npnf2-02.txt: Socrates Book VI Introduction (same form as the Book V "
      "introduction row 12722; the old title uses an em-dash separator after "
      "the comma)")
def _(r):
    if r[0] == 12749:
        return "The Ecclesiastical History of Socrates" + SEP + "Book VI" + SEP + "Introduction"
    return None


@rule("npnf2-02-socrates",
      "npnf2-02.txt: 'The Ecclesiastical History of Socrates', Books I-VII "
      "(12722 and 12749 have their own rules)")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. II" and title.startswith("The ECCLESIASTICAL HistorY") \
            and "sozomenus" not in title and _id not in (12722, 12749):
        rest = title[len("The ECCLESIASTICAL HistorY"):]
        rest = rest.replace(", Part IV", "")
        rest = rest.lstrip(", ").lstrip("\u2014- ")
        if rest.startswith("Book "):
            return "The Ecclesiastical History of Socrates, " + rest
        return "The Ecclesiastical History of Socrates" + SEP + rest
    return None


@rule("npnf2-02-sozomen",
      "npnf2-02.txt: 'The Ecclesiastical History of Sozomen', Books I-IX")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. II" and "of salaminius hermias sozomenus" in title:
        idx = title.find(", Book ")
        if idx == -1:
            return None
        rest = title[idx:]
        rest = rest.replace(", Part IV", "")
        return "The Ecclesiastical History of Sozomen" + rest
    return None


# ================================================================ NPNF II Vol IV
# Raw: npnf2-04.txt: 'Against the Heathen' Part I line 9337, Part II line
# 10776, Part III line 11015; 'On the Incarnation of the Word' begins
# line 12189 as a separate treatise with sections restarting at 1.

@rule("npnf2-04-incarnation-drop-part3",
      "npnf2-04.txt line 12189: 'On the Incarnation of the Word' is a separate "
      "treatise; ', Part III' belongs to 'Against the Heathen'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. IV" and title.startswith(
            "On the Incarnation of the Word, Part III"):
        return "On the Incarnation of the Word" + \
            title[len("On the Incarnation of the Word, Part III"):]
    return None


# ================================================================ NPNF II Vol VI
# Raw: npnf2-06.txt. Rows 14639-14672 are Jerome's Prefaces (raw heading
# line 52098: 'Prefaces.'), mislabeled under 'Against the Pelagians:, Book III'.

@rule("npnf2-06-letter78-fabiola",
      "npnf2-06.txt line 20084: 'Letter LXXVIII. To Fabiola.'")
def _(r):
    if r[0] == 14556:
        return "Letter LXXVIII" + SEP + "To Fabiola"
    return None


@rule("npnf2-06-hilarion",
      "npnf2-06.txt: 'The Life of S. Hilarion' (title truncated at 'was writt')")
def _(r):
    if r[0] == 14630:
        return "The Life of S. Hilarion"
    return None


@rule("npnf2-06-perpetual-virginity",
      "npnf2-06.txt: 'The Perpetual Virginity of Blessed Mary - Against Helvidius' "
      "(title truncated at 'This tract appeared about a.d. 383. T')")
def _(r):
    if r[0] == 14632:
        return "The Perpetual Virginity of Blessed Mary" + SEP + "Against Helvidius"
    return None


@rule("npnf2-06-jovinianus-book2",
      "npnf2-06.txt: 'Against Jovinianus', Book II (neighbour 14633 is Book I)")
def _(r):
    if r[0] == 14634:
        return "Against Jovinianus, Book II" + SEP + "I"
    return None


@rule("npnf2-06-pelagians-intro",
      "npnf2-06.txt: 'Against the Pelagians', Dialogue Between Atticus and Critobulus")
def _(r):
    if r[0] == 14635:
        return "Against the Pelagians" + SEP + \
            "Dialogue Between Atticus, a Catholic, and Critobulus, a Heretic"
    return None


@rule("npnf2-06-pelagians-books",
      "npnf2-06.txt: 'Against the Pelagians', Books I-III")
def _(r):
    if r[0] in (14636, 14637, 14638) and r[3].startswith("Against the Pelagians:"):
        return "Against the Pelagians, " + section_of(r[3])
    return None


@rule("npnf2-06-prefaces",
      "npnf2-06.txt line 52098: section heading 'Prefaces.' (Jerome's Prefaces "
      "to the Vulgate and to his works)")
def _(r):
    if 14639 <= r[0] <= 14672:
        sec = section_of(r[3])
        if not sec or sec == "Prefaces":
            return "Prefaces"
        return "Prefaces" + SEP + sec
    return None


# ================================================================ NPNF II Vol VII
# Raw: npnf2-07.txt. Cyril's Catechetical Lectures (Procatechesis +
# Lectures I-XXIII); rows 14693-14695 are continuations of Lecture XVIII.

@rule("npnf2-07-creed",
      "npnf2-07.txt: 'Pisteuomen eis hena Theon' (Greek Nicene Creed text)")
def _(r):
    if r[0] == 14673:
        return "Pisteuomen eis hena Theon"
    return None


@rule("npnf2-07-cyril-procatechesis",
      "npnf2-07.txt: title page + Procatechesis of the Catechetical Lectures")
def _(r):
    if r[0] == 14674:
        return "Catechetical Lectures of St. Cyril" + SEP + "Procatechesis"
    return None


@rule("npnf2-07-cyril-lecture1",
      "npnf2-07.txt: 'FIRST CATECHETICAL LECTURE'")
def _(r):
    if r[0] == 14675:
        return "Catechetical Lectures of St. Cyril" + SEP + "Lecture I"
    return None


@rule("npnf2-07-cyril-lectures",
      "npnf2-07.txt: Catechetical Lectures II-XVIII")
def _(r):
    if 14676 <= r[0] <= 14692 and not r[3].startswith("Catechetical Lectures of St. Cyril"):
        return "Catechetical Lectures of St. Cyril" + SEP + r[3]
    return None


@rule("npnf2-07-cyril-lecture18-sections",
      "npnf2-07.txt: continuations of Lecture XVIII (Baptism; Holy Catholic "
      "Church; conclusion)")
def _(r):
    if r[0] in (14693, 14694, 14695) and not r[3].startswith(
            "Catechetical Lectures of St. Cyril"):
        return "Catechetical Lectures of St. Cyril" + SEP + "Lecture XVIII" + SEP + r[3]
    return None


@rule("npnf2-07-cyril-lecture19",
      "npnf2-07.txt: title page + Lecture XIX, 'First Lecture on the Mysteries'")
def _(r):
    if r[0] == 14696:
        return "Catechetical Lectures of St. Cyril" + SEP + "Lecture XIX" + SEP + \
            "First Lecture on the Mysteries"
    return None


@rule("npnf2-07-cyril-lectures-20-23",
      "npnf2-07.txt: Mystagogical Lectures XX-XXIII (continuously numbered)")
def _(r):
    if 14697 <= r[0] <= 14700 and not r[3].startswith("Catechetical Lectures of St. Cyril"):
        return "Catechetical Lectures of St. Cyril" + SEP + r[3]
    return None


# ================================================================ NPNF II Vol XII
# Raw: npnf2-12.txt line 28681: ', Part IV' leaked from the Pastoral Rule
# Part IV; line 28797: the September/Indiction IX header belongs to Book I only.

_REGISTER_HDR = ". The Month of September, Indiction IX., Being the First Year of His Ordination"


@rule("npnf2-12-register",
      "npnf2-12.txt lines 28681/28797: ', Part IV' is stale; the September "
      "Indiction IX header belongs to Book I only (Books II-VIII have bare "
      "'Book N.' headings)")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. XII" and title.startswith(
            "Register of the Epistles of Saint Gregory the Great") and ", Part IV" in title:
        new = title.replace(", Part IV", "")
        m = re.search(r", Book ([IVX]+)", new)
        if m and m.group(1) != "I":
            new = new.replace(_REGISTER_HDR, "")
        return new
    return None


# ================================================================ NPNF II Vol XIII
# Raw: npnf2-13.txt line 46: "Selected Epistles OF Gregory THE GREAT
# BISHOP OF ROME, (Books IX.--XIV.)".

@rule("npnf2-13-gregory-epistles",
      "npnf2-13.txt line 46: 'Selected Epistles of Gregory the Great, Books IX-XIV'")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. XIII" and re.match(r"^Book [IVX]+", title):
        return "Selected Epistles of Gregory the Great, " + title
    return None


@rule("npnf2-13-ephraim-drop-book14",
      "npnf2-13.txt: 'First Part Ephraim the Syrian' is not Gregory Book XIV")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. XIII" and title.startswith(
            "First Part Ephraim the Syrian, Book XIV"):
        return "First Part Ephraim the Syrian" + \
            title[len("First Part Ephraim the Syrian, Book XIV"):]
    return None


@rule("npnf2-13-nisibene-drop-book14",
      "npnf2-13.txt: 'Nisibene Hymns' are not Gregory Book XIV")
def _(r):
    _id, _src, vol, title = r
    if vol == "NPNF Series II, Vol. XIII" and title.startswith("Nisibene Hymns, Book XIV"):
        return "Nisibene Hymns" + title[len("Nisibene Hymns, Book XIV"):]
    return None


# ================================================================ ANF Vol IV

@rule("anf04-de-fuga",
      "anf04.txt: 'De Fuga in Persecutione' (the 'IX.' is the volume's work number)")
def _(r):
    if r[0] == 2285:
        return "De Fuga in Persecutione"
    return None


@rule("anf04-modesty-ch1",
      "anf04.txt: row text is the Chapter I opening 'Modesty, the flower of manners...'")
def _(r):
    if r[0] == 2246:
        return "On Modesty" + SEP + "Chapter I"
    return None


# ================================================================ ANF Vol V
# Raw: anf05.txt line 50548 'Treatise XII.', line 50550 'Three Books of
# Testimonies Against the Jews.' The Exhortation itself (sections 1-13,
# ids ~3492-3506) keeps its label.

@rule("anf05-testimonies-header",
      "anf05.txt line 50550: 'Three Books of Testimonies Against the Jews'")
def _(r):
    if r[0] == 3507:
        return "Three Books of Testimonies Against the Jews"
    return None


@rule("anf05-testimonies-heads",
      "anf05.txt: 'Three Books of Testimonies Against the Jews', Book I, Heads")
def _(r):
    if r[0] == 3508:
        return "Three Books of Testimonies Against the Jews, Book I" + SEP + "Heads"
    return None


@rule("anf05-testimonies",
      "anf05.txt line 50550: 'Three Books of Testimonies Against the Jews', Books I-III")
def _(r):
    _id, _src, vol, title = r
    if 3509 <= _id <= 3685 and title.startswith(
            "Exhortation to Martyrdom, Addressed to Fortunatus"):
        rest = title[len("Exhortation to Martyrdom, Addressed to Fortunatus"):]
        if rest.startswith(SEP + "Book "):
            rest = ", Book " + rest[len(SEP + "Book "):]
        return "Three Books of Testimonies Against the Jews" + rest
    return None


# ================================================================ ANF Vol VII

@rule("anf07-divine-institutes-titlecase",
      "anf07.txt: 'The Divine Institutes', Books I-VII (same work already in "
      "proper case as 'The Divine Institutes, Book VII')")
def _(r):
    _id, _src, vol, title = r
    if vol == "ANF Vol. VII" and title.startswith("the divine institutes"):
        return "The Divine Institutes" + title[len("the divine institutes"):]
    return None


@rule("anf07-constitutions-titlecase",
      "anf07.txt: 'Constitutions of the Holy Apostles', Books I-VIII")
def _(r):
    _id, _src, vol, title = r
    if vol == "ANF Vol. VII" and title.startswith("constitutions of the holy apostles"):
        return "Constitutions of the Holy Apostles" + \
            title[len("constitutions of the holy apostles"):]
    return None


# ================================================================ ANF Vol VIII
# Raw: anf08.txt. The Recognitions fragment prefix is the tail of a
# sentence; the Epistle run is the Clementine Homilies (20 homilies,
# called 'Books I-XX' in the translators' note, raw line 19906-19910);
# the Narrative run is 28 separate apocryphal works filed under the
# Narrative of Joseph heading.

_RECOG_PREFIX = "Then Peter, being pleased to hear that I understood the purport of his, Book "

_RECOG_LONG = {
    5041: "Recognitions of Clement, Book II" + SEP + "Chapter III" + SEP + "Need of Caution",
    5090: "Recognitions of Clement, Book II" + SEP + "Chapter LII" + SEP + "Reductio Ad Absurdum",
    5125: "Recognitions of Clement, Book III" + SEP + "Chapter XXV" + SEP +
          "\"Who Hath Resisted His Will?\"",
    5142: "Recognitions of Clement, Book III" + SEP + "Chapter XLII" + SEP +
          "\"Full of All Subtlety and All Mischief.\"",
    5292: "Recognitions of Clement, Book VII" + SEP + "Chapter XXIX" + SEP +
          "\"Nothing Common or Unclean.\"",
    5293: "Recognitions of Clement, Book VII" + SEP + "Chapter XXX" + SEP +
          "\"Who Can Forbid Water?\"",
    5295: "Recognitions of Clement, Book VII" + SEP + "Chapter XXXII" + SEP +
          "\"He Bringeth Them Unto Their Desired Haven.\"",
    5338: "Recognitions of Clement, Book VIII" + SEP + "Chapter XXXVII" + SEP +
          "\"The Form of Sound Words, Which Ye Have Heard of Me.\"",
    5401: "Recognitions of Clement, Book IX" + SEP + "Chapter XXXVIII" + SEP +
          "\"Angels Unawares.\"",
    5417: "Recognitions of Clement, Book X" + SEP + "Chapter XVI" + SEP +
          "\"Would that All God's People Were Prophets.\"",
}


@rule("anf08-recognitions-long-titles",
      "anf08.txt: section heading is the quoted phrase; body text leaked after it")
def _(r):
    if r[0] in _RECOG_LONG:
        return _RECOG_LONG[r[0]]
    return None


@rule("anf08-recognitions",
      "anf08.txt: 'Recognitions of Clement', Books II-X (neighbours 5039-5040 "
      "are correctly labelled 'Recognitions of Clement, Book II'; the 10 "
      "long-title rows have their own rule)")
def _(r):
    _id, _src, vol, title = r
    if 5041 <= _id <= 5473 and _id not in _RECOG_LONG and title.startswith(_RECOG_PREFIX):
        rest = title[len(_RECOG_PREFIX):]
        book, _, sec = rest.partition(SEP)
        return "Recognitions of Clement, Book " + book + SEP + sec
    return None


@rule("anf08-epistle-peter-chapters",
      "anf08.txt line 19313: 'Epistle of Peter to James', Chapter I-V "
      "('Doctrine of Reserve' ... 'The Adjuration Accepted')")
def _(r):
    if 5474 <= r[0] <= 5478:
        return "Epistle of Peter to James" + SEP + section_of(r[3])
    return None


@rule("anf08-epistle-clement",
      "anf08.txt line 19497: 'Epistle of Clement to James' (the epistle itself)")
def _(r):
    if r[0] == 5479:
        return "Epistle of Clement to James"
    return None


@rule("anf08-epistle-clement-chapters",
      "anf08.txt: 'Epistle of Clement to James', Chapter II-XX "
      "('Ordination of Clement' ... \"Clement's Obedience\")")
def _(r):
    if 5480 <= r[0] <= 5498:
        return "Epistle of Clement to James" + SEP + section_of(r[3])
    return None


@rule("anf08-homily1-chapter1",
      "anf08.txt line 19914-19916: 'The Clementine Homilies. Homily I. "
      "Chapter I.--Boyish Questionings.' (row text holds the translators' note "
      "plus Homily I Chapter I)")
def _(r):
    if r[0] == 5499:
        return "The Clementine Homilies, Homily I" + SEP + "Chapter I" + SEP + \
            "Boyish Questionings"
    return None


_HOMILY_RANGES = [
    (1, 5500, 5520), (2, 5521, 5573), (3, 5574, 5646), (4, 5647, 5671),
    (5, 5672, 5701), (6, 5702, 5727), (7, 5728, 5739), (8, 5740, 5763),
    (9, 5764, 5786), (10, 5787, 5812), (11, 5813, 5848), (12, 5849, 5881),
    (13, 5882, 5902), (14, 5903, 5914), (15, 5915, 5925), (16, 5926, 5946),
    (17, 5947, 5966), (18, 5967, 5989), (19, 5990, 6014), (20, 6015, 6037),
]

_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI",
          "XII", "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX"]


@rule("anf08-clementine-homilies",
      "anf08.txt: 'The Clementine Homilies', Homily I-XX (chapter-I resets at "
      "each homily boundary; Homily XI ch. XIX is the source's own numbering, "
      "raw line 26757, kept as-is)")
def _(r):
    for n, lo, hi in _HOMILY_RANGES:
        if lo <= r[0] <= hi:
            return "The Clementine Homilies, Homily " + _ROMAN[n - 1] + SEP + \
                section_of(r[3])
    return None


@rule("anf08-arabic-gospel",
      "anf08.txt: 'The Arabic Gospel of the Infancy of the Saviour' "
      "(row text opens 'In the name of the Father, and the Son...')")
def _(r):
    if r[0] == 6113:
        return "The Arabic Gospel of the Infancy of the Saviour"
    return None


@rule("anf06-banquet-semicolon",
      "anf06.txt: 'The Banquet of the Ten Virgins' (trailing ';' is a parser artifact)")
def _(r):
    _id, _src, vol, title = r
    if vol == "ANF Vol. VI" and title.startswith("The Banquet of the Ten Virgins;"):
        return "The Banquet of the Ten Virgins" + \
            title[len("The Banquet of the Ten Virgins;"):]
    return None


@rule("anf08-theodotus-semicolon",
      "anf08.txt: 'Excerpts of Theodotus' (trailing ';' is a parser artifact)")
def _(r):
    _id, _src, vol, title = r
    if vol == "ANF Vol. VIII" and title.startswith("Excerpts of Theodotus;"):
        return "Excerpts of Theodotus" + title[len("Excerpts of Theodotus;"):]
    return None


_NARRATIVE = {
    6210: "The Avenging of the Saviour",
    6211: "Acts of the Holy Apostles Peter and Paul",
    6212: "The Story of Perpetua",
    6213: "Acts of Paul and Thecla",
    6214: "The Acts of Barnabus",
    6215: "The Acts of Philip",
    6216: "Acts of Saint Philip the Apostle When He Went to Upper Hellas",
    6217: "Addition to Acts of Philip",
    6218: "Acts and Martyrdom of the Holy Apostle Andrew",
    6219: "Acts of Andrew and Matthias",
    6220: "Acts of Peter and Andrew",
    6221: "Acts and Martyrdom of St. Matthew the Apostle",
    6222: "Acts of the Holy Apostle Thomas",
    6223: "Acts of the Holy Apostle Thomas" + SEP +
          "When He Came into India, and Built the Palace in the Heavens",
    6224: "Acts of the Holy Apostle Thomas" + SEP + "About the Dragon and the Young Man",
    6225: "Acts of the Holy Apostle Thomas" + SEP + "About the Demon that Dwelt in the Woman",
    6226: "Acts of the Holy Apostle Thomas" + SEP + "About the Young Man Who Killed the Maiden",
    6227: "Acts of the Holy Apostle Thomas" + SEP + "Consummation of Thomas the Apostle",
    6228: "Martyrdom of the Holy and Glorious Apostle Bartholomew",
    6229: "Acts of the Holy Apostle Thadd\u00e6us",
    6230: "Acts of the Holy Apostle and Evangelist John the Theologian",
    6231: "Revelation of Moses",
    6232: "Revelation of Esdras",
    6233: "Revelation of Paul",
    6234: "Revelation of John",
    6235: "The Book of John Concerning the Falling Asleep of Mary",
    6236: "The Passing of Mary",
    6237: "The Passing of Mary" + SEP + "Second Latin Form",
}


@rule("anf08-narrative-works",
      "anf08.txt: each row's section is its own apocryphal work, misfiled under "
      "'The Narrative of Joseph..., Part II'; 6224-6227 are Acts of Thomas "
      "sections (row texts); 6237 is the second Latin form of the Passing of Mary")
def _(r):
    if r[0] in _NARRATIVE:
        return _NARRATIVE[r[0]]
    return None


# ---------------------------------------------------------------- driver

def load_rows(con):
    return con.execute(
        "SELECT id, source_id, volume, title FROM fathers ORDER BY id").fetchall()


def table_counts(con):
    out = {}
    for (name,) in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        out[name] = con.execute(
            'SELECT COUNT(*) FROM "%s"' % name.replace('"', '""')).fetchone()[0]
    return out


def compute_changes(rows):
    """Return (changes, overlaps). changes: list of (id, old, new, rule, evidence)."""
    changes = []
    overlaps = []
    for row in rows:
        hits = []
        for rule_id, evidence, fn in RULES:
            try:
                new = fn(row)
            except Exception as exc:  # noqa: BLE001 - surface rule bugs in dry-run
                raise RuntimeError("rule %s failed on row %s: %s" % (rule_id, row[0], exc))
            if new is not None:
                hits.append((rule_id, evidence, new))
        if len(hits) > 1:
            overlaps.append((row, hits))
        elif len(hits) == 1:
            rule_id, evidence, new = hits[0]
            old = row[3]
            if new != old and new.strip():
                changes.append((row[0], old, new, rule_id, evidence))
    return changes, overlaps


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true",
                    help="Apply the changes to the live DB (default is dry run).")
    ap.add_argument("--force", action="store_true",
                    help="Allow a re-run after the marker file exists.")
    args = ap.parse_args()

    if os.path.exists(MARKER) and not args.force and args.apply:
        print("REFUSED: %s exists (already applied). Re-run with --force to "
              "re-check (it will find nothing left to change)." % MARKER)
        return 2

    con = sqlite3.connect(DB)
    rows = load_rows(con)
    before_counts = table_counts(con)
    changes, overlaps = compute_changes(rows)
    if overlaps:
        print("ERROR: %d row(s) matched more than one rule:" % len(overlaps))
        for row, hits in overlaps[:10]:
            print("  id %s %r -> %s" % (row[0], row[3][:100],
                                        [h[0] for h in hits]))
        return 3

    by_rule = {}
    for _id, _old, _new, rule_id, _ev in changes:
        by_rule[rule_id] = by_rule.get(rule_id, 0) + 1

    print("fathers rows: %d" % len(rows))
    print("planned changes: %d across %d rules" % (len(changes), len(by_rule)))
    for rule_id in sorted(by_rule):
        print("  %-42s %4d" % (rule_id, by_rule[rule_id]))

    with open(LOG, "w", encoding="utf-8") as log:
        log.write("Phase D label fix - %s\n" % ("APPLY" if args.apply else "DRY RUN"))
        log.write("fathers rows: %d; planned changes: %d\n\n" % (len(rows), len(changes)))
        for _id, old, new, rule_id, evidence in changes:
            log.write("id %d [%s]\n  old: %s\n  new: %s\n  evidence: %s\n" %
                      (_id, rule_id, old, new, evidence))
    print("change log: %s" % LOG)

    if not args.apply:
        print("DRY RUN only - no DB writes. Re-run with --apply to apply.")
        return 0

    # --apply: verify every target row still has its expected old title.
    fresh = {r[0]: r[3] for r in load_rows(con)}
    bad = [(c[0], fresh.get(c[0]), c[1]) for c in changes
           if fresh.get(c[0]) != c[1]]
    if bad:
        print("ERROR: %d target row(s) no longer have the expected old title:" % len(bad))
        for _id, now, expected in bad[:10]:
            print("  id %s now %r, expected %r" % (_id, (now or "")[:100], expected[:100]))
        return 4

    cur = con.cursor()
    cur.execute("BEGIN")
    for _id, _old, new, _rule, _ev in changes:
        cur.execute("UPDATE fathers SET title = ? WHERE id = ?", (new, _id))
    con.commit()
    after_counts = table_counts(con)
    if after_counts != before_counts:
        print("ERROR: row counts changed! before=%s after=%s" % (before_counts, after_counts))
        return 5
    print("APPLIED %d label changes; all table row counts unchanged "
          "(fathers %d)." % (len(changes), after_counts["fathers"]))

    with open(MARKER, "w", encoding="utf-8") as f:
        json.dump({
            "db": DB,
            "db_sha256_before": sha256_file(DB + ".bak-20261116-phased")
            if os.path.exists(DB + ".bak-20261116-phased") else None,
            "changes": len(changes),
            "rules": len(by_rule),
        }, f, indent=2)
    print("marker: %s" % MARKER)
    return 0


if __name__ == "__main__":
    sys.exit(main())
