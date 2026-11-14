"""The enriched ValuationAssessment: a complete, auditable valuation judgment.

The aggregate carries the number a caller wants and every number behind it. The
distinction matters: ``reason`` is a summary for a reader, while
``contributions``, ``method_weights``, ``peer_percentiles``, ``data_coverage``
and ``dcf_assumptions`` are the evidence. The old model packed all of the
evidence into the sentence, which is why the sentence had to be generated and
why the response could not be checked without re-parsing prose.

Every numeric field is ``Decimal`` or ``None``, and ``None`` means unavailable.
Nothing is ever reported as ``0`` to stand for a missing input — the prior model
substituted ``Debt(0)`` for missing debt, and a zero in a financial response is
read as a measurement by everyone downstream.

Reference: openspec/changes/valuation-model-v2/specs/valuation-assessment/spec.md
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any, Dict, Mapping, Optional, Tuple

from .frozen import (
    FrozenValue,
    decimal,
    non_empty_text,
    optional_decimal,
)
from .valuation_score import ValuationScore
from .weighting import (
    SCORE_INSUFFICIENT,
    Contribution,
    ScoreBands,
)

REASON_MAX_LENGTH = 500

NO_DCF_REASON = "no discount rate was available, so no discounted cash flow was computed"


class PeerPercentile(FrozenValue):
    """Where a multiple sits in its peer distribution, and how big that group is.

    The sample size travels with the percentile because the same percentile in a
    group of six and a group of forty is not the same claim.
    """

    def __init__(self, percentile: object, sample_size: int) -> None:
        if not isinstance(sample_size, int) or isinstance(sample_size, bool):
            raise TypeError(
                f"sample_size must be an int, not {type(sample_size).__name__}"
            )
        if sample_size < 0:
            raise ValueError(f"sample_size must not be negative, got {sample_size}")
        self._freeze(
            percentile=decimal(percentile, "percentile"),
            sample_size=sample_size,
        )

    @property
    def percentile(self) -> Any:
        return self._percentile

    @property
    def sample_size(self) -> int:
        return self._sample_size

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PeerPercentile):
            return NotImplemented
        return (self._percentile, self._sample_size) == (
            other._percentile,
            other._sample_size,
        )

    def __hash__(self) -> int:
        return hash((self._percentile, self._sample_size))

    def __repr__(self) -> str:
        return f"PeerPercentile({self._percentile}%, n={self._sample_size})"


class DcfAssumptions(FrozenValue):
    """The assumptions a DCF was computed from, or the reason none was.

    Reported rather than inferred. A per-share value with no visible discount
    rate is a number a reader has to take on trust, which is the thing this
    whole change is trying to stop.
    """

    def __init__(
        self,
        discount_rate: Optional[object] = None,
        high_growth_rate: Optional[object] = None,
        terminal_growth_rate: Optional[object] = None,
        projection_horizon: Optional[int] = None,
        reason: str = NO_DCF_REASON,
    ) -> None:
        if projection_horizon is not None:
            if not isinstance(projection_horizon, int) or isinstance(
                projection_horizon, bool
            ):
                raise TypeError("projection_horizon must be an int")
            if projection_horizon <= 0:
                raise ValueError(
                    f"projection_horizon must be positive, got {projection_horizon}"
                )
        self._freeze(
            discount_rate=optional_decimal(discount_rate, "discount rate"),
            high_growth_rate=optional_decimal(high_growth_rate, "high growth rate"),
            terminal_growth_rate=optional_decimal(
                terminal_growth_rate, "terminal growth rate"
            ),
            projection_horizon=projection_horizon,
            reason=reason,
        )

    @classmethod
    def absent(cls, reason: str = NO_DCF_REASON) -> "DcfAssumptions":
        return cls(reason=non_empty_text(reason, "reason"))

    @property
    def discount_rate(self) -> Optional[Any]:
        return self._discount_rate

    @property
    def high_growth_rate(self) -> Optional[Any]:
        return self._high_growth_rate

    @property
    def terminal_growth_rate(self) -> Optional[Any]:
        return self._terminal_growth_rate

    @property
    def projection_horizon(self) -> Optional[int]:
        return self._projection_horizon

    @property
    def is_available(self) -> bool:
        return self._discount_rate is not None

    @property
    def reason(self) -> str:
        return self._reason

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DcfAssumptions):
            return NotImplemented
        return (
            self._discount_rate,
            self._high_growth_rate,
            self._terminal_growth_rate,
            self._projection_horizon,
        ) == (
            other._discount_rate,
            other._high_growth_rate,
            other._terminal_growth_rate,
            other._projection_horizon,
        )

    def __hash__(self) -> int:
        return hash(
            (
                self._discount_rate,
                self._high_growth_rate,
                self._terminal_growth_rate,
                self._projection_horizon,
            )
        )

    def __repr__(self) -> str:
        if not self.is_available:
            return "DcfAssumptions(none)"
        return (
            f"DcfAssumptions(discount_rate={self._discount_rate}, "
            f"terminal_growth={self._terminal_growth_rate}, "
            f"horizon={self._projection_horizon})"
        )


class ValuationAssessment:
    """Immutable aggregate representing a stock valuation judgment.

    Business rules:
    - score: one of UNDERVALUED, FAIRLY_VALUED, OVERVALUED
    - reason: non-empty, <= 500 chars, human-readable explanation
    - confidence: integer 0-100
    - intrinsic value, upside, composite: Decimal or ``None`` for unavailable
    - contributions, method weights, peer percentiles, coverage, DCF
      assumptions: the structured evidence behind the judgment
    - every attribute is read-only after construction

    ``score_basis`` records which quantity the verdict was banded from, so a
    reader can tell a composite-backed verdict from an upside-only one from a
    verdict that made no directional claim at all.
    """

    def __init__(
        self,
        score: ValuationScore,
        reason: str,
        confidence: int,
        intrinsic_value: Optional[object] = None,
        intrinsic_low: Optional[object] = None,
        intrinsic_high: Optional[object] = None,
        upside_pct: Optional[object] = None,
        composite_score: Optional[object] = None,
        contributions: Tuple[Contribution, ...] = (),
        method_weights: Optional[Mapping[str, object]] = None,
        peer_percentiles: Optional[Mapping[str, object]] = None,
        data_coverage: Optional[object] = None,
        dcf_assumptions: Optional[DcfAssumptions] = None,
        undervalued_band: Optional[object] = None,
        overvalued_band: Optional[object] = None,
        score_basis: str = "composite",
        peer_sample_size: int = 0,
        metrics: Optional[object] = None,
    ) -> None:
        self._validate_inputs(score, reason, confidence)

        if (undervalued_band is None) != (overvalued_band is None):
            raise ValueError("undervalued_band and overvalued_band come as a pair")
        bands: Optional[ScoreBands] = (
            None
            if undervalued_band is None
            else ScoreBands(undervalued_band, overvalued_band)
        )
        if dcf_assumptions is not None and not isinstance(
            dcf_assumptions, DcfAssumptions
        ):
            raise TypeError(
                f"dcf_assumptions must be DcfAssumptions, "
                f"got {type(dcf_assumptions).__name__}"
            )
        if not isinstance(peer_sample_size, int) or isinstance(
            peer_sample_size, bool
        ):
            raise TypeError(
                f"peer_sample_size must be an int, got {type(peer_sample_size).__name__}"
            )
        if peer_sample_size < 0:
            raise ValueError(f"peer_sample_size must not be negative, got {peer_sample_size}")

        self._score = score
        self._reason = reason.strip()
        self._confidence = confidence
        self._intrinsic_value = optional_decimal(intrinsic_value, "intrinsic value")
        self._intrinsic_low = optional_decimal(intrinsic_low, "intrinsic low")
        self._intrinsic_high = optional_decimal(intrinsic_high, "intrinsic high")
        self._upside_pct = optional_decimal(upside_pct, "upside percentage")
        self._composite_score = optional_decimal(composite_score, "composite score")
        self._contributions = tuple(contributions)
        self._method_weights = _method_weights(method_weights)
        self._peer_percentiles = _peer_percentiles(peer_percentiles)
        self._data_coverage = (
            None
            if data_coverage is None
            else decimal(data_coverage, "data coverage")
        )
        self._dcf_assumptions = dcf_assumptions or DcfAssumptions.absent()
        self._bands = bands
        self._score_basis = non_empty_text(score_basis, "score basis")
        self._peer_sample_size = peer_sample_size
        self._metrics = metrics
        self._frozen = True

    @staticmethod
    def _validate_inputs(score: object, reason: object, confidence: object) -> None:
        if not isinstance(score, ValuationScore):
            raise TypeError(f"score must be ValuationScore, got {type(score).__name__}")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("reason must be a non-empty string")
        if len(reason) > REASON_MAX_LENGTH:
            raise ValueError(
                f"reason must not exceed {REASON_MAX_LENGTH} characters, "
                f"got {len(reason)}"
            )
        if not isinstance(confidence, int) or isinstance(confidence, bool):
            raise TypeError(f"confidence must be int, got {type(confidence).__name__}")
        if confidence < 0 or confidence > 100:
            raise ValueError(f"confidence must be 0-100, got {confidence}")

    def __setattr__(self, name, value):
        if getattr(self, "_frozen", False):
            raise AttributeError("ValuationAssessment is immutable")
        object.__setattr__(self, name, value)

    @property
    def score(self) -> ValuationScore:
        return self._score

    @property
    def reason(self) -> str:
        return self._reason

    @property
    def confidence(self) -> int:
        return self._confidence

    @property
    def intrinsic_value(self) -> Optional[Any]:
        return self._intrinsic_value

    @property
    def intrinsic_low(self) -> Optional[Any]:
        return self._intrinsic_low

    @property
    def intrinsic_high(self) -> Optional[Any]:
        return self._intrinsic_high

    @property
    def upside_pct(self) -> Optional[Any]:
        return self._upside_pct

    @property
    def composite_score(self) -> Optional[Any]:
        return self._composite_score

    @property
    def contributions(self) -> Tuple[Contribution, ...]:
        return self._contributions

    @property
    def method_weights(self) -> Mapping[str, Any]:
        return self._method_weights

    @property
    def peer_percentiles(self) -> Mapping[str, PeerPercentile]:
        return self._peer_percentiles

    @property
    def data_coverage(self) -> Optional[Any]:
        return self._data_coverage

    @property
    def dcf_assumptions(self) -> DcfAssumptions:
        return self._dcf_assumptions

    @property
    def bands(self) -> Optional[ScoreBands]:
        return self._bands

    @property
    def undervalued_band(self) -> Optional[Any]:
        return self._bands.undervalued if self._bands else None

    @property
    def overvalued_band(self) -> Optional[Any]:
        return self._bands.overvalued if self._bands else None

    @property
    def score_basis(self) -> str:
        return self._score_basis

    @property
    def peer_sample_size(self) -> int:
        return self._peer_sample_size

    @property
    def metrics(self):
        """Financial metrics snapshot that was assessed."""
        return self._metrics

    @property
    def available_signals(self) -> Tuple[Contribution, ...]:
        return tuple(c for c in self._contributions if c.available)

    @property
    def skipped_signals(self) -> Tuple[Contribution, ...]:
        return tuple(c for c in self._contributions if not c.available)

    @property
    def has_directional_evidence(self) -> bool:
        return self._score_basis != SCORE_INSUFFICIENT

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ValuationAssessment):
            return NotImplemented
        return (
            self._score,
            self._reason,
            self._confidence,
            self._intrinsic_value,
            self._upside_pct,
            self._composite_score,
        ) == (
            other._score,
            other._reason,
            other._confidence,
            other._intrinsic_value,
            other._upside_pct,
            other._composite_score,
        )

    def __hash__(self) -> int:
        return hash((self._score, self._reason, self._confidence))

    def as_dict(self) -> Dict[str, Any]:
        """A JSON-ready view, with ``None`` for every unavailable numeric.

        Deliberately not a rendering convenience: this is the shape the API layer
        serialises, so it is where "never send 0 for missing" is actually
        enforced.
        """
        return {
            "score": self._score.value,
            "reason": self._reason,
            "confidence": self._confidence,
            "intrinsic_value": self._intrinsic_value,
            "intrinsic_low": self._intrinsic_low,
            "intrinsic_high": self._intrinsic_high,
            "upside_pct": self._upside_pct,
            "composite_score": self._composite_score,
            "score_basis": self._score_basis,
            "data_coverage": self._data_coverage,
            "undervalued_band": self.undervalued_band,
            "overvalued_band": self.overvalued_band,
            "peer_sample_size": self._peer_sample_size,
            "method_weights": dict(self._method_weights),
            "peer_percentiles": {
                name: {
                    "percentile": entry.percentile,
                    "sample_size": entry.sample_size,
                }
                for name, entry in self._peer_percentiles.items()
            },
            "dcf_assumptions": {
                "discount_rate": self._dcf_assumptions.discount_rate,
                "high_growth_rate": self._dcf_assumptions.high_growth_rate,
                "terminal_growth_rate": self._dcf_assumptions.terminal_growth_rate,
                "projection_horizon": self._dcf_assumptions.projection_horizon,
                "reason": self._dcf_assumptions.reason,
            },
            "contributions": [
                {
                    "name": c.name,
                    "raw_value": c.raw_value,
                    "score": c.score,
                    "base_weight": c.base_weight,
                    "available": c.available,
                    "effective_weight": c.effective_weight,
                    "weighted_contribution": c.weighted_contribution,
                    "reason": c.reason,
                }
                for c in self._contributions
            ],
        }

    def __repr__(self):
        return (
            f"ValuationAssessment(score={self._score}, "
            f"confidence={self._confidence}, reason='{self._reason[:40]}...')"
        )

    def __str__(self) -> str:
        return (
            f"{self._score.value} (confidence: {self._confidence}%)\n"
            f"Reason: {self._reason}"
        )


def _method_weights(weights: Optional[Mapping[str, object]]) -> Mapping[str, Any]:
    """Read-only ``method name -> weight actually applied``.

    A method that produced no value reports ``0`` here, which is a real applied
    weight and not a missing one — the redistribution happened, and this is the
    record of it.
    """
    if not weights:
        return MappingProxyType({})
    parsed: Dict[str, Any] = {}
    for name, weight in weights.items():
        non_empty_text(name, "method weight key")
        parsed[name] = decimal(weight, f"method weight {name}")
    return MappingProxyType(parsed)


def _peer_percentiles(
    percentiles: Optional[Mapping[str, object]]
) -> Mapping[str, PeerPercentile]:
    if not percentiles:
        return MappingProxyType({})
    parsed: Dict[str, PeerPercentile] = {}
    for name, entry in percentiles.items():
        non_empty_text(name, "peer percentile key")
        if isinstance(entry, PeerPercentile):
            parsed[name] = entry
        else:
            raise TypeError(
                f"peer_percentiles[{name!r}] must be a PeerPercentile, "
                f"got {type(entry).__name__}"
            )
    return MappingProxyType(parsed)
