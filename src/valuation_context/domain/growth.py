"""Growth-adjusted multiples: what the growth is actually worth.

A P/E is a claim about the future, and the Gordon identity is that claim written
down: a multiple is justified when the growth is real, the payout is sustainable
and the return on new capital clears the cost of that capital. Each of those
three can fail, and the failure modes are different in kind:

* ``ke <= g`` makes the arithmetic meaningless - the denominator vanishes and the
  "justified" multiple is infinitely large. That is not a high valuation, it is
  an unsupportable assumption, so it is reported unavailable.
* A payout ratio that is too high for the growth rate is an arithmetic
  contradiction: you cannot compound at 20% while retaining 10% of earnings. It
  is flagged rather than corrected, because the correction is a judgement about
  which of the two numbers is wrong.
* Growth that does not clear the cost of capital is growth that destroys value.
  Paying for it anyway is the specific error this model exists to avoid, so the
  premium is capped at the sector benchmark unless the issuer demonstrably earns
  more than it pays for capital (decision D4).

Reference: openspec/changes/valuation-model-v2/specs/growth-adjustment/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from enum import Enum
from typing import Optional

from .frozen import FrozenValue, decimal

# Shared so the growth-dependent signals and the peer-implied value in the
# intrinsic-value group all abstain for the same stated reason. The earnings
# basis differs (trailing for the signals, forward for the peer-implied value),
# so the reason is built from the basis rather than hardcoded to one of them.
NON_POSITIVE_EARNINGS_REASON = (
    "trailing earnings per share is not positive, so earnings-dependent "
    "valuation is not meaningful"
)

NON_POSITIVE_FORWARD_EPS_REASON = (
    "forward earnings per share is not positive, so earnings-dependent "
    "valuation is not meaningful"
)

DENOMINATOR_REASON = (
    "cost of equity is not above the growth rate, so the justified multiple is "
    "undefined rather than very large"
)


class QualityGate(Enum):
    """Whether the issuer earns enough to be paid for its growth."""

    GRANTED = "GRANTED"
    CAPPED = "CAPPED"
    UNEVALUABLE = "UNEVALUABLE"

    def __str__(self) -> str:
        return self.value


def justified_pe(
    payout_ratio: object, growth_rate: object, cost_of_equity: object
) -> Optional[Decimal]:
    """``payout x (1 + g) / (ke - g)``, or ``None`` when ``ke <= g``.

    The unavailable case is the interesting one. As ``ke`` approaches ``g`` from
    above the formula tends to infinity, so returning a very large multiple would
    report "extremely attractive" for a set of assumptions that is internally
    inconsistent. ``None`` says the inputs do not support a conclusion.
    """
    payout = decimal(payout_ratio, "payout ratio")
    growth = decimal(growth_rate, "growth rate")
    required_return = decimal(cost_of_equity, "cost of equity")
    if required_return <= growth:
        return None
    return payout * (Decimal("1") + growth) / (required_return - growth)


def implied_internal_growth(
    payout_ratio: object, return_on_equity: object
) -> Optional[Decimal]:
    """``(1 - payout) x ROE``: the growth the issuer's own returns support.

    A company that retains a fraction of its earnings can grow at that fraction
    multiplied by the return it earns on them, and no faster without external
    funding it has not asked for. Comparing that with the growth rate being paid
    for is the check that a 20% growth assumption survives a 90% payout.
    """
    payout = decimal(payout_ratio, "payout ratio")
    returns = decimal(return_on_equity, "return on equity")
    return (Decimal("1") - payout) * returns


class QualityGateResult(FrozenValue):
    """The outcome of the ``ROIC > WACC`` test, including what it could not see."""

    def __init__(
        self,
        gate: QualityGate,
        reason: str,
        return_on_invested_capital: Optional[Decimal] = None,
        weight_averaged_cost_of_capital: Optional[Decimal] = None,
        metric_used: str = "roic",
    ) -> None:
        if not isinstance(gate, QualityGate):
            raise TypeError(f"gate must be a QualityGate, got {type(gate).__name__}")
        self._freeze(
            gate=gate,
            reason=reason,
            return_on_invested_capital=return_on_invested_capital,
            weight_averaged_cost_of_capital=weight_averaged_cost_of_capital,
            metric_used=metric_used,
        )

    @property
    def gate(self) -> QualityGate:
        return self._gate

    @property
    def granted(self) -> bool:
        return self._gate is QualityGate.GRANTED

    @property
    def reason(self) -> str:
        return self._reason

    @property
    def return_on_invested_capital(self) -> Optional[Decimal]:
        return self._return_on_invested_capital

    @property
    def weight_averaged_cost_of_capital(self) -> Optional[Decimal]:
        return self._weight_averaged_cost_of_capital

    @property
    def metric_used(self) -> str:
        """Which return metric cleared the hurdle: ``roic``, ``roe`` or none."""
        return self._metric_used

    def __repr__(self) -> str:
        return f"QualityGateResult({self._gate}, metric={self._metric_used})"


def evaluate_quality_gate(
    return_on_invested_capital: Optional[object] = None,
    return_on_equity: Optional[object] = None,
    total_debt: Optional[object] = None,
    weight_averaged_cost_of_capital: Optional[object] = None,
    cost_of_equity: Optional[object] = None,
) -> QualityGateResult:
    """Grant a growth premium only to value-creating growth (decision D4).

    Two substitutions, both conservative and both recorded on the result:

    * ``ROIC`` is not published by the data source. Return on equity is an
      acceptable stand-in only for an issuer with no debt, where the two
      measures coincide; for a levered issuer they do not, so the substitution
      is withheld and the premium is capped.
    * ``WACC`` needs a cost of debt. Where it is unavailable the cost of equity
      is used as the hurdle, which is exact for a debt-free issuer and strictly
      higher than the true WACC otherwise - a harder bar to clear, never an
      easier one.
    """
    roic = (
        decimal(return_on_invested_capital, "return on invested capital")
        if return_on_invested_capital is not None
        else None
    )
    wacc = (
        decimal(weight_averaged_cost_of_capital, "weighted average cost of capital")
        if weight_averaged_cost_of_capital is not None
        else None
    )
    metric_used = "roic"
    hurdle = wacc

    if roic is None:
        debt_is_zero = total_debt is not None and decimal(
            total_debt, "total debt"
        ) == 0
        if return_on_equity is not None and debt_is_zero:
            roic = decimal(return_on_equity, "return on equity")
            metric_used = "roe"
        else:
            return QualityGateResult(
                gate=QualityGate.UNEVALUABLE,
                reason=(
                    "return on invested capital is unavailable and cannot be "
                    "substituted from return on equity for a levered issuer"
                ),
                weight_averaged_cost_of_capital=wacc,
                metric_used="none",
            )

    if hurdle is None:
        if cost_of_equity is None:
            return QualityGateResult(
                gate=QualityGate.UNEVALUABLE,
                reason="neither a cost of capital nor a cost of equity is available",
                return_on_invested_capital=roic,
                metric_used=metric_used,
            )
        hurdle = decimal(cost_of_equity, "cost of equity")

    if roic > hurdle:
        return QualityGateResult(
            gate=QualityGate.GRANTED,
            reason=f"{metric_used} {roic} exceeds the cost of capital {hurdle}",
            return_on_invested_capital=roic,
            weight_averaged_cost_of_capital=hurdle,
            metric_used=metric_used,
        )
    return QualityGateResult(
        gate=QualityGate.CAPPED,
        reason=f"{metric_used} {roic} does not exceed the cost of capital {hurdle}",
        return_on_invested_capital=roic,
        weight_averaged_cost_of_capital=hurdle,
        metric_used=metric_used,
    )


class GrowthAdjustment(FrozenValue):
    """The growth-adjusted multiple and every caveat that shaped it.

    Construct through :meth:`compute` rather than directly: the quality gate has
    to run *before* the justified multiple is used as a valuation anchor, and
    the cap is what turns an uncapped premium into a sector-benchmark one.
    """

    def __init__(
        self,
        growth_rate: Decimal,
        cost_of_equity: Decimal,
        payout_ratio: Decimal,
        payout_defaulted: bool,
        reinvestment_rate: Decimal,
        implied_growth: Optional[Decimal],
        growth_inconsistent: Optional[bool],
        justified_pe_value: Optional[Decimal],
        unjustified_reason: str,
        sector_benchmark_pe: Optional[Decimal],
        quality_gate: QualityGateResult,
    ) -> None:
        # The uncapped premium is what the assumptions justify; the effective
        # multiple is what the gate allows it to be anchored on.
        capped_pe: Optional[Decimal] = None
        premium: Optional[Decimal] = None
        if justified_pe_value is not None:
            capped_pe = justified_pe_value
            if sector_benchmark_pe is not None:
                premium = justified_pe_value - sector_benchmark_pe
            if not quality_gate.granted and sector_benchmark_pe is not None:
                capped_pe = sector_benchmark_pe

        self._freeze(
            growth_rate=growth_rate,
            cost_of_equity=cost_of_equity,
            payout_ratio=payout_ratio,
            payout_defaulted=payout_defaulted,
            reinvestment_rate=reinvestment_rate,
            implied_growth=implied_growth,
            growth_inconsistent=growth_inconsistent,
            justified_pe_value=justified_pe_value,
            unjustified_reason=unjustified_reason,
            sector_benchmark_pe=sector_benchmark_pe,
            quality_gate=quality_gate,
            capped_pe=capped_pe,
            growth_premium=premium,
        )

    @classmethod
    def unavailable(
        cls,
        reason: str,
        growth_rate: object = Decimal("0"),
        payout_ratio: object = Decimal("0"),
        default_payout_ratio: object = Decimal("0"),
        sector_benchmark_pe: Optional[object] = None,
    ) -> "GrowthAdjustment":
        """A growth adjustment that abstains, and says why.

        Built without a justified multiple rather than with a placeholder one. A
        justified P/E needs a cost of equity, and a growth premium computed
        against an invented hurdle rate is a number with no argument behind it —
        which is the specific failure this change exists to remove.
        """
        return cls(
            growth_rate=decimal(growth_rate, "growth rate"),
            cost_of_equity=Decimal("0"),
            payout_ratio=decimal(payout_ratio, "payout ratio"),
            payout_defaulted=False,
            reinvestment_rate=Decimal("0"),
            implied_growth=None,
            growth_inconsistent=None,
            justified_pe_value=None,
            unjustified_reason=reason,
            sector_benchmark_pe=(
                decimal(sector_benchmark_pe, "sector benchmark P/E")
                if sector_benchmark_pe is not None
                else None
            ),
            quality_gate=QualityGateResult(
                gate=QualityGate.UNEVALUABLE,
                reason=reason,
                metric_used="none",
            ),
        )

    @classmethod
    def compute(
        cls,
        eps: object,
        growth_rate: object,
        cost_of_equity: object,
        payout_ratio: Optional[object],
        default_payout_ratio: object,
        sector_benchmark_pe: Optional[object] = None,
        return_on_equity: Optional[object] = None,
        total_debt: Optional[object] = None,
        return_on_invested_capital: Optional[object] = None,
        weight_averaged_cost_of_capital: Optional[object] = None,
    ) -> "GrowthAdjustment":
        """Compute the adjustment, or report precisely why it is unavailable."""
        earnings = decimal(eps, "earnings per share")
        growth = decimal(growth_rate, "growth rate")
        required_return = decimal(cost_of_equity, "cost of equity")
        benchmark = (
            decimal(sector_benchmark_pe, "sector benchmark P/E")
            if sector_benchmark_pe is not None
            else None
        )
        gate = evaluate_quality_gate(
            return_on_invested_capital=return_on_invested_capital,
            return_on_equity=return_on_equity,
            total_debt=total_debt,
            weight_averaged_cost_of_capital=weight_averaged_cost_of_capital,
            cost_of_equity=cost_of_equity,
        )
        if earnings <= 0:
            return cls.for_non_positive_earnings(
                growth_rate=growth,
                cost_of_equity=required_return,
                quality_gate=gate,
                sector_benchmark_pe=benchmark,
            )

        payout_defaulted = payout_ratio is None
        payout = decimal(
            default_payout_ratio if payout_defaulted else payout_ratio, "payout ratio"
        )
        reinvestment = Decimal("1") - payout
        implied = (
            implied_internal_growth(payout, return_on_equity)
            if return_on_equity is not None
            else None
        )
        inconsistent = None if implied is None else implied < growth
        value = justified_pe(payout, growth, required_return)
        return cls(
            growth_rate=growth,
            cost_of_equity=required_return,
            payout_ratio=payout,
            payout_defaulted=payout_defaulted,
            reinvestment_rate=reinvestment,
            implied_growth=implied,
            growth_inconsistent=inconsistent,
            justified_pe_value=value,
            unjustified_reason="" if value is not None else DENOMINATOR_REASON,
            sector_benchmark_pe=benchmark,
            quality_gate=gate,
        )

    @classmethod
    def for_non_positive_earnings(
        cls,
        growth_rate: object,
        cost_of_equity: object,
        quality_gate: QualityGateResult,
        sector_benchmark_pe: Optional[object] = None,
    ) -> "GrowthAdjustment":
        """The unavailable form, for an issuer that is not earning.

        The issuer is still assessed on everything that does not depend on
        earnings; this object exists to say that the earnings-dependent half is
        abstaining, and why (decision D9).
        """
        zero = Decimal("0")
        return cls(
            growth_rate=decimal(growth_rate, "growth rate"),
            cost_of_equity=decimal(cost_of_equity, "cost of equity"),
            payout_ratio=zero,
            payout_defaulted=True,
            reinvestment_rate=zero,
            implied_growth=None,
            growth_inconsistent=None,
            justified_pe_value=None,
            unjustified_reason=NON_POSITIVE_EARNINGS_REASON,
            sector_benchmark_pe=sector_benchmark_pe,
            quality_gate=quality_gate,
        )

    @property
    def growth_rate(self) -> Decimal:
        return self._growth_rate

    @property
    def cost_of_equity(self) -> Decimal:
        return self._cost_of_equity

    @property
    def payout_ratio(self) -> Decimal:
        return self._payout_ratio

    @property
    def payout_defaulted(self) -> bool:
        return self._payout_defaulted

    @property
    def reinvestment_rate(self) -> Decimal:
        return self._reinvestment_rate

    @property
    def implied_growth(self) -> Optional[Decimal]:
        return self._implied_growth

    @property
    def growth_inconsistent(self) -> Optional[bool]:
        """``True`` when the issuer's own returns cannot fund the growth rate."""
        return self._growth_inconsistent

    @property
    def justified_pe(self) -> Optional[Decimal]:
        return self._justified_pe_value

    @property
    def unjustified_reason(self) -> str:
        return self._unjustified_reason

    @property
    def is_available(self) -> bool:
        return self._justified_pe_value is not None

    @property
    def sector_benchmark_pe(self) -> Optional[Decimal]:
        return self._sector_benchmark_pe

    @property
    def quality_gate(self) -> QualityGateResult:
        return self._quality_gate

    @property
    def premium_capped(self) -> bool:
        """True when the gate replaced the justified multiple with the norm."""
        return (
            self._justified_pe_value is not None
            and not self._quality_gate.granted
            and self._sector_benchmark_pe is not None
        )

    @property
    def effective_pe(self) -> Optional[Decimal]:
        """The multiple to anchor on: justified, or the sector norm if capped."""
        return self._capped_pe

    @property
    def growth_premium(self) -> Optional[Decimal]:
        """Justified multiple minus the sector benchmark, before the cap."""
        return self._growth_premium

    def __repr__(self) -> str:
        return (
            f"GrowthAdjustment(g={self._growth_rate}, ke={self._cost_of_equity}, "
            f"justified_pe={self._justified_pe_value}, "
            f"effective={self._capped_pe}, gate={self._quality_gate.gate})"
        )
