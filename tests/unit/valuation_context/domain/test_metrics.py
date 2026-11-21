"""Unit tests for financial metric value objects

Reference: spec.md:3.2 (Financial Metrics Aggregate)
"""
import pytest
from decimal import Decimal
from src.valuation_context.domain.metrics import PERatio, PBRatio, PriceToCashFlow, EPS, Debt

pytestmark = pytest.mark.spec("financial-metrics")


class TestPERatio:
    """Tests for Price-to-Earnings ratio value object."""
    
    def test_create_valid_pe_ratio(self):
        """Test creating valid P/E ratio."""
        pe = PERatio(15)
        assert pe.value == Decimal("15")
    
    def test_create_pe_with_decimal(self):
        """Test creating P/E with decimal value."""
        pe = PERatio(Decimal("12.5"))
        assert pe.value == Decimal("12.5")
    
    def test_create_pe_with_float(self):
        """Test creating P/E with float."""
        pe = PERatio(12.5)
        assert pe.value == Decimal("12.5")
    
    def test_pe_negative_is_unavailable_not_invalid(self):
        """A negative P/E is *not available*, not a ValueError (decision D9)."""
        pe = PERatio(-5)
        assert pe.value is None
        assert pe.is_available is False

    def test_pe_zero_is_unavailable_not_invalid(self):
        """A zero P/E is *not available*, not a ValueError (decision D9)."""
        pe = PERatio(0)
        assert pe.value is None
        assert pe.reason is not None

    def test_pe_unavailable_factory(self):
        pe, reason = PERatio.unavailable()
        assert pe is None
        assert reason
    
    def test_pe_exceeds_threshold_raises_error(self):
        """Test that P/E > 500 raises ValueError."""
        with pytest.raises(ValueError):
            PERatio(501)
    
    def test_pe_non_numeric_raises_error(self):
        """Test that non-numeric value raises TypeError."""
        with pytest.raises(TypeError):
            PERatio("15")
    
    def test_pe_equality(self):
        """Test P/E equality comparison."""
        pe1 = PERatio(15)
        pe2 = PERatio(15)
        assert pe1 == pe2
    
    def test_pe_inequality(self):
        """Test P/E inequality."""
        pe1 = PERatio(15)
        pe2 = PERatio(20)
        assert pe1 != pe2
    
    def test_pe_string_representation(self):
        """Test P/E string representation."""
        pe = PERatio(12.5)
        assert str(pe) == "12.5"


class TestPBRatio:
    """Tests for Price-to-Book ratio value object."""
    
    def test_create_valid_pb_ratio(self):
        """Test creating valid P/B ratio."""
        pb = PBRatio(0.8)
        assert pb.value == Decimal("0.8")
    
    def test_pb_at_threshold(self):
        """Test P/B at threshold (1.0)."""
        pb = PBRatio(1)
        assert pb.value == Decimal("1")
    
    def test_pb_negative_raises_error(self):
        """Test negative P/B raises ValueError."""
        with pytest.raises(ValueError):
            PBRatio(-0.5)
    
    def test_pb_zero_raises_error(self):
        """Test zero P/B raises ValueError."""
        with pytest.raises(ValueError):
            PBRatio(0)
    
    def test_pb_exceeds_threshold_raises_error(self):
        """Test P/B > 100 raises ValueError."""
        with pytest.raises(ValueError):
            PBRatio(101)
    
    def test_pb_equality(self):
        """Test P/B equality."""
        pb1 = PBRatio(0.8)
        pb2 = PBRatio(0.8)
        assert pb1 == pb2


class TestPriceToCashFlow:
    """Tests for Price-to-Cash Flow ratio value object."""
    
    def test_create_valid_pcf(self):
        """Test creating valid P/CF ratio."""
        pcf = PriceToCashFlow(6)
        assert pcf.value == Decimal("6")
    
    def test_pcf_at_threshold(self):
        """Test P/CF at threshold (10)."""
        pcf = PriceToCashFlow(10)
        assert pcf.value == Decimal("10")
    
    def test_pcf_highly_undervalued(self):
        """Test P/CF below highly undervalued threshold (5)."""
        pcf = PriceToCashFlow(4)
        assert pcf.value == Decimal("4")
    
    def test_pcf_negative_raises_error(self):
        """Test negative P/CF raises ValueError."""
        with pytest.raises(ValueError):
            PriceToCashFlow(-3)
    
    def test_pcf_zero_raises_error(self):
        """Test zero P/CF raises ValueError."""
        with pytest.raises(ValueError):
            PriceToCashFlow(0)
    
    def test_pcf_exceeds_threshold_raises_error(self):
        """Test P/CF > 100 raises ValueError."""
        with pytest.raises(ValueError):
            PriceToCashFlow(101)
    
    def test_pcf_equality(self):
        """Test P/CF equality."""
        pcf1 = PriceToCashFlow(6)
        pcf2 = PriceToCashFlow(6)
        assert pcf1 == pcf2


class TestEPS:
    """Tests for Earnings Per Share value object."""
    
    def test_create_positive_eps(self):
        """Test creating positive EPS."""
        eps = EPS(25, "INR")
        assert eps.value == Decimal("25")
        assert eps.currency == "INR"
    
    def test_create_negative_eps(self):
        """Test creating negative EPS (loss)."""
        eps = EPS(-5, "INR")
        assert eps.value == Decimal("-5")
    
    def test_create_zero_eps(self):
        """Test creating zero EPS (break-even)."""
        eps = EPS(0, "INR")
        assert eps.value == Decimal("0")
    
    def test_eps_with_float(self):
        """Test EPS with float value."""
        eps = EPS(12.5, "INR")
        assert eps.value == Decimal("12.5")
    
    def test_eps_default_currency(self):
        """Test EPS defaults to INR."""
        eps = EPS(20)
        assert eps.currency == "INR"
    
    def test_eps_currency_uppercase(self):
        """Test currency is converted to uppercase."""
        eps = EPS(20, "usd")
        assert eps.currency == "USD"
    
    def test_eps_empty_currency_raises_error(self):
        """Test empty currency raises ValueError."""
        with pytest.raises(ValueError):
            EPS(20, "")
    
    def test_eps_non_numeric_raises_error(self):
        """Test non-numeric value raises TypeError."""
        with pytest.raises(TypeError):
            EPS("25", "INR")
    
    def test_eps_equality(self):
        """Test EPS equality."""
        eps1 = EPS(25, "INR")
        eps2 = EPS(25, "INR")
        assert eps1 == eps2
    
    def test_eps_inequality_different_value(self):
        """Test EPS inequality with different values."""
        eps1 = EPS(25, "INR")
        eps2 = EPS(20, "INR")
        assert eps1 != eps2
    
    def test_eps_inequality_different_currency(self):
        """Test EPS inequality with different currencies."""
        eps1 = EPS(25, "INR")
        eps2 = EPS(25, "USD")
        assert eps1 != eps2


class TestDebt:
    """Tests for Debt value object."""
    
    def test_create_positive_debt(self):
        """Test creating debt with positive value."""
        debt = Debt(Decimal("1000000000"), "INR")
        assert debt.value == Decimal("1000000000")
        assert debt.currency == "INR"
    
    def test_create_zero_debt(self):
        """Test creating zero debt (debt-free company)."""
        debt = Debt(0, "INR")
        assert debt.value == Decimal("0")
        assert debt.is_zero() is True
    
    def test_debt_negative_raises_error(self):
        """Test negative debt raises ValueError."""
        with pytest.raises(ValueError):
            Debt(-1000, "INR")
    
    def test_debt_non_numeric_raises_error(self):
        """Test non-numeric debt raises TypeError."""
        with pytest.raises(TypeError):
            Debt("1000", "INR")
    
    def test_debt_empty_currency_raises_error(self):
        """Test empty currency raises ValueError."""
        with pytest.raises(ValueError):
            Debt(1000, "")
    
    def test_is_zero_true(self):
        """Test is_zero returns True for zero debt."""
        debt = Debt(0, "INR")
        assert debt.is_zero() is True
    
    def test_is_zero_false(self):
        """Test is_zero returns False for positive debt."""
        debt = Debt(1000, "INR")
        assert debt.is_zero() is False
    
    def test_is_low_true(self):
        """Test is_low returns True when below threshold."""
        debt = Debt(100, "INR")
        assert debt.is_low(Decimal("500")) is True
    
    def test_is_low_false(self):
        """Test is_low returns False when above threshold."""
        debt = Debt(600, "INR")
        assert debt.is_low(Decimal("500")) is False
    
    def test_debt_equality(self):
        """Test debt equality."""
        debt1 = Debt(Decimal("1000000000"), "INR")
        debt2 = Debt(Decimal("1000000000"), "INR")
        assert debt1 == debt2
    
    def test_debt_inequality_different_value(self):
        """Test debt inequality with different values."""
        debt1 = Debt(Decimal("1000000000"), "INR")
        debt2 = Debt(Decimal("2000000000"), "INR")
        assert debt1 != debt2
    
    def test_debt_inequality_different_currency(self):
        """Test debt inequality with different currencies."""
        debt1 = Debt(Decimal("1000000000"), "INR")
        debt2 = Debt(Decimal("1000000000"), "USD")
        assert debt1 != debt2
