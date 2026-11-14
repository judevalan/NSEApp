"""FinancialMetrics aggregate for Valuation context

An immutable snapshot of everything the valuation model needs for one ticker at
one instant. Every measurement is a typed domain value object; anything Yahoo
does not publish is ``None`` and carries a reason in the aggregate's
unavailable-reason table. Nothing is ever coerced to a placeholder, so a
missing value is always distinguishable from a genuine zero.

Reference: spec.md:3.2 (FinancialMetrics Aggregate)
openspec/changes/valuation-model-v2/specs/financial-metrics/spec.md
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Mapping, Optional, Tuple

from .metrics import (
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

# Snapshot fields that may be absent, mapped to the value object they hold.
# ``debt`` is here because a missing total must stay distinguishable from a
# debt-free issuer, and ``forward_eps`` because the peer-implied fair value
# needs it while the ACL requires an absent forward estimate to be visible as an
# absence rather than back-filled with trailing earnings.
OPTIONAL_FIELDS: Tuple[str, ...] = (
    "debt",
    "pe_ratio",
    "pb_ratio",
    "price_to_cash_flow",
    "market_cap",
    "sector",
    "industry",
    "price",
    "shares_outstanding",
    "free_cash_flow",
    "book_value_per_share",
    "dividend_yield",
    "beta",
    "return_on_equity",
    "profit_margin",
    "revenue_growth",
    "earnings_growth",
    "forward_eps",
)

REQUIRED_FIELDS: Tuple[str, ...] = ("ticker_symbol", "eps", "timestamp")


class MetricTimestamp:
    """Immutable timestamp for a metrics snapshot."""

    __slots__ = ("_dt",)

    def __init__(self, dt: Optional[datetime] = None) -> None:
        object.__setattr__(self, "_dt", dt or datetime.now(timezone.utc))

    def __setattr__(self, name, value):
        if hasattr(self, "_dt"):
            raise AttributeError("MetricTimestamp is immutable")
        object.__setattr__(self, name, value)

    @property
    def value(self) -> datetime:
        return self._dt

    def is_stale(self, max_age_minutes: int = 5) -> bool:
        now = datetime.now(timezone.utc)
        dt = self._dt
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_seconds = (now - dt).total_seconds()
        return age_seconds > max_age_minutes * 60

    def __eq__(self, other):
        if not isinstance(other, MetricTimestamp):
            return NotImplemented
        return self._dt == other._dt

    def __hash__(self):
        return hash(self._dt)

    def __repr__(self):
        return f"MetricTimestamp({self._dt.isoformat()})"


def _check_optional(name: str, value: object, expected: type) -> None:
    """Validate an optional field's type when it is present."""
    if value is None:
        return
    if not isinstance(value, expected):
        raise TypeError(f"{name} must be {expected.__name__} or None, "
                        f"got {type(value).__name__}")


class FinancialMetrics:
    """Immutable aggregate snapshot of financial ratios at a point in time.

    Only ``ticker_symbol``, ``eps`` and ``timestamp`` are mandatory. Debt is
    optional because a missing ``totalDebt`` must be distinguishable from a
    genuinely debt-free issuer rather than coerced to ``Debt(0)``, and every
    other measurement is optional so that a partially-populated snapshot is
    still usable — the assessment renormalises signal weights over what is
    available instead of dropping the company.
    """

    __slots__ = (
        "_ticker_symbol",
        "_pe_ratio",
        "_pb_ratio",
        "_price_to_cash_flow",
        "_eps",
        "_debt",
        "_market_cap",
        "_sector",
        "_industry",
        "_price",
        "_shares_outstanding",
        "_free_cash_flow",
        "_book_value_per_share",
        "_dividend_yield",
        "_beta",
        "_return_on_equity",
        "_profit_margin",
        "_revenue_growth",
        "_earnings_growth",
        "_forward_eps",
        "_timestamp",
        "_unavailable",
        "_additional",
        "_frozen",
    )

    def __init__(
        self,
        ticker_symbol: str,
        eps: EPS,
        debt: Optional[Debt] = None,
        pe_ratio: Optional[PERatio] = None,
        pb_ratio: Optional[PBRatio] = None,
        price_to_cash_flow: Optional[PriceToCashFlow] = None,
        market_cap: Optional[MarketCap] = None,
        sector: Optional[Sector] = None,
        industry: Optional[Industry] = None,
        price: Optional[SharePrice] = None,
        shares_outstanding: Optional[ShareCount] = None,
        free_cash_flow: Optional[FreeCashFlow] = None,
        book_value_per_share: Optional[BookValuePerShare] = None,
        dividend_yield: Optional[DividendYield] = None,
        beta: Optional[Beta] = None,
        return_on_equity: Optional[ReturnOnEquity] = None,
        profit_margin: Optional[ProfitMargin] = None,
        revenue_growth: Optional[GrowthRate] = None,
        earnings_growth: Optional[GrowthRate] = None,
        forward_eps: Optional[EPS] = None,
        timestamp: Optional[MetricTimestamp] = None,
        unavailable: Optional[Mapping[str, str]] = None,
        additional: Optional[Mapping[str, object]] = None,
    ) -> None:
        if not isinstance(ticker_symbol, str) or not ticker_symbol.strip():
            raise ValueError("ticker_symbol must be a non-empty string")
        if not isinstance(eps, EPS):
            raise TypeError(f"eps must be EPS, got {type(eps).__name__}")
        _check_optional("debt", debt, Debt)

        typed = {
            "pe_ratio": (pe_ratio, PERatio),
            "pb_ratio": (pb_ratio, PBRatio),
            "price_to_cash_flow": (price_to_cash_flow, PriceToCashFlow),
            "market_cap": (market_cap, MarketCap),
            "sector": (sector, Sector),
            "industry": (industry, Industry),
            "price": (price, SharePrice),
            "shares_outstanding": (shares_outstanding, ShareCount),
            "free_cash_flow": (free_cash_flow, FreeCashFlow),
            "book_value_per_share": (book_value_per_share, BookValuePerShare),
            "dividend_yield": (dividend_yield, DividendYield),
            "beta": (beta, Beta),
            "return_on_equity": (return_on_equity, ReturnOnEquity),
            "profit_margin": (profit_margin, ProfitMargin),
            "revenue_growth": (revenue_growth, GrowthRate),
            "earnings_growth": (earnings_growth, GrowthRate),
            "forward_eps": (forward_eps, EPS),
        }
        for name, (value, expected) in typed.items():
            _check_optional(name, value, expected)

        self._ticker_symbol = ticker_symbol.strip().upper()
        self._eps = eps
        self._debt = debt
        for name, (value, _expected) in typed.items():
            object.__setattr__(self, f"_{name}", value)
        self._timestamp = timestamp or MetricTimestamp()
        self._unavailable = dict(unavailable or {})
        self._additional = dict(additional or {})
        self._frozen = True

    def __setattr__(self, name, value):
        if getattr(self, "_frozen", False):
            raise AttributeError("FinancialMetrics is immutable")
        object.__setattr__(self, name, value)

    # ------------------------------------------------------------------ fields

    @property
    def ticker_symbol(self) -> str:
        return self._ticker_symbol

    @property
    def pe_ratio(self) -> Optional[PERatio]:
        return self._pe_ratio

    @property
    def pb_ratio(self) -> Optional[PBRatio]:
        return self._pb_ratio

    @property
    def price_to_cash_flow(self) -> Optional[PriceToCashFlow]:
        return self._price_to_cash_flow

    @property
    def eps(self) -> EPS:
        return self._eps

    @property
    def debt(self) -> Debt:
        return self._debt

    @property
    def market_cap(self) -> Optional[MarketCap]:
        return self._market_cap

    @property
    def sector(self) -> Optional[Sector]:
        return self._sector

    @property
    def industry(self) -> Optional[Industry]:
        return self._industry

    @property
    def price(self) -> Optional[SharePrice]:
        return self._price

    @property
    def shares_outstanding(self) -> Optional[ShareCount]:
        return self._shares_outstanding

    @property
    def free_cash_flow(self) -> Optional[FreeCashFlow]:
        return self._free_cash_flow

    @property
    def book_value_per_share(self) -> Optional[BookValuePerShare]:
        return self._book_value_per_share

    @property
    def dividend_yield(self) -> Optional[DividendYield]:
        return self._dividend_yield

    @property
    def beta(self) -> Optional[Beta]:
        return self._beta

    @property
    def return_on_equity(self) -> Optional[ReturnOnEquity]:
        return self._return_on_equity

    @property
    def profit_margin(self) -> Optional[ProfitMargin]:
        return self._profit_margin

    @property
    def revenue_growth(self) -> Optional[GrowthRate]:
        return self._revenue_growth

    @property
    def earnings_growth(self) -> Optional[GrowthRate]:
        return self._earnings_growth

    @property
    def forward_eps(self) -> Optional[EPS]:
        return self._forward_eps

    @property
    def timestamp(self) -> MetricTimestamp:
        return self._timestamp

    @property
    def additional(self) -> Dict[str, object]:
        return dict(self._additional)

    # ------------------------------------------------------- unavailable state

    def _is_absent(self, field: str) -> bool:
        """True when ``field`` carries no usable measurement.

        A ``PERatio`` constructed from a non-positive multiple is an
        *unavailable* multiple rather than a zero one, so it counts as absent
        even though the attribute is not ``None``.
        """
        value = getattr(self, field, None)
        if value is None:
            return True
        if isinstance(value, PERatio):
            return not value.is_available
        return False

    def unavailable_reason(self, field: str) -> Optional[str]:
        """Why ``field`` is absent, or ``None`` when it is present or unknown."""
        if not self._is_absent(field):
            return None
        return self._unavailable.get(field)

    def unavailable_fields(self) -> Tuple[str, ...]:
        """Every optional field that is absent, in declaration order."""
        return tuple(name for name in OPTIONAL_FIELDS if self._is_absent(name))

    def missing_fields(self) -> Tuple[str, ...]:
        """Absent fields that also carry an explicit reason."""
        return tuple(
            name
            for name in OPTIONAL_FIELDS
            if self._is_absent(name) and name in self._unavailable
        )

    def is_stale(self, max_age_minutes: int = 5) -> bool:
        return self._timestamp.is_stale(max_age_minutes)

    def is_profitable(self) -> bool:
        return self._eps.is_profitable()

    # --------------------------------------------------------------- protocol

    def __eq__(self, other):
        if not isinstance(other, FinancialMetrics):
            return NotImplemented
        return (
            self._ticker_symbol == other._ticker_symbol
            and self._timestamp == other._timestamp
        )

    def __hash__(self):
        return hash((self._ticker_symbol, self._timestamp))

    def __repr__(self):
        return (
            f"FinancialMetrics(ticker={self._ticker_symbol}, "
            f"P/E={self._pe_ratio}, P/B={self._pb_ratio}, "
            f"P/CF={self._price_to_cash_flow}, "
            f"unavailable={list(self.missing_fields())})"
        )
