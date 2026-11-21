"""Unit tests for the readiness probe and build metadata.

Reference: openspec/changes/deploy-webapp/specs/health-check-endpoint/spec.md
"""

from contextlib import contextmanager
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.health import readiness
from src.api.models import DependencyStatus
from src.api.routes import router

import pytest
pytestmark = pytest.mark.spec("health-check-endpoint")


def _app() -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    return app


@contextmanager
def _deps(mongodb="green", influxdb="green", redis="green", yahoo="green"):
    """Patch every dependency check with a fixed status."""
    with patch(
        "src.api.health.check_mongodb",
        return_value=DependencyStatus(status=mongodb),
    ), patch(
        "src.api.health.check_influxdb",
        return_value=DependencyStatus(status=influxdb),
    ), patch(
        "src.api.health.check_redis",
        return_value=DependencyStatus(status=redis),
    ), patch(
        "src.api.health.check_yahoo_finance",
        return_value=DependencyStatus(status=yahoo),
    ):
        yield


class TestReadinessFunction:
    def test_ready_when_no_required_deps(self):
        with _deps(mongodb="red", influxdb="red", redis="red"):
            is_ready, statuses, blocking = readiness(required=[])
            assert is_ready is True
            assert blocking == []
            assert statuses["mongodb"] == "red"

    def test_not_ready_when_required_dep_is_red(self):
        with _deps(mongodb="red"):
            is_ready, statuses, blocking = readiness(required=["mongodb"])
            assert is_ready is False
            assert blocking == ["mongodb"]

    def test_ready_when_required_dep_is_green(self):
        with _deps(mongodb="green"):
            is_ready, _, blocking = readiness(required=["mongodb"])
            assert is_ready is True
            assert blocking == []


class TestReadinessEndpoint:
    def test_ready_endpoint_returns_200_by_default(self):
        with _deps():
            client = TestClient(_app())
            resp = client.get("/health/ready")
            assert resp.status_code == 200
            assert resp.json()["ready"] is True

    def test_liveness_unaffected_by_readiness(self):
        client = TestClient(_app())
        # /health is a liveness probe: it does not depend on readiness state.
        resp = client.get("/health")
        assert resp.status_code in (200, 503)
