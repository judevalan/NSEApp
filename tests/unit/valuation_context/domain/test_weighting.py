"""Weighting: the composite, the renormalization, the bands, the confidence.

The scenarios use the spec's own figures. Where the spec's illustration and the
rule it states disagree, the rule is what is asserted and the test says so; the
weighting spec's missing-P/CF example is one of those, since its three quoted
effective weights (0.5714, 0.4285, 0.1428) sum to 1.1429 and cannot all be
weights in a set that is required to sum to one. With base weights P/E 0.4,
P/B 0.3, P/CF 0.2, leverage 0.1 and P/CF missing, the available total is 0.8 and
the effective weights are 0.5, 0.375 and 0.125.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.valuation_context.domain.valuation_score import ValuationScore
from src.valuation_context.domain.weighting import (
    SCORE_COMPOSITE,
    SCORE_INSUFFICIENT,
    SCORE_UPSIDE,
    Composite,
    Contribution,
    ScoreBands,
    agreement,
    confidence,
    dispersion_ratio,
    map_to_score,
    weight_signals,
)

pytestmark = pytest.mark.spec("valuation-weighting")

D = Decimal

BANDS = ScoreBands(D("0.30"), D("-0.30"))


class Signal:
    """A minimal stand-in for the domain signals, with their public shape."""

    def __init__(self, score, value=D("1"), available=True, reason="") -> None:
        self.score = score
        self.value = value
        self.is_available = available
        self.reason = reason


class Unavailable:
    value = None
    score = None
    is_available = False
    reason = "peer set carries no usable P/CF"


class TestCompositeScore:
    def test_equal_weights_with_opposing_scores_cancel(self):
        composite = weight_signals(
            {"a": D("1"), "b": D("1"), "c": D("1")},
            {"a": Signal(D("1")), "b": Signal(D("0")), "c": Signal(D("-1"))},
        )

        assert abs(composite.score) <= D("0.000001")
        for contribution in composite.contributions:
            assert abs(contribution.effective_weight - D(1) / D(3)) <= D("0.000001")

    def test_all_favourable_signals_reach_plus_one(self):
        composite = weight_signals(
            {"a": D("1"), "b": D("1")}, {"a": Signal(D("1")), "b": Signal(D("1"))}
        )

        assert composite.score == D("1")

    def test_all_unfavourable_signals_reach_minus_one(self):
        composite = weight_signals(
            {"a": D("1"), "b": D("1")}, {"a": Signal(D("-1")), "b": Signal(D("-1"))}
        )

        assert composite.score == D("-1")

    def test_score_stays_inside_the_closed_unit_interval(self):
        for score in (D("7"), D("-7")):
            composite = weight_signals({"a": D("1")}, {"a": Signal(score)})
            assert -D("1") <= composite.score <= D("1")

    def test_contributions_sum_to_the_composite(self):
        composite = weight_signals(
            {"pe": D("0.4"), "pb": D("0.3"), "lev": D("0.3")},
            {
                "pe": Signal(D("0.62"), D("12.4")),
                "pb": Signal(D("-0.2"), D("1.8")),
                "lev": Signal(D("-0.4"), D("0.31")),
            },
        )
        total = sum(
            (c.weighted_contribution for c in composite.contributions), D("0")
        )

        assert total == composite.score

    def test_a_heavy_signal_outweighs_two_light_ones(self):
        """The case a count-of-booleans model cannot express."""
        composite = weight_signals(
            {"heavy": D("0.8"), "light_a": D("0.1"), "light_b": D("0.1")},
            {
                "heavy": Signal(D("1")),
                "light_a": Signal(D("-1")),
                "light_b": Signal(D("-1")),
            },
        )

        assert composite.score > 0
        assert composite.score == D("0.6")

    def test_effective_weights_sum_to_exactly_one(self):
        composite = weight_signals(
            {"pe": D("0.4"), "pb": D("0.3"), "lev": D("0.1")},
            {
                "pe": Signal(D("0.5")),
                "pb": Signal(D("0.2")),
                "lev": Signal(D("-0.1")),
            },
        )

        total = sum(
            (c.effective_weight for c in composite.available_contributions), D("0")
        )

        assert total == D("1")


class TestMissingEvidenceIsRedistributed:
    WEIGHTS = {"pe": D("0.4"), "pb": D("0.3"), "pcf": D("0.2"), "lev": D("0.1")}

    def signals(self):
        return {
            "pe": Signal(D("0.4"), D("12")),
            "pb": Signal(D("0.1"), D("1.2")),
            "pcf": Unavailable(),
            "lev": Signal(D("-0.3"), D("0.2")),
        }

    def test_weights_are_renormalised_across_the_available_signals(self):
        composite = weight_signals(self.WEIGHTS, self.signals())
        weights = {
            c.name: c.effective_weight for c in composite.available_contributions
        }

        assert weights["pe"] == D("0.5")
        assert weights["pb"] == D("0.375")
        assert weights["lev"] == D("0.125")

    def test_unavailable_signal_is_reported_with_a_reason(self):
        composite = weight_signals(self.WEIGHTS, self.signals())
        pcf = next(c for c in composite.contributions if c.name == "pcf")

        assert pcf.available is False
        assert pcf.reason == Unavailable.reason
        assert pcf.effective_weight == D("0")
        assert pcf.weighted_contribution == D("0")

    def test_unavailable_signal_is_excluded_from_the_numerator(self):
        composite = weight_signals(self.WEIGHTS, self.signals())
        expected = D("0.5") * D("0.4") + D("0.375") * D("0.1") + D("0.125") * D("-0.3")

        assert composite.score == expected

    def test_missing_signal_is_not_counted_as_a_failure(self):
        """The other three signals are all favourable, so the composite is."""
        composite = weight_signals(self.WEIGHTS, self.signals())

        assert composite.score > 0

    def test_a_signal_with_no_result_at_all_is_reported(self):
        composite = weight_signals(self.WEIGHTS, {"pe": Signal(D("0.5"))})
        names = [c.name for c in composite.contributions]

        assert names == ["pe", "pb", "pcf", "lev"]
        assert all(not c.available for c in composite.contributions[1:])


class TestInapplicableSignals:
    def test_zero_weight_is_not_applicable_not_missing(self):
        """A bank does not use P/CF, so it is not penalised for lacking it."""
        composite = weight_signals(
            {"pe": D("0.5"), "pcf": D("0")},
            {"pe": Signal(D("0.4")), "pcf": Unavailable()},
        )
        pcf = next(c for c in composite.contributions if c.name == "pcf")

        assert pcf.available is False
        assert "does not apply to this sector" in pcf.reason
        assert composite.data_coverage == D("1")

    def test_coverage_ignores_inapplicable_weight(self):
        with_pcf = weight_signals(
            {"pe": D("0.5"), "pcf": D("0.5")},
            {"pe": Signal(D("0.4")), "pcf": Signal(D("0.1"))},
        )

        assert with_pcf.data_coverage == D("1")

    def test_data_coverage_is_the_available_share_of_applicable_weight(self):
        composite = weight_signals(
            {"pe": D("0.4"), "pb": D("0.3"), "pcf": D("0.2"), "lev": D("0.1")},
            {
                "pe": Signal(D("0.4")),
                "pb": Signal(D("0.1")),
                "pcf": Unavailable(),
                "lev": Signal(D("-0.3")),
            },
        )

        assert composite.data_coverage == D("0.8")

    def test_full_coverage_when_everything_is_available(self):
        composite = weight_signals(
            {"pe": D("0.5"), "pb": D("0.5")},
            {"pe": Signal(D("0.4")), "pb": Signal(D("0.1"))},
        )

        assert composite.data_coverage == D("1")


class TestNoSignalsAvailable:
    def test_every_signal_unavailable_yields_no_composite(self):
        composite = weight_signals({"pe": D("1")}, {"pe": Unavailable()})

        assert composite.score is None
        assert not composite.is_available
        assert composite.data_coverage == D("0")

    def test_no_signals_at_all_yields_no_composite(self):
        composite = weight_signals({"pe": D("1")}, {})

        assert composite.score is None

    def test_every_contribution_carries_a_reason(self):
        composite = weight_signals({"pe": D("1")}, {"pe": Unavailable()})

        assert all(c.reason for c in composite.contributions)

    def test_the_contributions_survive_so_relative_signals_remain_visible(self):
        composite = weight_signals(
            {"pe": D("0.5"), "pb": D("0.5")},
            {"pe": Unavailable(), "pb": Unavailable()},
        )

        assert len(composite.contributions) == 2


class TestScoreBands:
    def test_at_the_undervalued_boundary(self):
        outcome = map_to_score(D("0.30"), BANDS)

        assert outcome.score is ValuationScore.UNDERVALUED
        assert outcome.basis == SCORE_COMPOSITE

    def test_inside_the_neutral_band(self):
        outcome = map_to_score(D("0.05"), BANDS)

        assert outcome.score is ValuationScore.FAIRLY_VALUED

    def test_at_the_overvalued_boundary(self):
        outcome = map_to_score(D("-0.30"), BANDS)

        assert outcome.score is ValuationScore.OVERVALUED

    def test_bands_come_from_the_sector_profile(self):
        """0.35 is undervalued under the default bands and fair under wider ones."""
        strict = ScoreBands(D("0.30"), D("-0.30"))
        wide = ScoreBands(D("0.45"), D("-0.30"))

        assert map_to_score(D("0.35"), strict).score is ValuationScore.UNDERVALUED
        assert map_to_score(D("0.35"), wide).score is ValuationScore.FAIRLY_VALUED

    def test_bands_are_published_with_the_outcome(self):
        outcome = map_to_score(D("0.35"), BANDS)

        assert outcome.bands == BANDS
        assert outcome.bands.undervalued == D("0.30")
        assert outcome.bands.overvalued == D("-0.30")

    def test_bands_must_not_be_inverted(self):
        with pytest.raises(ValueError):
            ScoreBands(D("-0.3"), D("0.3"))

    def test_equal_bands_are_rejected(self):
        with pytest.raises(ValueError):
            ScoreBands(D("0.3"), D("0.3"))


class TestScoreFallback:
    def test_missing_composite_falls_back_to_the_upside_band(self):
        outcome = map_to_score(None, BANDS, D("0.40"))

        assert outcome.score is ValuationScore.UNDERVALUED
        assert outcome.basis == SCORE_UPSIDE

    def test_negative_upside_bands_as_overvalued(self):
        outcome = map_to_score(None, BANDS, D("-0.35"))

        assert outcome.score is ValuationScore.OVERVALUED

    def test_small_upside_is_fairly_valued(self):
        outcome = map_to_score(None, BANDS, D("0.05"))

        assert outcome.score is ValuationScore.FAIRLY_VALUED

    def test_neither_available_makes_no_directional_claim(self):
        outcome = map_to_score(None, BANDS, None)

        assert outcome.score is not ValuationScore.UNDERVALUED
        assert outcome.score is not ValuationScore.OVERVALUED
        assert outcome.basis == SCORE_INSUFFICIENT

    def test_the_composite_is_preferred_over_the_upside(self):
        outcome = map_to_score(D("0"), BANDS, D("0.9"))

        assert outcome.basis == SCORE_COMPOSITE
        assert outcome.score is ValuationScore.FAIRLY_VALUED


class TestAgreement:
    def available(self, *scores):
        return tuple(
            Contribution(
                name=f"s{index}",
                raw_value=D("1"),
                score=score,
                base_weight=D("0.25"),
                available=True,
                effective_weight=D("0.25"),
                weighted_contribution=D("0"),
            )
            for index, score in enumerate(scores)
        )

    def test_unanimous_favourable_evidence_fully_agrees(self):
        assert agreement(self.available(D("0.5"), D("0.2"), D("0.9"))) == D("1")

    def test_split_evidence_agrees_less(self):
        value = agreement(self.available(D("0.5"), D("-0.2"), D("0.9")))

        assert value == D(2) / D(3)

    def test_neutral_signals_do_not_count_either_way(self):
        assert agreement(self.available(D("0.5"), D("0"), D("0.9"))) == D("1")

    def test_no_directional_signals_agrees_by_default(self):
        assert agreement(self.available(D("0"))) == D("1")

    def test_unavailable_signals_are_excluded(self):
        contributions = self.available(D("0.5")) + (
            Contribution(
                "skipped",
                None,
                None,
                D("0.5"),
                False,
                D("0"),
                D("0"),
                "no data",
            ),
        )

        assert agreement(contributions) == D("1")


class TestDispersion:
    def test_zero_dispersion_is_a_full_term(self):
        assert D("1") - dispersion_ratio(D("20"), D("0")) == D("1")

    def test_dispersion_is_the_spread_over_the_median(self):
        assert dispersion_ratio(D("20"), D("6")) == D("0.3")

    def test_dispersion_is_clamped_to_one(self):
        assert dispersion_ratio(D("10"), D("40")) == D("1")

    def test_a_negative_median_does_not_divide_by_zero(self):
        assert dispersion_ratio(D("-10"), D("4")) == D("0")


class TestConfidence:
    def full_coverage(self, *scores):
        composite = weight_signals(
            {f"s{index}": D("0.25") for index in range(len(scores))},
            {f"s{index}": Signal(score) for index, score in enumerate(scores)},
        )
        return composite

    def test_full_coverage_tight_peers_and_agreement_yields_100(self):
        composite = self.full_coverage(D("0.5"), D("0.2"), D("0.9"), D("0.1"))

        assert confidence(composite.data_coverage, composite.contributions) == 100

    def test_missing_evidence_prevents_100(self):
        composite = weight_signals(
            {"pe": D("0.5"), "pb": D("0.5")},
            {"pe": Signal(D("0.5")), "pb": Unavailable()},
        )
        value = confidence(composite.data_coverage, composite.contributions)

        assert value < 100

    def test_wide_dispersion_reduces_confidence(self):
        composite = self.full_coverage(D("0.5"), D("0.2"), D("0.9"), D("0.1"))
        wide = confidence(composite.data_coverage, composite.contributions, D("0.6"))
        tight = confidence(composite.data_coverage, composite.contributions, D("0.1"))

        assert wide < tight

    def test_conflicting_evidence_reduces_confidence(self):
        agreeing = self.full_coverage(D("0.5"), D("0.2"), D("0.9"), D("0.1"))
        split = self.full_coverage(D("0.5"), D("-0.2"), D("0.9"), D("-0.1"))

        assert confidence(split.data_coverage, split.contributions) < confidence(
            agreeing.data_coverage, agreeing.contributions
        )

    def test_low_coverage_reduces_confidence(self):
        composite = self.full_coverage(D("0.5"), D("0.2"))

        assert confidence(D("0.55"), composite.contributions) < confidence(
            D("1"), composite.contributions
        )

    def test_fractional_confidence_is_rounded_to_nearest(self):
        composite = self.full_coverage(D("0.5"))

        assert confidence(D("0.666"), composite.contributions) == 67

    def test_confidence_is_an_integer_in_range(self):
        composite = self.full_coverage(D("0.5"), D("-0.5"))

        for coverage, dispersion in (
            (D("0"), D("0")),
            (D("0.5"), D("0.5")),
            (D("1"), D("0")),
            (D("2"), D("-1")),
        ):
            value = confidence(coverage, composite.contributions, dispersion)
            assert isinstance(value, int)
            assert 0 <= value <= 100

    def test_100_is_unreachable_while_coverage_is_short(self):
        composite = self.full_coverage(D("0.5"), D("0.5"))

        assert confidence(D("0.999"), composite.contributions) <= 99


class TestContributionRecord:
    def test_every_field_of_the_audit_trail_is_present(self):
        contribution = Contribution(
            "pe_relative",
            D("12.4"),
            D("0.62"),
            D("0.4"),
            True,
            D("0.5"),
            D("0.31"),
        )

        assert contribution.name == "pe_relative"
        assert contribution.raw_value == D("12.4")
        assert contribution.score == D("0.62")
        assert contribution.base_weight == D("0.4")
        assert contribution.available is True
        assert contribution.effective_weight == D("0.5")
        assert contribution.weighted_contribution == D("0.31")

    def test_direction_is_derived_from_the_score(self):
        def build(score):
            return Contribution("s", D("1"), score, D("1"), True, D("1"), D("0"))

        assert build(D("0.5")).direction == 1
        assert build(D("-0.5")).direction == -1
        assert build(D("0")).direction == 0

    def test_unavailable_contribution_has_no_direction(self):
        contribution = Contribution("s", None, None, D("1"), False, D("0"), D("0"), "no")

        assert contribution.direction == 0

    def test_availability_flag_must_be_a_bool(self):
        with pytest.raises(TypeError):
            Contribution("s", D("1"), D("1"), D("1"), 1, D("1"), D("0"))  # type: ignore[arg-type]

    def test_contributions_are_immutable(self):
        contribution = Contribution("s", D("1"), D("1"), D("1"), True, D("1"), D("0"))

        with pytest.raises(AttributeError):
            contribution.score = D("0")  # type: ignore[misc]

    def test_composite_is_immutable(self):
        composite = weight_signals({"a": D("1")}, {"a": Signal(D("0.5"))})

        with pytest.raises(AttributeError):
            composite.score = D("0")  # type: ignore[misc]

    def test_repr_mentions_the_signal(self):
        composite = weight_signals({"pe": D("1")}, {"pe": Signal(D("0.5"))})

        assert "pe" in repr(composite.contributions[0])


class TestInputValidation:
    def test_negative_weights_are_rejected(self):
        with pytest.raises(ValueError):
            weight_signals({"pe": D("-0.1")}, {"pe": Signal(D("0.5"))})

    def test_blank_signal_name_is_rejected(self):
        with pytest.raises(ValueError):
            weight_signals({"  ": D("1")}, {})

    def test_non_numeric_weight_is_rejected(self):
        with pytest.raises(TypeError):
            weight_signals({"pe": "half"}, {})

    def test_a_signal_claiming_unavailable_is_never_scored(self):
        composite = weight_signals(
            {"pe": D("1")},
            {"pe": Signal(D("0.9"), available=False, reason="no peer median")},
        )

        assert composite.score is None

    def test_composite_can_be_built_without_a_Composite_object(self):
        """``Composite`` is constructible for callers holding their own records."""
        composite = Composite(score=None, contributions=(), data_coverage=D("0"))

        assert not composite.is_available
        assert composite.skipped == ()
