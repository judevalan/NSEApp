"""Unit tests for the market environment and cost of equity.

Reference: openspec/changes/valuation-model-v2/specs/market-environment/spec.md
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.valuation_context.domain.market_environment import (
    DEFAULT_MAX_AGE_DAYS,
    MarketEnvironment,
    SourcedValue,
)

pytestmark = pytest.mark.spec("market-environment")

AS_OF = date(2026, 9, 27)


def make_environment(
    risk_free_rate: object = 0.065,
    equity_risk_premium: object = 0.055,
    index_pe: object = 22.0,
    as_of: date = AS_OF,
) -> MarketEnvironment:
    return MarketEnvironment(
        risk_free_rate=SourcedValue(risk_free_rate, as_of, "configured"),
        equity_risk_premium=SourcedValue(equity_risk_premium, as_of, "configured"),
        index_pe=None if index_pe is None else SourcedValue(index_pe, as_of, "configured"),
    )


class TestSourcedValue:
    def test_carries_value_date_and_provenance(self):
        sourced = SourcedValue(0.065, AS_OF, "config/risk_free_rate")
        assert sourced.value == Decimal("0.065")
        assert sourced.as_of == AS_OF
        assert sourced.source == "config/risk_free_rate"

    def test_rejects_missing_provenance(self):
        with pytest.raises(ValueError, match="non-empty"):
            SourcedValue(0.065, AS_OF, "")
        with pytest.raises(TypeError, match="as_of"):
            SourcedValue(0.065, "2026-09-27", "config")

    def test_age_and_staleness(self):
        sourced = SourcedValue(0.065, AS_OF, "config")
        assert sourced.age_days(AS_OF) == 0
        assert sourced.is_stale(AS_OF) is False
        assert sourced.is_stale(AS_OF + timedelta(days=46)) is True
        assert sourced.is_stale(AS_OF + timedelta(days=46), max_age_days=90) is False

    def test_is_immutable(self):
        sourced = SourcedValue(0.065, AS_OF, "config")
        with pytest.raises(AttributeError, match="immutable"):
            sourced.value = Decimal("0.08")


class TestMarketEnvironment:
    def test_exposes_its_inputs(self):
        environment = make_environment()
        assert environment.risk_free_rate.value == Decimal("0.065")
        assert environment.equity_risk_premium.value == Decimal("0.055")
        assert environment.index_pe.value == Decimal("22.0")

    def test_index_pe_is_optional(self):
        environment = make_environment(index_pe=None)
        assert environment.index_pe is None
        assert environment.as_of == AS_OF

    def test_as_of_is_the_least_current_input(self):
        environment = MarketEnvironment(
            risk_free_rate=SourcedValue(0.065, date(2026, 9, 1), "config"),
            equity_risk_premium=SourcedValue(0.055, date(2026, 8, 1), "config"),
            index_pe=SourcedValue(22, date(2026, 9, 20), "config"),
        )
        assert environment.as_of == date(2026, 8, 1)

    def test_rejects_non_sourced_inputs(self):
        sourced = SourcedValue(0.065, AS_OF, "config")
        with pytest.raises(TypeError, match="risk_free_rate"):
            MarketEnvironment(
                risk_free_rate=0.065,
                equity_risk_premium=SourcedValue(0.055, AS_OF, "config"),
            )
        with pytest.raises(TypeError, match="equity_risk_premium"):
            MarketEnvironment(
                risk_free_rate=sourced,
                equity_risk_premium=0.055,
            )
        with pytest.raises(TypeError, match="index_pe"):
            MarketEnvironment(
                risk_free_rate=sourced,
                equity_risk_premium=sourced,
                index_pe=22,
            )

    def test_negative_equity_risk_premium_rejected(self):
        with pytest.raises(ValueError, match="equity risk premium"):
            make_environment(equity_risk_premium=-0.01)

    def test_staleness_follows_the_oldest_input(self):
        environment = MarketEnvironment(
            risk_free_rate=SourcedValue(0.065, date(2026, 9, 20), "config"),
            equity_risk_premium=SourcedValue(0.055, date(2026, 1, 1), "config"),
        )
        assert environment.is_stale(AS_OF) is True
        assert environment.is_stale(AS_OF, max_age_days=365) is False

    def test_default_max_age_is_defined(self):
        assert DEFAULT_MAX_AGE_DAYS > 0

    def test_is_immutable(self):
        environment = make_environment()
        with pytest.raises(AttributeError, match="immutable"):
            environment.index_pe = None


class TestCostOfEquity:
    def test_capm_is_risk_free_plus_beta_times_erp(self):
        coefficients = make_environment().cost_of_equity(1.1)
        assert coefficients.value == Decimal("0.065") + (
            Decimal("1.1") * Decimal("0.055")
        )

    def test_derived_per_issuer_from_one_shared_environment(self):
        environment = make_environment()
        low = environment.cost_of_equity(0.8)
        high = environment.cost_of_equity(1.4)
        assert low.value < high.value

    def test_zero_beta_gives_the_risk_free_rate(self):
        assert make_environment().cost_of_equity(0).value == Decimal("0.065")

    def test_negative_beta_rejected(self):
        with pytest.raises(ValueError, match="beta"):
            make_environment().cost_of_equity(-0.2)

    def test_non_numeric_beta_rejected(self):
        with pytest.raises(TypeError, match="beta"):
            make_environment().cost_of_equity("1.1")

    def test_debt_free_issuer_records_that_no_relevering_happened(self):
        """Task 3.3: the unlevered path is recorded, not silently taken."""
        coefficients = make_environment().cost_of_equity(
            1.2, is_debt_free=True, unlevered_beta=0.8
        )
        assert coefficients.beta == Decimal("0.8")
        assert coefficients.relevered is False
        assert "no relevering" in coefficients.note
        assert coefficients.value == Decimal("0.065") + (
            Decimal("0.8") * Decimal("0.055")
        )

    def test_levered_issuer_uses_the_reported_beta(self):
        coefficients = make_environment().cost_of_equity(1.2)
        assert coefficients.beta == Decimal("1.2")
        assert coefficients.relevered is False
        assert coefficients.note == ""

    def test_debt_free_without_an_unlevered_beta_uses_the_reported_beta(self):
        coefficients = make_environment().cost_of_equity(1.2, is_debt_free=True)
        assert coefficients.beta == Decimal("1.2")
        assert coefficients.note == ""

    def test_unlevered_beta_must_be_non_negative(self):
        with pytest.raises(ValueError, match="unlevered beta"):
            make_environment().cost_of_equity(
                1.2, is_debt_free=True, unlevered_beta=-0.1
            )

    def test_non_positive_cost_of_equity_rejected(self):
        with pytest.raises(ValueError, match="cost of equity"):
            MarketEnvironment(
                risk_free_rate=SourcedValue(-0.01, AS_OF, "config"),
                equity_risk_premium=SourcedValue(0.005, AS_OF, "config"),
            ).cost_of_equity(1.0)

    def test_sector_adjustment_is_applied_after_capm(self):
        """Task 3.4: the profile's adjustment lands on the CAPM result."""
        base = make_environment().cost_of_equity(1.0)
        adjusted = base.adjusted(Decimal("-0.01"))
        assert adjusted.value == base.value - Decimal("0.01")
        assert adjusted.beta == base.beta
        assert "adjusted by" in adjusted.note

    def test_zero_adjustment_leaves_the_note_alone(self):
        base = make_environment().cost_of_equity(1.0)
        assert base.adjusted(Decimal("0")).note == base.note

    def test_adjusted_cost_of_equity_stays_positive(self):
        base = make_environment().cost_of_equity(1.0)
        with pytest.raises(ValueError, match="positive"):
            base.adjusted(Decimal("-99"))

    def test_is_immutable(self):
        coefficients = make_environment().cost_of_equity(1.0)
        with pytest.raises(AttributeError, match="immutable"):
            coefficients.value = Decimal("0.5")
        with pytest.raises(AttributeError, match="immutable"):
            coefficients.beta = Decimal("0.5")
