"""Regression tests for the Oct 26, 2026 live defect (P2).

The deployed image lacked api/data/plans.json and api/data/topics.json,
so /v1/reading-plans, /v1/topics and /v1/moods returned unhandled
HTTP 500 while /health stayed green. These tests pin three things:
the bundled files exist with the expected shape, the endpoints serve
them, a missing file fails as a clear 503 (not 500), and the Docker
packaging explicitly copies and asserts the files at build time.
"""

import json
from pathlib import Path

import app as app_module

API_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = API_DIR.parent


def test_bundled_data_files_exist_with_expected_shape():
    plans = json.loads((API_DIR / "data" / "plans.json").read_text())
    topics = json.loads((API_DIR / "data" / "topics.json").read_text())
    assert len(plans["plans"]) == 4
    assert len(topics["topics"]) >= 60
    assert topics["moods"]


def test_plans_and_topics_endpoints_serve_bundled_data(client, auth):
    plans = client.get("/v1/reading-plans", headers=auth)
    assert plans.status_code == 200
    assert len(plans.json()) == 4
    assert client.get("/v1/topics", headers=auth).status_code == 200
    assert client.get("/v1/moods", headers=auth).status_code == 200


def test_missing_bundled_data_is_503_not_500(client, auth, tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "DATA_DIR", tmp_path)
    app_module._plans_data.cache_clear()
    app_module._topics_data.cache_clear()
    try:
        for path in ("/v1/reading-plans", "/v1/topics", "/v1/moods"):
            resp = client.get(path, headers=auth)
            assert resp.status_code == 503, path
            assert "api/data" in resp.json()["detail"]
        # Health does not depend on the bundled JSON and stays green.
        assert client.get("/health").status_code == 200
    finally:
        app_module._plans_data.cache_clear()
        app_module._topics_data.cache_clear()


def test_dockerfile_explicitly_copies_and_asserts_bundled_data():
    dockerfile = (REPO_DIR / "Dockerfile").read_text()
    assert "COPY api/data/plans.json api/data/topics.json ./data/" in dockerfile
    assert "test -f data/plans.json" in dockerfile
    assert "test -f data/topics.json" in dockerfile


def test_dockerignore_never_excludes_bundled_data():
    dockerignore = (REPO_DIR / ".dockerignore").read_text()
    assert "!api/data/plans.json" in dockerignore
    assert "!api/data/topics.json" in dockerignore
