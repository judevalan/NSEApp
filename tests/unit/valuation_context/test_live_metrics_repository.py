"""Unit tests for the shared-client-powered LiveMetricsRepository.

Covers graceful degradation, ticker-variant fallback, the repo's in-memory
cache, and price/metadata surfacing — all against a mocked YahooFinanceClient.

Reference: openspec/specs/metrics-repository (canonical adapter contract)
Reference: openspec/specs/yahoo-finance-acl (shared client ACL)
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock

from src.valuation_context.domain.financial_metrics import MetricTimestamp
from src.valuation_context.infrastructure.live_metrics_repository import (
    LiveMetricsRepository,
    MetricsFetchResult,
)

from tests.unit.valuation_context.conftest import make_metrics

import pytest
pytestmark = pytest.mark.spec("metrics-repository")


def _quote(
    metrics=None,
    missing_fields=None,
    confidence=1.0,
    source="yahoo_finance",
    price=None,
    currency="INR",
    company_name=None,
    market_cap=None,
):
    """QuoteResult-shaped object returned by the mocked shared client."""
    return SimpleNamespace(
        metrics=metrics,
        missing_fields=missing_fields or [],
        confidence=confidence,
        source=source,
        price=price,
        currency=currency,
        company_name=company_name,
        market_cap=market_cap,
        cached=False,
    )


def _repo_with(client):
    return LiveMetricsRepository(client=client)


class TestLiveMetricsRepositoryWiring:
    def test_creates_default_client_when_none_given(self):
        repo = LiveMetricsRepository()
        assert repo._client is not None

    def test_uses_provided_client(self):
        client = Mock()
        repo = LiveMetricsRepository(client=client)
        assert repo._client is client


class TestTickerVariants:
    def test_plain_nse_ticker_generates_suffix_variants(self):
        repo = LiveMetricsRepository(Mock())
        assert repo._get_ticker_variants("SBIN") == ["SBIN.NS", "SBIN.BO", "SBIN"]

    def test_already_suffixed_ticker_used_as_is(self):
        repo = LiveMetricsRepository(Mock())
        assert repo._get_ticker_variants("TCS.NS") == ["TCS.NS"]

    def test_prepare_ticker_appends_nse_suffix(self):
        repo = LiveMetricsRepository(Mock())
        assert repo._prepare_ticker("RELIANCE") == "RELIANCE.NS"
        assert repo._prepare_ticker("WIPRO.NS") == "WIPRO.NS"


class TestLiveMetricsRepositoryFetch:
    def test_get_latest_returns_full_metrics(self):
        client = Mock()
        metrics = make_metrics(ticker="INFY")
        client.fetch_quote.return_value = _quote(metrics=metrics)
        repo = _repo_with(client)

        assert repo.get_latest("INFY") is metrics
        client.fetch_quote.assert_called_once_with("INFY.NS")

    def test_get_latest_none_on_complete_failure(self):
        client = Mock()
        client.fetch_quote.return_value = _quote(
            metrics=None, confidence=0.0, source="none", missing_fields=["all"]
        )
        repo = _repo_with(client)

        assert repo.get_latest("INFY") is None
        assert client.fetch_quote.call_count == 3  # .NS, .BO, raw all tried

        client.fetch_quote.reset_mock()
        assert repo.get_latest_with_quality("INFY") is None
        assert client.fetch_quote.call_count == 3

    def test_degraded_partial_result_is_preserved(self):
        client = Mock()
        client.fetch_quote.return_value = _quote(
            metrics=None,
            confidence=0.8,
            missing_fields=["priceToFreeCashflow"],
            price=Decimal("996.2"),
            currency="INR",
            company_name="State Bank of India",
            market_cap=Decimal("4500000000000"),
        )
        repo = _repo_with(client)

        assert repo.get_latest("SBIN") is None
        result = repo.get_latest_with_quality("SBIN")
        assert isinstance(result, MetricsFetchResult)
        assert result.metrics is None
        assert result.confidence == 0.8
        assert result.missing_fields == ["priceToFreeCashflow"]
        assert result.source == "yahoo_finance"
        assert result.price == Decimal("996.2")
        assert result.company_name == "State Bank of India"
        assert result.market_cap == Decimal("4500000000000")

    def test_ticks_next_variant_when_first_fails(self):
        client = Mock()
        good = make_metrics(ticker="SBIN")
        client.fetch_quote.side_effect = [
            _quote(metrics=None, confidence=0.0, source="none", missing_fields=["all"]),
            _quote(metrics=good),
        ]
        repo = _repo_with(client)

        assert repo.get_latest("SBIN") is good
        assert [c.args[0] for c in client.fetch_quote.call_args_list] == [
            "SBIN.NS",
            "SBIN.BO",
        ]

    def test_metrics_age_minutes_computed_from_timestamp(self):
        client = Mock()
        five_minutes_ago = MetricTimestamp(datetime.now(UTC) - timedelta(minutes=5))
        client.fetch_quote.return_value = _quote(
            metrics=make_metrics(ticker="TCS", timestamp=five_minutes_ago)
        )
        repo = _repo_with(client)

        result = repo.get_latest_with_quality("TCS")
        assert 4 <= result.metrics_age_minutes <= 6
        assert result.cached is False


class TestLiveMetricsRepositoryCache:
    def test_second_call_within_ttl_short_circuits_client(self):
        client = Mock()
        client.fetch_quote.return_value = _quote(metrics=make_metrics(ticker="INFY"))
        repo = _repo_with(client)

        first = repo.get_latest_with_quality("INFY")
        second = repo.get_latest_with_quality("INFY")

        assert client.fetch_quote.call_count == 1
        assert first.metrics is second.metrics
        assert second.cached is True

    def test_clear_cache_forces_refetch(self):
        client = Mock()
        client.fetch_quote.return_value = _quote(metrics=make_metrics(ticker="INFY"))
        repo = _repo_with(client)

        repo.get_latest_with_quality("INFY")
        repo.clear_cache("INFY")
        repo.get_latest_with_quality("INFY")

        assert client.fetch_quote.call_count == 2

    def test_save_then_get_latest_without_client_call(self):
        client = Mock()
        metrics = make_metrics(ticker="HDFCBANK")
        repo = _repo_with(client)

        repo.save(metrics)

        assert repo.get_latest("HDFCBANK") is metrics
        assert not client.fetch_quote.called


class TestLiveMetricsRepositoryTimeseries:
    def test_get_timeseries_not_supported(self):
        repo = LiveMetricsRepository(Mock())
        start = datetime(2024, 1, 1, tzinfo=UTC)
        end = datetime(2024, 1, 2, tzinfo=UTC)
        assert repo.get_timeseries("TCS", start, end) == []
