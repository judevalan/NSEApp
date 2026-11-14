"""The human-readable reason, generated from the structured evidence.

This replaces a format string that emitted ``"P/E 12 (< 15) + P/B 0.8 (< 1)"``.
That string was a function of four hardcoded thresholds, so it described the
rules rather than the evidence, and it could not say which numbers were
comparisons and which were absolute. It also had nowhere to record a signal it
had no data for, which is how a missing P/CF came to look like a passing one.

The summary built here is required to be reproducible from the structured fields
alone. That constraint is the point: if a reader cannot reconstruct every number
in the sentence from ``contributions``, ``peer_percentiles``,
``method_weights`` and ``dcf_assumptions``, then one of those two is lying.

Length is capped at 500 characters, and the truncation is by omission of whole
clauses rather than mid-number, because a sentence ending in ``"P/E 1`` is worse
than one that simply says less.

Reference: openspec/changes/valuation-model-v2/specs/valuation-assessment/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from typing import Optional, Sequence

from .frozen import non_empty_text
from .valuation_assessment import REASON_MAX_LENGTH
from .valuation_score import ValuationScore
from .weighting import SCORE_INSUFFICIENT, SCORE_UPSIDE, Contribution

# Signal name -> how it is described to a reader. The mapping is a display
# concern, deliberately kept out of the scoring code, so renaming a signal in a
# profile does not silently change the vocabulary of the sentence.
SIGNAL_LABELS = {
    "pe_relative": "P/E",
    "pb_relative": "P/B",
    "pcf_relative": "P/CF",
    "fcf_yield": "FCF yield",
    "leverage": "debt/market cap",
    "justified_pe": "justified P/E",
    "peg": "PEG",
    "dividend_yield": "dividend yield",
    "quality": "return on equity",
}

INSUFFICIENT_REASON = (
    "insufficient data was available to judge direction: no signal produced a "
    "composite score and no intrinsic value could be computed"
)


def _percent(value: Decimal) -> str:
    return f"{value * 100:.1f}%"


def _percentile_text(value: Decimal) -> str:
    """A percentile on its own 0–100 scale.

    Distinct from ``_percent``, which renders a fraction. A percentile is
    already 50 for "the middle of the group", and multiplying it again reports a
    50th-percentile stock as being in the 5000th — the kind of error that only
    shows up if someone reads the sentence.
    """
    return f"{value:.1f}%"


def _plain(value: Decimal) -> str:
    """A Decimal at its own precision, without scientific notation."""
    normalised = value.normalize()
    if normalised == normalised.to_integral_value():
        return str(normalised.quantize(Decimal("1")))
    return str(normalised)


def describe_contribution(
    contribution: Contribution,
    peer_percentiles,
    benchmarks=None,
) -> str:
    """One clause for one signal, naming the basis it was scored against.

    A relative multiple is described against its peer distribution, because a
    percentile is a claim about comparables and a fixed threshold is a claim
    about all companies. Leverage is described as a ratio to market
    capitalisation against the sector norm, because an absolute rupee amount
    would make a large bank look over-levered and a small one look
    under-levered regardless of either one's balance sheet.

    Every branch here tolerates a missing number. A reason string is the last
    thing standing between a partial assessment and a raised exception, and a
    model that has already decided something should never fail to explain
    itself.
    """
    label = SIGNAL_LABELS.get(contribution.name, contribution.name)
    if not contribution.available:
        return f"{label} skipped: {contribution.reason}"
    if contribution.raw_value is None:
        score = _plain(contribution.score) if contribution.score is not None else "?"
        return f"{label} scored {score}"

    value = _plain(contribution.raw_value)
    score = _plain(contribution.score) if contribution.score is not None else "?"
    percentile = peer_percentiles.get(contribution.name)
    if percentile is not None:
        return (
            f"{label} {value} at the {_percentile_text(percentile.percentile)} "
            f"percentile of {percentile.sample_size} peers"
        )
    benchmark = (benchmarks or {}).get(contribution.name)
    if benchmark is not None:
        return f"{label} {value} vs sector norm {_plain(benchmark)} (score {score})"
    return f"{label} {value} (score {score})"


def build_reason(
    score: ValuationScore,
    composite_score: Optional[Decimal],
    contributions: Sequence[Contribution],
    peer_percentiles=None,
    sector: str = "",
    peer_sample_size: int = 0,
    intrinsic_value: Optional[Decimal] = None,
    intrinsic_low: Optional[Decimal] = None,
    intrinsic_high: Optional[Decimal] = None,
    upside_pct: Optional[Decimal] = None,
    method_weights=None,
    benchmarks=None,
    score_basis: str = "composite",
    unavailable_note: str = "",
) -> str:
    """Compose the summary, dropping whole clauses rather than truncating text.

    Order is by contribution weight so that what survives truncation is the
    evidence that mattered most, not the evidence that happened to be listed
    first.
    """
    if peer_percentiles is None:
        peer_percentiles = {}
    if score_basis == SCORE_INSUFFICIENT:
        return INSUFFICIENT_REASON

    parts: list = []
    if composite_score is not None:
        parts.append(
            f"composite {_plain(composite_score)} against a "
            f"{_describe_peers(sector, peer_sample_size)}"
        )
    else:
        parts.append("composite unavailable")
    if unavailable_note:
        # Ahead of the evidence, not behind it: this is the caveat that qualifies
        # everything after it, so it is the last thing truncation should cost.
        parts.append(unavailable_note)

    available = sorted(
        (c for c in contributions if c.available),
        key=lambda c: c.effective_weight,
        reverse=True,
    )
    skipped = [c for c in contributions if not c.available]

    for contribution in available:
        parts.append(describe_contribution(contribution, peer_percentiles, benchmarks))

    if intrinsic_value is not None:
        span = ""
        if intrinsic_low is not None and intrinsic_high is not None:
            span = f" (range {_plain(intrinsic_low)}-{_plain(intrinsic_high)})"
        upside = f", upside {_percent(upside_pct)}" if upside_pct is not None else ""
        parts.append(f"intrinsic value {_plain(intrinsic_value)}{span}{upside}")
    elif upside_pct is not None:
        parts.append(f"no intrinsic value, upside {_percent(upside_pct)}")

    if method_weights:
        applied = ", ".join(
            f"{name} {_plain(weight)}"
            for name, weight in method_weights.items()
        )
        parts.append(f"method weights {applied}")

    if skipped:
        parts.append(
            "skipped "
            + ", ".join(
                f"{SIGNAL_LABELS.get(c.name, c.name)} ({c.reason})"
                for c in skipped
            )
        )

    reason = "; ".join(parts)
    reason = _clamp_length(reason)
    if score_basis == SCORE_UPSIDE:
        reason = f"{reason} (composite unavailable, verdict banded on upside)"
    return non_empty_text(reason, "reason")


def _describe_peers(sector: str, peer_sample_size: int) -> str:
    if sector and peer_sample_size:
        return f"{sector} peer group of {peer_sample_size}"
    if peer_sample_size:
        return f"peer group of {peer_sample_size}"
    if sector:
        return f"{sector} peer group"
    return "sector peer group"


def _clamp_length(reason: str) -> str:
    """Trim whole clauses from the end until the reason fits.

    Never cuts mid-clause: a summary that stops in the middle of a number is
    worse than a shorter true one.
    """
    if len(reason) <= REASON_MAX_LENGTH:
        return reason
    parts = reason.split("; ")
    while parts and len("; ".join(parts)) > REASON_MAX_LENGTH:
        parts.pop()
    trimmed = "; ".join(parts)
    if not trimmed:
        return reason[:REASON_MAX_LENGTH]
    return trimmed
