"""API tests: OpenBible Topical Bible, curated 77 topics (Viz.Bible Phase 3,
Nov 19, 2026).

Covers GET /v1/topics?topic=... and GET /v1/topics/sources, auth, error
paths, and the scope rules:
- only the 77 approved topics were ingested (screened-out topics return
  404 even though they exist in the source file)
- verse references only, best-voted first; vote_rank is internal and no
  vote count or score is ever served
- verse refs are on KJV versification (no approved ref hit a remap key)
- every verse carries the CC BY 4.0 source and attribution
- the plain GET /v1/topics list (curated reading-plan topics) is
  unchanged when no ?topic= is passed
"""

import json

# The 77 approved topics with the per-topic verse-ref counts from the
# approved draft list (viz-bible-phase3-topic-list-DRAFT-20261119.md).
APPROVED_COUNTS = {
    "worry": 17, "stress": 15, "fear": 14, "depression": 15,
    "loneliness": 14, "identity": 13, "purpose": 12, "overwhelmed": 12,
    "mental health": 15, "self-esteem": 17, "unemployment": 14,
    "loss": 13, "trials": 10, "regret": 14, "disappointment": 15,
    "failure": 12, "addiction": 19, "boundaries": 18,
    "apologizing": 14, "reconciliation": 11, "forgiving others": 10,
    "second chances": 14, "new beginnings": 15,
    "loving your neighbor": 15, "loving your enemies": 11,
    "parenting": 13, "dating": 14, "singleness": 19, "foster care": 22,
    "bullying": 16, "peer pressure": 11, "teenagers": 13,
    "grandparents": 16, "siblings": 9, "mothers": 12, "fathers": 13,
    "success": 17, "video games": 17, "hard work": 19, "tithing": 13,
    "stewardship": 13, "saving money": 13, "trusting god": 19,
    "waiting on god": 17, "making decisions": 19, "doubt": 15,
    "wisdom": 9, "following jesus": 16, "reading the bible": 15,
    "quiet time": 23, "bible study": 20, "going to church": 15,
    "being brave": 18, "helping others": 19, "prayer for healing": 12,
    "racism": 14, "christmas": 10, "easter": 11, "faith": 12,
    "prayer": 9, "forgiveness": 13, "hope": 9, "love": 12, "joy": 13,
    "peace": 18, "patience": 13, "gratitude": 15, "courage": 17,
    "grief": 18, "anger": 16, "temptation": 13, "trust": 12,
    "anxiety": 20, "marriage": 13, "family": 12, "friendship": 17,
    "children": 9,
}


def _assert_no_vote_data(body):
    # vote_rank is internal only: no vote count, score, or rank may
    # appear anywhere in a served response.
    dumped = json.dumps(body).lower()
    assert "vote" not in dumped
    assert "score" not in dumped
    assert "rank" not in dumped


# --- sources --------------------------------------------------------------- #


def test_topics_sources(client, auth):
    r = client.get("/v1/topics/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert set(rows) == {"openbible_topical"}
    src = rows["openbible_topical"]
    assert src["rights"] == "CC BY 4.0"
    assert src["attribution"] == "Topical data: OpenBible.info (CC BY 4.0)."
    assert src["entries"] == 1112
    assert "2da2d1672e283eb3387fdbf3200c8a1df9956e4c3adb30ee1d126b3ede81fb65" in src["rights_basis"]
    assert "76f66cbe620c26f6f9ed774178c71f9062eeff5d218aa902a6097239d0e27ba4" in src["rights_basis"]
    assert "77 topics" in src["rights_basis"]


def test_topics_sources_requires_key(client):
    assert client.get("/v1/topics/sources").status_code == 401


# --- by topic --------------------------------------------------------------- #


def test_topics_by_topic_anxiety(client, auth):
    # Best-voted first: Philippians 4:6-7, then 1 Peter 5:7, John 14:27.
    r = client.get("/v1/topics?topic=anxiety", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert body["topic"] == "anxiety"
    assert len(body["verses"]) == 20
    assert body["verses"][0]["verse_ref"] == "Philippians 4:6-7"
    assert body["verses"][0]["book"] == "Philippians"
    assert body["verses"][0]["chapter"] == 4
    assert body["verses"][0]["verse"] == 6
    assert body["verses"][0]["end_chapter"] == 4
    assert body["verses"][0]["end_verse"] == 7
    assert body["verses"][1]["verse_ref"] == "1 Peter 5:7"
    assert body["verses"][1]["end_chapter"] is None
    assert body["verses"][1]["end_verse"] is None
    assert body["verses"][2]["verse_ref"] == "John 14:27"
    for v in body["verses"]:
        assert v["source"]["id"] == "openbible_topical"
        assert v["source"]["rights"] == "CC BY 4.0"
        assert v["source"]["attribution"] == (
            "Topical data: OpenBible.info (CC BY 4.0)."
        )
    assert body["rights_note"] == "Topical data: OpenBible.info (CC BY 4.0)."
    _assert_no_vote_data(body)


def test_topics_by_topic_case_insensitive(client, auth):
    r = client.get("/v1/topics?topic=ANXIETY", headers=auth)
    assert r.status_code == 200
    assert r.json()["topic"] == "anxiety"
    assert len(r.json()["verses"]) == 20


def test_topics_by_topic_multiword(client, auth):
    r = client.get("/v1/topics?topic=quiet+time", headers=auth)
    assert r.status_code == 200
    assert len(r.json()["verses"]) == 23


def test_topics_all_77_counts(client, auth):
    # Every approved topic serves exactly its approved verse-ref count.
    assert len(APPROVED_COUNTS) == 77
    total = 0
    for topic, expected in APPROVED_COUNTS.items():
        r = client.get(f"/v1/topics?topic={topic}", headers=auth)
        assert r.status_code == 200, topic
        body = r.json()
        assert body["topic"] == topic
        assert len(body["verses"]) == expected, topic
        _assert_no_vote_data(body)
        total += len(body["verses"])
    assert total == 1112


def test_topics_screened_out_return_404(client, auth):
    # These topics exist in the source file (44 / 30 / 38 / 32 refs)
    # but were screened out of the approved list and never ingested.
    for topic in ("the da vinci code", "condoms", "gypsies",
                  "women as pastors", "lent", "facebook"):
        r = client.get(f"/v1/topics?topic={topic}", headers=auth)
        assert r.status_code == 404, topic


def test_topics_unknown_returns_404(client, auth):
    r = client.get("/v1/topics?topic=Zzxq", headers=auth)
    assert r.status_code == 404


def test_topics_blank_returns_400(client, auth):
    r = client.get("/v1/topics?topic=", headers=auth)
    assert r.status_code == 400


def test_topics_requires_key(client):
    assert client.get("/v1/topics?topic=anxiety").status_code == 401


# --- the curated list is unchanged without ?topic= -------------------------- #


def test_topics_list_unchanged_without_param(client, auth):
    r = client.get("/v1/topics", headers=auth)
    assert r.status_code == 200
    body = r.json()
    assert isinstance(body, list)
    ids = {t["id"] for t in body}
    assert "peace" in ids
    assert "anxiety" in ids


# --- sources table ----------------------------------------------------------- #


def test_topics_sources_in_all_sources(client, auth):
    r = client.get("/v1/sources", headers=auth)
    assert r.status_code == 200
    rows = {s["id"]: s for s in r.json()}
    assert "openbible_topical" in rows
    assert rows["openbible_topical"]["rights"] == "CC BY 4.0"
    assert rows["openbible_topical"]["kind"] == "topics"
