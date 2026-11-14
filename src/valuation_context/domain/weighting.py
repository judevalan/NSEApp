"""Weighting: how weighted signals become one number, and how much to trust it.

Two problems get solved here, and they are the same problem seen twice.

The first is aggregation. With a fixed threshold model the score fell out of
"how many booleans passed", which is why a heavily-weighted favourable signal
could not outweigh two light unfavourable ones. Here every signal carries a
normalised score in ``[-1, +1]`` and a weight, and the composite is the
weight-normalised sum. The count no longer decides anything.

The second is missing evidence, and the choice in this module is the one the
design record calls out: a signal with no data is **excluded from the numerator
and its weight is redistributed**, rather than counted as a failure. Both
approaches reduce the number. Only one of them stops a company from being
penalised for a line item its sector does not even use — and the spec's own
example is a stock with strong P/E, P/B and low debt but no P/CF, which is not a
company in trouble.

The consequence is that ``confidence`` has to carry the honesty that the
composite gives up. A composite built from three of four signals is a real
measurement, just a narrower one, and ``data_coverage`` plus the dispersion
discount is where that shows up in the output.

Reference: openspec/changes/valuation-model-v2/specs/valuation-weighting/spec.md
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Mapping, Optional, Tuple

from .frozen import FrozenValue, decimal, non_empty_text, optional_decimal
from .sector_profile import SectorValuationProfile

# Six places is enough to make a sum of three hundred weights exact to the
# published precision and coarse enough that the last digit is not a rounding
# artefact pretending to be precision.
WEIGHT_PRECISION = Decimal("0.000001")
SCORE_PRECISION = Decimal("0.000001")

# Below this a direction is not a direction: a score of 0.0001 says the signal
# was measured and came out dead level, which neither agrees nor disagrees.
NEUTRAL_SCORE = Decimal("0")

SCORE_COMPOSITE = "composite"
SCORE_UPSIDE = "upside"
SCORE_INSUFFICIENT = "insufficient_data"

# A confidence of 100 is only reachable with every applicable signal present and
# tight peers. Missing evidence therefore has to cost at least this much, or
# rounding would hand back 100 for a 0.996 that is not full coverage.
CONFIDENCE_CEILING_WITH_GAPS = 99


def _clamp(value: Decimal, low: Decimal, high: Decimal) -> Decimal:
    if value < low:
        return low
    if value > high:
        return high
    return value


class Contribution(FrozenValue):
    """One signal's full audit trail, from raw input to weighted contribution.

    Every number the composite was built from is here, so the aggregate can be
    audited without re-running the calculation. An unavailable signal is reported
    with ``available`` false and a reason rather than omitted, because a silently
    missing line is indistinguishable from one that scored zero.
    """

    def __init__(
        self,
        name: str,
        raw_value: Optional[Decimal],
        score: Optional[Decimal],
        base_weight: Decimal,
        available: bool,
        effective_weight: Decimal,
        weighted_contribution: Decimal,
        reason: str = "",
    ) -> None:
        if not isinstance(available, bool):
            raise TypeError(f"available must be a bool, not {type(available).__name__}")
        self._freeze(
            name=non_empty_text(name, "contribution name"),
            raw_value=optional_decimal(raw_value, "raw value"),
            score=optional_decimal(score, "normalised score"),
            base_weight=decimal(base_weight, "base weight"),
            available=available,
            effective_weight=decimal(effective_weight, "effective weight"),
            weighted_contribution=decimal(
                weighted_contribution, "weighted contribution"
            ),
            reason=reason,
        )

    @property
    def name(self) -> str:
        return self._name

    @property
    def raw_value(self) -> Optional[Decimal]:
        return self._raw_value

    @property
    def score(self) -> Optional[Decimal]:
        return self._score

    @property
    def base_weight(self) -> Decimal:
        return self._base_weight

    @property
    def available(self) -> bool:
        return self._available

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def effective_weight(self) -> Decimal:
        return self._effective_weight

    @property
    def weighted_contribution(self) -> Decimal:
        return self._weighted_contribution

    @property
    def reason(self) -> str:
        return self._reason

    @property
    def direction(self) -> int:
        """``+1`` favourable (undervalued), ``-1`` unfavourable, ``0`` neutral."""
        if not self._available or self._score is None:
            return 0
        if self._score > NEUTRAL_SCORE:
            return 1
        if self._score < NEUTRAL_SCORE:
            return -1
        return 0

    def __repr__(self) -> str:
        return (
            f"Contribution({self._name}, score={self._score}, "
            f"weight={self._effective_weight}, available={self._available})"
        )


class Composite(FrozenValue):
    """The weighted aggregate, the contributions behind it, and the coverage."""

    def __init__(
        self,
        score: Optional[Decimal],
        contributions: Tuple[Contribution, ...],
        data_coverage: Decimal,
    ) -> None:
        self._freeze(
            score=optional_decimal(score, "composite score"),
            contributions=tuple(contributions),
            data_coverage=decimal(data_coverage, "data coverage"),
        )

    @property
    def score(self) -> Optional[Decimal]:
        return self._score

    @property
    def contributions(self) -> Tuple[Contribution, ...]:
        return self._contributions

    @property
    def data_coverage(self) -> Decimal:
        return self._data_coverage

    @property
    def is_available(self) -> bool:
        return self._score is not None

    @property
    def available_contributions(self) -> Tuple[Contribution, ...]:
        return tuple(c for c in self._contributions if c.available)

    @property
    def skipped(self) -> Tuple[Contribution, ...]:
        return tuple(c for c in self._contributions if not c.available)

    def __repr__(self) -> str:
        return f"Composite(score={self._score}, coverage={self._data_coverage})"


def weight_signals(
    base_weights: Mapping[str, object],
    signals: Mapping[str, object],
) -> Composite:
    """Weight-normalise the available signals into one composite score.

    ``w_eff = w_base × availability_weight``, renormalised across the available
    signals so the effective weights sum to exactly one. A signal whose base
    weight is zero is *not applicable* to this sector, so it sits in neither the
    numerator nor the coverage denominator — a bank is not missing P/CF, and
    counting it as missing would put a permanent ceiling on bank confidence.
    """
    weights: dict = {}
    for name, weight in base_weights.items():
        non_empty_text(name, "signal weight key")
        parsed = decimal(weight, f"signal weight {name}")
        if parsed < 0:
            raise ValueError(f"signal weight {name} must be non-negative, got {parsed}")
        weights[name] = parsed

    applicable = [name for name, weight in weights.items() if weight > 0]
    applicable_total = sum((weights[name] for name in applicable), Decimal("0"))

    pending: list = []
    for name, weight in weights.items():
        signal = signals.get(name)
        if weight <= 0:
            pending.append(
                (
                    name,
                    _raw_value(signal),
                    None,
                    weight,
                    False,
                    f"{name} does not apply to this sector and carries no weight",
                )
            )
            continue
        score = _normalised_score(signal)
        available = score is not None
        reason = getattr(signal, "reason", "") or ""
        pending.append(
            (
                name,
                _raw_value(signal),
                score,
                weight,
                available,
                "" if available else (reason or f"{name} produced no score"),
            )
        )

    available_pending = [entry for entry in pending if entry[4]]
    available_total = sum((entry[3] for entry in available_pending), Decimal("0"))
    if not available_pending or available_total <= 0 or applicable_total <= 0:
        contributions = tuple(
            Contribution(
                name=name,
                raw_value=raw,
                score=None if not available else score,
                base_weight=weight,
                available=False,
                effective_weight=Decimal("0"),
                weighted_contribution=Decimal("0"),
                reason=reason or "no signal produced a score",
            )
            for name, raw, score, weight, available, reason in pending
        )
        return Composite(
            score=None,
            contributions=contributions,
            data_coverage=Decimal("0"),
        )

    coverage = (available_total / applicable_total).quantize(SCORE_PRECISION)

    # The largest contribution absorbs the rounding residual so the effective
    # weights sum to exactly one rather than to 0.999999. It is applied to the
    # biggest weight, where a sub-micro-unit shift is least visible.
    scaled = [entry[3] / available_total for entry in available_pending]
    quantised = [weight.quantize(WEIGHT_PRECISION) for weight in scaled]
    residual = Decimal("1") - sum(quantised, Decimal("0"))
    if residual:
        anchor = max(range(len(quantised)), key=lambda i: quantised[i])
        quantised[anchor] = quantised[anchor] + residual

    contributions: list = []
    exact_sum = Decimal("0")
    stored_sum = Decimal("0")
    for index, (name, raw, score, weight, _available, _reason) in enumerate(
        available_pending
    ):
        effective = quantised[index]
        weighted = (effective * score).quantize(SCORE_PRECISION)
        exact_sum += scaled[index] * score
        stored_sum += weighted
        contributions.append(
            Contribution(
                name=name,
                raw_value=raw,
                score=score,
                base_weight=weight,
                available=True,
                effective_weight=effective,
                weighted_contribution=weighted,
            )
        )

    # The composite is the sum of the stored contributions, so the audit trail
    # reproduces the published number rather than merely approximating it. The
    # one exception is an exact cancellation: signals that genuinely sum to zero
    # should read as zero, not as the 1e-6 that absorbing the residual into a
    # single weight leaves behind.
    composite_score = Decimal("0") if exact_sum == 0 else stored_sum
    composite_score = _clamp(composite_score, Decimal("-1"), Decimal("1"))
    skipped = tuple(
        Contribution(
            name=name,
            raw_value=raw,
            score=None,
            base_weight=weight,
            available=False,
            effective_weight=Decimal("0"),
            weighted_contribution=Decimal("0"),
            reason=reason,
        )
        for name, raw, _score, weight, _available, reason in pending
        if not _available
    )
    return Composite(
        score=composite_score,
        contributions=tuple(contributions) + skipped,
        data_coverage=coverage,
    )


def _raw_value(signal: object) -> Optional[Decimal]:
    """The number a signal was scored on, or ``None`` if it exposes none.

    Not every signal publishes a ``value``: leverage is scored on a debt-to-cap
    ratio and PEG on price per unit of growth, so those are read from the
    attribute that names what they were computed from. The reason string is the
    only consumer, and a contribution it cannot put a number to still gets
    described by its score.
    """
    for attribute in ("value", "ratio", "peg"):
        value = getattr(signal, attribute, None)
        if value is None:
            continue
        return optional_decimal(value, "signal raw value")
    return None


def _normalised_score(signal: object) -> Optional[Decimal]:
    """The signal's score, or ``None`` when it is unavailable.

    A signal with no score is not a signal scoring zero. The difference is the
    whole reason this module exists.
    """
    if signal is None:
        return None
    if not getattr(signal, "is_available", False):
        return None
    score = getattr(signal, "score", None)
    if score is None:
        return None
    parsed = decimal(score, "normalised score")
    return _clamp(parsed, Decimal("-1"), Decimal("1"))


class ScoreBands(FrozenValue):
    """The composite boundaries in force, published so the mapping is inspectable."""

    def __init__(self, undervalued: object, overvalued: object) -> None:
        low = decimal(undervalued, "undervalued band")
        high = decimal(overvalued, "overvalued band")
        if low <= high:
            raise ValueError(
                f"undervalued band {low} must exceed overvalued band {high}"
            )
        self._freeze(undervalued=low, overvalued=high)

    @property
    def undervalued(self) -> Decimal:
        return self._undervalued

    @property
    def overvalued(self) -> Decimal:
        return self._overvalued

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ScoreBands):
            return NotImplemented
        return (self._undervalued, self._overvalued) == (
            other._undervalued,
            other._overvalued,
        )

    def __hash__(self) -> int:
        return hash((self._undervalued, self._overvalued))

    def __repr__(self) -> str:
        return f"ScoreBands(undervalued={self._undervalued}, overvalued={self._overvalued})"


class ScoreOutcome(FrozenValue):
    """The banded verdict, which quantity it came from, and the bands used."""

    def __init__(self, score: object, basis: str, bands: ScoreBands) -> None:
        from .valuation_score import ValuationScore

        if not isinstance(score, ValuationScore):
            raise TypeError(f"score must be ValuationScore, got {type(score).__name__}")
        self._freeze(
            score=score,
            basis=non_empty_text(basis, "basis"),
            bands=bands,
        )

    @property
    def score(self) -> object:
        return self._score

    @property
    def basis(self) -> str:
        return self._basis

    @property
    def bands(self) -> ScoreBands:
        return self._bands

    def __repr__(self) -> str:
        return f"ScoreOutcome({self._score}, basis={self._basis})"


def map_to_score(
    composite_score: Optional[object],
    bands: ScoreBands,
    upside_pct: Optional[object] = None,
) -> ScoreOutcome:
    """Band the composite, falling back to the upside, then to no claim.

    When neither is available the verdict is ``FAIRLY_VALUED`` with basis
    ``insufficient_data``. That is the three-value enum's only non-directional
    member, and it is the intended reading: the enum keeps three values to
    preserve the API contract, so "we cannot tell" is expressed as the absence of
    a directional claim plus a stated reason, not as a fourth value.
    """
    from .valuation_score import ValuationScore

    if composite_score is not None:
        value = decimal(composite_score, "composite score")
        return ScoreOutcome(
            score=_band(value, bands), basis=SCORE_COMPOSITE, bands=bands
        )
    if upside_pct is not None:
        upside = decimal(upside_pct, "upside percentage")
        return ScoreOutcome(
            score=_band(upside, bands), basis=SCORE_UPSIDE, bands=bands
        )
    return ScoreOutcome(
        score=ValuationScore.FAIRLY_VALUED, basis=SCORE_INSUFFICIENT, bands=bands
    )


def _band(value: Decimal, bands: ScoreBands) -> object:
    from .valuation_score import ValuationScore

    if value >= bands.undervalued:
        return ValuationScore.UNDERVALUED
    if value <= bands.overvalued:
        return ValuationScore.OVERVALUED
    return ValuationScore.FAIRLY_VALUED


def bands_for(profile: SectorValuationProfile) -> ScoreBands:
    return ScoreBands(profile.undervalued_band, profile.overvalued_band)


def dispersion_ratio(median: object, interquartile_range: object) -> Decimal:
    """``IQR / median``, the share of a median that the peer spread accounts for.

    A percentile measured inside a group whose multiples span 6 to 90 is a much
    weaker statement than the same percentile in a group spanning 14 to 19, and
    this is the number that says so.
    """
    centre = decimal(median, "peer median")
    spread = decimal(interquartile_range, "peer interquartile range")
    if centre <= 0:
        return Decimal("0")
    return _clamp(spread / centre, Decimal("0"), Decimal("1"))


def confidence(
    data_coverage: object,
    contributions: Tuple[Contribution, ...],
    dispersion: object = Decimal("0"),
) -> int:
    """``coverage × agreement × (1 - IQR/peer_median)``, as an integer 0-100.

    The three terms answer three different questions: how much of the applicable
    evidence was actually there, how much of it pointed the same way, and how
    sharply the peer distribution pinned that direction down. Multiplying them
    means the weakest link is what survives, which is the intended behaviour.
    """
    coverage = decimal(data_coverage, "data coverage")
    tightness = Decimal("1") - _clamp(
        decimal(dispersion, "dispersion ratio"), Decimal("0"), Decimal("1")
    )
    raw = _clamp(coverage, Decimal("0"), Decimal("1")) * agreement(contributions) * tightness
    scaled = _clamp(raw * Decimal("100"), Decimal("0"), Decimal("100"))
    if coverage < 1:
        scaled = min(scaled, Decimal(CONFIDENCE_CEILING_WITH_GAPS))
    return int(scaled.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def agreement(contributions: Tuple[Contribution, ...]) -> Decimal:
    """The share of directional signals that point the way the composite does.

    Signals that measured dead level are excluded from both sides: they neither
    agree nor disagree, and counting them as agreement would let a model look
    unanimous by being imprecise.
    """
    directional = [c for c in contributions if c.available and c.direction != 0]
    if not directional:
        return Decimal("1")
    dominant = 1 if sum(c.direction for c in directional) > 0 else -1
    agreeing = sum(1 for c in directional if c.direction == dominant)
    return Decimal(agreeing) / Decimal(len(directional))
