"""Shared fixtures for the BDD pilot.

The pilot is deliberately thin: two feature files that pin the contracts of
capabilities with existing tests (``ticker-catalog`` and ``news-context``).
Gherkin in ``openspec/specs/`` remains normative; see ``tests.md``.
"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.routes import router
from src.news_context.infrastructure import FakeNewsRepository


@pytest.fixture
def api_client():
    """A TestClient over the ticker routes only (no external dependencies)."""
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.fixture
def news_state():
    """Mutable per-scenario state shared between news step definitions."""
    return {
        "repository": FakeNewsRepository(),
        "articles": [],
        "query": [],
        "saved": None,
        "error": None,
    }
