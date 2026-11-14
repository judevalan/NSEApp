"""Macro inputs to the discount rate, as dated and sourced values.

Intrinsic value needs a cost of equity, and a cost of equity needs a risk-free
rate. Both are *macro* facts rather than company facts: they are shared by every
issuer, they are not published by the company's data source, and quietly
inventing them is how a valuation model ends up confident and wrong. So each
value carries its own ``as_of`` and ``source``, and when the environment is
absent the model degrades explicitly instead of falling back on a default.

Reference: openspec/changes/valuation-model-v2/specs/market-environment/spec.md
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from .frozen import FrozenValue, decimal, non_empty_text

# How old a macro input may be before the environment is flagged stale. The
# risk-free rate moves in basis points, not per cent, so a month is generous.
DEFAULT_MAX_AGE_DAYS = 45


class SourcedValue(FrozenValue):
    """A macro number with the date and provenance it was read from."""

    def __init__(self, value: object, as_of: date, source: str) -> None:
        if not isinstance(as_of, date):
            raise TypeError(f"as_of must be a date, got {type(as_of).__name__}")
        self._freeze(
            value=decimal(value, "sourced value"),
            as_of=as_of,
            source=non_empty_text(source, "source"),
        )

    @property
    def value(self) -> Decimal:
        return self._value

    @property
    def as_of(self) -> date:
        return self._as_of

    @property
    def source(self) -> str:
        return self._source

    def age_days(self, reference: date) -> int:
        return (reference - self._as_of).days

    def is_stale(self, reference: date, max_age_days: int = DEFAULT_MAX_AGE_DAYS) -> bool:
        return self.age_days(reference) > max_age_days

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SourcedValue):
            return NotImplemented
        return (self._value, self._as_of, self._source) == (
            other._value,
            other._as_of,
            other._source,
        )

    def __hash__(self) -> int:
        return hash((self._value, self._as_of, self._source))

    def __repr__(self) -> str:
        return (
            f"SourcedValue({self._value}, as_of={self._as_of.isoformat()}, "
            f"source={self._source!r})"
        )


class CostOfEquity(FrozenValue):
    """A computed discount rate, with the beta actually used to obtain it.

    ``relevered`` records whether the beta needed adjusting for leverage. For a
    debt-free issuer it did not, and saying so is the difference between an
    auditable cost of equity and an opaque one.
    """

    def __init__(
        self,
        value: Decimal,
        beta: Decimal,
        relevered: bool,
        note: str = "",
    ) -> None:
        if value <= 0:
            raise ValueError(f"cost of equity must be positive, got {value}")
        self._freeze(value=value, beta=beta, relevered=relevered, note=note)

    @property
    def value(self) -> Decimal:
        return self._value

    @property
    def beta(self) -> Decimal:
        return self._beta

    @property
    def relevered(self) -> bool:
        return self._relevered

    @property
    def note(self) -> str:
        return self._note

    def adjusted(self, adjustment: Decimal) -> "CostOfEquity":
        """Apply a sector profile's cost-of-equity adjustment after CAPM."""
        return CostOfEquity(
            value=self._value + adjustment,
            beta=self._beta,
            relevered=self._relevered,
            note=(
                f"CAPM {self._value} adjusted by {adjustment} for sector"
                if adjustment
                else self._note
            ),
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CostOfEquity):
            return NotImplemented
        return (self._value, self._beta, self._relevered, self._note) == (
            other._value,
            other._beta,
            other._relevered,
            other._note,
        )

    def __hash__(self) -> int:
        return hash((self._value, self._beta, self._relevered, self._note))

    def __repr__(self) -> str:
        return f"CostOfEquity({self._value}, beta={self._beta})"


class MarketEnvironment(FrozenValue):
    """The shared macro inputs from which a cost of equity is derived.

    The environment itself is issuer-independent; the cost of equity is not,
    because it depends on that issuer's beta. Recomputing it per issuer from one
    shared, dated environment is what keeps the macro input auditable while
    still giving each company its own discount rate.
    """

    def __init__(
        self,
        risk_free_rate: SourcedValue,
        equity_risk_premium: SourcedValue,
        index_pe: Optional[SourcedValue] = None,
    ) -> None:
        if not isinstance(risk_free_rate, SourcedValue):
            raise TypeError("risk_free_rate must be SourcedValue")
        if not isinstance(equity_risk_premium, SourcedValue):
            raise TypeError("equity_risk_premium must be SourcedValue")
        if index_pe is not None and not isinstance(index_pe, SourcedValue):
            raise TypeError("index_pe must be SourcedValue or None")
        if equity_risk_premium.value < 0:
            raise ValueError(
                f"equity risk premium must be non-negative, "
                f"got {equity_risk_premium.value}"
            )
        self._freeze(
            risk_free_rate=risk_free_rate,
            equity_risk_premium=equity_risk_premium,
            index_pe=index_pe,
        )

    @property
    def risk_free_rate(self) -> SourcedValue:
        return self._risk_free_rate

    @property
    def equity_risk_premium(self) -> SourcedValue:
        return self._equity_risk_premium

    @property
    def index_pe(self) -> Optional[SourcedValue]:
        return self._index_pe

    @property
    def as_of(self) -> date:
        """The oldest of the supplied inputs, i.e. the least current one."""
        dates = [self._risk_free_rate.as_of, self._equity_risk_premium.as_of]
        if self._index_pe is not None:
            dates.append(self._index_pe.as_of)
        return min(dates)

    def is_stale(
        self, reference: date, max_age_days: int = DEFAULT_MAX_AGE_DAYS
    ) -> bool:
        return any(
            value.is_stale(reference, max_age_days)
            for value in (self._risk_free_rate, self._equity_risk_premium)
        )

    def cost_of_equity(
        self,
        beta: object,
        is_debt_free: bool = False,
        unlevered_beta: Optional[object] = None,
    ) -> CostOfEquity:
        """CAPM: ``risk_free_rate + beta x equity_risk_premium``.

        For a debt-free issuer an unlevered beta needs no relevering, and the
        result records that rather than leaving the reader to assume a
        relevering step happened.
        """
        beta_value = decimal(beta, "beta")
        if beta_value < 0:
            raise ValueError(f"beta must be non-negative, got {beta_value}")

        note = ""
        relevered = False
        if is_debt_free and unlevered_beta is not None:
            unlevered = decimal(unlevered_beta, "unlevered beta")
            if unlevered < 0:
                raise ValueError(
                    f"unlevered beta must be non-negative, got {unlevered}"
                )
            beta_value = unlevered
            note = "unlevered beta used: issuer is debt-free, no relevering required"

        value = self._risk_free_rate.value + (
            beta_value * self._equity_risk_premium.value
        )
        if value <= 0:
            raise ValueError(
                f"cost of equity must be positive, got {value}; check the "
                "risk-free rate and beta"
            )
        return CostOfEquity(value=value, beta=beta_value, relevered=relevered, note=note)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, MarketEnvironment):
            return NotImplemented
        return (
            self._risk_free_rate == other._risk_free_rate
            and self._equity_risk_premium == other._equity_risk_premium
            and self._index_pe == other._index_pe
        )

    def __hash__(self) -> int:
        return hash((self._risk_free_rate, self._equity_risk_premium, self._index_pe))

    def __repr__(self) -> str:
        return (
            f"MarketEnvironment(risk_free={self._risk_free_rate.value}, "
            f"erp={self._equity_risk_premium.value}, as_of={self.as_of.isoformat()})"
        )
