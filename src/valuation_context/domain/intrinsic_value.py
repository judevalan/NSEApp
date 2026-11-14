"""Intrinsic value: what the business is worth, triangulated three ways.

Three methods, because no single one is trustworthy alone and their failures are
unrelated. A two-stage DCF is sensitive to the discount rate and the terminal
growth rate, which are judgements rather than measurements. The Graham number
ignores both entirely, which is what makes it a useful independent check rather
than a second opinion from the same assumptions. The peer-implied value says
nothing at all about the business and everything about its price relative to its
comparables, which is why it is flagged as *relative* and never presented as an
absolute worth.

The three are combined with the weights on the active sector profile, and an
absent method's weight is redistributed proportionally across the ones that
produced a value. That is the only combination rule worth defending: it does not
silently promote a single method to certainty, and it keeps the published
intrinsic value on the same scale as its inputs no matter which methods ran.

Nothing here invents an input. A missing free cash flow is not zero free cash
flow, and a terminal growth rate at or above the discount rate is not a very high
valuation - it is an unsupportable pair of assumptions, reported as unavailable.

Reference: openspec/changes/valuation-model-v2/specs/intrinsic-valuation/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from typing import Mapping, Optional, Sequence, Tuple

from .frozen import FrozenValue, decimal, non_empty_text, optional_decimal
from .growth import NON_POSITIVE_EARNINGS_REASON, NON_POSITIVE_FORWARD_EPS_REASON
from .signals import DEFAULT_MIN_PEERS, quantile, sorted_decimals

# Published money is rounded here rather than at full ``Decimal`` precision. Four
# decimal places is already finer than a share price is quoted, and it keeps a
# published value from carrying 28 significant digits of false confidence.
MONEY_PRECISION = Decimal("0.0001")

# Effective method weights are published to six places so that a set of
# contributions still sums to exactly one after rounding.
WEIGHT_PRECISION = Decimal("0.000001")

# Graham's constant: 22.5 = 15 (his P/E ceiling) x 1.5 (his P/B ceiling).
GRAHAM_CONSTANT = Decimal("22.5")

DEFAULT_HIGH_GROWTH_YEARS = 5

# The sensitivity grid is expressed as offsets from the caller's own assumptions
# rather than as absolute rates, so the range is always a statement about the
# sensitivity of the conclusion and not a second guess at the inputs.
DEFAULT_DISCOUNT_RATE_OFFSETS = (Decimal("-0.02"), Decimal("0"), Decimal("0.02"))
DEFAULT_TERMINAL_GROWTH_OFFSETS = (Decimal("-0.01"), Decimal("0"), Decimal("0.01"))

TERMINAL_NOT_BELOW_DISCOUNT_REASON = (
    "terminal growth rate must be strictly below the discount rate"
)
NON_POSITIVE_FCF_REASON = (
    "free cash flow is not positive, so a discounted cash flow has no value to "
    "discount"
)


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_PRECISION)


class DcfResult(FrozenValue):
    """A two-stage discounted cash flow per share, with its sensitivity range.

    The discount rate is an argument rather than a constant. It comes from the
    market environment, is derived from the issuer's own beta, and is dated; a DCF
    that hardcoded it would be claiming more certainty about the cost of capital
    than the market environment can support.
    """

    def __init__(
        self,
        value_per_share: Optional[Decimal],
        low: Optional[Decimal],
        high: Optional[Decimal],
        free_cash_flow_per_share: Decimal,
        discount_rate: Decimal,
        high_growth_rate: Decimal,
        terminal_growth_rate: Decimal,
        high_growth_years: int,
        reason: str = "",
    ) -> None:
        self._freeze(
            value_per_share=optional_decimal(value_per_share, "value per share"),
            low=optional_decimal(low, "low"),
            high=optional_decimal(high, "high"),
            free_cash_flow_per_share=optional_decimal(
                free_cash_flow_per_share, "free cash flow per share"
            ),
            discount_rate=decimal(discount_rate, "discount rate"),
            high_growth_rate=decimal(high_growth_rate, "high growth rate"),
            terminal_growth_rate=decimal(terminal_growth_rate, "terminal growth rate"),
            high_growth_years=high_growth_years,
            reason=reason,
        )

    @property
    def value_per_share(self) -> Optional[Decimal]:
        return self._value_per_share

    @property
    def low(self) -> Optional[Decimal]:
        return self._low

    @property
    def high(self) -> Optional[Decimal]:
        return self._high

    @property
    def free_cash_flow_per_share(self) -> Optional[Decimal]:
        return self._free_cash_flow_per_share

    @property
    def discount_rate(self) -> Decimal:
        return self._discount_rate

    @property
    def high_growth_rate(self) -> Decimal:
        return self._high_growth_rate

    @property
    def terminal_growth_rate(self) -> Decimal:
        return self._terminal_growth_rate

    @property
    def high_growth_years(self) -> int:
        return self._high_growth_years

    @property
    def is_available(self) -> bool:
        return self._value_per_share is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return f"DcfResult({self._value_per_share}, low={self._low}, high={self._high})"


def _stage_growth_rate(
    high_growth_rate: Decimal, terminal_growth_rate: Decimal, year: int, years: int
) -> Decimal:
    """The growth rate for one explicit year, decaying linearly to the terminal.

    A linear decay is the point of the two-stage structure: it makes the
    assumption "growth fades to the economy's rate over these years" explicit and
    checkable, rather than leaving a high-growth rate running forever.
    """
    if years <= 1:
        return high_growth_rate if year == 1 else terminal_growth_rate
    step = (terminal_growth_rate - high_growth_rate) / Decimal(years - 1)
    return high_growth_rate + step * Decimal(year - 1)


def _dcf_per_share(
    free_cash_flow: Decimal,
    discount_rate: Decimal,
    high_growth_rate: Decimal,
    terminal_growth_rate: Decimal,
    high_growth_years: int,
) -> Optional[Decimal]:
    """The discounted value of the two stages, or ``None`` if unsupportable."""
    if terminal_growth_rate >= discount_rate:
        return None
    present_value = Decimal("0")
    cash_flow = free_cash_flow
    for year in range(1, high_growth_years + 1):
        cash_flow *= Decimal("1") + _stage_growth_rate(
            high_growth_rate, terminal_growth_rate, year, high_growth_years
        )
        present_value += cash_flow / (Decimal("1") + discount_rate) ** year
    terminal_value = (
        cash_flow
        * (Decimal("1") + terminal_growth_rate)
        / (discount_rate - terminal_growth_rate)
    )
    present_value += terminal_value / (Decimal("1") + discount_rate) ** high_growth_years
    return present_value


def discounted_cash_flow(
    free_cash_flow_per_share: object,
    discount_rate: object,
    high_growth_rate: object,
    terminal_growth_rate: object,
    high_growth_years: int = DEFAULT_HIGH_GROWTH_YEARS,
    discount_rate_offsets: Sequence[Decimal] = DEFAULT_DISCOUNT_RATE_OFFSETS,
    terminal_growth_offsets: Sequence[Decimal] = DEFAULT_TERMINAL_GROWTH_OFFSETS,
) -> DcfResult:
    """Two-stage DCF per share, with a range from a sensitivity grid.

    A missing free cash flow is unavailable, not zero. The prior model substituted
    ``Debt(0)`` for missing debt and dropped the whole aggregate; a DCF that treats
    a missing input as zero cash flow would be doing the same thing with a
    different number attached.
    """
    required_return = decimal(discount_rate, "discount rate")
    high_growth = decimal(high_growth_rate, "high growth rate")
    terminal_growth = decimal(terminal_growth_rate, "terminal growth rate")
    if not isinstance(high_growth_years, int) or isinstance(high_growth_years, bool):
        raise TypeError("high_growth_years must be an int")
    if high_growth_years < 1:
        raise ValueError(f"high_growth_years must be positive, got {high_growth_years}")

    if free_cash_flow_per_share is None:
        return DcfResult(
            value_per_share=None,
            low=None,
            high=None,
            free_cash_flow_per_share=None,
            discount_rate=required_return,
            high_growth_rate=high_growth,
            terminal_growth_rate=terminal_growth,
            high_growth_years=high_growth_years,
            reason="free cash flow per share is unavailable",
        )
    cash_flow = decimal(free_cash_flow_per_share, "free cash flow per share")

    if cash_flow <= 0:
        # Zero is not a company that happens to be worth nothing; it is a company
        # whose cash generation is unknown or negative, and there is no honest DCF.
        reason = (
            "free cash flow is zero, so there is no cash flow to discount"
            if cash_flow == 0
            else NON_POSITIVE_FCF_REASON
        )
        return DcfResult(
            value_per_share=None,
            low=None,
            high=None,
            free_cash_flow_per_share=cash_flow,
            discount_rate=required_return,
            high_growth_rate=high_growth,
            terminal_growth_rate=terminal_growth,
            high_growth_years=high_growth_years,
            reason=reason,
        )

    if terminal_growth >= required_return:
        return DcfResult(
            value_per_share=None,
            low=None,
            high=None,
            free_cash_flow_per_share=cash_flow,
            discount_rate=required_return,
            high_growth_rate=high_growth,
            terminal_growth_rate=terminal_growth,
            high_growth_years=high_growth_years,
            reason=TERMINAL_NOT_BELOW_DISCOUNT_REASON,
        )

    value = _dcf_per_share(
        cash_flow, required_return, high_growth, terminal_growth, high_growth_years
    )
    if value is None:  # pragma: no cover - guarded by the check above
        return DcfResult(
            value_per_share=None,
            low=None,
            high=None,
            free_cash_flow_per_share=cash_flow,
            discount_rate=required_return,
            high_growth_rate=high_growth,
            terminal_growth_rate=terminal_growth,
            high_growth_years=high_growth_years,
            reason=TERMINAL_NOT_BELOW_DISCOUNT_REASON,
        )

    low, high = _sensitivity_grid(
        cash_flow,
        required_return,
        high_growth,
        terminal_growth,
        high_growth_years,
        discount_rate_offsets,
        terminal_growth_offsets,
    )
    return DcfResult(
        value_per_share=_money(value),
        low=low,
        high=high,
        free_cash_flow_per_share=cash_flow,
        discount_rate=required_return,
        high_growth_rate=high_growth,
        terminal_growth_rate=terminal_growth,
        high_growth_years=high_growth_years,
    )


def _sensitivity_grid(
    free_cash_flow: Decimal,
    discount_rate: Decimal,
    high_growth_rate: Decimal,
    terminal_growth_rate: Decimal,
    high_growth_years: int,
    discount_rate_offsets: Sequence[Decimal],
    terminal_growth_offsets: Sequence[Decimal],
) -> Tuple[Optional[Decimal], Optional[Decimal]]:
    """``(low, high)`` as the min and max of the grid, not an arbitrary margin.

    An arbitrary margin is a number with no argument behind it. Varying the two
    assumptions the conclusion is actually sensitive to produces a range whose
    width is itself a result: a wide range says the value is a function of the
    assumptions, which is the honest thing for a consumer to see.
    """
    cells = []
    for rate_offset in discount_rate_offsets:
        cell_discount = discount_rate + rate_offset
        for growth_offset in terminal_growth_offsets:
            cell_terminal = terminal_growth_rate + growth_offset
            value = _dcf_per_share(
                free_cash_flow,
                cell_discount,
                high_growth_rate,
                cell_terminal,
                high_growth_years,
            )
            if value is not None:
                cells.append(_money(value))
    if not cells:
        return None, None
    return min(cells), max(cells)


class GrahamNumber(FrozenValue):
    """``sqrt(22.5 x EPS x BVPS)``: an independent book-and-earnings floor.

    Computed with no reference to the DCF's discount rate or growth assumptions,
    which is the whole point - it is a check on them rather than a restatement of
    them.
    """

    def __init__(
        self,
        value: Optional[Decimal],
        eps: Optional[Decimal],
        book_value_per_share: Optional[Decimal] = None,
        reason: str = "",
    ) -> None:
        self._freeze(
            value=optional_decimal(value, "graham number"),
            eps=optional_decimal(eps, "earnings per share"),
            book_value_per_share=optional_decimal(
                book_value_per_share, "book value per share"
            ),
            reason=reason,
        )

    @property
    def value(self) -> Optional[Decimal]:
        return self._value

    @property
    def eps(self) -> Optional[Decimal]:
        return self._eps

    @property
    def book_value_per_share(self) -> Optional[Decimal]:
        return self._book_value_per_share

    @property
    def is_available(self) -> bool:
        return self._value is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return f"GrahamNumber({self._value})"


def graham_number(
    eps: Optional[object], book_value_per_share: Optional[object]
) -> GrahamNumber:
    """The Graham number, unavailable rather than zero for a missing input."""
    if eps is None or book_value_per_share is None:
        return GrahamNumber(
            value=None,
            eps=None,
            book_value_per_share=None,
            reason="earnings per share or book value per share is unavailable",
        )
    earnings = decimal(eps, "earnings per share")
    book = decimal(book_value_per_share, "book value per share")
    if earnings <= 0:
        return GrahamNumber(
            value=None,
            eps=earnings,
            book_value_per_share=book,
            reason=NON_POSITIVE_EARNINGS_REASON,
        )
    if book <= 0:
        return GrahamNumber(
            value=None,
            eps=earnings,
            book_value_per_share=book,
            reason="book value per share is not positive, so the product has no root",
        )
    return GrahamNumber(
        value=_money((GRAHAM_CONSTANT * earnings * book).sqrt()),
        eps=earnings,
        book_value_per_share=book,
    )


class PeerImpliedValue(FrozenValue):
    """``peer median P/E x forward EPS``, flagged as a relative estimate.

    ``is_relative`` is fixed true. This number says the stock is priced like its
    peers, which is a comparison and not a valuation, and a caller that forgets
    to check the flag could otherwise report "intrinsic value" for something
    derived entirely from other people's market prices.
    """

    def __init__(
        self,
        value_per_share: Optional[Decimal],
        peer_median_pe: Optional[Decimal],
        forward_eps: Optional[Decimal],
        sample_size: int,
        reason: str = "",
    ) -> None:
        self._freeze(
            value_per_share=optional_decimal(value_per_share, "peer implied value"),
            peer_median_pe=optional_decimal(peer_median_pe, "peer median P/E"),
            forward_eps=optional_decimal(forward_eps, "forward earnings per share"),
            sample_size=int(sample_size),
            is_relative=True,
            reason=reason,
        )

    @property
    def value_per_share(self) -> Optional[Decimal]:
        return self._value_per_share

    @property
    def peer_median_pe(self) -> Optional[Decimal]:
        return self._peer_median_pe

    @property
    def forward_eps(self) -> Optional[Decimal]:
        return self._forward_eps

    @property
    def sample_size(self) -> int:
        return self._sample_size

    @property
    def is_relative(self) -> bool:
        return self._is_relative

    @property
    def is_available(self) -> bool:
        return self._value_per_share is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return f"PeerImpliedValue({self._value_per_share}, relative=True)"


def peer_implied_value(
    forward_eps: Optional[object],
    peer_pe_values: Sequence[object],
    min_peers: int = DEFAULT_MIN_PEERS,
) -> PeerImpliedValue:
    """The peer median P/E applied to forward earnings, from the resolved peers."""
    sample = sorted_decimals(peer_pe_values)
    if forward_eps is None:
        return PeerImpliedValue(
            value_per_share=None,
            peer_median_pe=None,
            forward_eps=None,
            sample_size=len(sample),
            reason="forward earnings per share is unavailable",
        )
    earnings = decimal(forward_eps, "forward earnings per share")
    if earnings <= 0:
        return PeerImpliedValue(
            value_per_share=None,
            peer_median_pe=None,
            forward_eps=earnings,
            sample_size=len(sample),
            reason=NON_POSITIVE_FORWARD_EPS_REASON,
        )
    if len(sample) < min_peers:
        return PeerImpliedValue(
            value_per_share=None,
            peer_median_pe=None,
            forward_eps=earnings,
            sample_size=len(sample),
            reason=f"only {len(sample)} peers carry a usable P/E, minimum is {min_peers}",
        )
    median_pe = quantile(sample, Decimal("0.5"))
    return PeerImpliedValue(
        value_per_share=_money(median_pe * earnings),
        peer_median_pe=median_pe,
        forward_eps=earnings,
        sample_size=len(sample),
    )


class MethodContribution(FrozenValue):
    """One method's input to the intrinsic value, and its share of the answer."""

    def __init__(
        self,
        name: str,
        value: Optional[Decimal],
        base_weight: Decimal,
        effective_weight: Decimal,
        low: Optional[Decimal],
        high: Optional[Decimal],
        relative: bool = False,
        reason: str = "",
    ) -> None:
        self._freeze(
            name=non_empty_text(name, "method name"),
            value=optional_decimal(value, "method value"),
            base_weight=decimal(base_weight, "base weight"),
            effective_weight=decimal(effective_weight, "effective weight"),
            low=optional_decimal(low, "method low"),
            high=optional_decimal(high, "method high"),
            relative=bool(relative),
            reason=reason,
        )

    @property
    def name(self) -> str:
        return self._name

    @property
    def value(self) -> Optional[Decimal]:
        return self._value

    @property
    def base_weight(self) -> Decimal:
        return self._base_weight

    @property
    def effective_weight(self) -> Decimal:
        return self._effective_weight

    @property
    def low(self) -> Optional[Decimal]:
        return self._low

    @property
    def high(self) -> Optional[Decimal]:
        return self._high

    @property
    def is_relative(self) -> bool:
        return self._relative

    @property
    def is_available(self) -> bool:
        return self._value is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return (
            f"MethodContribution({self._name}, value={self._value}, "
            f"weight={self._effective_weight})"
        )


class IntrinsicValue(FrozenValue):
    """The triangulated intrinsic value, its range, and the upside to the price."""

    def __init__(
        self,
        value: Optional[Decimal],
        low: Optional[Decimal],
        high: Optional[Decimal],
        upside_pct: Optional[Decimal],
        contributions: Tuple[MethodContribution, ...],
        reason: str = "",
    ) -> None:
        self._freeze(
            value=optional_decimal(value, "intrinsic value"),
            low=optional_decimal(low, "intrinsic low"),
            high=optional_decimal(high, "intrinsic high"),
            upside_pct=optional_decimal(upside_pct, "upside percentage"),
            contributions=tuple(contributions),
            reason=reason,
        )

    @property
    def value(self) -> Optional[Decimal]:
        return self._value

    @property
    def low(self) -> Optional[Decimal]:
        return self._low

    @property
    def high(self) -> Optional[Decimal]:
        return self._high

    @property
    def upside_pct(self) -> Optional[Decimal]:
        return self._upside_pct

    @property
    def contributions(self) -> Tuple[MethodContribution, ...]:
        return self._contributions

    @property
    def is_available(self) -> bool:
        return self._value is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return f"IntrinsicValue({self._value}, low={self._low}, high={self._high})"


def upside_pct(intrinsic_value: object, price: object) -> Optional[Decimal]:
    """``(intrinsic - price) / price``, unavailable for a missing or bad price."""
    if intrinsic_value is None or price is None:
        return None
    value = decimal(intrinsic_value, "intrinsic value")
    current = decimal(price, "price")
    if value <= 0 or current <= 0:
        return None
    return (value - current) / current


def combine_methods(
    method_weights: Mapping[str, object],
    results: Mapping[str, object],
) -> IntrinsicValue:
    """Combine the available methods, redistributing the unavailable weights.

    The redistribution is proportional, not equal: a method the sector profile
    trusts more keeps more of its share when a sibling is missing, and an
    available method always ends up summing to exactly one across the set. So a
    two-method result is never reported on a scale the inputs were not on.
    """
    base_weights: dict = {}
    for name, weight in method_weights.items():
        base_weights[name] = decimal(weight, f"method weight {name}")

    def contribution_for(name: str, weight: Decimal) -> MethodContribution:
        result = results.get(name)
        value = getattr(result, "value", None) or getattr(
            result, "value_per_share", None
        )
        reason = getattr(result, "reason", "")
        if result is None:
            return MethodContribution(
                name=name,
                value=None,
                base_weight=weight,
                effective_weight=Decimal("0"),
                low=None,
                high=None,
                reason=f"{name} was not evaluated",
            )
        if value is None:
            return MethodContribution(
                name=name,
                value=None,
                base_weight=weight,
                effective_weight=Decimal("0"),
                low=None,
                high=None,
                relative=bool(getattr(result, "is_relative", False)),
                reason=reason or f"{name} produced no value",
            )
        return MethodContribution(
            name=name,
            value=value,
            base_weight=weight,
            effective_weight=Decimal("0"),
            low=getattr(result, "low", None),
            high=getattr(result, "high", None),
            relative=bool(getattr(result, "is_relative", False)),
            reason=reason,
        )

    contributions = [
        contribution_for(name, weight) for name, weight in base_weights.items()
    ]
    available = [c for c in contributions if c.is_available]
    total_available_weight = sum((c.base_weight for c in available), Decimal("0"))
    if not available or total_available_weight <= 0:
        return IntrinsicValue(
            value=None,
            low=None,
            high=None,
            upside_pct=None,
            contributions=tuple(contributions),
            reason="no intrinsic value method produced a value",
        )

    finalised: list = []
    weighted_sum = Decimal("0")
    for contribution in available:
        effective = (
            contribution.base_weight / total_available_weight
        ).quantize(WEIGHT_PRECISION)
        weighted_sum += contribution.value * effective
        # A method with no range of its own contributes its point value, so it
        # neither widens the published range nor is excluded from it.
        low = contribution.low if contribution.low is not None else contribution.value
        high = contribution.high if contribution.high is not None else contribution.value
        finalised.append(
            MethodContribution(
                name=contribution.name,
                value=contribution.value,
                base_weight=contribution.base_weight,
                effective_weight=effective,
                low=low,
                high=high,
                relative=contribution.is_relative,
                reason=contribution.reason,
            )
        )

    # Union of the contributing methods' own ranges, so the published range is
    # never narrower than the widest method that fed the point estimate.
    low = _money(min(c.low for c in finalised if c.low is not None))
    high = _money(max(c.high for c in finalised if c.high is not None))
    unavailable = [c for c in contributions if not c.is_available]
    return IntrinsicValue(
        value=_money(weighted_sum),
        low=low,
        high=high,
        upside_pct=None,
        contributions=tuple(finalised + unavailable),
    )


def intrinsic_value(
    method_weights: Mapping[str, object],
    dcf_result: Optional[object] = None,
    graham: Optional[object] = None,
    peer_implied: Optional[object] = None,
    price: Optional[object] = None,
) -> IntrinsicValue:
    """Triangulate the available methods and publish the upside to the price."""
    combined = combine_methods(
        method_weights,
        {"dcf": dcf_result, "graham": graham, "peer_implied": peer_implied},
    )
    upside = upside_pct(combined.value, price)
    return IntrinsicValue(
        value=combined.value,
        low=combined.low,
        high=combined.high,
        upside_pct=upside,
        contributions=combined.contributions,
        reason=combined.reason,
    )
