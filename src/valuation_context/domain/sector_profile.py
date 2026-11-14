"""Sector-specific valuation behaviour expressed as configuration, not code.

Every real difference between sectors is a *number*, not an algorithm: a bank
has no cash-flow multiple, its leverage norm is a balance-sheet norm rather than
an industrial one, and its price-to-book is only interpretable against return on
equity. Encoding those as an immutable profile means adding a sector is adding a
profile (decision D1), and means the divergence is inspectable data rather than
control flow in a strategy hierarchy.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Mapping, Optional, Tuple

from .frozen import (
    FrozenValue,
    decimal,
    decimal_weights,
    non_empty_text,
    read_only,
)

# Signal names the model can produce. Kept as constants so a profile, a
# contribution record and a test all refer to the same strings. A signal whose
# base weight is zero is treated as *not applicable* to that sector, which is
# how a bank is excused from cash-flow-based signals without special-casing
# "bank" anywhere in the aggregation code.
SIGNAL_PE = "pe_relative"
SIGNAL_PB = "pb_relative"
SIGNAL_PCF = "pcf_relative"
SIGNAL_FCF_YIELD = "fcf_yield"
SIGNAL_LEVERAGE = "leverage"
SIGNAL_JUSTIFIED_PE = "justified_pe"
SIGNAL_PEG = "peg"
SIGNAL_DIVIDEND = "dividend_yield"
SIGNAL_QUALITY = "quality"  # return on equity relative to the sector

# Benchmark names. Benchmark multiples are keyed by the multiple they bound.
BENCHMARK_PE = "pe"
BENCHMARK_PB = "pb"
BENCHMARK_PCF = "pcf"

# Intrinsic-value methods.
METHOD_DCF = "dcf"
METHOD_GRAHAM = "graham"
METHOD_PEER_IMPLIED = "peer_implied"


class BenchmarkMultiple(FrozenValue):
    """A sector benchmark: median with its interquartile spread.

    The spread is not decoration — it is what lets confidence discount a
    percentile measured inside a group whose multiples range from 6 to 90.
    """

    def __init__(
        self,
        median: object,
        p25: Optional[object] = None,
        p75: Optional[object] = None,
    ) -> None:
        median_value = decimal(median, "benchmark median")
        if median_value <= 0:
            raise ValueError(f"benchmark median must be positive, got {median_value}")
        low = median_value if p25 is None else decimal(p25, "benchmark p25")
        high = median_value if p75 is None else decimal(p75, "benchmark p75")
        if low > high:
            raise ValueError(f"benchmark p25 {low} exceeds p75 {high}")
        self._freeze(median=median_value, p25=low, p75=high)

    @property
    def median(self) -> Decimal:
        return self._median

    @property
    def p25(self) -> Decimal:
        return self._p25

    @property
    def p75(self) -> Decimal:
        return self._p75

    @property
    def iqr(self) -> Decimal:
        return self._p75 - self._p25

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BenchmarkMultiple):
            return NotImplemented
        return (self._median, self._p25, self._p75) == (
            other._median,
            other._p25,
            other._p75,
        )

    def __hash__(self) -> int:
        return hash((self._median, self._p25, self._p75))

    def __repr__(self) -> str:
        return (
            f"BenchmarkMultiple(median={self._median}, p25={self._p25}, "
            f"p75={self._p75})"
        )


class SectorValuationProfile(FrozenValue):
    """Immutable per-sector valuation configuration.

    Args:
        sector: sector name this profile applies to; matched case-insensitively.
        benchmarks: multiple name -> :class:`BenchmarkMultiple`.
        expected_growth: sustainable growth rate assumed for the sector.
        cost_of_equity_adjustment: added to CAPM for issuers in this sector.
        signal_weights: signal name -> base weight, in ``[0, 1]``.
        method_weights: method name -> base weight for the intrinsic value.
        leverage_benchmark: sector-normal ``total_debt / market_cap``; a value
            above it is unfavourable. There is no absolute rupee threshold
            anywhere (decision D6).
        peg_benchmark: sector PEG below which growth-adjusted valuation is
            favourable.
        default_payout_ratio: used when the issuer's payout is unavailable.
        undervalued_band: composite score at or above this is undervalued.
        overvalued_band: composite score at or below this is overvalued.
        required_applicable_signals: signals a reviewer expects to see for this
            sector. A bank excludes P/CF and free-cash-flow signals because the
            data is meaningless for a deposit-taking balance sheet.
        pb_roe_cross_check: when true, P/B is read alongside return on equity
            through the Gordon relationship, which is how a bank's book value is
            actually interpretable.
        min_peers: peer sample below which a relative signal is unavailable.
        source: where the benchmarks came from, so a profile can be audited.
        as_of: the date those benchmarks were derived.

    A signal weight of zero marks the signal as not applicable to the sector: it
    is reported as a skipped contribution with a reason rather than silently
    dropping out of the weighting.
    """

    def __init__(
        self,
        sector: str,
        benchmarks: Mapping[str, BenchmarkMultiple],
        expected_growth: object,
        cost_of_equity_adjustment: object,
        signal_weights: Mapping[str, object],
        method_weights: Mapping[str, object],
        leverage_benchmark: object,
        peg_benchmark: object,
        default_payout_ratio: object,
        undervalued_band: object,
        overvalued_band: object,
        required_applicable_signals: Tuple[str, ...],
        source: str,
        as_of: date,
        pb_roe_cross_check: bool = False,
        min_peers: int = 6,
    ) -> None:
        if not isinstance(benchmarks, Mapping) or not benchmarks:
            raise ValueError("benchmarks must be a non-empty mapping")
        for name, benchmark in benchmarks.items():
            if not isinstance(benchmark, BenchmarkMultiple):
                raise TypeError(
                    f"benchmarks[{name!r}] must be BenchmarkMultiple, "
                    f"got {type(benchmark).__name__}"
                )
        if not isinstance(min_peers, int) or isinstance(min_peers, bool):
            raise TypeError("min_peers must be an int")
        if min_peers < 2:
            raise ValueError(f"min_peers must be at least 2, got {min_peers}")
        if not isinstance(as_of, date):
            raise TypeError(f"as_of must be a date, got {type(as_of).__name__}")
        for name in required_applicable_signals:
            non_empty_text(name, "required_applicable_signals entry")
        unknown = [
            name
            for name in required_applicable_signals
            if name not in signal_weights
        ]
        if unknown:
            raise ValueError(
                f"required_applicable_signals names {unknown} which carry no "
                "signal weight"
            )
        if not isinstance(pb_roe_cross_check, bool):
            raise TypeError("pb_roe_cross_check must be a bool")

        undervalued = decimal(undervalued_band, "undervalued_band")
        overvalued = decimal(overvalued_band, "overvalued_band")
        if undervalued <= -1 or undervalued >= 1:
            raise ValueError("undervalued_band must lie strictly inside (-1, 1)")
        if overvalued <= -1 or overvalued >= 1:
            raise ValueError("overvalued_band must lie strictly inside (-1, 1)")
        if undervalued <= overvalued:
            raise ValueError(
                f"undervalued_band {undervalued} must exceed "
                f"overvalued_band {overvalued}"
            )

        self._freeze(
            sector=non_empty_text(sector, "sector"),
            benchmarks=read_only(dict(benchmarks)),
            expected_growth=decimal(expected_growth, "expected_growth"),
            cost_of_equity_adjustment=decimal(
                cost_of_equity_adjustment, "cost_of_equity_adjustment"
            ),
            signal_weights=decimal_weights(signal_weights, "signal_weights"),
            method_weights=decimal_weights(method_weights, "method_weights"),
            leverage_benchmark=decimal(leverage_benchmark, "leverage_benchmark"),
            peg_benchmark=decimal(peg_benchmark, "peg_benchmark"),
            default_payout_ratio=decimal(default_payout_ratio, "default_payout_ratio"),
            undervalued_band=undervalued,
            overvalued_band=overvalued,
            required_applicable_signals=tuple(required_applicable_signals),
            source=non_empty_text(source, "source"),
            as_of=as_of,
            pb_roe_cross_check=pb_roe_cross_check,
            min_peers=min_peers,
        )

    @property
    def sector(self) -> str:
        return self._sector

    @property
    def key(self) -> str:
        """Case-folded lookup key for the registry."""
        return self._sector.casefold()

    @property
    def benchmarks(self) -> Mapping[str, BenchmarkMultiple]:
        return self._benchmarks

    def benchmark(self, name: str) -> Optional[BenchmarkMultiple]:
        return self._benchmarks.get(name)

    @property
    def expected_growth(self) -> Decimal:
        return self._expected_growth

    @property
    def cost_of_equity_adjustment(self) -> Decimal:
        return self._cost_of_equity_adjustment

    @property
    def signal_weights(self) -> Mapping[str, Decimal]:
        return self._signal_weights

    def signal_weight(self, name: str) -> Decimal:
        return self._signal_weights.get(name, Decimal("0"))

    def is_applicable(self, signal: str) -> bool:
        """False when the sector zeroes a signal out, e.g. P/CF for a bank."""
        return self.signal_weight(signal) > 0

    @property
    def method_weights(self) -> Mapping[str, Decimal]:
        return self._method_weights

    def method_weight(self, name: str) -> Decimal:
        return self._method_weights.get(name, Decimal("0"))

    @property
    def leverage_benchmark(self) -> Decimal:
        return self._leverage_benchmark

    @property
    def peg_benchmark(self) -> Decimal:
        return self._peg_benchmark

    @property
    def default_payout_ratio(self) -> Decimal:
        return self._default_payout_ratio

    @property
    def undervalued_band(self) -> Decimal:
        return self._undervalued_band

    @property
    def overvalued_band(self) -> Decimal:
        return self._overvalued_band

    @property
    def required_applicable_signals(self) -> Tuple[str, ...]:
        return self._required_applicable_signals

    @property
    def source(self) -> str:
        return self._source

    @property
    def as_of(self) -> date:
        return self._as_of

    @property
    def pb_roe_cross_check(self) -> bool:
        return self._pb_roe_cross_check

    @property
    def min_peers(self) -> int:
        return self._min_peers

    def __repr__(self) -> str:
        return (
            f"SectorValuationProfile(sector={self._sector!r}, "
            f"as_of={self._as_of.isoformat()}, source={self._source!r})"
        )
