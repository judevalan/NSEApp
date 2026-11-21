"""Unit tests for the growth adjustment: justified multiple, gate, PEG.

Reference: openspec/changes/valuation-model-v2/specs/growth-adjustment/spec.md
"""

from decimal import Decimal

import pytest

from src.valuation_context.domain.growth import (
    DENOMINATOR_REASON,
    NON_POSITIVE_EARNINGS_REASON,
    GrowthAdjustment,
    QualityGate,
    evaluate_quality_gate,
    implied_internal_growth,
    justified_pe,
)
from src.valuation_context.domain.signals import PegSignal, SignalDirection

pytestmark = pytest.mark.spec("growth-adjustment")


def compute(**overrides) -> GrowthAdjustment:
    """A profitable issuer that clears the quality gate, with any input varied."""
    kwargs = {
        "eps": 20,
        "growth_rate": 0.10,
        "cost_of_equity": 0.12,
        "payout_ratio": 0.4,
        "default_payout_ratio": 0.35,
        "sector_benchmark_pe": 18,
        "return_on_equity": 0.18,
        "total_debt": 0,
    }
    kwargs.update(overrides)
    return GrowthAdjustment.compute(**kwargs)


class TestJustifiedMultiple:
    def test_spec_scenario_high_growth_issuer(self):
        """ke 0.12, g 0.10, payout 0.4 -> 22, a positive premium over 18."""
        adjustment = compute()
        assert adjustment.justified_pe == Decimal("22")
        assert adjustment.growth_premium == Decimal("4")
        assert adjustment.growth_premium > 0

    def test_ke_at_or_below_growth_yields_no_justified_multiple(self):
        """ke == g is the boundary and is also unavailable, with no exception."""
        for cost_of_equity in (0.10, 0.09):
            adjustment = compute(growth_rate=0.10, cost_of_equity=cost_of_equity)
            assert adjustment.justified_pe is None
            assert adjustment.is_available is False
            assert adjustment.unjustified_reason == DENOMINATOR_REASON

    def test_the_unavailable_result_is_not_a_huge_number(self):
        """ke just above g gives a very large multiple; ke == g gives none."""
        assert justified_pe(0.4, 0.10, 0.1001) > Decimal("1000")
        assert justified_pe(0.4, 0.10, 0.10) is None

    def test_formula_is_payout_times_one_plus_g_over_ke_minus_g(self):
        assert justified_pe(0.4, 0.10, 0.12) == Decimal("0.4") * Decimal("1.10") / (
            Decimal("0.12") - Decimal("0.10")
        )

    def test_reported_alongside_the_sector_benchmark(self):
        adjustment = compute()
        assert adjustment.sector_benchmark_pe == Decimal("18")
        assert adjustment.justified_pe != adjustment.sector_benchmark_pe

    def test_non_numeric_input_rejected(self):
        with pytest.raises(TypeError, match="payout"):
            justified_pe("forty percent", 0.10, 0.12)


class TestPayoutDefaulting:
    def test_spec_scenario_missing_payout_uses_the_profile_default(self):
        """Default 0.35 with ke 0.12, g 0.10 -> 0.35 * 1.10 / 0.02 = 19.25."""
        adjustment = compute(payout_ratio=None, default_payout_ratio=0.35)
        assert adjustment.payout_ratio == Decimal("0.35")
        assert adjustment.justified_pe == Decimal("19.25")
        assert adjustment.payout_defaulted is True

    def test_the_defaulting_is_recorded(self):
        assert compute(payout_ratio=None).payout_defaulted is True
        assert compute(payout_ratio=0.4).payout_defaulted is False

    def test_reinvestment_rate_is_one_minus_payout(self):
        assert compute(payout_ratio=0.4).reinvestment_rate == Decimal("0.6")
        assert compute(payout_ratio=None, default_payout_ratio=0.35).reinvestment_rate == (
            Decimal("0.65")
        )


class TestGrowthConsistency:
    def test_spec_scenario_high_growth_with_high_payout_is_flagged(self):
        """g 0.20 and payout 0.9 -> reinvestment 0.1, which cannot fund 20%."""
        adjustment = compute(
            growth_rate=0.20,
            payout_ratio=0.9,
            return_on_equity=0.15,
            cost_of_equity=0.25,
        )
        assert adjustment.reinvestment_rate == Decimal("0.1")
        assert adjustment.implied_growth == Decimal("0.1") * Decimal("0.15")
        assert adjustment.growth_inconsistent is True

    def test_implied_internal_growth_formula(self):
        assert implied_internal_growth(0.9, 0.15) == Decimal("0.015")
        assert implied_internal_growth(0.4, 0.18) == Decimal("0.108")

    def test_consistent_growth_is_not_flagged(self):
        adjustment = compute(
            growth_rate=0.05, payout_ratio=0.4, return_on_equity=0.18
        )
        assert adjustment.implied_growth == Decimal("0.108")
        assert adjustment.growth_inconsistent is False

    def test_check_is_not_evaluated_without_return_on_equity(self):
        """No ROE means no verdict, which is different from a negative verdict."""
        adjustment = compute(payout_ratio=0.9, return_on_equity=None)
        assert adjustment.implied_growth is None
        assert adjustment.growth_inconsistent is None


class TestQualityGate:
    def test_spec_scenario_premium_granted_when_roic_exceeds_wacc(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.18,
            weight_averaged_cost_of_capital=0.11,
        )
        assert result.gate is QualityGate.GRANTED
        assert result.granted is True
        assert result.metric_used == "roic"

        adjustment = compute(
            return_on_invested_capital=0.18,
            weight_averaged_cost_of_capital=0.11,
        )
        assert adjustment.premium_capped is False
        assert adjustment.effective_pe == adjustment.justified_pe

    def test_spec_scenario_premium_capped_when_roic_does_not_exceed_wacc(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.08,
            weight_averaged_cost_of_capital=0.12,
        )
        assert result.gate is QualityGate.CAPPED
        assert "does not exceed" in result.reason

        adjustment = compute(
            return_on_invested_capital=0.08,
            weight_averaged_cost_of_capital=0.12,
        )
        assert adjustment.premium_capped is True
        assert adjustment.effective_pe == Decimal("18")
        assert adjustment.growth_premium == Decimal("4")

    def test_spec_scenario_missing_roic_caps_conservatively(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=None,
            return_on_equity=0.18,
            total_debt=500,
            weight_averaged_cost_of_capital=0.11,
        )
        assert result.gate is QualityGate.UNEVALUABLE
        assert "cannot be substituted" in result.reason

        adjustment = compute(
            return_on_invested_capital=None,
            return_on_equity=0.18,
            total_debt=500,
            weight_averaged_cost_of_capital=0.11,
        )
        assert adjustment.premium_capped is True
        assert adjustment.effective_pe == Decimal("18")

    def test_spec_scenario_roic_equal_to_wacc_earns_no_premium(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.11, weight_averaged_cost_of_capital=0.11
        )
        assert result.gate is QualityGate.CAPPED
        assert compute(
            return_on_invested_capital=0.11, weight_averaged_cost_of_capital=0.11
        ).premium_capped is True

    def test_roe_substitutes_for_roic_only_without_debt(self):
        """ROE and ROIC coincide for an unlevered issuer and only then."""
        debt_free = evaluate_quality_gate(
            return_on_equity=0.18, total_debt=0, cost_of_equity=0.12
        )
        assert debt_free.metric_used == "roe"
        assert debt_free.gate is QualityGate.GRANTED

        levered = evaluate_quality_gate(
            return_on_equity=0.18, total_debt=500, cost_of_equity=0.12
        )
        assert levered.metric_used == "none"
        assert levered.gate is QualityGate.UNEVALUABLE

    def test_roic_is_preferred_over_roe(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.10,
            return_on_equity=0.40,
            total_debt=0,
            cost_of_equity=0.12,
        )
        assert result.metric_used == "roic"
        assert result.gate is QualityGate.CAPPED

    def test_cost_of_equity_is_a_conservative_hurdle_without_a_wacc(self):
        """It is exact for a debt-free issuer and higher than WACC otherwise."""
        result = evaluate_quality_gate(
            return_on_invested_capital=0.13, total_debt=0, cost_of_equity=0.12
        )
        assert result.granted is True
        assert result.weight_averaged_cost_of_capital == Decimal("0.12")

    def test_no_hurdle_at_all_is_unevaluable(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.18, cost_of_equity=None
        )
        assert result.gate is QualityGate.UNEVALUABLE

    def test_the_capped_outcome_is_distinguishable_from_an_uncapped_one(self):
        capped = compute(return_on_invested_capital=0.08, weight_averaged_cost_of_capital=0.12)
        granted = compute(
            return_on_invested_capital=0.18, weight_averaged_cost_of_capital=0.11
        )
        assert capped.quality_gate.gate is not granted.quality_gate.gate
        assert capped.premium_capped != granted.premium_capped

    def test_a_cap_without_a_sector_benchmark_leaves_the_multiple_alone(self):
        adjustment = compute(
            return_on_invested_capital=0.08,
            weight_averaged_cost_of_capital=0.12,
            sector_benchmark_pe=None,
        )
        assert adjustment.premium_capped is False
        assert adjustment.effective_pe == adjustment.justified_pe

    def test_gate_result_is_immutable(self):
        result = evaluate_quality_gate(
            return_on_invested_capital=0.18, weight_averaged_cost_of_capital=0.11
        )
        with pytest.raises(AttributeError, match="immutable"):
            result.gate = QualityGate.CAPPED


class TestEarningsGuard:
    def test_spec_scenario_negative_eps_skips_growth_adjusted_multiples(self):
        adjustment = compute(eps=-5)
        assert adjustment.justified_pe is None
        assert adjustment.is_available is False
        assert adjustment.unjustified_reason == NON_POSITIVE_EARNINGS_REASON

    def test_spec_scenario_zero_eps_is_treated_like_negative(self):
        assert compute(eps=0).justified_pe is None
        assert compute(eps=0).unjustified_reason == NON_POSITIVE_EARNINGS_REASON

    def test_a_loss_making_issuer_still_gets_a_result_object(self):
        """Decision D9: the assessment proceeds on the signals that remain."""
        adjustment = compute(eps=-5)
        assert adjustment.cost_of_equity == Decimal("0.12")
        assert adjustment.quality_gate is not None
        assert adjustment.effective_pe is None

    def test_no_growth_premium_is_claimed_for_a_loss_maker(self):
        assert compute(eps=-5).growth_premium is None
        assert compute(eps=-5).premium_capped is False


class TestPegSignal:
    def test_spec_scenario_low_peg_is_favourable(self):
        """P/E 15 on 20% growth is a PEG of 0.75 against a 1.0 benchmark."""
        signal = PegSignal(pe_ratio=15, growth_rate=0.20, sector_benchmark=1.0)
        assert signal.peg == Decimal("0.75")
        assert signal.direction is SignalDirection.UNDERVALUED

    def test_spec_scenario_high_peg_is_unfavourable(self):
        """P/E 40 on 10% growth is a PEG of 4.0."""
        signal = PegSignal(pe_ratio=40, growth_rate=0.10, sector_benchmark=1.0)
        assert signal.peg == Decimal("4.0")
        assert signal.direction is SignalDirection.OVERVALUED

    def test_spec_scenario_negative_growth_yields_no_signal(self):
        signal = PegSignal(pe_ratio=20, growth_rate=-0.05, sector_benchmark=1.0)
        assert signal.is_available is False
        assert signal.direction is SignalDirection.UNAVAILABLE
        assert "not positive" in signal.reason

    def test_spec_scenario_zero_growth_is_neither_favourable_nor_unfavourable(self):
        signal = PegSignal(pe_ratio=20, growth_rate=0, sector_benchmark=1.0)
        assert signal.is_available is False
        assert signal.direction is SignalDirection.UNAVAILABLE

    def test_missing_inputs_yield_no_signal(self):
        assert PegSignal(None, 0.2, 1.0).is_available is False
        assert PegSignal(20, None, 1.0).is_available is False

    def test_non_positive_pe_yields_no_signal(self):
        assert PegSignal(0, 0.2, 1.0).is_available is False
        assert PegSignal(-5, 0.2, 1.0).is_available is False

    def test_peg_equal_to_the_benchmark_is_neutral(self):
        signal = PegSignal(pe_ratio=20, growth_rate=0.20, sector_benchmark=1.0)
        assert signal.peg == Decimal("1.0")
        assert signal.direction is SignalDirection.NEUTRAL

    def test_benchmark_must_be_positive(self):
        with pytest.raises(ValueError, match="PEG benchmark"):
            PegSignal(pe_ratio=20, growth_rate=0.2, sector_benchmark=0)

    def test_peg_is_reported_separately_from_the_justified_multiple(self):
        """Both price growth; summing them would count it twice."""
        adjustment = compute()
        peg = PegSignal(pe_ratio=18, growth_rate=0.10, sector_benchmark=1.0)
        assert adjustment.justified_pe is not None
        assert peg.peg is not None
        assert adjustment.__class__.__name__ != peg.__class__.__name__
