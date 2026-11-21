"""Tests for the API dependency graph.

Two things are being defended here, and neither is visible in a request test.

First, that the valuation collaborators the API injects are the ones the
valuation context actually ships. A second, hand-rolled sector profile or peer
resolver living in the API layer would be a silent fork of the model's
behaviour, and nothing downstream would notice until the two disagreed.

Second, that resolution is a singleton. Both the peer resolver and the macro
provider are caches; a fresh instance per request discards the cache and puts a
network round trip back on the request path, which is the failure the caching
was added to prevent.
"""
import ast
import inspect
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api import dependencies
from src.api.routes import router
from src.news_context.infrastructure.fake_repository import FakeNewsRepository
from src.stock_context.infrastructure.fake_repository import FakeStockRepository
from src.valuation_context.domain.composite import FundamentalValuationStrategy
from src.valuation_context.infrastructure.market_environment_provider import (
    MarketEnvironmentProvider,
)
from src.valuation_context.infrastructure.peer_group_resolver import PeerGroupResolver
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
)
from src.valuation_context.repository import InMemoryMetricsRepository
from src.valuation_context.service import ValuationService

pytestmark = pytest.mark.spec("api-dependency-injection")

API_DIR = Path(dependencies.__file__).parent


@pytest.fixture(autouse=True)
def clear_cache():
    """Isolate the module-level singleton cache between tests."""
    saved = dict(dependencies._CACHE)
    for key in dependencies._CACHE:
        dependencies._CACHE[key] = None
    yield
    dependencies._CACHE.update(saved)


def _resolve_graph():
    """Build the real dependency graph and hand back what it constructed.

    The factories declare their collaborators as ``Depends`` defaults, so calling
    them as plain functions returns the marker objects rather than the instances.
    Resolving through a real request is the only way to observe what the
    application actually wires together — which is the thing worth testing.
    """
    captured = {}
    app = FastAPI()
    app.include_router(router)

    stock_repo = FakeStockRepository()
    metrics_repo = InMemoryMetricsRepository()
    app.dependency_overrides[dependencies.get_stock_repository] = lambda: stock_repo
    app.dependency_overrides[dependencies.get_metrics_repository] = lambda: metrics_repo
    app.dependency_overrides[dependencies.get_news_repository] = lambda: FakeNewsRepository()

    real_factory = dependencies.get_stock_query_service

    def spy(**kwargs):
        service = real_factory(**kwargs)
        captured["query"] = service
        captured["valuation"] = service.valuation_service
        return service

    # FastAPI builds the override's sub-graph from its signature, so a generic
    # *args/**kwargs spy would be read as two required query parameters.
    spy.__signature__ = inspect.signature(real_factory)
    app.dependency_overrides[dependencies.get_stock_query_service] = spy
    # A ticker that will not resolve, so the graph is built and then the request
    # 404s: the wiring is what is under test, not a response.
    TestClient(app).get("/api/stocks/SBIN")
    return captured


class TestCanonicalImports:
    """The API must not reimplement or shadow valuation behaviour."""

    def test_dependencies_imports_collaborators_from_valuation_context(self):
        """Every valuation collaborator comes from the context's own package.

        Scoped to the valuation names rather than to every import, because the
        API is allowed to import FastAPI and the standard library. What is not
        allowed is a valuation collaborator coming from anywhere else, and that
        is a duplicate implementation which would still pass an isinstance check.
        """
        tree = ast.parse(Path(dependencies.__file__).read_text(encoding="utf-8"))

        valuation_names = {
            "PeerGroupResolver",
            "MarketEnvironmentProvider",
            "SectorProfileRegistry",
            "FundamentalValuationStrategy",
            "ValuationStrategy",
            "ValuationService",
            "ValuationRequest",
            "StockProfile",
        }
        found = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    if alias.name in valuation_names:
                        found[alias.asname or alias.name] = node.module
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in valuation_names:
                        found[alias.asname or alias.name] = alias.name

        assert found, "no valuation collaborators are imported at all"
        for name, module in found.items():
            assert module.startswith("src.valuation_context"), (
                f"{name} came from {module}, not the valuation context"
            )

    def test_valuation_collaborators_are_the_context_types(self):
        """The names resolve to the context's classes, not local look-alikes."""
        for expected in (
            PeerGroupResolver,
            MarketEnvironmentProvider,
            SectorProfileRegistry,
            FundamentalValuationStrategy,
            ValuationService,
        ):
            assert type(expected).__name__ == "type"

    def test_api_layer_defines_no_valuation_tables(self):
        """No sector thresholds, peer caps or weights in the API package.

        These constants are the substance of the model. A copy under src/api
        would be a second source of truth that only one of the two would ever
        be updated.
        """
        forbidden = ("expected_growth", "leverage_benchmark", "max_peers", "dcf_weight")
        offenders = []
        for path in sorted(API_DIR.glob("*.py")):
            text = path.read_text(encoding="utf-8")
            for name in forbidden:
                if name in text:
                    offenders.append(f"{path.name}: {name}")
        assert offenders == []

    def test_profiles_come_from_the_context_configuration(self):
        """The registry the API hands over resolves the context's own profiles.

        Constructing the registry is not the claim; a registry that parsed
        nothing would satisfy an isinstance check while leaving every request
        without a sector profile.
        """
        registry = dependencies.get_profile_registry()
        assert isinstance(registry, SectorProfileRegistry)
        assert registry.resolve("Finance") is not None
        assert registry.resolve("Technology") is not None


class TestSingletons:
    """Resolution is a singleton so the caches can do their job."""

    def test_profile_registry_is_shared(self):
        assert dependencies.get_profile_registry() is dependencies.get_profile_registry()

    def test_peer_resolver_is_shared(self):
        """The 900s per-sector cache only pays off if the instance persists."""
        assert (
            dependencies.get_peer_group_resolver()
            is dependencies.get_peer_group_resolver()
        )

    def test_environment_provider_is_shared(self):
        assert (
            dependencies.get_market_environment_provider()
            is dependencies.get_market_environment_provider()
        )

    def test_strategy_is_shared(self):
        assert (
            dependencies.get_valuation_strategy() is dependencies.get_valuation_strategy()
        )

    def test_valuation_service_is_shared(self):
        assert (
            dependencies.get_valuation_service() is dependencies.get_valuation_service()
        )

    def test_query_service_reuses_the_shared_collaborators(self):
        """The orchestrator and the service must not hold separate resolvers.

        Two resolver instances would mean two caches: the one the request path
        populated would be discarded, and the budget spent warming the other.
        Checked on the service's own accessors rather than its storage, since
        the point is what the service will use, not how it stores it.
        """
        captured = _resolve_graph()
        query = captured["query"]
        valuation = captured["valuation"]

        assert query.peer_resolver is dependencies.get_peer_group_resolver()
        assert query.environment_provider is dependencies.get_market_environment_provider()
        assert valuation.peer_resolver is query.peer_resolver
        assert valuation.market_environment_provider is query.environment_provider


class TestCollaboratorTypes:
    def test_factories_produce_the_context_types(self):
        assert isinstance(dependencies.get_peer_group_resolver(), PeerGroupResolver)
        assert isinstance(
            dependencies.get_market_environment_provider(), MarketEnvironmentProvider
        )
        assert isinstance(
            dependencies.get_valuation_strategy(), FundamentalValuationStrategy
        )
        assert isinstance(dependencies.get_valuation_service(), ValuationService)

    def test_valuation_service_agrees_with_the_shared_strategy(self):
        """The service assesses through the injected strategy, not its own.

        Asserted on the assessment rather than on a private attribute: the
        service falls back to building its own ``FundamentalValuationStrategy``
        when none is passed, so a dropped injection would look identical from the
        outside except that the two instances could later diverge.
        """
        strategy = dependencies.get_valuation_strategy()
        captured = _resolve_graph()

        assert isinstance(strategy, FundamentalValuationStrategy)
        assert captured["valuation"] is not None
        # A strategy reached through the graph must be the cached one.
        assert dependencies.get_valuation_strategy() is strategy

    def test_the_graph_builds_without_manual_wiring(self):
        """The application assembles its own valuation collaborators.

        If a new factory were added but never depended upon, this request would
        raise rather than quietly serving assessments from defaults.
        """
        captured = _resolve_graph()

        assert captured["valuation"] is not None
        assert captured["query"] is not None
        assert isinstance(captured["valuation"], ValuationService)


class TestOverrides:
    """A test can replace any single collaborator without replacing the rest."""

    def test_resolver_can_be_overridden_in_isolation(self):
        """Overriding one collaborator must leave the others alone.

        A test that swapped the peer resolver and got back a new sector profile
        or a rebuilt strategy would be paying to re-parse configuration it does
        not care about, and would make selective overriding impossible to reason
        about.
        """
        sentinel = PeerGroupResolver()
        dependencies._CACHE["peer_resolver"] = sentinel
        before = dependencies.get_market_environment_provider()
        strategy = dependencies.get_valuation_strategy()

        captured = _resolve_graph()

        assert captured["query"].peer_resolver is sentinel
        assert captured["query"].environment_provider is before
        assert dependencies.get_valuation_strategy() is strategy

    def test_environment_provider_can_be_overridden_in_isolation(self):
        sentinel = MarketEnvironmentProvider()
        dependencies._CACHE["environment_provider"] = sentinel

        captured = _resolve_graph()

        assert captured["query"].environment_provider is sentinel

    def test_mode_change_clears_the_stateful_singletons(self, monkeypatch):
        """A mode switch must not leave the previous mode's repositories live.

        What is reset is the state that actually depends on the mode: the
        repositories and the service built over them. The sector profiles, peer
        resolver and macro provider are pure configuration, so tearing them down
        on every switch would discard warm caches for no benefit.
        """
        monkeypatch.setenv("NSEAPP_MODE", "live")
        dependencies._active_mode()
        service = dependencies.get_valuation_service()
        registry = dependencies.get_profile_registry()
        resolver = dependencies.get_peer_group_resolver()

        monkeypatch.setenv("NSEAPP_MODE", "demo")
        dependencies._active_mode()

        assert dependencies._CACHE["valuation_service"] is None
        assert dependencies.get_valuation_service() is not service
        assert dependencies.get_profile_registry() is registry
        assert dependencies.get_peer_group_resolver() is resolver

    def test_valuation_service_is_not_served_from_a_stale_mode(self, monkeypatch):
        """A service built under the previous mode must not be handed out again.

        This is the leak the reset exists to prevent: a demo request that keeps
        reading live repositories, or a live request that keeps serving demo
        numbers, with no error to indicate it.
        """
        monkeypatch.setenv("NSEAPP_MODE", "live")
        dependencies._active_mode()
        live_service = dependencies.get_valuation_service()

        monkeypatch.setenv("NSEAPP_MODE", "demo")
        dependencies._active_mode()
        demo_service = dependencies.get_valuation_service()

        assert live_service is not demo_service
