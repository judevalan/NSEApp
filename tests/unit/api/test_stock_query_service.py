"""
Unit tests for StockQueryService — the orchestration boundary.

The service now assembles the valuation request itself and holds peer and macro
resolution to a latency budget, so the tests here are about that boundary: what
reaches the request, what a slow or failing resolver costs, and what the response
says about it. The valuation arithmetic is not retested here; it lives behind
``ValuationService`` and is tested there.
"""
import pytest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock
from src.api.stock_query_service import StockQueryService, StockQueryResult, StockNotFoundError
from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.metrics import Debt, EPS, Industry, PBRatio, PERatio
from src.valuation_context.domain.metrics import Debt, EPS, PBRatio, PERatio
from src.valuation_context.domain.peer_group import Peer, PeerFundamentals, PeerGroup
from src.stock_context.domain.ticker import Ticker

pytestmark = pytest.mark.spec("stock-query-service")


def _stock(ticker="SBIN", sector="Finance", market_cap=50000000000):
    return Mock(
        ticker=Ticker(ticker),
        company_name="State Bank of India",
        sector=sector,
        market_cap=market_cap,
        exchange=Mock(value="NSE"),
        industry=None,
    )


def _metrics(**overrides):
    """A real metrics snapshot, so the mapping is exercised end to end."""
    values = dict(
        ticker_symbol="SBIN",
        eps=EPS(Decimal("50"), "INR"),
        debt=Debt(Decimal("100000000"), "INR"),
        pe_ratio=PERatio(Decimal("12.5")),
        pb_ratio=PBRatio(Decimal("0.8")),
        timestamp=MetricTimestamp(datetime(2026, 6, 6, tzinfo=timezone.utc)),
    )
    values.update(overrides)
    return FinancialMetrics(**values)


def _assessment(metrics, **overrides):
    """An assessment mock carrying the full enriched field set."""
    assessment = Mock(
        metrics=metrics,
        score=Mock(value="UNDERVALUED"),
        reason="P/E 12.5 at the 20th percentile of 8 peers",
        confidence=72,
        metrics_age_minutes=2,
        intrinsic_value=Decimal("1450.25"),
        intrinsic_low=Decimal("1200"),
        intrinsic_high=Decimal("1600"),
        upside_pct=Decimal("0.31"),
        composite_score=Decimal("0.42"),
        contributions=(),
        method_weights={"graham": Decimal("0.4"), "peer_implied": Decimal("0.6")},
        peer_percentiles={},
        data_coverage=Decimal("0.85"),
        dcf_assumptions=None,
        undervalued_band=Decimal("0.25"),
        overvalued_band=Decimal("-0.25"),
        score_basis="composite",
        peer_sample_size=8,
    )
    for key, value in overrides.items():
        setattr(assessment, key, value)
    return assessment


def _peer_resolver(tickers=("AAA", "BBB", "CCC")):
    resolver = Mock()
    resolver.resolve.return_value = PeerGroup(
        members=tuple(Peer(ticker_symbol=t, sector="Finance") for t in tickers),
        subject_ticker="SBIN",
    )
    resolver.peer_fundamentals.return_value = {
        t: PeerFundamentals(ticker_symbol=t, pe=Decimal("18")) for t in tickers
    }
    return resolver


class TestStockQueryService:
    """Unit tests for StockQueryService."""

    @pytest.fixture
    def mock_stock_repo(self):
        return Mock()

    @pytest.fixture
    def mock_valuation_service(self):
        service = Mock()
        # Simulate a repository without live data-quality reporting (demo mode):
        # get_latest_with_quality reports nothing, so StockQueryService must
        # degrade without crashing.
        service.get_latest_with_quality.return_value = None
        return service

    @pytest.fixture
    def mock_news_repo(self):
        return Mock()

    @pytest.fixture
    def service(self, mock_stock_repo, mock_valuation_service, mock_news_repo):
        return StockQueryService(
            stock_repository=mock_stock_repo,
            valuation_service=mock_valuation_service,
            news_repository=mock_news_repo,
        )

    def test_get_stock_success(self, service, mock_stock_repo, mock_valuation_service, mock_news_repo):
        """Test successful retrieval of stock, valuation, and news data."""
        # Arrange
        ticker = Ticker("SBIN")
        mock_stock_repo.find_by_ticker.return_value = _stock()

        mock_metrics = _metrics()
        mock_valuation_service.get_metrics.return_value = mock_metrics
        mock_valuation_service.assess_request.return_value = _assessment(mock_metrics)

        mock_news_article = Mock(
            headline="SBIN announces record profits",
            summary="State Bank of India reports highest quarterly profits in history.",
            source="Economic Times",
            published_at=datetime(2026, 5, 22, 9, 0, 0, tzinfo=timezone.utc),
            age_minutes=15,
        )
        mock_news_repo.find_by_ticker.return_value = [mock_news_article]

        # Act
        result = service.query(ticker)

        # Assert
        assert isinstance(result, StockQueryResult)
        assert result.stock["ticker"] == "SBIN"
        assert result.stock["company_name"] == "State Bank of India"
        assert result.metrics["pe_ratio"] == 12.5
        assert result.valuation["score"] == "UNDERVALUED"
        assert len(result.news) == 1
        assert result.data_freshness["metrics_age_minutes"] == 2
        assert result.warnings == []

    def test_get_stock_not_found(self, service, mock_stock_repo):
        """Test stock not found raises StockNotFoundError."""
        # Arrange
        mock_stock_repo.find_by_ticker.return_value = None

        # Act & Assert
        with pytest.raises(StockNotFoundError):
            service.query(Ticker("UNKN"))

    def test_get_stock_degraded_metrics(self, service, mock_stock_repo, mock_valuation_service, mock_news_repo):
        """Test degraded metrics service returns partial data with warning."""
        # Arrange
        mock_stock_repo.find_by_ticker.return_value = _stock()
        mock_valuation_service.get_metrics.side_effect = Exception("Yahoo Finance API failed")

        mock_news_repo.find_by_ticker.return_value = []

        # Act
        result = service.query(Ticker("SBIN"))

        # Assert
        assert result.stock["ticker"] == "SBIN"
        assert result.metrics is None
        assert result.valuation is None
        assert result.warnings == ["Metrics unavailable: Yahoo Finance API failed"]

    def test_get_stock_degraded_news(self, service, mock_stock_repo, mock_valuation_service, mock_news_repo):
        """Test degraded news service returns partial data with warning."""
        # Arrange
        mock_stock_repo.find_by_ticker.return_value = _stock()
        mock_metrics = _metrics()
        mock_valuation_service.get_metrics.return_value = mock_metrics
        mock_valuation_service.assess_request.return_value = _assessment(mock_metrics)
        mock_news_repo.find_by_ticker.side_effect = Exception("News API failed")

        # Act
        result = service.query(Ticker("SBIN"))

        # Assert
        assert result.stock["ticker"] == "SBIN"
        assert result.metrics["pe_ratio"] == 12.5
        assert result.news == []
        assert result.warnings == ["News unavailable: News API failed"]

    def test_get_stock_degraded_both(self, service, mock_stock_repo, mock_valuation_service, mock_news_repo):
        """Test degraded metrics and news services return partial data with warnings."""
        # Arrange
        mock_stock_repo.find_by_ticker.return_value = _stock()
        mock_valuation_service.get_metrics.side_effect = Exception("Yahoo Finance API failed")
        mock_news_repo.find_by_ticker.side_effect = Exception("News API failed")

        # Act
        result = service.query(Ticker("SBIN"))

        # Assert
        assert result.stock["ticker"] == "SBIN"
        assert result.metrics is None
        assert result.valuation is None
        assert result.news == []
        assert "Metrics unavailable: Yahoo Finance API failed" in result.warnings
        assert "News unavailable: News API failed" in result.warnings


class TestRequestAssembly:
    """The service, not the caller, assembles the valuation request."""

    @pytest.fixture
    def repos(self):
        stock_repo, news_repo, valuation = Mock(), Mock(), Mock()
        valuation.get_latest_with_quality.return_value = None
        stock_repo.find_by_ticker.return_value = _stock()
        news_repo.find_by_ticker.return_value = []
        return stock_repo, news_repo, valuation

    def _service(self, repos, **kwargs):
        stock_repo, news_repo, valuation = repos
        return StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
            **kwargs,
        )

    def test_request_carries_metrics_profile_peers_and_environment(self, repos):
        from src.valuation_context.domain.market_environment import (
            MarketEnvironment,
            SourcedValue,
        )
        from datetime import date

        stock_repo, news_repo, valuation = repos
        valuation.get_metrics.return_value = _metrics()
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        environment = MarketEnvironment(
            risk_free_rate=SourcedValue(Decimal("0.065"), date(2026, 9, 27), "t"),
            equity_risk_premium=SourcedValue(Decimal("0.055"), date(2026, 9, 27), "t"),
        )
        provider = Mock()
        provider.get.return_value = environment
        resolver = _peer_resolver()

        self._service(
            repos, peer_resolver=resolver, environment_provider=provider
        ).query(Ticker("SBIN"))

        request = valuation.assess_request.call_args[0][0]
        assert request.metrics is valuation.get_metrics()
        assert request.stock_profile.ticker_symbol == "SBIN"
        assert request.stock_profile.sector == "Finance"
        assert request.has_peer_group
        assert request.market_environment is environment
        assert len(request.peer_sample()) == 3

    def test_resolver_is_asked_to_exclude_the_subject(self, repos):
        _, _, valuation = repos
        valuation.get_metrics.return_value = _metrics()
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        resolver = _peer_resolver()

        self._service(repos, peer_resolver=resolver).query(Ticker("SBIN"))

        args, kwargs = resolver.resolve.call_args
        assert args[0] == "Finance"
        assert kwargs["subject_ticker"] == "SBIN"

    def test_industry_is_carried_from_the_metrics_snapshot(self, repos):
        _, _, valuation = repos
        valuation.get_metrics.return_value = _metrics(industry=Industry("Banks"))
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        result = self._service(repos).query(Ticker("SBIN"))
        assert result.stock["industry"] == "Banks"

    def test_unknown_industry_serialises_as_null(self, repos):
        _, _, valuation = repos
        valuation.get_metrics.return_value = _metrics(industry=None)
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        result = self._service(repos).query(Ticker("SBIN"))
        assert result.stock["industry"] is None

    def test_no_injected_resolver_still_assesses(self, repos):
        """Degradation by absence, not only by failure."""
        _, _, valuation = repos
        valuation.get_metrics.return_value = _metrics()
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        result = self._service(repos).query(Ticker("SBIN"))
        assert result.valuation is not None
        assert result.warnings == []


class TestResolverDegradation:
    """A resolver that fails or overruns costs its input, not the response."""

    @pytest.fixture
    def repos(self):
        stock_repo, news_repo, valuation = Mock(), Mock(), Mock()
        valuation.get_latest_with_quality.return_value = None
        stock_repo.find_by_ticker.return_value = _stock()
        news_repo.find_by_ticker.return_value = []
        valuation.get_metrics.return_value = _metrics()
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        return stock_repo, news_repo, valuation

    def test_failing_peer_resolver_degrades_with_a_warning(self, repos):
        stock_repo, news_repo, valuation = repos
        resolver = Mock()
        resolver.resolve.side_effect = RuntimeError("catalog down")
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
            peer_resolver=resolver,
        )

        result = service.query(Ticker("SBIN"))

        assert result.valuation is not None
        request = valuation.assess_request.call_args[0][0]
        assert request.peer_group is not None
        assert request.peer_group.is_empty
        assert any("Peer group unavailable" in w for w in result.warnings)

    def test_slow_peer_resolver_degrades_within_budget(self, repos):
        """The endpoint's 500ms promise is enforced here, not hoped for.

        A resolver that overruns its allowance is abandoned and the response is
        produced from the inputs that did arrive, with a warning naming what went
        missing — rather than blocking on a slow catalog.
        """
        import time

        stock_repo, news_repo, valuation = repos
        resolver = Mock()

        def slow(*args, **kwargs):
            time.sleep(1.0)
            return PeerGroup(())

        resolver.resolve.side_effect = slow
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
            peer_resolver=resolver,
            resolution_timeout=0.05,
        )

        started = time.monotonic()
        result = service.query(Ticker("SBIN"))
        elapsed = time.monotonic() - started

        assert elapsed < 0.5, f"budget breached: {elapsed:.3f}s"
        assert result.valuation is not None
        assert any("latency budget" in w for w in result.warnings)

    def test_missing_environment_provider_is_silent_not_a_warning(self, repos):
        """An environment nobody configured is not a degraded input.

        Only a resolver that was present and failed earns a warning; a warning
        on every demo-mode request would train readers to ignore them.
        """
        stock_repo, news_repo, valuation = repos
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
        )
        result = service.query(Ticker("SBIN"))
        assert result.warnings == []

    def test_failing_environment_provider_warns(self, repos):
        stock_repo, news_repo, valuation = repos
        provider = Mock()
        provider.get.side_effect = RuntimeError("macro feed down")
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
            environment_provider=provider,
        )
        result = service.query(Ticker("SBIN"))
        assert any("Market environment unavailable" in w for w in result.warnings)

    def test_failing_peer_fundamentals_warns_but_keeps_the_group(self, repos):
        stock_repo, news_repo, valuation = repos
        resolver = _peer_resolver()
        resolver.peer_fundamentals.side_effect = RuntimeError("yahoo down")
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
            peer_resolver=resolver,
        )
        result = service.query(Ticker("SBIN"))
        assert any("fundamentals" in w for w in result.warnings)
        request = valuation.assess_request.call_args[0][0]
        assert request.peer_sample() == []


class TestEnrichedValuationMapping:
    """The response carries the assessment, with absent numbers as null."""

    @pytest.fixture
    def repos(self):
        stock_repo, news_repo, valuation = Mock(), Mock(), Mock()
        valuation.get_latest_with_quality.return_value = None
        stock_repo.find_by_ticker.return_value = _stock()
        news_repo.find_by_ticker.return_value = []
        valuation.get_metrics.return_value = _metrics()
        return stock_repo, news_repo, valuation

    def _service(self, repos):
        stock_repo, news_repo, valuation = repos
        return StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation,
            news_repository=news_repo,
        )

    def test_every_enriched_field_is_present(self, repos):
        _, _, valuation = repos
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        result = self._service(repos).query(Ticker("SBIN"))
        for key in (
            "score", "reason", "confidence", "intrinsic_value", "intrinsic_low",
            "intrinsic_high", "upside_pct", "composite_score", "contributions",
            "method_weights", "peer_percentiles", "data_coverage",
            "dcf_assumptions",
        ):
            assert key in result.valuation, key

    def test_unavailable_intrinsic_value_is_null_not_zero(self, repos):
        """A missing intrinsic value is a fact about the evidence.

        Zero would be a claim that the company is worth nothing, and a consumer
        rendering the pair side by side would reasonably believe it.
        """
        _, _, valuation = repos
        assessment = _assessment(
            valuation.get_metrics(),
            intrinsic_value=None,
            intrinsic_low=None,
            intrinsic_high=None,
            upside_pct=None,
        )
        valuation.assess_request.return_value = assessment
        result = self._service(repos).query(Ticker("SBIN"))
        assert result.valuation["intrinsic_value"] is None
        assert result.valuation["upside_pct"] is None
        assert result.valuation["intrinsic_value"] != 0

    def test_contributions_carry_weight_and_reason(self, repos):
        from src.valuation_context.domain.weighting import Contribution

        _, _, valuation = repos
        assessment = _assessment(
            valuation.get_metrics(),
            contributions=(
                Contribution(
                    name="pe_relative",
                    raw_value=Decimal("12.5"),
                    score=Decimal("0.4"),
                    base_weight=Decimal("0.2"),
                    available=True,
                    effective_weight=Decimal("0.25"),
                    weighted_contribution=Decimal("0.1"),
                ),
                Contribution(
                    name="pcf_relative",
                    raw_value=None,
                    score=None,
                    base_weight=Decimal("0.1"),
                    available=False,
                    effective_weight=Decimal("0"),
                    weighted_contribution=Decimal("0"),
                    reason="the issuer's P/CF is unavailable",
                ),
            ),
        )
        valuation.assess_request.return_value = assessment
        result = self._service(repos).query(Ticker("SBIN"))

        scored, skipped = result.valuation["contributions"]
        assert scored["effective_weight"] == 0.25
        assert scored["weighted_contribution"] == 0.1
        assert skipped["available"] is False
        assert skipped["raw_value"] is None
        assert "unavailable" in skipped["reason"]

    def test_dcf_assumptions_are_mapped_when_present(self, repos):
        from src.valuation_context.domain.valuation_assessment import DcfAssumptions

        _, _, valuation = repos
        valuation.assess_request.return_value = _assessment(
            valuation.get_metrics(),
            dcf_assumptions=DcfAssumptions(
                discount_rate=Decimal("0.12"),
                high_growth_rate=Decimal("0.09"),
                terminal_growth_rate=Decimal("0.045"),
                projection_horizon=5,
            ),
        )
        result = self._service(repos).query(Ticker("SBIN"))
        assert result.valuation["dcf_assumptions"]["discount_rate"] == 0.12
        assert result.valuation["dcf_assumptions"]["projection_horizon"] == 5

    def test_omitting_valuation_leaves_the_key_null(self, repos):
        _, _, valuation = repos
        valuation.assess_request.return_value = _assessment(valuation.get_metrics())
        result = self._service(repos).query(Ticker("SBIN"), include=["metrics"])
        assert result.valuation is None
        assert result.metrics is not None
