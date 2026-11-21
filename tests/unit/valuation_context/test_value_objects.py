"""Comprehensive unit tests for financial metric value objects.

Covers the absolute multiples and amounts (PERatio, PBRatio,
PriceToCashFlow, EPS, Debt) and the size/return/classification objects added for
intrinsic value, growth adjustment and sector benchmarking.

Reference: spec.md:3.2 (FinancialMetrics Value Objects)
openspec/changes/valuation-model-v2/specs/financial-metrics/spec.md
"""

from decimal import Decimal

import pytest

from src.valuation_context.domain.metrics import (
    EPS,
    Beta,
    BookValuePerShare,
    Debt,
    DividendYield,
    FreeCashFlow,
    GrowthRate,
    Industry,
    MarketCap,
    PBRatio,
    PERatio,
    PriceToCashFlow,
    ProfitMargin,
    ReturnOnEquity,
    Sector,
    ShareCount,
    SharePrice,
)

pytestmark = pytest.mark.spec("financial-metrics")

# ===========================================================================
# PERatio
# ===========================================================================


class TestPERatioConstruction:
    """Valid construction paths for PERatio."""

    def test_accepts_int(self):
        pe = PERatio(10)
        assert pe.value == Decimal("10")

    def test_accepts_float(self):
        pe = PERatio(12.5)
        assert pe.value == Decimal("12.5")

    def test_accepts_decimal(self):
        pe = PERatio(Decimal("14.99"))
        assert pe.value == Decimal("14.99")

    def test_value_property_returns_decimal(self):
        pe = PERatio(20)
        assert isinstance(pe.value, Decimal)

    def test_str_representation(self):
        pe = PERatio(15)
        assert str(pe) == "15"

    def test_repr_contains_value(self):
        pe = PERatio(10)
        assert "10" in repr(pe)

class TestPERatioValidation:
    """Validation rules: implausible outliers, and non-positive as *unavailable*.

    A non-positive P/E is no longer an invalid object (decision D9): it means
    the issuer has no meaningful multiple, so it is modelled as unavailable.
    """

    def test_zero_is_unavailable_not_invalid(self):
        pe = PERatio(0)
        assert pe.value is None
        assert pe.is_available is False
        assert "earnings" in pe.reason

    def test_negative_is_unavailable_not_invalid(self):
        pe = PERatio(-5)
        assert pe.value is None
        assert pe.is_available is False

    def test_unavailable_factory_returns_none_and_reason(self):
        pe, reason = PERatio.unavailable()
        assert pe is None
        assert "not meaningful" in reason

    def test_unavailable_factory_accepts_a_custom_reason(self):
        pe, reason = PERatio.unavailable("no analyst coverage")
        assert pe is None
        assert reason == "no analyst coverage"

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            PERatio("15")  # type: ignore[arg-type]

    def test_bool_not_silently_accepted_as_valid_pe(self):
        with pytest.raises(TypeError):
            PERatio(True)  # type: ignore[arg-type]

    # --- Outlier boundary ---

    def test_just_below_outlier_limit_is_accepted(self):
        """499.9 < 500 → should succeed."""
        pe = PERatio(Decimal("499.9"))
        assert pe.value == Decimal("499.9")

    def test_at_outlier_limit_raises_value_error(self):
        """500 >= 500 → outlier rejection."""
        with pytest.raises(ValueError, match="outlier"):
            PERatio(500)

    def test_above_outlier_limit_raises_value_error(self):
        with pytest.raises(ValueError, match="outlier"):
            PERatio(501)


class TestPERatioImmutability:
    """PERatio must be immutable after construction."""

    def test_setting_value_raises_attribute_error(self):
        pe = PERatio(10)
        with pytest.raises(AttributeError):
            pe.value = Decimal("20")  # type: ignore[misc]

    def test_setting_arbitrary_attribute_raises_attribute_error(self):
        pe = PERatio(10)
        with pytest.raises(AttributeError):
            pe._value = Decimal("20")  # type: ignore[misc]


class TestPERatioBusinessLogic:
    """Business-rule predicates."""

    # is_undervalued(): True when value < 15

    def test_is_undervalued_just_below_threshold(self):
        assert PERatio(Decimal("14.9")).is_undervalued() is True

    def test_is_undervalued_at_threshold_returns_false(self):
        assert PERatio(Decimal("15")).is_undervalued() is False

    def test_is_undervalued_above_threshold_returns_false(self):
        assert PERatio(Decimal("20")).is_undervalued() is False

    # is_acceptable(): True when value < 25

    def test_is_acceptable_just_below_threshold(self):
        assert PERatio(Decimal("24.9")).is_acceptable() is True

    def test_is_acceptable_at_threshold_returns_false(self):
        assert PERatio(Decimal("25")).is_acceptable() is False

    def test_is_acceptable_above_threshold_returns_false(self):
        assert PERatio(Decimal("30")).is_acceptable() is False

    def test_undervalued_also_acceptable(self):
        """A value < 15 satisfies both predicates."""
        pe = PERatio(Decimal("10"))
        assert pe.is_undervalued() is True
        assert pe.is_acceptable() is True

    def test_unavailable_pe_is_neither_undervalued_nor_acceptable(self):
        pe = PERatio(0)
        assert pe.is_undervalued() is False
        assert pe.is_acceptable() is False


class TestPERatioEquality:
    """Equality is determined purely by numeric value."""

    def test_same_value_are_equal(self):
        assert PERatio(10) == PERatio(10)

    def test_different_values_are_not_equal(self):
        assert PERatio(10) != PERatio(20)

    def test_equal_objects_have_same_hash(self):
        assert hash(PERatio(10)) == hash(PERatio(10))

    def test_not_equal_to_other_types(self):
        assert PERatio(10) != 10


# ===========================================================================
# PBRatio
# ===========================================================================


class TestPBRatioConstruction:
    """Valid construction paths."""

    def test_accepts_int(self):
        pb = PBRatio(1)
        assert pb.value == Decimal("1")

    def test_accepts_float(self):
        pb = PBRatio(0.8)
        assert pb.value == Decimal("0.8")

    def test_accepts_decimal(self):
        pb = PBRatio(Decimal("0.75"))
        assert pb.value == Decimal("0.75")


class TestPBRatioValidation:
    """Validation: positive, < 100."""

    def test_zero_raises_value_error(self):
        with pytest.raises(ValueError):
            PBRatio(0)

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError):
            PBRatio(-0.5)

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            PBRatio("0.8")  # type: ignore[arg-type]

    def test_just_below_outlier_limit_is_accepted(self):
        """99.9 < 100 → accepted."""
        pb = PBRatio(Decimal("99.9"))
        assert pb.value == Decimal("99.9")

    def test_at_outlier_limit_raises_value_error(self):
        with pytest.raises(ValueError, match="outlier"):
            PBRatio(100)

    def test_above_outlier_limit_raises_value_error(self):
        with pytest.raises(ValueError):
            PBRatio(101)


class TestPBRatioImmutability:
    def test_mutation_raises_attribute_error(self):
        pb = PBRatio(0.8)
        with pytest.raises(AttributeError):
            pb._value = Decimal("1.0")  # type: ignore[misc]


class TestPBRatioBusinessLogic:
    """is_undervalued and is_acceptable_for_banking predicates."""

    # is_undervalued(): True when value < 1.0

    def test_is_undervalued_just_below_threshold(self):
        assert PBRatio(Decimal("0.99")).is_undervalued() is True

    def test_is_undervalued_at_threshold_returns_false(self):
        assert PBRatio(Decimal("1.0")).is_undervalued() is False

    def test_is_undervalued_above_threshold_returns_false(self):
        assert PBRatio(Decimal("2.0")).is_undervalued() is False

    # is_acceptable_for_banking(): True when value < 1.5

    def test_is_acceptable_for_banking_just_below_threshold(self):
        assert PBRatio(Decimal("1.49")).is_acceptable_for_banking() is True

    def test_is_acceptable_for_banking_at_threshold_returns_false(self):
        assert PBRatio(Decimal("1.5")).is_acceptable_for_banking() is False

    def test_is_acceptable_for_banking_above_threshold_returns_false(self):
        assert PBRatio(Decimal("2.0")).is_acceptable_for_banking() is False


class TestPBRatioEquality:
    def test_same_value_are_equal(self):
        assert PBRatio(Decimal("0.8")) == PBRatio(Decimal("0.8"))

    def test_different_values_are_not_equal(self):
        assert PBRatio(Decimal("0.8")) != PBRatio(Decimal("1.2"))

    def test_equal_objects_have_same_hash(self):
        assert hash(PBRatio(Decimal("0.8"))) == hash(PBRatio(Decimal("0.8")))

    def test_not_equal_to_other_types(self):
        assert PBRatio(Decimal("0.8")) != 0.8


# ===========================================================================
# PriceToCashFlow
# ===========================================================================


class TestPriceToCashFlowConstruction:
    def test_accepts_int(self):
        pcf = PriceToCashFlow(6)
        assert pcf.value == Decimal("6")

    def test_accepts_float(self):
        pcf = PriceToCashFlow(7.5)
        assert pcf.value == Decimal("7.5")

    def test_accepts_decimal(self):
        pcf = PriceToCashFlow(Decimal("4.9"))
        assert pcf.value == Decimal("4.9")


class TestPriceToCashFlowValidation:
    def test_zero_raises_value_error(self):
        with pytest.raises(ValueError):
            PriceToCashFlow(0)

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError):
            PriceToCashFlow(-3)

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            PriceToCashFlow("6")  # type: ignore[arg-type]

    def test_just_below_outlier_limit_is_accepted(self):
        pcf = PriceToCashFlow(Decimal("99.9"))
        assert pcf.value == Decimal("99.9")

    def test_at_outlier_limit_raises_value_error(self):
        with pytest.raises(ValueError, match="outlier"):
            PriceToCashFlow(100)

    def test_above_outlier_limit_raises_value_error(self):
        with pytest.raises(ValueError):
            PriceToCashFlow(101)


class TestPriceToCashFlowImmutability:
    def test_mutation_raises_attribute_error(self):
        pcf = PriceToCashFlow(6)
        with pytest.raises(AttributeError):
            pcf._value = Decimal("10")  # type: ignore[misc]


class TestPriceToCashFlowBusinessLogic:
    """is_highly_undervalued and is_undervalued predicates."""

    # is_highly_undervalued(): True when value < 5.0

    def test_is_highly_undervalued_just_below_threshold(self):
        assert PriceToCashFlow(Decimal("4.9")).is_highly_undervalued() is True

    def test_is_highly_undervalued_at_threshold_returns_false(self):
        assert PriceToCashFlow(Decimal("5.0")).is_highly_undervalued() is False

    def test_is_highly_undervalued_above_threshold_returns_false(self):
        assert PriceToCashFlow(Decimal("8.0")).is_highly_undervalued() is False

    # is_undervalued(): True when value < 5.0

    def test_is_undervalued_just_below_threshold(self):
        assert PriceToCashFlow(Decimal("4.9")).is_undervalued() is True

    def test_is_undervalued_at_threshold_returns_false(self):
        assert PriceToCashFlow(Decimal("5.0")).is_undervalued() is False

    def test_is_undervalued_above_threshold_returns_false(self):
        assert PriceToCashFlow(Decimal("15.0")).is_undervalued() is False

    def test_highly_undervalued_also_undervalued(self):
        """A value < 5 satisfies both predicates."""
        pcf = PriceToCashFlow(Decimal("3.0"))
        assert pcf.is_highly_undervalued() is True
        assert pcf.is_undervalued() is True


class TestPriceToCashFlowEquality:
    def test_same_values_are_equal(self):
        assert PriceToCashFlow(6) == PriceToCashFlow(6)

    def test_different_values_not_equal(self):
        assert PriceToCashFlow(6) != PriceToCashFlow(7)

    def test_equal_objects_have_same_hash(self):
        assert hash(PriceToCashFlow(6)) == hash(PriceToCashFlow(6))


# ===========================================================================
# EPS
# ===========================================================================


class TestEPSConstruction:
    """EPS is unique in allowing negative/zero values."""

    def test_positive_value(self):
        eps = EPS(25, "INR")
        assert eps.value == Decimal("25")

    def test_negative_value_allowed(self):
        eps = EPS(-5, "INR")
        assert eps.value == Decimal("-5")

    def test_zero_value_allowed(self):
        eps = EPS(0, "INR")
        assert eps.value == Decimal("0")

    def test_float_value(self):
        eps = EPS(12.5, "INR")
        assert eps.value == Decimal("12.5")

    def test_decimal_value(self):
        eps = EPS(Decimal("30.75"), "INR")
        assert eps.value == Decimal("30.75")

    def test_default_currency_is_inr(self):
        eps = EPS(20)
        assert eps.currency == "INR"

    def test_currency_stored_uppercase(self):
        eps = EPS(20, "usd")
        assert eps.currency == "USD"

    def test_currency_whitespace_stripped_and_uppercased(self):
        eps = EPS(20, "  inr  ")
        assert eps.currency == "INR"


class TestEPSValidation:
    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            EPS("25", "INR")  # type: ignore[arg-type]

    def test_empty_currency_raises_value_error(self):
        with pytest.raises(ValueError):
            EPS(20, "")

    def test_whitespace_only_currency_raises_value_error(self):
        with pytest.raises(ValueError):
            EPS(20, "   ")

    def test_non_string_currency_raises_value_error(self):
        with pytest.raises((ValueError, TypeError)):
            EPS(20, 42)  # type: ignore[arg-type]


class TestEPSImmutability:
    def test_mutation_raises_attribute_error(self):
        eps = EPS(20)
        with pytest.raises(AttributeError):
            eps._value = Decimal("30")  # type: ignore[misc]

    def test_currency_mutation_raises_attribute_error(self):
        eps = EPS(20)
        with pytest.raises(AttributeError):
            eps._currency = "USD"  # type: ignore[misc]


class TestEPSBusinessLogic:
    def test_is_profitable_positive(self):
        assert EPS(10).is_profitable() is True

    def test_is_profitable_zero_returns_false(self):
        assert EPS(0).is_profitable() is False

    def test_is_profitable_negative_returns_false(self):
        assert EPS(-5).is_profitable() is False


class TestEPSEquality:
    def test_same_value_and_currency_are_equal(self):
        assert EPS(25, "INR") == EPS(25, "INR")

    def test_different_values_not_equal(self):
        assert EPS(25, "INR") != EPS(20, "INR")

    def test_different_currencies_not_equal(self):
        assert EPS(25, "INR") != EPS(25, "USD")

    def test_equal_objects_have_same_hash(self):
        assert hash(EPS(25, "INR")) == hash(EPS(25, "INR"))

    def test_not_equal_to_non_eps(self):
        assert EPS(25) != 25


# ===========================================================================
# Debt
# ===========================================================================


class TestDebtConstruction:
    def test_positive_debt(self):
        debt = Debt(1_000_000, "INR")
        assert debt.value == Decimal("1000000")
        assert debt.amount == Decimal("1000000")

    def test_zero_debt(self):
        debt = Debt(0, "INR")
        assert debt.value == Decimal("0")

    def test_decimal_debt(self):
        debt = Debt(Decimal("500000.50"), "INR")
        assert debt.amount == Decimal("500000.50")

    def test_default_currency_is_inr(self):
        debt = Debt(0)
        assert debt.currency == "INR"

    def test_currency_stored_uppercase(self):
        debt = Debt(100, "usd")
        assert debt.currency == "USD"

    def test_value_and_amount_are_aliases(self):
        debt = Debt(500)
        assert debt.value == debt.amount


class TestDebtValidation:
    def test_negative_amount_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            Debt(-1000, "INR")

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            Debt("1000", "INR")  # type: ignore[arg-type]

    def test_empty_currency_raises_value_error(self):
        with pytest.raises(ValueError):
            Debt(1000, "")

    def test_whitespace_only_currency_raises_value_error(self):
        with pytest.raises(ValueError):
            Debt(1000, "  ")


class TestDebtImmutability:
    def test_mutation_raises_attribute_error(self):
        debt = Debt(1000)
        with pytest.raises(AttributeError):
            debt._amount = Decimal("0")  # type: ignore[misc]

    def test_currency_mutation_raises_attribute_error(self):
        debt = Debt(1000)
        with pytest.raises(AttributeError):
            debt._currency = "USD"  # type: ignore[misc]


class TestDebtBusinessLogic:
    # is_zero() / is_low_debt()

    def test_is_zero_true_when_amount_is_zero(self):
        assert Debt(0).is_zero() is True

    def test_is_zero_false_when_amount_positive(self):
        assert Debt(1000).is_zero() is False

    def test_is_low_debt_accepts_debt_below_constitution_cap(self):
        debt = Debt(0)
        assert debt.is_low_debt() is True

    def test_is_low_debt_accepts_small_positive_debt(self):
        debt = Debt(1000)
        assert debt.is_low_debt() is True

    # is_low(threshold)

    def test_is_low_below_threshold(self):
        assert Debt(100).is_low(Decimal("500")) is True

    def test_is_low_at_threshold(self):
        """At threshold is not low because the rule is strict (<)."""
        assert Debt(500).is_low(Decimal("500")) is False

    def test_is_low_above_threshold(self):
        assert Debt(600).is_low(Decimal("500")) is False

    def test_is_low_zero_debt_always_low(self):
        assert Debt(0).is_low(Decimal("0")) is False


class TestDebtEquality:
    def test_same_amount_and_currency_are_equal(self):
        assert Debt(1_000_000, "INR") == Debt(1_000_000, "INR")

    def test_different_amounts_not_equal(self):
        assert Debt(1_000_000, "INR") != Debt(2_000_000, "INR")

    def test_different_currencies_not_equal(self):
        assert Debt(1_000_000, "INR") != Debt(1_000_000, "USD")

    def test_equal_objects_have_same_hash(self):
        assert hash(Debt(500, "INR")) == hash(Debt(500, "INR"))

    def test_not_equal_to_non_debt(self):
        assert Debt(0) != 0


# ===========================================================================
# Size, price and per-share statistics
# ===========================================================================


class TestMarketCap:
    def test_positive_amount_with_currency(self):
        cap = MarketCap(Decimal("7616073826304"), "INR")
        assert cap.value == Decimal("7616073826304")
        assert cap.amount == Decimal("7616073826304")
        assert cap.currency == "INR"

    def test_zero_is_valid(self):
        assert MarketCap(0).value == 0

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            MarketCap(-1)

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            MarketCap("1000")  # type: ignore[arg-type]

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            MarketCap(100)._value = Decimal("1")  # type: ignore[misc]


class TestSharePrice:
    def test_positive_price(self):
        assert SharePrice(Decimal("2105.0")).value == Decimal("2105.0")

    def test_zero_raises_value_error(self):
        """A zero price makes upside undefined, so it is rejected."""
        with pytest.raises(ValueError, match="positive"):
            SharePrice(0)

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="positive"):
            SharePrice(-5)

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            SharePrice(100)._value = Decimal("1")  # type: ignore[misc]


class TestShareCount:
    def test_positive_count(self):
        assert ShareCount(Decimal("1000000000")).value == Decimal("1000000000")

    def test_zero_is_valid(self):
        assert ShareCount(0).value == 0

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            ShareCount(-1)


class TestFreeCashFlow:
    def test_positive_cash_flow(self):
        assert FreeCashFlow(Decimal("150000000000")).value == Decimal("150000000000")

    def test_negative_cash_flow_is_valid(self):
        """Cash burn is a meaningful fact, not an invalid input."""
        fcf = FreeCashFlow(-5000000)
        assert fcf.value == Decimal("-5000000")

    def test_zero_is_valid(self):
        assert FreeCashFlow(0).value == 0

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            FreeCashFlow(100)._value = Decimal("0")  # type: ignore[misc]


class TestBookValuePerShare:
    def test_positive_book_value(self):
        assert BookValuePerShare(Decimal("302.5")).value == Decimal("302.5")

    def test_negative_book_value_is_valid(self):
        assert BookValuePerShare(-12).value == Decimal("-12")

    def test_non_numeric_raises_type_error(self):
        with pytest.raises(TypeError):
            BookValuePerShare("302.5")  # type: ignore[arg-type]


# ===========================================================================
# Rates and returns
# ===========================================================================


class TestDividendYield:
    def test_fraction_is_stored_as_decimal(self):
        assert DividendYield(Decimal("0.014")).value == Decimal("0.014")

    def test_zero_is_valid_for_a_non_payer(self):
        assert DividendYield(0).value == 0

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            DividendYield(-0.01)


class TestBeta:
    def test_beta_value(self):
        assert Beta(Decimal("0.8")).value == Decimal("0.8")

    def test_zero_is_valid(self):
        assert Beta(0).value == 0

    def test_negative_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            Beta(-0.5)


class TestReturnOnEquity:
    def test_positive_roe(self):
        assert ReturnOnEquity(Decimal("0.22")).value == Decimal("0.22")

    def test_negative_roe_is_valid(self):
        assert ReturnOnEquity(-0.05).value == Decimal("-0.05")

    def test_zero_is_valid(self):
        assert ReturnOnEquity(0).value == 0


class TestProfitMargin:
    def test_positive_margin(self):
        assert ProfitMargin(Decimal("0.18")).value == Decimal("0.18")

    def test_negative_margin_is_valid(self):
        assert ProfitMargin(-0.2).value == Decimal("-0.2")


class TestGrowthRate:
    def test_positive_growth(self):
        assert GrowthRate(Decimal("0.05")).value == Decimal("0.05")

    def test_contraction_is_valid(self):
        """An 8% contraction is a fact the model must be able to represent."""
        growth = GrowthRate(-0.08)
        assert growth.value == Decimal("-0.08")

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            GrowthRate(0.05)._value = Decimal("0.5")  # type: ignore[misc]


# ===========================================================================
# Classification
# ===========================================================================


class TestSector:
    def test_name_is_stripped(self):
        assert Sector("  Technology  ").name == "Technology"

    def test_equality_is_case_insensitive(self):
        assert Sector("Technology") == Sector("technology")

    def test_equal_objects_have_same_hash(self):
        assert hash(Sector("Technology")) == hash(Sector("TECHNOLOGY"))

    def test_different_sectors_are_not_equal(self):
        assert Sector("Technology") != Sector("Finance")

    def test_empty_raises_value_error(self):
        with pytest.raises(ValueError, match="non-empty"):
            Sector("")

    def test_whitespace_only_raises_value_error(self):
        with pytest.raises(ValueError, match="non-empty"):
            Sector("   ")

    def test_non_string_raises_type_error(self):
        with pytest.raises(TypeError):
            Sector(42)  # type: ignore[arg-type]

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            Sector("Technology")._name = "Finance"  # type: ignore[misc]


class TestIndustry:
    def test_equality_is_case_insensitive(self):
        assert Industry("Banks") == Industry("banks")

    def test_empty_raises_value_error(self):
        with pytest.raises(ValueError, match="non-empty"):
            Industry("  ")

    def test_different_industries_are_not_equal(self):
        assert Industry("Banks") != Industry("Software")

    def test_not_equal_to_sector(self):
        assert Industry("Banks") != Sector("Banks")

    def test_mutation_raises_attribute_error(self):
        with pytest.raises(AttributeError):
            Industry("Banks")._name = "Software"  # type: ignore[misc]
