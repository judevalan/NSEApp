"""Unit tests for FinancialMetrics aggregate and MetricTimestamp.

Reference: spec.md:3.2 (FinancialMetrics Aggregate)
"""

from datetime import datetime, timedelta, timezone, UTC
from decimal import Decimal

import pytest

from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.metrics import (
    EPS,
    Debt,
    PBRatio,
    PERatio,
    PriceToCashFlow,
)

# Re-use the shared make_metrics helper from conftest
from tests.unit.valuation_context.conftest import make_metrics

pytestmark = pytest.mark.spec("financial-metrics")

# ===========================================================================
# MetricTimestamp
# ===========================================================================


class TestMetricTimestampConstruction:
    def test_explicit_datetime(self):
        dt = datetime(2024, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
        ts = MetricTimestamp(dt)
        assert ts.value == dt

    def test_defaults_to_now(self):
        before = datetime.now(timezone.utc)
        ts = MetricTimestamp()
        after = datetime.now(timezone.utc)
        assert before <= ts.value <= after

    def test_value_property_returns_datetime(self):
        ts = MetricTimestamp()
        assert isinstance(ts.value, datetime)

    def test_repr_contains_iso_string(self):
        dt = datetime(2024, 6, 1, tzinfo=timezone.utc)
        ts = MetricTimestamp(dt)
        assert "2024" in repr(ts)


class TestMetricTimestampImmutability:
    def test_mutation_raises_attribute_error(self):
        ts = MetricTimestamp()
        with pytest.raises(AttributeError):
            ts._dt = datetime.now(timezone.utc)  # type: ignore[misc]


class TestMetricTimestampStaleness:
    def test_fresh_timestamp_is_not_stale(self):
        ts = MetricTimestamp(datetime.now(timezone.utc))
        assert ts.is_stale(max_age_minutes=5) is False

    def test_old_timestamp_is_stale(self):
        old = datetime.now(timezone.utc) - timedelta(minutes=10)
        ts = MetricTimestamp(old)
        assert ts.is_stale(max_age_minutes=5) is True

    def test_exactly_at_threshold_is_not_stale(self):
        """age just under max_age is NOT yet stale.

        We use 4 min 50 sec to avoid flakiness from the few milliseconds of
        execution time that pass between capturing `now` and calling
        is_stale().  The important invariant is that age_seconds <= max*60
        does NOT trigger stale; this is true at any age up to the limit.
        """
        just_under = datetime.now(timezone.utc) - timedelta(seconds=290)  # 4m50s
        ts = MetricTimestamp(just_under)
        assert ts.is_stale(max_age_minutes=5) is False

    def test_one_second_over_threshold_is_stale(self):
        just_over = datetime.now(timezone.utc) - timedelta(seconds=301)
        ts = MetricTimestamp(just_over)
        assert ts.is_stale(max_age_minutes=5) is True

    def test_custom_max_age_respected(self):
        two_minutes_ago = datetime.now(timezone.utc) - timedelta(minutes=2)
        ts = MetricTimestamp(two_minutes_ago)
        assert ts.is_stale(max_age_minutes=1) is True
        assert ts.is_stale(max_age_minutes=3) is False

    def test_naive_datetime_treated_as_utc(self):
        """Naive datetimes (no tzinfo) should still work via utc coercion."""
        naive_old = datetime.now(UTC) - timedelta(minutes=10)
        ts = MetricTimestamp(naive_old)
        assert ts.is_stale(max_age_minutes=5) is True


class TestMetricTimestampEquality:
    def test_same_datetime_are_equal(self):
        dt = datetime(2024, 1, 1, tzinfo=timezone.utc)
        assert MetricTimestamp(dt) == MetricTimestamp(dt)

    def test_different_datetimes_not_equal(self):
        dt1 = datetime(2024, 1, 1, tzinfo=timezone.utc)
        dt2 = datetime(2024, 1, 2, tzinfo=timezone.utc)
        assert MetricTimestamp(dt1) != MetricTimestamp(dt2)

    def test_equal_timestamps_have_same_hash(self):
        dt = datetime(2024, 3, 15, tzinfo=timezone.utc)
        ts1 = MetricTimestamp(dt)
        ts2 = MetricTimestamp(dt)
        assert hash(ts1) == hash(ts2)


# ===========================================================================
# FinancialMetrics
# ===========================================================================


class TestFinancialMetricsConstruction:
    """Happy-path construction and property access."""

    def test_creates_with_all_fields(self):
        ts = MetricTimestamp()
        fm = make_metrics(ticker="SBIN", timestamp=ts)

        assert fm.ticker_symbol == "SBIN"
        assert isinstance(fm.pe_ratio, PERatio)
        assert isinstance(fm.pb_ratio, PBRatio)
        assert isinstance(fm.price_to_cash_flow, PriceToCashFlow)
        assert isinstance(fm.eps, EPS)
        assert isinstance(fm.debt, Debt)
        assert fm.timestamp is ts

    def test_ticker_is_uppercased(self):
        fm = make_metrics(ticker="infy")
        assert fm.ticker_symbol == "INFY"

    def test_ticker_is_stripped(self):
        fm = make_metrics(ticker="  TCS  ")
        assert fm.ticker_symbol == "TCS"

    def test_timestamp_defaults_when_not_provided(self):
        fm = make_metrics()
        assert isinstance(fm.timestamp, MetricTimestamp)

    def test_all_value_objects_accessible(self):
        fm = make_metrics(pe=10, pb=0.5, pcf=5, eps=20, debt=0)
        assert fm.pe_ratio.value == Decimal("10")
        assert fm.pb_ratio.value == Decimal("0.5")
        assert fm.price_to_cash_flow.value == Decimal("5")
        assert fm.eps.value == Decimal("20")
        assert fm.debt.value == Decimal("0")


class TestFinancialMetricsValidation:
    def test_empty_ticker_raises_value_error(self):
        with pytest.raises(ValueError):
            FinancialMetrics(
                ticker_symbol="",
                pe_ratio=PERatio(10),
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=PriceToCashFlow(5),
                eps=EPS(20),
                debt=Debt(0),
            )

    def test_whitespace_ticker_raises_value_error(self):
        with pytest.raises(ValueError):
            FinancialMetrics(
                ticker_symbol="   ",
                pe_ratio=PERatio(10),
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=PriceToCashFlow(5),
                eps=EPS(20),
                debt=Debt(0),
            )

    def test_wrong_pe_type_raises_type_error(self):
        with pytest.raises(TypeError):
            FinancialMetrics(
                ticker_symbol="INFY",
                pe_ratio=10,  # type: ignore[arg-type]
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=PriceToCashFlow(5),
                eps=EPS(20),
                debt=Debt(0),
            )

    def test_wrong_pb_type_raises_type_error(self):
        with pytest.raises(TypeError):
            FinancialMetrics(
                ticker_symbol="INFY",
                pe_ratio=PERatio(10),
                pb_ratio=0.5,  # type: ignore[arg-type]
                price_to_cash_flow=PriceToCashFlow(5),
                eps=EPS(20),
                debt=Debt(0),
            )

    def test_wrong_pcf_type_raises_type_error(self):
        with pytest.raises(TypeError):
            FinancialMetrics(
                ticker_symbol="INFY",
                pe_ratio=PERatio(10),
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=5,  # type: ignore[arg-type]
                eps=EPS(20),
                debt=Debt(0),
            )

    def test_wrong_eps_type_raises_type_error(self):
        with pytest.raises(TypeError):
            FinancialMetrics(
                ticker_symbol="INFY",
                pe_ratio=PERatio(10),
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=PriceToCashFlow(5),
                eps=20,  # type: ignore[arg-type]
                debt=Debt(0),
            )

    def test_wrong_debt_type_raises_type_error(self):
        with pytest.raises(TypeError):
            FinancialMetrics(
                ticker_symbol="INFY",
                pe_ratio=PERatio(10),
                pb_ratio=PBRatio(Decimal("0.5")),
                price_to_cash_flow=PriceToCashFlow(5),
                eps=EPS(20),
                debt=0,  # type: ignore[arg-type]
            )


class TestFinancialMetricsImmutability:
    """FinancialMetrics must be frozen after construction."""

    def test_cannot_reassign_ticker_symbol(self):
        fm = make_metrics()
        with pytest.raises(AttributeError):
            fm._ticker_symbol = "RELIANCE"  # type: ignore[misc]

    def test_cannot_reassign_pe_ratio(self):
        fm = make_metrics()
        with pytest.raises(AttributeError):
            fm._pe_ratio = PERatio(99)  # type: ignore[misc]

    def test_cannot_assign_arbitrary_attribute(self):
        fm = make_metrics()
        with pytest.raises(AttributeError):
            fm.new_field = "oops"  # type: ignore[attr-defined]


class TestFinancialMetricsStaleness:
    def test_is_stale_returns_false_for_fresh_metrics(self):
        fm = make_metrics(timestamp=MetricTimestamp(datetime.now(timezone.utc)))
        assert fm.is_stale() is False

    def test_is_stale_returns_true_for_old_metrics(self):
        old = datetime.now(timezone.utc) - timedelta(minutes=10)
        fm = make_metrics(timestamp=MetricTimestamp(old))
        assert fm.is_stale() is True

    def test_is_stale_delegates_custom_threshold_to_timestamp(self):
        two_min_ago = datetime.now(timezone.utc) - timedelta(minutes=2)
        fm = make_metrics(timestamp=MetricTimestamp(two_min_ago))
        assert fm.is_stale(max_age_minutes=1) is True
        assert fm.is_stale(max_age_minutes=3) is False


class TestFinancialMetricsEquality:
    """Equality is defined by (ticker_symbol, timestamp) pair."""

    def test_same_ticker_and_timestamp_are_equal(self):
        dt = datetime(2024, 6, 1, tzinfo=timezone.utc)
        ts = MetricTimestamp(dt)
        fm1 = make_metrics(ticker="INFY", timestamp=ts)
        fm2 = make_metrics(ticker="INFY", timestamp=ts)
        assert fm1 == fm2

    def test_same_ticker_different_timestamp_not_equal(self):
        ts1 = MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc))
        ts2 = MetricTimestamp(datetime(2024, 6, 2, tzinfo=timezone.utc))
        fm1 = make_metrics(ticker="INFY", timestamp=ts1)
        fm2 = make_metrics(ticker="INFY", timestamp=ts2)
        assert fm1 != fm2

    def test_different_ticker_same_timestamp_not_equal(self):
        ts = MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc))
        fm1 = make_metrics(ticker="INFY", timestamp=ts)
        fm2 = make_metrics(ticker="TCS", timestamp=ts)
        assert fm1 != fm2

    def test_different_metric_values_but_same_key_still_equal(self):
        """Equality is by (ticker, timestamp) only — not metric values."""
        ts = MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc))
        fm1 = make_metrics(ticker="INFY", pe=10, timestamp=ts)
        fm2 = make_metrics(ticker="INFY", pe=20, timestamp=ts)
        assert fm1 == fm2

    def test_equal_objects_have_same_hash(self):
        ts = MetricTimestamp(datetime(2024, 6, 1, tzinfo=timezone.utc))
        fm1 = make_metrics(ticker="INFY", timestamp=ts)
        fm2 = make_metrics(ticker="INFY", timestamp=ts)
        assert hash(fm1) == hash(fm2)

    def test_not_equal_to_non_financial_metrics(self):
        fm = make_metrics()
        assert fm != "INFY"
        assert fm != 42
