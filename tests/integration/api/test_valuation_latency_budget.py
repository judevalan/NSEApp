"""End-to-end checks on the endpoint's latency contract.

Two claims are tested here that a unit test with mocked collaborators cannot
make: that a full request through the real pipeline finishes inside 500ms, and
that a peer resolver that hangs costs its input rather than the response.

Both are asserted through the HTTP layer with in-memory repositories, so what is
measured is the wiring the application actually serves, not the orchestration
class in isolation. A mocked service would return instantly and prove nothing.
"""
import time
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.dependencies import get_stock_query_service
from src.api.routes import router
from src.api.stock_query_service import StockQueryService
from src.news_context.infrastructure.fake_repository import FakeNewsRepository
from src.stock_context.domain import Exchange, Stock, Ticker
from src.stock_context.infrastructure.fake_repository import FakeStockRepository
from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)
from src.valuation_context.domain.metrics import (
    Beta,
    Debt,
    DividendYield,
    EPS,
    MarketCap,
    PBRatio,
    PERatio,
    PriceToCashFlow,
    ReturnOnEquity,
    ShareCount,
    SharePrice,
)
from src.valuation_context.domain.peer_group import Peer, PeerFundamentals, PeerGroup
from src.valuation_context.infrastructure.peer_group_resolver import PeerGroupResolver
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
)
from src.valuation_context.repository import InMemoryMetricsRepository
from src.valuation_context.service import ValuationService

pytestmark = pytest.mark.spec("rest-api-endpoint")

TICKERS = {
    "SBIN": ("State Bank of India", "Finance", Decimal("4500000000000")),
    "TCS": ("Tata Consultancy Services", "Technology", Decimal("15000000000000")),
    "INFY": ("Infosys", "Technology", Decimal("6000000000000")),
    "BAJFINANCE": ("Bajaj Finance", "Finance", Decimal("9000000000000")),
    "RELIANCE": ("Reliance Industries", "Energy", Decimal("17000000000000")),
}
BUDGET_SECONDS = 0.5


def _metrics(ticker: str, pe: str, pb: str) -> FinancialMetrics:
    return FinancialMetrics(
        ticker_symbol=ticker,
        eps=EPS(Decimal("50"), "INR"),
        forward_eps=EPS(Decimal("52"), "INR"),
        debt=Debt(Decimal("100000000"), "INR"),
        pe_ratio=PERatio(Decimal(pe)),
        pb_ratio=PBRatio(Decimal(pb)),
        price_to_cash_flow=PriceToCashFlow(Decimal("8")),
        market_cap=MarketCap(Decimal("1000000000000"), "INR"),
        price=SharePrice(Decimal("600"), "INR"),
        shares_outstanding=ShareCount(Decimal("1000000000")),
        dividend_yield=DividendYield(Decimal("0.012")),
        beta=Beta(Decimal("1.0")),
        return_on_equity=ReturnOnEquity(Decimal("0.16")),
        timestamp=MetricTimestamp(datetime.now(timezone.utc)),
    )


def _environment() -> MarketEnvironment:
    as_of = datetime.now(timezone.utc).date()
    return MarketEnvironment(
        risk_free_rate=SourcedValue(Decimal("0.065"), as_of, "integration test"),
        equity_risk_premium=SourcedValue(Decimal("0.055"), as_of, "integration test"),
        index_pe=SourcedValue(Decimal("22"), as_of, "integration test"),
    )


def _build_app(peer_resolver, environment_provider, resolution_timeout=0.15) -> FastAPI:
    """An app wired exactly as production wires it, over in-memory data."""
    stock_repo = FakeStockRepository()
    metrics_repo = InMemoryMetricsRepository()
    multiples = {"SBIN": ("12", "0.8"), "TCS": ("25", "4.1"), "INFY": ("10", "0.5")}
    for ticker, (name, sector, cap) in TICKERS.items():
        stock_repo.save(
            Stock(
                ticker=Ticker(ticker),
                exchange=Exchange.NSE,
                company_name=name,
                sector=sector,
                market_cap=cap,
            )
        )
        pe, pb = multiples.get(ticker, ("18", "2.5"))
        metrics_repo.save(_metrics(ticker, pe, pb))

    service = ValuationService(
        repository=metrics_repo,
        profile_registry=SectorProfileRegistry(),
        peer_resolver=peer_resolver,
        market_environment_provider=environment_provider,
    )
    query_service = StockQueryService(
        stock_repository=stock_repo,
        valuation_service=service,
        news_repository=FakeNewsRepository(),
        peer_resolver=peer_resolver,
        environment_provider=environment_provider,
        resolution_timeout=resolution_timeout,
    )

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_stock_query_service] = lambda: query_service
    return app


def _fast_resolver(peers=("HDFCBANK", "ICICIBANK", "AXISBANK", "KOTAKBANK", "SBILIFE", "PNB")):
    """A resolver that answers from memory, standing in for the catalog."""
    class _Resolver:
        def resolve(self, sector, industry=None, subject_ticker=None):
            return PeerGroup(
                members=tuple(
                    Peer(ticker_symbol=t, sector=sector or "Finance") for t in peers
                ),
                subject_ticker=subject_ticker or "",
            )

        def peer_fundamentals(self, group):
            return {
                member.ticker_symbol: PeerFundamentals(
                    ticker_symbol=member.ticker_symbol,
                    pe=Decimal("16"),
                    pb=Decimal("1.6"),
                    pcf=Decimal("12"),
                    dividend_yield=Decimal("0.011"),
                    return_on_equity=Decimal("0.15"),
                )
                for member in group
            }

    return _Resolver()


def _raising_resolve(*args, **kwargs):
    """A resolver that fails immediately, to separate failure from slowness."""
    raise RuntimeError("catalog unavailable")


def _environment_provider():
    class _Provider:
        def get(self):
            return _environment()

    return _Provider()


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield


class TestLatencyBudget:
    def test_demo_mode_response_completes_within_budget(self):
        """The 500ms guarantee, measured through the real pipeline.

        Peer and macro resolution are in the path, served from in-memory
        collaborators, and every ticker is asked for in turn so one cached path
        cannot flatter the measurement.
        """
        app = _build_app(_fast_resolver(), _environment_provider())
        client = TestClient(app)

        slowest = 0.0
        for ticker in TICKERS:
            started = time.monotonic()
            response = client.get(f"/api/stocks/{ticker}")
            elapsed = time.monotonic() - started
            slowest = max(slowest, elapsed)
            assert response.status_code == 200, response.text

        assert slowest < BUDGET_SECONDS, f"slowest response was {slowest:.3f}s"

    def test_enriched_valuation_is_served_in_the_budget(self):
        app = _build_app(_fast_resolver(), _environment_provider())
        client = TestClient(app)
        started = time.monotonic()
        response = client.get("/api/stocks/SBIN?include=valuation")
        elapsed = time.monotonic() - started
        body = response.json()

        assert response.status_code == 200
        assert elapsed < BUDGET_SECONDS, f"response took {elapsed:.3f}s"
        assert "intrinsic_value" in body["valuation"]
        assert isinstance(body["valuation"]["contributions"], list)

    def test_second_request_reuses_the_cached_peer_group(self):
        """Caching is what keeps the budget reachable on repeat requests.

        Asserted against the real resolver rather than the in-memory stand-in,
        because the claim is about the adapter's 900s per-sector cache: a second
        resolution of the same sector must come back without touching the
        catalog, which a fresh instance per request could never do.
        """
        resolver = PeerGroupResolver()
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        second = resolver.resolve("Finance", subject_ticker="SBIN")

        assert first.size > 0
        assert second is first

        app = _build_app(_fast_resolver(), _environment_provider())
        client = TestClient(app)
        started = time.monotonic()
        assert client.get("/api/stocks/SBIN").status_code == 200
        assert client.get("/api/stocks/SBIN").status_code == 200
        assert time.monotonic() - started < BUDGET_SECONDS


class TestSlowPeerResolution:
    def test_slow_peer_resolution_returns_200_with_a_warning(self):
        """A hanging catalog must not hang the endpoint.

        The response is produced from whatever resolved inside the budget, with
        a warning naming the degraded input — which is the difference between a
        slower answer and no answer.
        """
        app = _build_app(
            _fast_resolver(), _environment_provider(), resolution_timeout=0.05
        )
        service = app.dependency_overrides[get_stock_query_service]()
        original = service.peer_resolver.resolve

        def slow_resolve(*args, **kwargs):
            time.sleep(2.0)
            return original(*args, **kwargs)

        service.peer_resolver.resolve = slow_resolve
        client = TestClient(app)

        started = time.monotonic()
        response = client.get("/api/stocks/SBIN")
        elapsed = time.monotonic() - started
        body = response.json()

        assert response.status_code == 200
        assert elapsed < BUDGET_SECONDS, f"budget breached: {elapsed:.3f}s"
        assert any("latency budget" in w for w in body["warnings"])
        assert body["valuation"] is not None
        assert body["valuation"]["score"] is not None

    def test_all_resolvers_hanging_stays_within_budget(self):
        """The bound that matters: every resolver slow at once.

        Peers and peer fundamentals cannot both be spent, because a peer lookup
        that overruns yields an empty group and there is then nothing to fetch
        fundamentals for. The worst case is therefore one resolver's full
        timeout plus another's, and this asserts the total rather than trusting
        the arithmetic to survive a future edit.
        """
        app = _build_app(_fast_resolver(), _environment_provider())
        service = app.dependency_overrides[get_stock_query_service]()
        service.peer_resolver.resolve = lambda *a, **k: time.sleep(5)
        service.peer_resolver.peer_fundamentals = lambda *a, **k: time.sleep(5)
        service.environment_provider.get = lambda: time.sleep(5)
        client = TestClient(app)

        started = time.monotonic()
        response = client.get("/api/stocks/SBIN")
        elapsed = time.monotonic() - started

        assert response.status_code == 200
        assert elapsed < BUDGET_SECONDS, f"budget breached: {elapsed:.3f}s"
        assert response.json()["valuation"]["score"] is not None

    def test_a_timed_out_peer_group_is_not_also_fetched_for(self):
        """An empty group means there is nothing left to ask about.

        Worth pinning because it is what keeps the worst case at two timeouts
        rather than three: a second full timeout spent on fundamentals for a
        group that does not exist would put the endpoint over budget.
        """
        app = _build_app(_fast_resolver(), _environment_provider())
        service = app.dependency_overrides[get_stock_query_service]()
        service.peer_resolver.resolve = lambda *a, **k: time.sleep(5)

        asked = []
        service.peer_resolver.peer_fundamentals = lambda group: asked.append(group)
        client = TestClient(app)
        client.get("/api/stocks/SBIN")

        assert asked == []

    def test_slow_peer_resolution_leaves_the_assessment_honest(self):
        """Without peers the relative signals abstain — they are not scored as zero."""
        app = _build_app(
            _fast_resolver(), _environment_provider(), resolution_timeout=0.05
        )
        service = app.dependency_overrides[get_stock_query_service]()
        service.peer_resolver.resolve = lambda *a, **k: time.sleep(2.0)
        client = TestClient(app)

        body = client.get("/api/stocks/SBIN").json()
        contributions = {
            c["name"]: c for c in body["valuation"]["contributions"]
        }
        assert contributions["pe_relative"]["available"] is False
        assert body["valuation"]["confidence"] is not None
        assert body["valuation"]["data_coverage"] is not None

    def test_failing_peer_resolution_still_returns_an_assessment(self):
        app = _build_app(_fast_resolver(), _environment_provider())
        service = app.dependency_overrides[get_stock_query_service]()
        service.peer_resolver.resolve = _raising_resolve
        client = TestClient(app)

        response = client.get("/api/stocks/SBIN")
        assert response.status_code == 200
        assert response.json()["valuation"]["score"] is not None


class TestSectorCoverage:
    @pytest.mark.parametrize("ticker", sorted(TICKERS))
    def test_every_sector_yields_an_assessment(self, ticker):
        """Finance, IT and consumer names all get a verdict.

        The previous model could not assess a loss-making issuer at all, so the
        bar is that every ticker in the set produces an assessment at all.
        """
        app = _build_app(_fast_resolver(), _environment_provider())
        client = TestClient(app)
        response = client.get(f"/api/stocks/{ticker}")
        assert response.status_code == 200
        valuation = response.json()["valuation"]
        assert valuation["score"] is not None
        assert valuation["reason"]
