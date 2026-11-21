"""Unit tests for ValuationScore and the enriched ValuationAssessment.

The aggregate used to carry three fields: a score, a reason, and a confidence
derived from a count of passing booleans. It now carries the verdict plus every
number behind it, and these tests are mostly about the second half — that the
evidence is present, that it is ``None`` rather than zero when it is missing, and
that the reason can be rebuilt from it.

Reference: openspec/changes/valuation-model-v2/specs/valuation-assessment/spec.md
"""

import json
from decimal import Decimal

import pytest

from src.valuation_context.domain.valuation_assessment import (
    DcfAssumptions,
    PeerPercentile,
    ValuationAssessment,
)
from src.valuation_context.domain.valuation_reason import (
    INSUFFICIENT_REASON,
    build_reason,
)
from src.valuation_context.domain.valuation_score import ValuationScore
from src.valuation_context.domain.weighting import (
    SCORE_COMPOSITE,
    SCORE_INSUFFICIENT,
    SCORE_UPSIDE,
    ScoreBands,
    confidence,
    dispersion_ratio,
    weight_signals,
)

pytestmark = pytest.mark.spec("valuation-assessment")

D = Decimal

# ===========================================================================
# ValuationScore
# ===========================================================================


class TestValuationScore:
    """ValuationScore is a str Enum with three variants."""

    def test_undervalued_member_exists(self):
        assert ValuationScore.UNDERVALUED is not None

    def test_fairly_valued_member_exists(self):
        assert ValuationScore.FAIRLY_VALUED is not None

    def test_overvalued_member_exists(self):
        assert ValuationScore.OVERVALUED is not None

    def test_undervalued_string_value(self):
        assert ValuationScore.UNDERVALUED == "UNDERVALUED"
        assert str(ValuationScore.UNDERVALUED) == "UNDERVALUED"

    def test_fairly_valued_string_value(self):
        assert ValuationScore.FAIRLY_VALUED == "FAIRLY_VALUED"
        assert str(ValuationScore.FAIRLY_VALUED) == "FAIRLY_VALUED"

    def test_overvalued_string_value(self):
        assert ValuationScore.OVERVALUED == "OVERVALUED"
        assert str(ValuationScore.OVERVALUED) == "OVERVALUED"

    def test_is_str_subclass(self):
        assert isinstance(ValuationScore.UNDERVALUED, str)

    def test_all_three_members_present(self):
        members = {m.value for m in ValuationScore}
        assert members == {"UNDERVALUED", "FAIRLY_VALUED", "OVERVALUED"}

    def test_lookup_by_string_value(self):
        assert ValuationScore("UNDERVALUED") is ValuationScore.UNDERVALUED


# ===========================================================================
# Fixtures
# ===========================================================================


class Signal:
    def __init__(self, score, value=D("1"), available=True, reason=""):
        self.score = score
        self.value = value
        self.is_available = available
        self.reason = reason


class Unavailable:
    value = None
    score = None
    is_available = False
    reason = "peer set carries no usable P/CF"


BANDS = ScoreBands(D("0.30"), D("-0.30"))


@pytest.fixture()
def composite():
    """A four-signal composite with one unavailable signal."""
    return weight_signals(
        {
            "pe_relative": D("0.4"),
            "pb_relative": D("0.3"),
            "pcf_relative": D("0.2"),
            "leverage": D("0.1"),
        },
        {
            "pe_relative": Signal(D("0.62"), D("12.4")),
            "pb_relative": Signal(D("-0.2"), D("1.8")),
            "pcf_relative": Unavailable(),
            "leverage": Signal(D("-0.4"), D("0.31")),
        },
    )


@pytest.fixture()
def peer_percentiles():
    return {
        "pe_relative": PeerPercentile(D("0.18"), 8),
        "pb_relative": PeerPercentile(D("0.62"), 8),
    }


@pytest.fixture()
def assessment(composite, peer_percentiles):
    reason = build_reason(
        ValuationScore.FAIRLY_VALUED,
        composite.score,
        composite.contributions,
        peer_percentiles,
        sector="Finance",
        peer_sample_size=8,
        intrinsic_value=D("214.5"),
        intrinsic_low=D("180"),
        intrinsic_high=D("260"),
        upside_pct=D("0.12"),
        method_weights={"dcf": D("0.6"), "graham": D("0.4"), "peer_implied": D("0")},
        benchmarks={"leverage": D("0.6")},
    )
    return ValuationAssessment(
        score=ValuationScore.FAIRLY_VALUED,
        reason=reason,
        confidence=confidence(
            composite.data_coverage, composite.contributions, dispersion_ratio(D("22"), D("9"))
        ),
        intrinsic_value=D("214.5"),
        intrinsic_low=D("180"),
        intrinsic_high=D("260"),
        upside_pct=D("0.12"),
        composite_score=composite.score,
        contributions=composite.contributions,
        method_weights={"dcf": D("0.6"), "graham": D("0.4"), "peer_implied": D("0")},
        peer_percentiles=peer_percentiles,
        data_coverage=composite.data_coverage,
        dcf_assumptions=DcfAssumptions(D("0.11"), D("0.12"), D("0.04"), 5),
        undervalued_band=D("0.30"),
        overvalued_band=D("-0.30"),
        score_basis=SCORE_COMPOSITE,
        peer_sample_size=8,
    )


# ===========================================================================
# Construction and field access
# ===========================================================================


class TestValuationAssessmentConstruction:
    def test_minimal_construction_still_works(self):
        va = ValuationAssessment(
            score=ValuationScore.UNDERVALUED,
            reason="P/E is very low",
            confidence=75,
        )
        assert va.score is ValuationScore.UNDERVALUED
        assert va.reason == "P/E is very low"
        assert va.confidence == 75

    def test_every_evidence_field_is_present(self, assessment):
        assert assessment.intrinsic_value == D("214.5")
        assert assessment.intrinsic_low == D("180")
        assert assessment.intrinsic_high == D("260")
        assert assessment.upside_pct == D("0.12")
        assert assessment.composite_score is not None
        assert assessment.contributions
        assert assessment.method_weights
        assert assessment.peer_percentiles
        assert assessment.data_coverage is not None
        assert assessment.dcf_assumptions.is_available

    def test_bands_are_published_with_the_verdict(self, assessment):
        assert assessment.undervalued_band == D("0.30")
        assert assessment.overvalued_band == D("-0.30")
        assert assessment.bands == BANDS

    def test_score_basis_is_recorded(self, assessment):
        assert assessment.score_basis == SCORE_COMPOSITE

    def test_reason_is_stripped(self):
        va = ValuationAssessment(
            score=ValuationScore.UNDERVALUED,
            reason="  value stock  ",
            confidence=75,
        )
        assert va.reason == "value stock"

    def test_confidence_zero_is_valid(self):
        va = ValuationAssessment(
            score=ValuationScore.OVERVALUED,
            reason="All metrics failed",
            confidence=0,
        )
        assert va.confidence == 0

    def test_confidence_100_is_valid(self):
        va = ValuationAssessment(
            score=ValuationScore.UNDERVALUED,
            reason="All metrics passed",
            confidence=100,
        )
        assert va.confidence == 100

    def test_reason_exactly_500_chars_is_valid(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="x" * 500,
            confidence=50,
        )
        assert len(va.reason) == 500

    def test_all_score_variants_accepted(self):
        for score in ValuationScore:
            va = ValuationAssessment(score=score, reason="test reason", confidence=50)
            assert va.score is score

    def test_signal_helpers_expose_available_and_skipped(self, assessment):
        assert len(assessment.available_signals) == 3
        assert [c.name for c in assessment.skipped_signals] == ["pcf_relative"]

    def test_has_directional_evidence_reflects_the_basis(self, assessment):
        assert assessment.has_directional_evidence is True

        no_claim = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason=INSUFFICIENT_REASON,
            confidence=0,
            score_basis=SCORE_INSUFFICIENT,
        )
        assert no_claim.has_directional_evidence is False


# ===========================================================================
# Unavailable means None
# ===========================================================================


class TestUnavailableIsNeverZero:
    def test_no_method_produced_a_value(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="no intrinsic value method produced a value",
            confidence=0,
            score_basis=SCORE_INSUFFICIENT,
        )

        assert va.intrinsic_value is None
        assert va.intrinsic_low is None
        assert va.intrinsic_high is None
        assert va.upside_pct is None
        assert va.composite_score is None

    def test_none_fields_are_not_zero(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="nothing measurable",
            confidence=0,
        )

        for field in (
            va.intrinsic_value,
            va.intrinsic_low,
            va.intrinsic_high,
            va.upside_pct,
            va.composite_score,
            va.data_coverage,
        ):
            assert field is None
            assert field != 0

    def test_serialised_unavailable_numerics_are_null(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="nothing measurable",
            confidence=0,
        )
        payload = json.loads(json.dumps(va.as_dict(), default=str))

        for field in (
            "intrinsic_value",
            "intrinsic_low",
            "intrinsic_high",
            "upside_pct",
            "composite_score",
            "data_coverage",
        ):
            assert payload[field] is None

    def test_a_real_zero_composite_is_still_published(self):
        """A measured 0.0 is evidence; it must not be confused with absence."""
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="signals cancel",
            confidence=40,
            composite_score=D("0"),
        )

        assert va.composite_score == D("0")
        assert va.as_dict()["composite_score"] == 0

    def test_unavailable_contribution_reports_zero_weight_not_missing(self):
        """Zero is the applied weight, which is a fact, not an absence."""
        composite = weight_signals(
            {"pe": D("0.5"), "pcf": D("0.5")},
            {"pe": Signal(D("0.5")), "pcf": Unavailable()},
        )
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="partial",
            confidence=50,
            composite_score=composite.score,
            contributions=composite.contributions,
        )
        pcf = next(c for c in va.contributions if c.name == "pcf")

        assert pcf.available is False
        assert pcf.effective_weight == D("0")
        assert pcf.raw_value is None
        assert pcf.score is None


# ===========================================================================
# No directional claim without evidence
# ===========================================================================


class TestNoDirectionalClaim:
    def test_assessment_is_still_produced(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason=INSUFFICIENT_REASON,
            confidence=0,
            score_basis=SCORE_INSUFFICIENT,
        )

        assert va.score is ValuationScore.FAIRLY_VALUED

    def test_no_undervaluation_or_overvaluation_is_claimed(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason=INSUFFICIENT_REASON,
            confidence=0,
            score_basis=SCORE_INSUFFICIENT,
        )

        assert va.score is not ValuationScore.UNDERVALUED
        assert va.score is not ValuationScore.OVERVALUED

    def test_reason_states_insufficient_data(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason=INSUFFICIENT_REASON,
            confidence=0,
            score_basis=SCORE_INSUFFICIENT,
        )

        assert "insufficient data" in va.reason

    def test_upside_only_verdict_records_its_basis(self):
        va = ValuationAssessment(
            score=ValuationScore.UNDERVALUED,
            reason="no composite; upside 40.0%",
            confidence=30,
            upside_pct=D("0.40"),
            score_basis=SCORE_UPSIDE,
        )

        assert va.score_basis == SCORE_UPSIDE
        assert va.composite_score is None


# ===========================================================================
# The reason
# ===========================================================================


class TestReason:
    def test_reason_is_non_empty_and_within_the_limit(self, assessment):
        assert assessment.reason
        assert len(assessment.reason) <= 500

    def test_relative_multiples_are_described_against_peers(self, assessment):
        assert "percentile" in assessment.reason
        assert "8 peers" in assessment.reason

    def test_leverage_is_described_as_a_ratio_to_market_cap(self, assessment):
        assert "debt/market cap" in assessment.reason
        assert "sector norm" in assessment.reason

    def test_no_absolute_rupee_debt_threshold_appears(self, assessment):
        assert "INR" not in assessment.reason
        assert "crore" not in assessment.reason.lower()

    def test_the_intrinsic_value_is_named(self, assessment):
        assert "intrinsic value 214.5" in assessment.reason
        assert "upside 12.0%" in assessment.reason

    def test_the_sector_and_peer_group_are_named(self, assessment):
        assert "Finance peer group of 8" in assessment.reason

    def test_skipped_signals_are_named_with_their_reason(self, assessment):
        assert "skipped P/CF" in assessment.reason
        assert Unavailable.reason in assessment.reason

    def test_method_weights_are_reported_with_zero_for_the_unused(self, assessment):
        assert "peer_implied 0" in assessment.reason

    def test_reason_is_reproducible_from_the_structured_fields(
        self, assessment, composite, peer_percentiles
    ):
        rebuilt = build_reason(
            assessment.score,
            assessment.composite_score,
            assessment.contributions,
            assessment.peer_percentiles,
            sector="Finance",
            peer_sample_size=assessment.peer_sample_size,
            intrinsic_value=assessment.intrinsic_value,
            intrinsic_low=assessment.intrinsic_low,
            intrinsic_high=assessment.intrinsic_high,
            upside_pct=assessment.upside_pct,
            method_weights=assessment.method_weights,
            benchmarks={"leverage": D("0.6")},
        )

        assert rebuilt == assessment.reason

    def test_every_number_in_the_reason_comes_from_the_structured_fields(
        self, assessment
    ):
        """No threshold literals from the old reason format survive."""
        assert "(< " not in assessment.reason
        assert "threshold" not in assessment.reason

    def test_a_long_reason_is_trimmed_by_dropping_clauses(self):
        contributions = weight_signals(
            {f"s{index}": D("0.02") for index in range(40)},
            {
                f"s{index}": Signal(D("0.5"), D("123456.789"))
                for index in range(40)
            },
        ).contributions
        reason = build_reason(
            ValuationScore.FAIRLY_VALUED,
            D("0.5"),
            contributions,
            {},
            sector="Financial Services",
            peer_sample_size=40,
        )

        assert len(reason) <= 500
        assert not reason.endswith(",")

    def test_insufficient_basis_short_circuits_to_the_fixed_statement(self):
        reason = build_reason(
            ValuationScore.FAIRLY_VALUED,
            None,
            (),
            {},
            score_basis=SCORE_INSUFFICIENT,
        )

        assert reason == INSUFFICIENT_REASON


# ===========================================================================
# DCF assumptions
# ===========================================================================


class TestDcfAssumptions:
    def test_reports_the_assumptions_used(self, assessment):
        assumptions = assessment.dcf_assumptions

        assert assumptions.discount_rate == D("0.11")
        assert assumptions.high_growth_rate == D("0.12")
        assert assumptions.terminal_growth_rate == D("0.04")
        assert assumptions.projection_horizon == 5
        assert assumptions.is_available

    def test_no_dcf_reports_the_reason_rather_than_a_placeholder(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="no market environment",
            confidence=20,
        )

        assert not va.dcf_assumptions.is_available
        assert va.dcf_assumptions.discount_rate is None
        assert "no discount rate was available" in va.dcf_assumptions.reason

    def test_absent_carries_a_custom_reason(self):
        assumptions = DcfAssumptions.absent("cost of equity unavailable")

        assert assumptions.reason == "cost of equity unavailable"

    def test_horizon_must_be_positive(self):
        with pytest.raises(ValueError):
            DcfAssumptions(D("0.11"), D("0.12"), D("0.04"), 0)

    def test_absent_is_serialised_with_nulls(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="no dcf",
            confidence=10,
        )
        payload = va.as_dict()["dcf_assumptions"]

        assert payload["discount_rate"] is None
        assert payload["projection_horizon"] is None
        assert payload["reason"]

    def test_repr_makes_the_absence_visible(self):
        assert "none" in repr(DcfAssumptions.absent())


# ===========================================================================
# Peer percentiles
# ===========================================================================


class TestPeerPercentiles:
    def test_percentile_and_sample_size_are_carried_together(self, assessment):
        pe = assessment.peer_percentiles["pe_relative"]

        assert pe.percentile == D("0.18")
        assert pe.sample_size == 8

    def test_serialised_with_both_fields(self, assessment):
        payload = assessment.as_dict()["peer_percentiles"]["pe_relative"]

        assert payload["percentile"] == D("0.18")
        assert payload["sample_size"] == 8

    def test_a_raw_decimal_is_rejected(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="r",
                confidence=50,
                peer_percentiles={"pe": D("0.2")},
            )

    def test_negative_sample_size_is_rejected(self):
        with pytest.raises(ValueError):
            PeerPercentile(D("0.2"), -1)


# ===========================================================================
# Method weights
# ===========================================================================


class TestMethodWeights:
    def test_unavailable_method_reports_zero(self, assessment):
        assert assessment.method_weights["peer_implied"] == D("0")

    def test_available_methods_are_renormalised(self, assessment):
        total = sum(assessment.method_weights.values(), D("0"))

        assert total == D("1")

    def test_mapping_is_read_only(self, assessment):
        with pytest.raises(TypeError):
            assessment.method_weights["dcf"] = D("0.9")  # type: ignore[index]

    def test_absent_mapping_is_empty_not_a_default(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="r",
            confidence=50,
        )

        assert dict(va.method_weights) == {}


# ===========================================================================
# Validation
# ===========================================================================


class TestValuationAssessmentValidation:
    # --- reason ---

    def test_empty_reason_raises_value_error(self):
        with pytest.raises(ValueError, match="non-empty"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="", confidence=50
            )

    def test_whitespace_only_reason_raises_value_error(self):
        with pytest.raises(ValueError, match="non-empty"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="    ", confidence=50
            )

    def test_reason_501_chars_raises_value_error(self):
        with pytest.raises(ValueError, match="500"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="x" * 501, confidence=50
            )

    def test_reason_1000_chars_raises_value_error(self):
        with pytest.raises(ValueError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="a" * 1000, confidence=50
            )

    # --- confidence ---

    def test_confidence_negative_one_raises_value_error(self):
        with pytest.raises(ValueError, match="0-100"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="reason", confidence=-1
            )

    def test_confidence_101_raises_value_error(self):
        with pytest.raises(ValueError, match="0-100"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED, reason="reason", confidence=101
            )

    def test_confidence_float_raises_type_error(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="reason",
                confidence=75.5,  # type: ignore[arg-type]
            )

    def test_confidence_bool_raises_type_error(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.UNDERVALUED,
                reason="reason",
                confidence=True,  # type: ignore[arg-type]
            )

    def test_confidence_string_raises_type_error(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="reason",
                confidence="50",  # type: ignore[arg-type]
            )

    # --- score ---

    def test_invalid_score_type_raises_type_error(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score="UNDERVALUED", reason="reason", confidence=50  # type: ignore[arg-type]
            )

    def test_none_score_raises_type_error(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=None, reason="reason", confidence=50  # type: ignore[arg-type]
            )

    # --- new fields ---

    def test_bands_must_arrive_as_a_pair(self):
        with pytest.raises(ValueError, match="pair"):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="r",
                confidence=50,
                undervalued_band=D("0.3"),
            )

    def test_wrong_dcf_assumptions_type_is_rejected(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="r",
                confidence=50,
                dcf_assumptions=D("0.11"),
            )

    def test_negative_peer_sample_size_is_rejected(self):
        with pytest.raises(ValueError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="r",
                confidence=50,
                peer_sample_size=-1,
            )

    def test_non_numeric_intrinsic_value_is_rejected(self):
        with pytest.raises(TypeError):
            ValuationAssessment(
                score=ValuationScore.FAIRLY_VALUED,
                reason="r",
                confidence=50,
                intrinsic_value="two hundred",
            )

    def test_int_and_float_inputs_are_coerced_to_decimal(self):
        va = ValuationAssessment(
            score=ValuationScore.FAIRLY_VALUED,
            reason="r",
            confidence=50,
            intrinsic_value=200,
            composite_score=0.5,
        )

        assert va.intrinsic_value == D("200")
        assert isinstance(va.intrinsic_value, Decimal)
        assert va.composite_score == D("0.5")


# ===========================================================================
# Immutability
# ===========================================================================


class TestValuationAssessmentImmutability:
    @pytest.fixture()
    def value(self) -> ValuationAssessment:
        return ValuationAssessment(
            score=ValuationScore.UNDERVALUED,
            reason="Solid fundamentals",
            confidence=75,
            intrinsic_value=D("120"),
        )

    def test_cannot_mutate_score(self, value):
        with pytest.raises(AttributeError):
            value._score = ValuationScore.OVERVALUED  # type: ignore[misc]

    def test_cannot_mutate_reason(self, value):
        with pytest.raises(AttributeError):
            value._reason = "changed"  # type: ignore[misc]

    def test_cannot_mutate_confidence(self, value):
        with pytest.raises(AttributeError):
            value._confidence = 0  # type: ignore[misc]

    def test_cannot_mutate_intrinsic_value(self, value):
        with pytest.raises(AttributeError):
            value.intrinsic_value = D("1")  # type: ignore[misc]

    def test_cannot_mutate_composite_score(self, value):
        with pytest.raises(AttributeError):
            value.composite_score = D("1")  # type: ignore[misc]

    def test_cannot_add_arbitrary_attribute(self, value):
        with pytest.raises(AttributeError):
            value.extra = "oops"  # type: ignore[attr-defined]

    def test_contributions_tuple_cannot_be_replaced(self, value):
        with pytest.raises(AttributeError):
            value._contributions = ()  # type: ignore[misc]


# ===========================================================================
# Serialisation
# ===========================================================================


class TestSerialisation:
    def test_payload_carries_the_verdict_and_the_evidence(self, assessment):
        payload = assessment.as_dict()

        assert payload["score"] == "FAIRLY_VALUED"
        assert payload["confidence"] == assessment.confidence
        assert payload["composite_score"] == assessment.composite_score
        assert payload["data_coverage"] == assessment.data_coverage
        assert len(payload["contributions"]) == 4

    def test_payload_contributions_carry_every_audit_field(self, assessment):
        entry = assessment.as_dict()["contributions"][0]

        for field in (
            "name",
            "raw_value",
            "score",
            "base_weight",
            "available",
            "effective_weight",
            "weighted_contribution",
            "reason",
        ):
            assert field in entry

    def test_payload_is_json_serialisable(self, assessment):
        payload = json.dumps(assessment.as_dict(), default=str)

        assert json.loads(payload)["score"] == "FAIRLY_VALUED"

    def test_equality_uses_the_verdict(self, assessment):
        twin = ValuationAssessment(
            score=assessment.score,
            reason=assessment.reason,
            confidence=assessment.confidence,
            intrinsic_value=assessment.intrinsic_value,
            intrinsic_low=assessment.intrinsic_low,
            intrinsic_high=assessment.intrinsic_high,
            upside_pct=assessment.upside_pct,
            composite_score=assessment.composite_score,
        )

        assert twin == assessment

    def test_a_different_composite_is_a_different_assessment(self, assessment):
        twin = ValuationAssessment(
            score=assessment.score,
            reason=assessment.reason,
            confidence=assessment.confidence,
            intrinsic_value=assessment.intrinsic_value,
            upside_pct=assessment.upside_pct,
            composite_score=D("-0.5"),
        )

        assert twin != assessment

    def test_repr_and_str_are_readable(self, assessment):
        assert "ValuationAssessment" in repr(assessment)
        assert "FAIRLY_VALUED" in str(assessment)
