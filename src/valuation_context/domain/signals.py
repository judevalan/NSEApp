"""Relative signals: how a stock's multiple sits inside its peer distribution.

The old model compared a P/E of 15 to a hardcoded threshold. That is wrong in a
way that is hard to see: a threshold encodes no view about *what else exists*,
so the same number means "cheap" for a bank and "expensive" for a software
company. A percentile against the actual peer set carries the comparison inside
the number.

Two things are reported for every multiple, because they fail differently. A
percentile is robust to the long right tail that makes multiples unusable for
mean-based comparison, but it throws away *how far* out a stock sits. A z-score
keeps that distance and is unstable on a thin sample. Together they let a reader
see both "cheapest of twelve" and "four sigma below".

The inversion is a flag on the signal, not a sign flip buried in the aggregator
(decision D5): a P/E below the median is cheap, a price-to-book above the median
is cheap, and the aggregator has no per-metric special cases to maintain.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from decimal import Decimal
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from .frozen import FrozenValue, decimal

# A sample below this cannot produce a percentile worth publishing. It is the
# same floor the peer resolver uses, repeated here so a caller scoring an
# externally supplied sample is held to the same standard.
DEFAULT_MIN_PEERS = 6

# The fraction of a standard deviation between the quartiles for a normal
# distribution. Unused as a divisor on purpose - the z-score here is a true
# mean/standard-deviation z-score - but recorded so the IQR is not mistaken for
# a standard deviation by a later reader.
IQR_NORMAL_FRACTION = Decimal("1.349")


class SignalDirection(Enum):
    """Which way a signal points, in the vocabulary the API exposes."""

    UNDERVALUED = "UNDERVALUED"
    NEUTRAL = "NEUTRAL"
    OVERVALUED = "OVERVALUED"
    UNAVAILABLE = "UNAVAILABLE"

    def __str__(self) -> str:
        return self.value


def sorted_decimals(values: Sequence[object]) -> List[Decimal]:
    """Coerce to ``Decimal`` and sort. Raises on non-numeric input."""
    return sorted(decimal(value, "peer sample") for value in values)


def quantile(sorted_sample: Sequence[Decimal], fraction: object) -> Decimal:
    """Linearly interpolated quantile of a sorted sample.

    The interpolated form (``numpy``'s default, Excel's ``PERCENTILE.INC``) is
    used rather than a nearest-rank lookup so that a median of an even-sized
    sample is the average of the two middle values, which is what a benchmark
    multiple of 13 is expected to mean.
    """
    percent = decimal(fraction, "quantile fraction")
    if percent < 0 or percent > 1:
        raise ValueError(f"quantile fraction must lie in [0, 1], got {percent}")
    if not sorted_sample:
        raise ValueError("cannot take a quantile of an empty sample")
    if len(sorted_sample) == 1:
        return sorted_sample[0]
    position = percent * Decimal(len(sorted_sample) - 1)
    lower = int(position)  # int() truncates toward zero; position is >= 0
    upper = min(lower + 1, len(sorted_sample) - 1)
    fraction_between = position - Decimal(lower)
    return sorted_sample[lower] + fraction_between * (
        sorted_sample[upper] - sorted_sample[lower]
    )


def population_stddev(sorted_sample: Sequence[Decimal]) -> Decimal:
    """Population standard deviation of the peer sample.

    Population, not sample: this is the whole peer group, not a draw from a
    larger population, and dividing by ``n - 1`` would overstate the spread of a
    group that was deliberately capped.
    """
    count = len(sorted_sample)
    if count == 0:
        return Decimal("0")
    mean = sum(sorted_sample, Decimal("0")) / Decimal(count)
    variance = sum(
        ((value - mean) ** 2 for value in sorted_sample), Decimal("0")
    ) / Decimal(count)
    return variance.sqrt()


def interquartile_range(sorted_sample: Sequence[Decimal]) -> Decimal:
    return quantile(sorted_sample, Decimal("0.75")) - quantile(
        sorted_sample, Decimal("0.25")
    )


def percentile_rank(sorted_sample: Sequence[Decimal], value: Decimal) -> Decimal:
    """Where ``value`` sits in the sample, as a percentile in ``[0, 100]``.

    Interpolation does the work: a value between two observations is placed
    between their ranks in proportion to how far it lies between them, and a
    value equal to a block of tied observations takes the block's mid-rank, so a
    stock sitting exactly on the sample median reads exactly 50.
    """
    count = len(sorted_sample)
    if count < 2:
        return Decimal("50")
    if sorted_sample[0] == sorted_sample[-1]:
        # No dispersion at all: every peer is identical, so any rank would be an
        # artefact of ordering. Neutral is the only honest answer.
        return Decimal("50")

    if value <= sorted_sample[0]:
        return Decimal("0")
    if value >= sorted_sample[-1]:
        return Decimal("100")

    upper_index = bisect_left(sorted_sample, value)
    if sorted_sample[upper_index] == value:
        lower_index = bisect_right(sorted_sample, value)
        position = (Decimal(upper_index) + Decimal(lower_index) - 1) / Decimal("2")
    else:
        below = sorted_sample[upper_index - 1]
        above = sorted_sample[upper_index]
        position = Decimal(upper_index - 1) + (value - below) / (above - below)
    return Decimal("100") * position / Decimal(count - 1)


class MultipleSignal(FrozenValue):
    """One comparable multiple, scored against its peer distribution.

    ``higher_is_better`` is the explicit inversion flag. A signal's ``score`` is
    already oriented so that positive always means "more attractive", which is
    what lets the aggregator sum signals without knowing what a P/E is.
    """

    def __init__(
        self,
        name: str,
        value: Decimal,
        peer_sample: Sequence[Decimal],
        higher_is_better: bool,
        min_peers: int = DEFAULT_MIN_PEERS,
        unavailable_reason: Optional[str] = None,
    ) -> None:
        if not isinstance(higher_is_better, bool):
            raise TypeError("higher_is_better must be a bool")
        ordered = list(peer_sample)
        sample_size = len(ordered)
        available = sample_size >= min_peers and sample_size >= 2

        if available:
            ordered.sort()
            median = quantile(ordered, Decimal("0.5"))
            p25 = quantile(ordered, Decimal("0.25"))
            p75 = quantile(ordered, Decimal("0.75"))
            iqr = p75 - p25
            stddev = population_stddev(ordered)
            if iqr == 0 or stddev == 0:
                # A degenerate spread has no meaningful rank, so the signal is
                # reported neutral rather than dividing by zero (decision D5).
                percentile = Decimal("50")
                z_score = Decimal("0")
            else:
                percentile = percentile_rank(ordered, value)
                mean = sum(ordered, Decimal("0")) / Decimal(sample_size)
                z_score = (value - mean) / stddev
            percentile = min(max(percentile, Decimal("0")), Decimal("100"))
            if percentile == Decimal("50"):
                direction = SignalDirection.NEUTRAL
            elif (percentile > Decimal("50")) == higher_is_better:
                # A high reading is attractive for a higher-is-better multiple
                # (a yield) and unattractive for a lower-is-better one (a P/E).
                # The flag, not the aggregator, decides which it is.
                direction = SignalDirection.UNDERVALUED
            else:
                direction = SignalDirection.OVERVALUED
            score = (
                (percentile - Decimal("50")) / Decimal("50")
                if higher_is_better
                else (Decimal("50") - percentile) / Decimal("50")
            )
            reason = ""
        else:
            median = p25 = p75 = iqr = stddev = None
            percentile = z_score = score = None
            direction = SignalDirection.UNAVAILABLE
            reason = (
                unavailable_reason
                or f"peer sample of {sample_size} is below the minimum of {min_peers}"
            )

        self._freeze(
            name=name,
            value=value,
            peer_median=median,
            peer_p25=p25,
            peer_p75=p75,
            peer_iqr=iqr,
            peer_stddev=stddev,
            sample_size=sample_size,
            higher_is_better=higher_is_better,
            percentile=percentile,
            z_score=z_score,
            score=score,
            direction=direction,
            available=available,
            reason=reason,
        )

    @property
    def name(self) -> str:
        return self._name

    @property
    def value(self) -> Decimal:
        return self._value

    @property
    def peer_median(self) -> Optional[Decimal]:
        return self._peer_median

    @property
    def peer_p25(self) -> Optional[Decimal]:
        return self._peer_p25

    @property
    def peer_p75(self) -> Optional[Decimal]:
        return self._peer_p75

    @property
    def peer_iqr(self) -> Optional[Decimal]:
        return self._peer_iqr

    @property
    def peer_stddev(self) -> Optional[Decimal]:
        return self._peer_stddev

    @property
    def sample_size(self) -> int:
        return self._sample_size

    @property
    def higher_is_better(self) -> bool:
        return self._higher_is_better

    @property
    def percentile(self) -> Optional[Decimal]:
        return self._percentile

    @property
    def z_score(self) -> Optional[Decimal]:
        return self._z_score

    @property
    def score(self) -> Optional[Decimal]:
        """Signed attractiveness in ``[-1, 1]``; positive is always better."""
        return self._score

    @property
    def direction(self) -> SignalDirection:
        return self._direction

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return (
            f"MultipleSignal({self._name}, value={self._value}, "
            f"percentile={self._percentile}, direction={self._direction})"
        )


class LeverageSignal(FrozenValue):
    """Financial leverage relative to the sector norm.

    Leverage is ``total_debt / market_capitalisation`` and is compared with the
    active profile's benchmark, never with an absolute rupee figure. The old
    ``DEBT_THRESHOLD`` rated a INR 5,000 crore company and a INR 5 lakh crore
    company with identical leverage as opposite risks, because the threshold
    measured company size and was read as a measure of company risk (decision
    D6). It is a ratio here, so two companies at 0.5 are the same signal.
    """

    def __init__(
        self,
        total_debt: object,
        market_capitalisation: object,
        sector_benchmark: object,
    ) -> None:
        benchmark = decimal(sector_benchmark, "leverage benchmark")
        if benchmark < 0:
            raise ValueError(f"leverage benchmark must be non-negative, got {benchmark}")

        if total_debt is None or market_capitalisation is None:
            self._freeze(
                ratio=None,
                sector_benchmark=benchmark,
                score=None,
                direction=SignalDirection.UNAVAILABLE,
                available=False,
                reason="total debt or market capitalisation is unavailable",
            )
            return

        debt = decimal(total_debt, "total debt")
        capitalisation = decimal(market_capitalisation, "market capitalisation")
        if capitalisation <= 0:
            # A zero or negative denominator is not "no leverage"; it is an
            # unusable one, and scoring it would invert the signal.
            self._freeze(
                ratio=None,
                sector_benchmark=benchmark,
                score=None,
                direction=SignalDirection.UNAVAILABLE,
                available=False,
                reason="market capitalisation is not positive",
            )
            return

        ratio = debt / capitalisation
        if benchmark == 0:
            # Any leverage at all is above a zero benchmark.
            score = Decimal("0") if ratio == 0 else Decimal("-1")
        else:
            score = (benchmark - ratio) / benchmark
            score = min(max(score, Decimal("-1")), Decimal("1"))
        if ratio == 0:
            # Debt-free is maximally conservative, and worth saying outright
            # rather than leaving it as a score of exactly 1.
            direction = SignalDirection.UNDERVALUED
        elif ratio < benchmark:
            direction = SignalDirection.UNDERVALUED
        elif ratio > benchmark:
            direction = SignalDirection.OVERVALUED
        else:
            direction = SignalDirection.NEUTRAL

        self._freeze(
            ratio=ratio,
            sector_benchmark=benchmark,
            score=score,
            direction=direction,
            available=True,
            reason="",
        )

    @property
    def ratio(self) -> Optional[Decimal]:
        return self._ratio

    @property
    def sector_benchmark(self) -> Decimal:
        return self._sector_benchmark

    @property
    def score(self) -> Optional[Decimal]:
        return self._score

    @property
    def direction(self) -> SignalDirection:
        return self._direction

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return (
            f"LeverageSignal(ratio={self._ratio}, "
            f"benchmark={self._sector_benchmark}, direction={self._direction})"
        )


class PegSignal(FrozenValue):
    """P/E per unit of growth, against the sector's PEG benchmark.

    Reported as its own signal and deliberately never summed with the
    justified-multiple signal: both price growth, so combining them would count
    the same growth twice with two different definitions of it.
    """

    def __init__(
        self,
        pe_ratio: object,
        growth_rate: object,
        sector_benchmark: object,
    ) -> None:
        benchmark = decimal(sector_benchmark, "PEG benchmark")
        if benchmark <= 0:
            raise ValueError(f"PEG benchmark must be positive, got {benchmark}")

        if pe_ratio is None or growth_rate is None:
            self._unavailable("P/E or growth rate is unavailable")
            return

        pe = decimal(pe_ratio, "P/E ratio")
        growth = decimal(growth_rate, "growth rate")
        if pe <= 0:
            self._unavailable("P/E is not positive, so a PEG is meaningless")
            return
        if growth <= 0:
            # Neither favourable nor unfavourable: there is no growth to pay for.
            self._unavailable("growth rate is not positive, so a PEG is meaningless")
            return

        # In percent form, which is the convention the sector benchmarks use.
        peg = pe / (growth * Decimal("100"))
        if peg < benchmark:
            direction = SignalDirection.UNDERVALUED
        elif peg > benchmark:
            direction = SignalDirection.OVERVALUED
        else:
            direction = SignalDirection.NEUTRAL
        self._freeze(
            peg=peg,
            sector_benchmark=benchmark,
            direction=direction,
            available=True,
            reason="",
        )

    def _unavailable(self, reason: str) -> None:
        self._freeze(
            peg=None,
            sector_benchmark=None,
            direction=SignalDirection.UNAVAILABLE,
            available=False,
            reason=reason,
        )

    @property
    def peg(self) -> Optional[Decimal]:
        return self._peg

    @property
    def sector_benchmark(self) -> Optional[Decimal]:
        return self._sector_benchmark

    @property
    def direction(self) -> SignalDirection:
        return self._direction

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def reason(self) -> str:
        return self._reason

    def __repr__(self) -> str:
        return f"PegSignal(peg={self._peg}, direction={self._direction})"


def peer_samples(
    fundamentals: Sequence[object], attribute: str
) -> Tuple[Decimal, ...]:
    """The peers that actually carry a given multiple, in ticker order.

    Filtering rather than failing is the point: a peer without a usable P/E is
    absent from the P/E distribution and still present for P/B, and the
    resulting sample size is published on the signal so a thin distribution is
    visible rather than implied.
    """
    return tuple(
        value
        for value in (
            getattr(fundamentals_item, attribute) for fundamentals_item in fundamentals
        )
        if value is not None
    )
