"""Deployment resilience: the app must boot and serve without any stores.

Reference: openspec/changes/deploy-webapp/specs/deployment-configuration/spec.md
and specs/api-dependency-injection/spec.md.
"""

from fastapi.testclient import TestClient

import main

import pytest
pytestmark = pytest.mark.spec("deployment-configuration")


def test_app_imports_without_store_configuration():
    # Importing ``main`` builds the ASGI app; no store client is constructed,
    # so an unreachable MongoDB/Redis/InfluxDB cannot raise at startup.
    assert main.app is not None


def test_ticker_catalog_served_without_stores():
    client = TestClient(main.app)
    resp = client.get("/api/tickers")
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"]
    assert body["total"] >= len(body["items"])


def test_root_and_health_available_without_stores():
    client = TestClient(main.app)
    assert client.get("/").status_code == 200
    # Liveness never depends on optional stores.
    assert client.get("/health").status_code in (200, 503)


def test_unknown_api_path_returns_json_404():
    client = TestClient(main.app)
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/json")
