"""The composite strategy: everything the model knows, assembled into a verdict.

The sequence is fixed and reads top to bottom as the argument it is making:
profile, then signals, then the growth adjustment, then intrinsic value, then
weighting, then banding. Each step consumes the previous one's output and
nothing else, so the judgment is reproducible from a ``ValuationRequest`` and the
active profile without re-running anything.

Two decisions are what let a single strategy work across sectors. Sector
behaviour arrives as a profile rather than as a subclass, so there is no factory
branch and no ``if sector == "bank"`` anywhere below; a sector that zeroes a
signal is excused from it by configuration. And every step may come back
empty-handed — no peers, no macro, a thin sample, negative earnings. Each of
those produces an unavailable contribution with a reason and the sequence
continues, because the alternative, dropping the company, is what made a
loss-making issuer unassessable before.

This module performs no I/O. Peers and the market environment arrive resolved on
the request.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List, Optional

from .frozen import optional_decimal
from .growth import GrowthAdjustment
from .intrinsic_value import (
    graham_number,
    intrinsic_value,
    peer_implied_value,
)
from .sector_profile import (
    METHOD_DCF,
    METHOD_GRAHAM,
    METHOD_PEER_IMPLIED,
    SIGNAL_DIVIDEND,
    SIGNAL_FCF_YIELD,
    SIGNAL_JUSTIFIED_PE,
    SIGNAL_LEVERAGE,
    SIGNAL_PB,
    SIGNAL_PCF,
    SIGNAL_PE,
    SIGNAL_PEG,
    SIGNAL_QUALITY,
    SectorValuationProfile,
)
from .signals import LeverageSignal, MultipleSignal, PegSignal
from .valuation_assessment import DcfAssumptions, PeerPercentile, ValuationAssessment
from .valuation_reason import build_reason
from .valuation_request import ValuationRequest
from .weighting import (
    SCORE_UPSIDE,
    bands_for,
    confidence,
    dispersion_ratio,
    map_to_score,
    weight_signals,
)

ONE = Decimal("1")
HALF = Decimal("0.5")

NO_ENVIRONMENT_DCF_REASON = (
    "no market environment was available, so no discount rate was available"
)
NO_BETA_DCF_REASON = "beta is unavailable, so no discount rate was available"
NO_GROWTH_RATE_REASON = (
    "no growth rate and no cost of equity were available, so no growth premium "
    "was computed"
)


class FundamentalValuationStrategy:
    """The one production strategy: a weighted composite over a sector profile.

    Args:
        profile_registry: supplies the ``SectorValuationProfile`` for a sector.
            Injected rather than constructed so the strategy stays a pure
            function of its request and the profiles stay application
            configuration.
    """

    def __init__(self, profile_registry) -> None:
        if profile_registry is None:
            raise TypeError("profile_registry cannot be None")
        self._profiles = profile_registry

    def assess(self, request: ValuationRequest) -> ValuationAssessment:
        """Assess a stock. Never returns ``None`` and never fetches anything."""
        if not isinstance(request, ValuationRequest):
            raise TypeError(
                f"request must be ValuationRequest, got {type(request).__name__}"
            )

        profile = self._profiles.resolve(request.stock_profile.sector)
        price = _value(request.metrics.price)
        growth = self._growth_adjustment(request, profile)
        signals = self._build_signals(request, profile, growth)
        methods = self._build_intrinsic(request, profile, price)
        combined = intrinsic_value(
            profile.method_weights,
            dcf_result=methods[METHOD_DCF],
            graham=methods[METHOD_GRAHAM],
            peer_implied=methods[METHOD_PEER_IMPLIED],
            price=price,
        )
        composite = weight_signals(profile.signal_weights, signals)
        outcome = map_to_score(composite.score, bands_for(profile), combined.upside_pct)
        percentiles = self._peer_percentiles(signals)
        return ValuationAssessment(
            score=outcome.score,
            reason=self._reason(
                request,
                profile,
                composite,
                combined,
                percentiles,
                outcome,
                methods,
            ),
            confidence=confidence(
                composite.data_coverage,
                composite.contributions,
                self._worst_dispersion(signals),
            ),
            intrinsic_value=combined.value,
            intrinsic_low=combined.low,
            intrinsic_high=combined.high,
            upside_pct=combined.upside_pct,
            composite_score=composite.score,
            contributions=composite.contributions,
            method_weights={
                c.name: c.effective_weight for c in combined.contributions
            },
            peer_percentiles=percentiles,
            data_coverage=composite.data_coverage,
            dcf_assumptions=methods["assumptions"],
            undervalued_band=profile.undervalued_band,
            overvalued_band=profile.overvalued_band,
            score_basis=outcome.basis,
            peer_sample_size=len(request.peer_sample()),
            metrics=request.metrics,
        )

    # ------------------------------------------------------------------
    # Signals
    # ------------------------------------------------------------------

    def _build_signals(
        self,
        request: ValuationRequest,
        profile: SectorValuationProfile,
        growth: GrowthAdjustment,
    ) -> Dict[str, Optional[object]]:
        peers = request.peer_sample()
        return {
            SIGNAL_PE: _relative(
                SIGNAL_PE,
                _value(request.metrics.pe_ratio),
                [peer.pe for peer in peers],
                profile,
                higher_is_better=False,
                unavailable="the issuer's P/E is unavailable",
            ),
            SIGNAL_PB: _relative(
                SIGNAL_PB,
                _value(request.metrics.pb_ratio),
                [peer.pb for peer in peers],
                profile,
                higher_is_better=False,
                unavailable="the issuer's P/B is unavailable",
            ),
            SIGNAL_PCF: _relative(
                SIGNAL_PCF,
                _value(request.metrics.price_to_cash_flow),
                [peer.pcf for peer in peers],
                profile,
                higher_is_better=False,
                unavailable="the issuer's P/CF is unavailable",
            ),
            SIGNAL_FCF_YIELD: _relative(
                SIGNAL_FCF_YIELD,
                self._fcf_yield(request),
                [_reciprocal(peer.pcf) for peer in peers],
                profile,
                higher_is_better=True,
                unavailable=(
                    "free cash flow or market capitalisation is unavailable"
                ),
            ),
            SIGNAL_DIVIDEND: _relative(
                SIGNAL_DIVIDEND,
                _value(request.metrics.dividend_yield),
                [peer.dividend_yield for peer in peers],
                profile,
                higher_is_better=True,
                unavailable="the issuer's dividend yield is unavailable",
            ),
            SIGNAL_QUALITY: _relative(
                SIGNAL_QUALITY,
                _value(request.metrics.return_on_equity),
                [peer.return_on_equity for peer in peers],
                profile,
                higher_is_better=True,
                unavailable="the issuer's return on equity is unavailable",
            ),
            SIGNAL_LEVERAGE: self._leverage(request, profile),
            SIGNAL_JUSTIFIED_PE: _anchored(
                SIGNAL_JUSTIFIED_PE,
                _value(request.metrics.pe_ratio),
                growth,
                profile,
                higher_is_better=False,
            ),
            SIGNAL_PEG: self._peg(request, profile, growth),
        }

    def _leverage(
        self, request: ValuationRequest, profile: SectorValuationProfile
    ) -> Optional[LeverageSignal]:
        if not profile.is_applicable(SIGNAL_LEVERAGE):
            return None
        market_cap = request.stock_profile.market_cap
        if market_cap is None:
            market_cap = _value(request.metrics.market_cap)
        return LeverageSignal(
            total_debt=_value(request.metrics.debt),
            market_capitalisation=market_cap,
            sector_benchmark=profile.leverage_benchmark,
        )

    def _peg(
        self,
        request: ValuationRequest,
        profile: SectorValuationProfile,
        growth: GrowthAdjustment,
    ) -> Optional[PegSignal]:
        if not profile.is_applicable(SIGNAL_PEG):
            return None
        return PegSignal(
            pe_ratio=_value(request.metrics.pe_ratio),
            growth_rate=growth.growth_rate,
            sector_benchmark=profile.peg_benchmark,
        )

    def _fcf_yield(self, request: ValuationRequest) -> Optional[Decimal]:
        """Free cash flow over market capitalisation.

        Computed here rather than read from the metrics because a yield and a
        price-to-cash-flow are the same number inverted, and the peer side of the
        comparison only publishes the multiple.
        """
        free_cash_flow = _value(request.metrics.free_cash_flow)
        market_cap = request.stock_profile.market_cap or _value(
            request.metrics.market_cap
        )
        if free_cash_flow is None or market_cap is None or market_cap <= 0:
            return None
        return free_cash_flow / market_cap

    # ------------------------------------------------------------------
    # Growth adjustment
    # ------------------------------------------------------------------

    def _cost_of_equity(
        self, request: ValuationRequest, profile: SectorValuationProfile
    ) -> Optional[Decimal]:
        """CAPM from the shared environment, then the sector adjustment.

        Returns ``None`` rather than a default rate. A justified multiple priced
        against an invented cost of equity is a fabricated input wearing a
        calculation, and the spec is explicit that a missing environment must not
        produce one.
        """
        environment = request.market_environment
        beta = _value(request.metrics.beta)
        if environment is None or beta is None:
            return None
        try:
            cost = environment.cost_of_equity(
                beta=beta,
                is_debt_free=_value(request.metrics.debt) == 0,
                # A debt-free issuer's beta is already its unlevered beta, so it
                # needs no relevering; the pass-through says so explicitly.
                unlevered_beta=beta,
            )
        except (TypeError, ValueError):
            return None
        return cost.adjusted(profile.cost_of_equity_adjustment).value

    def _growth_adjustment(
        self, request: ValuationRequest, profile: SectorValuationProfile
    ) -> GrowthAdjustment:
        benchmark = profile.benchmark("pe")
        benchmark_pe = benchmark.median if benchmark is not None else None
        cost_of_equity = self._cost_of_equity(request, profile)
        growth_rate = _value(request.metrics.earnings_growth) or _value(
            request.metrics.revenue_growth
        )
        if cost_of_equity is None or growth_rate is None:
            return GrowthAdjustment.unavailable(
                NO_GROWTH_RATE_REASON,
                growth_rate=growth_rate or profile.expected_growth,
                default_payout_ratio=profile.default_payout_ratio,
                sector_benchmark_pe=benchmark_pe,
            )
        return GrowthAdjustment.compute(
            eps=_value(request.metrics.eps),
            growth_rate=growth_rate,
            cost_of_equity=cost_of_equity,
            payout_ratio=_value(request.metrics.dividend_yield),
            default_payout_ratio=profile.default_payout_ratio,
            sector_benchmark_pe=benchmark_pe,
            return_on_equity=_value(request.metrics.return_on_equity),
            total_debt=_value(request.metrics.debt),
        )

    # ------------------------------------------------------------------
    # Intrinsic value
    # ------------------------------------------------------------------

    def _build_intrinsic(
        self,
        request: ValuationRequest,
        profile: SectorValuationProfile,
        price: Optional[Decimal],
    ) -> Dict[str, object]:
        metrics = request.metrics
        dcf, assumptions = self._dcf(request, profile, price)
        return {
            METHOD_DCF: dcf,
            METHOD_GRAHAM: graham_number(
                _value(metrics.eps), _value(metrics.book_value_per_share)
            ),
            METHOD_PEER_IMPLIED: peer_implied_value(
                forward_eps=_value(metrics.forward_eps),
                peer_pe_values=[
                    peer.pe for peer in request.peer_sample() if peer.pe is not None
                ],
                min_peers=profile.min_peers,
            ),
            "assumptions": assumptions,
        }

    def _dcf(
        self,
        request: ValuationRequest,
        profile: SectorValuationProfile,
        price: Optional[Decimal],
    ) -> tuple:
        """The DCF, or the precise reason there is not one.

        A sector that zeroes the DCF method weight gets no DCF: computing one and
        then dropping it would be the same act as never computing it, with extra
        arithmetic in between to mislead a reader of the contributions.
        """
        if profile.method_weight(METHOD_DCF) <= 0:
            return None, DcfAssumptions.absent(
                "the sector profile assigns no weight to a discounted cash flow"
            )
        cost_of_equity = self._cost_of_equity(request, profile)
        if cost_of_equity is None:
            return None, DcfAssumptions.absent(
                NO_BETA_DCF_REASON
                if request.market_environment is not None
                else NO_ENVIRONMENT_DCF_REASON
            )
        per_share_cash_flow = _per_share_free_cash_flow(request)
        terminal_growth = _terminal_growth(profile)
        if per_share_cash_flow is None:
            return None, DcfAssumptions(
                discount_rate=cost_of_equity,
                high_growth_rate=profile.expected_growth,
                terminal_growth_rate=terminal_growth,
                reason="per-share free cash flow is unavailable",
            )
        from .intrinsic_value import discounted_cash_flow

        result = discounted_cash_flow(
            free_cash_flow_per_share=per_share_cash_flow,
            discount_rate=cost_of_equity,
            high_growth_rate=profile.expected_growth,
            terminal_growth_rate=terminal_growth,
        )
        return result, DcfAssumptions(
            discount_rate=cost_of_equity,
            high_growth_rate=profile.expected_growth,
            terminal_growth_rate=terminal_growth,
            projection_horizon=result.high_growth_years,
            reason="" if result.is_available else result.reason,
        )

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def _peer_percentiles(
        self, signals: Dict[str, Optional[object]]
    ) -> Dict[str, PeerPercentile]:
        percentiles: Dict[str, PeerPercentile] = {}
        for name, signal in signals.items():
            if not getattr(signal, "is_available", False):
                continue
            sample_size = getattr(signal, "sample_size", 0)
            if sample_size:
                percentiles[name] = PeerPercentile(
                    signal.percentile, sample_size
                )
        return percentiles

    def _worst_dispersion(
        self, signals: Dict[str, Optional[object]]
    ) -> Decimal:
        """The loosest peer distribution any available signal was scored in.

        The weakest link sets the discount. A decisive P/E signal scored inside a
        group whose multiples span 6 to 90 is not decisive evidence, however
        confident the percentile looks on its own.
        """
        worst: Optional[Decimal] = None
        for signal in signals.values():
            if not getattr(signal, "is_available", False):
                continue
            median = getattr(signal, "peer_median", None)
            spread = getattr(signal, "peer_iqr", None)
            if median is None or spread is None:
                continue
            ratio = dispersion_ratio(median, spread)
            worst = ratio if worst is None else max(worst, ratio)
        return worst if worst is not None else Decimal("0")

    def _reason(
        self,
        request: ValuationRequest,
        profile: SectorValuationProfile,
        composite,
        combined,
        percentiles: dict,
        outcome,
        methods: Dict[str, object],
    ) -> str:
        notes: List[str] = []
        if outcome.basis == SCORE_UPSIDE:
            notes.append("composite unavailable, verdict banded on the upside")
        if not request.has_peer_group:
            notes.append("no peers resolved, so relative signals were unavailable")
        if not request.has_market_environment:
            notes.append(
                "no market environment, so discount-rate-dependent methods were skipped"
            )
        elif composite.data_coverage < ONE:
            notes.append(
                f"evidence coverage {composite.data_coverage}, so confidence is reduced"
            )
        assumptions: DcfAssumptions = methods["assumptions"]
        if not assumptions.is_available and assumptions.reason:
            notes.append(assumptions.reason)
        return build_reason(
            score=outcome.score,
            composite_score=composite.score,
            contributions=composite.contributions,
            peer_percentiles=percentiles,
            sector=request.stock_profile.sector or profile.sector,
            peer_sample_size=len(request.peer_sample()),
            intrinsic_value=combined.value,
            intrinsic_low=combined.low,
            intrinsic_high=combined.high,
            upside_pct=combined.upside_pct,
            method_weights={
                c.name: c.effective_weight for c in combined.contributions
            },
            benchmarks={SIGNAL_LEVERAGE: profile.leverage_benchmark},
            score_basis=outcome.basis,
            unavailable_note="; ".join(notes),
        )


# ----------------------------------------------------------------------
# Signal construction
# ----------------------------------------------------------------------


def _value(metric) -> Optional[Decimal]:
    """A metric's number, or ``None``.

    The metrics aggregate holds typed value objects rather than bare decimals, so
    this is where the boundary is crossed. ``None`` stays ``None`` the whole way
    through: a missing multiple must not become zero, which would score as the
    most expensive name in the peer group instead of as an unknown one.
    """
    if metric is None:
        return None
    return optional_decimal(getattr(metric, "value", metric), "metric value")


def _reciprocal(value) -> Optional[Decimal]:
    if value is None:
        return None
    number = optional_decimal(value, "multiple")
    if number is None or number <= 0:
        return None
    return ONE / number


def _per_share_free_cash_flow(request: ValuationRequest) -> Optional[Decimal]:
    """Total free cash flow divided by shares, the input a per-share DCF expects.

    The data source publishes a total and the DCF is a per-share model. An
    issuer with no share count has no per-share cash flow, which is unavailable
    rather than the total being reused as though it already were one.
    """
    free_cash_flow = _value(request.metrics.free_cash_flow)
    shares = _value(request.metrics.shares_outstanding)
    if free_cash_flow is None or shares is None or shares <= 0:
        return None
    return free_cash_flow / shares


def _terminal_growth(profile: SectorValuationProfile) -> Decimal:
    """A perpetuity rate below the sector's expected growth.

    Half of the expected growth rate, which keeps it below any plausible cost of
    equity without inventing a second configured number that would then need its
    own validation against every profile.
    """
    return profile.expected_growth * HALF


def _relative(
    name: str,
    value: Optional[Decimal],
    peer_values: List[Optional[Decimal]],
    profile: SectorValuationProfile,
    higher_is_better: bool,
    unavailable: str,
) -> Optional[MultipleSignal]:
    """A relative multiple scored against its peer distribution.

    A sector that zeroes the signal returns ``None``, and the weighting reports
    it as not applicable. Those are different statements from a missing input,
    and conflating them would make a bank's absent P/CF look like a data gap.
    """
    if not profile.is_applicable(name):
        return None
    if value is None:
        return MultipleSignal(
            name=name,
            value=None,
            peer_sample=(),
            higher_is_better=higher_is_better,
            min_peers=profile.min_peers,
            unavailable_reason=unavailable,
        )
    return MultipleSignal(
        name=name,
        value=value,
        peer_sample=[v for v in peer_values if v is not None],
        higher_is_better=higher_is_better,
        min_peers=profile.min_peers,
    )


def _anchored(
    name: str,
    market_multiple: Optional[Decimal],
    growth: GrowthAdjustment,
    profile: SectorValuationProfile,
    higher_is_better: bool,
) -> Optional[MultipleSignal]:
    """The issuer's multiple positioned between the benchmark and what growth justifies.

    A two-point distribution rather than a peer one, because the question is not
    "where does this company sit among its peers" but "how far does the market
    price sit from the sector norm and from the multiple the growth assumptions
    support". Below the benchmark is favourable for a price-to-earnings multiple.
    """
    if not profile.is_applicable(name):
        return None
    benchmark = growth.sector_benchmark_pe
    justified = growth.justified_pe
    if market_multiple is None or benchmark is None or justified is None:
        return MultipleSignal(
            name=name,
            value=None,
            peer_sample=(),
            higher_is_better=higher_is_better,
            min_peers=profile.min_peers,
            unavailable_reason=(
                growth.unjustified_reason or "the justified multiple is unavailable"
            ),
        )
    return MultipleSignal(
        name=name,
        value=market_multiple,
        peer_sample=(benchmark, justified),
        higher_is_better=higher_is_better,
        min_peers=1,
    )
