"""Unit tests for the shared Yahoo Finance REST client.

These tests mock the transport (a fake `requests.Session`) so no network is
touched. They cover: full quote fetch, graceful degradation for missing
fields, chart fallback, P/CF derivation, negative EPS handling, retry/backoff,
TTL caching, and total failure.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/yahoo-finance-acl/spec.md
"""

import pytest
from decimal import Decimal
from unittest.mock import patch

from src.clients.yahoo_finance import (
    YahooFinanceClient,
    COOKIE_URL,
    CRUMB_URL,
    CHART_URL,
    QUOTE_SUMMARY_URL,
)
from src.valuation_context.domain.metrics import Debt, Industry, Sector

pytestmark = pytest.mark.spec("yahoo-finance-acl")


def _num(value):
    """Build a Yahoo `{raw, fmt}` style number field."""
    return {"raw": value, "fmt": str(value)}


def _full_quote_payload():
    """A complete quoteSummary payload for a profitable, debt-ful company."""
    return {
        "quoteSummary": {
            "result": [
                {
                    "summaryDetail": {
                        "trailingPE": _num(15.29),
                        "totalDebt": _num(113090002944),
                        "dividendYield": _num(0.014),
                        "beta": _num(0.8),
                    },
                    "financialData": {
                        "freeCashflow": _num(150000000000),
                        "returnOnEquity": _num(0.22),
                        "profitMargins": _num(0.18),
                        "revenueGrowth": _num(0.05),
                    },
                    "defaultKeyStatistics": {
                        "priceToBook": _num(6.95),
                        "trailingEps": _num(137.67),
                        "priceToFreeCashflow": _num(19.18),
                        "sharesOutstanding": _num(1000000000),
                    },
                    "price": {
                        "regularMarketPrice": _num(2105.0),
                        "currency": _num("INR"),
                        "longName": _num("Tata Consultancy Services Limited"),
                        "regularMarketTime": 1717689600,
                        "marketCap": _num(7616073826304),
                    },
                    "assetProfile": {"sector": "Technology"},
                }
            ]
        }
    }


def _bank_payload():
    """P/C/F-unavailable payload (e.g. a bank) → degraded aggregate."""
    return {
        "quoteSummary": {
            "result": [
                {
                    "summaryDetail": {
                        "trailingPE": _num(10.65),
                        "totalDebt": _num(8200000000000),
                    },
                    "financialData": {
                        "freeCashflow": {},
                        "returnOnEquity": _num(0.15),
                    },
                    "defaultKeyStatistics": {
                        "priceToBook": _num(1.48),
                        "trailingEps": _num(93.54),
                        "sharesOutstanding": _num(9230000000),
                    },
                    "price": {
                        "regularMarketPrice": _num(996.2),
                        "currency": _num("INR"),
                        "longName": _num("State Bank of India"),
                        "regularMarketTime": 1717689600,
                        "marketCap": _num(9195541757952),
                    },
                    "assetProfile": {"sector": "Finance"},
                }
            ]
        }
    }


def _loss_maker_payload():
    """Loss-making company: negative EPS is valid, aggregate still builds."""
    return {
        "quoteSummary": {
            "result": [
                {
                    "summaryDetail": {
                        "trailingPE": _num(12.0),
                        "totalDebt": _num(2000000000000),
                    },
                    "financialData": {"freeCashflow": _num(100000000000)},
                    "defaultKeyStatistics": {
                        "priceToBook": _num(2.0),
                        "trailingEps": _num(-1.5),
                        "priceToFreeCashflow": _num(8.0),
                        "sharesOutstanding": _num(1000000000),
                    },
                    "price": {
                        "regularMarketPrice": _num(100.0),
                        "currency": _num("INR"),
                        "regularMarketTime": 1717689600,
                    },
                    "assetProfile": {"sector": "Telecom"},
                }
            ]
        }
    }


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, text="", raise_exc=None):
        self.status_code = status_code
        self._json = json_data
        self.text = text
        self._raise_exc = raise_exc

    def json(self):
        if self._raise_exc:
            raise self._raise_exc
        return self._json


class FakeSession:
    """Minimal requests.Session stand-in that routes responses by URL."""

    def __init__(self, quote_payload, chart_payload=None, quote_status=200):
        self.quote_payload = quote_payload
        self.chart_payload = chart_payload
        self.quote_status = quote_status
        self.calls = []  # (url, timeout)

    def get(self, url, timeout=None, **kwargs):
        self.calls.append((url, timeout))
        if url == COOKIE_URL:
            return FakeResponse(status_code=200, text="")
        if url == CRUMB_URL:
            return FakeResponse(status_code=200, text="crumb123")
        if "quoteSummary" in url:
            if self.quote_status != 200:
                return FakeResponse(status_code=self.quote_status)
            return FakeResponse(status_code=200, json_data=self.quote_payload)
        if "/chart/" in url:
            return FakeResponse(status_code=200, json_data=self.chart_payload)
        return FakeResponse(status_code=404)


@pytest.fixture
def client():
    return YahooFinanceClient(ttl_seconds=300, max_attempts=2)


def _make_client(payload, chart_payload=None, quote_status=200):
    session = FakeSession(payload, chart_payload=chart_payload, quote_status=quote_status)
    return YahooFinanceClient(get_session=lambda: session, ttl_seconds=300, max_attempts=2), session


class TestFetchQuote:
    def test_full_quote_builds_metrics(self):
        client, session = _make_client(_full_quote_payload())
        result = client.fetch_quote("TCS.NS")

        assert result.source == "yahoo_finance"
        assert result.confidence == 1.0
        # The fixture publishes no earningsTrend, so the absent forward
        # estimate is surfaced instead of being back-filled with trailing EPS.
        assert result.missing_fields == ["forwardEps"]
        assert result.metrics is not None
        assert result.metrics.pe_ratio.value == Decimal("15.29")
        assert result.metrics.pb_ratio.value == Decimal("6.95")
        assert result.metrics.price_to_cash_flow.value == Decimal("19.18")
        assert result.metrics.eps.value == Decimal("137.67")
        assert result.metrics.debt.value == Decimal("113090002944")
        assert result.price == Decimal("2105.0")
        assert result.currency == "INR"
        assert result.company_name == "Tata Consultancy Services Limited"
        assert result.market_cap == Decimal("7616073826304")

    def test_size_and_return_fields_are_typed_attributes(self):
        """Widened contract: promoted off the untyped ``additional`` dict."""
        payload = _full_quote_payload()
        payload["quoteSummary"]["result"][0]["assetProfile"]["industry"] = (
            "Information Technology Services"
        )
        payload["quoteSummary"]["result"][0]["defaultKeyStatistics"]["bookValue"] = (
            _num(302.5)
        )
        payload["quoteSummary"]["result"][0]["financialData"]["earningsGrowth"] = _num(
            0.11
        )
        client, _ = _make_client(payload)
        metrics = client.fetch_quote("TCS.NS").metrics

        assert metrics is not None
        assert metrics.market_cap.value == Decimal("7616073826304")
        assert metrics.sector == Sector("Technology")
        assert metrics.industry == Industry("Information Technology Services")
        assert metrics.price.value == Decimal("2105.0")
        assert metrics.shares_outstanding.value == Decimal("1000000000")
        assert metrics.free_cash_flow.value == Decimal("150000000000")
        assert metrics.book_value_per_share.value == Decimal("302.5")
        assert metrics.dividend_yield.value == Decimal("0.014")
        assert metrics.beta.value == Decimal("0.8")
        assert metrics.return_on_equity.value == Decimal("0.22")
        assert metrics.profit_margin.value == Decimal("0.18")
        assert metrics.revenue_growth.value == Decimal("0.05")
        assert metrics.earnings_growth.value == Decimal("0.11")

        # Nothing is carried only in the passthrough dict any more.
        for key in (
            "dividendYield",
            "beta",
            "returnOnEquity",
            "profitMargins",
            "revenueGrowth",
            "price",
        ):
            assert key not in metrics.additional

    def test_forward_eps_from_earnings_trend(self):
        payload = _full_quote_payload()
        payload["quoteSummary"]["result"][0]["earningsTrend"] = {
            "trend": [
                {"period": "0q", "epsTrend": {"avg": 33.0}},
                {"period": "+1y", "epsTrend": {"avg": 160.5}},
            ]
        }
        client, _ = _make_client(payload)
        result = client.fetch_quote("TCS.NS")

        assert result.metrics.forward_eps.value == Decimal("160.5")
        assert "forwardEps" not in result.missing_fields

    def test_absent_forward_eps_is_not_back_filled(self):
        client, _ = _make_client(_full_quote_payload())
        metrics = client.fetch_quote("TCS.NS").metrics

        assert metrics.forward_eps is None
        assert metrics.unavailable_reason("forward_eps").startswith("earningsTrend")

    def test_absent_total_debt_is_not_coerced_to_zero(self):
        payload = _full_quote_payload()
        payload["quoteSummary"]["result"][0]["summaryDetail"].pop("totalDebt")
        client, _ = _make_client(payload)
        result = client.fetch_quote("TCS.NS")

        assert result.metrics is not None
        assert result.metrics.debt is None
        assert "totalDebt" in result.missing_fields
        # A genuinely debt-free issuer remains distinguishable.
        debt_free, _ = _make_client(payload)
        assert Debt(0) != debt_free.fetch_quote("TCS.NS").metrics.debt

    def test_snapshot_without_pe_and_pb_is_still_built(self):
        """Loss-making issuer: P/E is unavailable, the rest of the snapshot lives."""
        payload = _bank_payload()
        payload["quoteSummary"]["result"][0]["summaryDetail"]["trailingPE"] = _num(0.0)
        payload["quoteSummary"]["result"][0]["defaultKeyStatistics"].pop("priceToBook")
        client, _ = _make_client(payload)
        result = client.fetch_quote("SBIN.NS")

        assert result.metrics is not None
        assert result.metrics.pe_ratio is None
        assert result.metrics.pb_ratio is None
        assert result.metrics.eps.value == Decimal("93.54")
        assert "trailingPE" in result.missing_fields
        assert "priceToBook" in result.missing_fields
        assert result.metrics.unavailable_reason("pe_ratio") == (
            "P/E is not meaningful: earnings are zero or negative"
        )

    def test_missing_pcf_keeps_other_metrics(self):
        """A missing P/CF must not discard P/E, P/B, EPS and debt.

        Banks publish no cash-flow figure to Yahoo, so the aggregate is still
        built with ``price_to_cash_flow`` left as None and the gap is reported
        through ``missing_fields``/``confidence``.
        """
        client, session = _make_client(_bank_payload())
        result = client.fetch_quote("SBIN.NS")

        assert "priceToFreeCashflow" in result.missing_fields
        # Six of the eight scored fields are present: P/CF and free cash flow.
        assert result.confidence == 0.75
        assert result.price == Decimal("996.2")
        assert result.company_name == "State Bank of India"

        assert result.metrics is not None
        assert result.metrics.price_to_cash_flow is None
        assert result.metrics.pe_ratio.value == Decimal("10.65")
        assert result.metrics.pb_ratio.value == Decimal("1.48")
        assert result.metrics.eps.value == Decimal("93.54")
        assert result.metrics.debt.value == Decimal("8200000000000")

    def test_missing_eps_discards_aggregate(self):
        """Without any earnings there is no issuer to assess, so nothing is built."""
        payload = _bank_payload()
        payload["quoteSummary"]["result"][0]["defaultKeyStatistics"].pop("trailingEps")
        client, session = _make_client(payload)
        result = client.fetch_quote("SBIN.NS")

        assert result.metrics is None
        assert "trailingEps" in result.missing_fields

    def test_chart_fallback_returns_price(self):
        chart = {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "regularMarketPrice": 996.2,
                            "currency": "INR",
                            "shortName": "State Bank of India",
                        }
                    }
                ]
            }
        }
        client, session = _make_client(None, chart_payload=chart, quote_status=401)
        result = client.fetch_quote("SBIN.NS")

        assert result.source == "yahoo_chart"
        assert result.metrics is None
        assert result.price == Decimal("996.2")
        assert session.calls[-1][0].startswith(CHART_URL.split("{ticker}")[0])

    def test_total_failure_returns_none_source(self):
        client, _ = _make_client(None, chart_payload=None, quote_status=500)
        result = client.fetch_quote("ZZZZ.NS")

        assert result.source == "none"
        assert result.missing_fields == ["all"]
        assert result.confidence == 0.0
        assert result.metrics is None

    def test_derived_pcf_is_used_when_price_to_free_cashflow_missing(self):
        payload = _bank_payload()
        # Give the bank free cash flow so P/CF can be derived.
        payload["quoteSummary"]["result"][0]["financialData"]["freeCashflow"] = _num(230000000000)
        client, _ = _make_client(payload)
        result = client.fetch_quote("SBIN.NS")

        # P/CF = 996.2 / (230e9 / 9.23e9) ≈ 40
        assert result.metrics is not None
        assert result.metrics.price_to_cash_flow.value > 0
        assert "priceToFreeCashflow" not in result.missing_fields

    def test_negative_eps_is_valid(self):
        client, _ = _make_client(_loss_maker_payload())
        result = client.fetch_quote("IDEA.NS")

        assert result.metrics is not None
        assert result.metrics.eps.value == Decimal("-1.5")
        assert "trailingEps" not in result.missing_fields


class TestCacheAndRetry:
    def test_second_call_is_cached(self):
        client, session = _make_client(_full_quote_payload())
        first = client.fetch_quote("TCS.NS")
        second = client.fetch_quote("TCS.NS")

        assert first.cached is False
        assert second.cached is True
        quote_calls = [c for c in session.calls if "quoteSummary" in c[0]]
        assert len(quote_calls) == 1

    def test_clear_cache_forces_refetch(self):
        client, session = _make_client(_full_quote_payload())
        client.fetch_quote("TCS.NS")
        client.clear_cache("TCS.NS")
        client.fetch_quote("TCS.NS")

        quote_calls = [c for c in session.calls if "quoteSummary" in c[0]]
        assert len(quote_calls) == 2

    def test_retries_transient_failures_before_fallback(self):
        class WobblySession(FakeSession):
            def get(self, url, timeout=None, **kwargs):
                self.calls.append((url, timeout))
                if "quoteSummary" in url:
                    return FakeResponse(status_code=500)
                if "/chart/" in url:
                    chart = {
                        "chart": {
                            "result": [
                                {"meta": {"regularMarketPrice": 100.0, "currency": "INR"}}
                            ]
                        }
                    }
                    return FakeResponse(status_code=200, json_data=chart)
                return super().get(url, timeout=timeout, **kwargs)

        wobbly = WobblySession(None, None, 500)
        client = YahooFinanceClient(get_session=lambda: wobbly, ttl_seconds=300, max_attempts=2)
        with patch("src.clients.yahoo_finance.time.sleep"):
            result = client.fetch_quote("SBIN.NS")

        quote_calls = [c for c in wobbly.calls if "quoteSummary" in c[0]]
        assert len(quote_calls) == 2  # one attempt + one retry
        assert result.price == Decimal("100.0")


class TestFetchStockInfo:
    def test_stock_info_from_quote(self):
        client, _ = _make_client(_full_quote_payload())
        info = client.fetch_stock_info("TCS.NS")

        assert info is not None
        assert info.company_name == "Tata Consultancy Services Limited"
        assert info.sector == "Technology"
        assert info.market_cap == Decimal("7616073826304")

    def test_stock_info_none_on_total_failure(self):
        client, _ = _make_client(None, chart_payload=None, quote_status=500)
        assert client.fetch_stock_info("ZZZZ.NS") is None
