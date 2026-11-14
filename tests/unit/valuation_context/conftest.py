"""Shared pytest fixtures for valuation_context unit tests.

These fixtures provide ready-made domain objects so individual test modules
don't have to repeat boilerplate construction.
"""

from datetime import datetime, timedelta, timezone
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

# ---------------------------------------------------------------------------
# Low-level value-object fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def pe_undervalued() -> PERatio:
    """P/E ratio that is undervalued (< 15)."""
    return PERatio(Decimal("10"))


@pytest.fixture()
def pb_undervalued() -> PBRatio:
    """P/B ratio that is undervalued (< 1.0)."""
    return PBRatio(Decimal("0.5"))


@pytest.fixture()
def pcf_undervalued() -> PriceToCashFlow:
    """P/CF ratio that is undervalued (< 10.0)."""
    return PriceToCashFlow(Decimal("5"))


@pytest.fixture()
def eps_positive() -> EPS:
    """Profitable EPS."""
    return EPS(Decimal("20"), "INR")


@pytest.fixture()
def debt_zero() -> Debt:
    """Zero-debt company."""
    return Debt(Decimal("0"), "INR")


@pytest.fixture()
def fresh_timestamp() -> MetricTimestamp:
    """MetricTimestamp created just now (not stale)."""
    return MetricTimestamp(datetime.now(timezone.utc))


@pytest.fixture()
def stale_timestamp() -> MetricTimestamp:
    """MetricTimestamp that is 10 minutes old (stale with default 5-min threshold)."""
    return MetricTimestamp(datetime.now(timezone.utc) - timedelta(minutes=10))


# ---------------------------------------------------------------------------
# FinancialMetrics helper / fixture
# ---------------------------------------------------------------------------


def make_metrics(
    ticker: str = "INFY",
    pe: float = 10.0,
    pb: float = 0.5,
    pcf: float = 5.0,
    eps: float = 20.0,
    debt: float = 0.0,
    timestamp: MetricTimestamp = None,
) -> FinancialMetrics:
    """Construct a FinancialMetrics instance with overridable field values.

    Defaults produce an UNDERVALUED assessment under NormalValuationStrategy.
    """
    return FinancialMetrics(
        ticker_symbol=ticker,
        pe_ratio=PERatio(Decimal(str(pe))),
        pb_ratio=PBRatio(Decimal(str(pb))),
        price_to_cash_flow=PriceToCashFlow(Decimal(str(pcf))),
        eps=EPS(Decimal(str(eps)), "INR"),
        debt=Debt(Decimal(str(debt)), "INR"),
        timestamp=timestamp,
    )


@pytest.fixture()
def default_metrics() -> FinancialMetrics:
    """FinancialMetrics with all-undervalued defaults."""
    return make_metrics()
