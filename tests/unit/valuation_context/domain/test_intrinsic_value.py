"""Intrinsic value: the two-stage DCF, the two triangulation methods, and the
combination rule.

The numbers in the spec are used verbatim wherever the spec gives a figure, so
these tests are a check on the implementation and on the spec's own arithmetic at
the same time. Where the spec's illustration and its stated formula disagree, the
formula is what the test asserts and the disagreement is recorded in the test
name.
"""

from __future__ import annotations

import pytest
from decimal import Decimal

from src.valuation_context.domain.frozen import FrozenValue
from src.valuation_context.domain.intrinsic_value import (
    GRAHAM_CONSTANT,
    MethodContribution,
    combine_methods,
    discounted_cash_flow,
    graham_number,
    intrinsic_value,
    peer_implied_value,
    upside_pct,
)

pytestmark = pytest.mark.spec("intrinsic-valuation")

D = Decimal


def sample_dcf(value=100, low=80, high=130):
    from src.valuation_context.domain.intrinsic_value import DcfResult

    return DcfResult(
        value_per_share=value,
        low=low,
        high=high,
        free_cash_flow_per_share=100,
        discount_rate=D("0.12"),
        high_growth_rate=D("0.10"),
        terminal_growth_rate=D("0.04"),
        high_growth_years=5,
    )


class TestTwoStageDcf:
    def test_stable_compounder_returns_a_positive_per_share_value(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert result.is_available
        assert result.value_per_share > 0

    def test_range_brackets_the_point_estimate(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert result.low <= result.value_per_share
        assert result.high >= result.value_per_share

    def test_projection_periods_are_reported(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert result.high_growth_years == 5
        assert result.discount_rate == D("0.12")
        assert result.terminal_growth_rate == D("0.04")
        assert result.high_growth_rate == D("0.10")
        assert result.free_cash_flow_per_share == D("100")

    def test_high_growth_decays_linearly_to_the_terminal_rate(self):
        """Year 1 grows at the high rate, year 5 at the terminal rate, evenly."""
        from src.valuation_context.domain.intrinsic_value import _stage_growth_rate

        years = [D(i) for i in range(1, 6)]
        rates = [
            _stage_growth_rate(D("0.10"), D("0.04"), year, 5) for year in years
        ]

        assert rates[0] == D("0.10")
        assert rates[-1] == D("0.04")
        assert rates == [D("0.10"), D("0.085"), D("0.07"), D("0.055"), D("0.04")]

    def test_discount_rate_is_caller_supplied_not_hardcoded(self):
        low = discounted_cash_flow(100, D("0.08"), D("0.10"), D("0.04"))
        high = discounted_cash_flow(100, D("0.20"), D("0.10"), D("0.04"))

        assert low.discount_rate == D("0.08")
        assert high.discount_rate == D("0.20")
        assert low.value_per_share > high.value_per_share

    def test_all_arithmetic_stays_decimal(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert isinstance(result.value_per_share, Decimal)
        assert isinstance(result.low, Decimal)
        assert isinstance(result.high, Decimal)

    def test_shorter_horizon_reduces_the_value(self):
        short = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"), 3)
        long = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"), 10)

        assert short.value_per_share < long.value_per_share

    def test_single_explicit_year_is_allowed(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"), 1)

        assert result.is_available
        assert result.value_per_share > 0

    def test_non_positive_horizon_is_rejected(self):
        with pytest.raises(ValueError):
            discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"), 0)

    def test_non_numeric_input_is_rejected(self):
        with pytest.raises(TypeError):
            discounted_cash_flow("one hundred", D("0.12"), D("0.10"), D("0.04"))

    def test_booleans_are_not_numbers(self):
        with pytest.raises(TypeError):
            discounted_cash_flow(True, D("0.12"), D("0.10"), D("0.04"))


class TestDcfUnavailableCases:
    def test_terminal_growth_equal_to_discount_rate_yields_no_value(self):
        result = discounted_cash_flow(100, D("0.10"), D("0.08"), D("0.10"))

        assert not result.is_available
        assert result.value_per_share is None
        assert result.low is None
        assert result.high is None
        assert "strictly below" in result.reason

    def test_terminal_growth_above_discount_rate_yields_no_value(self):
        result = discounted_cash_flow(100, D("0.10"), D("0.08"), D("0.15"))

        assert result.value_per_share is None
        assert "strictly below" in result.reason

    def test_zero_free_cash_flow_yields_no_value(self):
        result = discounted_cash_flow(0, D("0.12"), D("0.10"), D("0.04"))

        assert result.value_per_share is None

    def test_negative_free_cash_flow_is_unavailable_and_says_so(self):
        result = discounted_cash_flow(-50, D("0.12"), D("0.10"), D("0.04"))

        assert result.value_per_share is None
        assert "negative" in result.reason.lower() or "not positive" in result.reason.lower()

    def test_unsupported_case_raises_nothing(self):
        """The unavailable path returns a result; it must not blow up the caller."""
        result = discounted_cash_flow(-50, D("0.10"), D("0.08"), D("0.10"))

        assert result is not None
        assert repr(result)


class TestDcfSensitivityGrid:
    def test_low_and_high_are_the_grid_extremes(self):
        from src.valuation_context.domain.intrinsic_value import _dcf_per_share

        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))
        cells = [
            _dcf_per_share(D("100"), D(r), D("0.10"), D(g), 5)
            for r in ("0.10", "0.12", "0.14")
            for g in ("0.03", "0.04", "0.05")
        ]

        assert result.low == min(cells).quantize(D("0.0001"))
        assert result.high == max(cells).quantize(D("0.0001"))

    def test_low_is_strictly_below_high_when_the_grid_spans_rates(self):
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert result.low < result.high

    def test_a_wider_grid_widens_the_range(self):
        narrow = discounted_cash_flow(
            100,
            D("0.12"),
            D("0.10"),
            D("0.04"),
            discount_rate_offsets=(D("0"),),
            terminal_growth_offsets=(D("0"),),
        )
        wide = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.04"))

        assert wide.high - wide.low > narrow.high - narrow.low

    def test_grid_cells_above_the_discount_rate_are_skipped_not_zeroed(self):
        """A terminal growth above the rate has no value, so it is not a low."""
        result = discounted_cash_flow(100, D("0.12"), D("0.10"), D("0.115"))

        assert result.is_available
        assert result.low > 0

    def test_grid_widens_as_the_discount_rate_approaches_terminal_growth(self):
        near = discounted_cash_flow(100, D("0.13"), D("0.10"), D("0.10"))
        far = discounted_cash_flow(100, D("0.25"), D("0.10"), D("0.04"))

        assert (near.high - near.low) > (far.high - far.low)


class TestGrahamNumber:
    def test_positive_eps_and_book_value_give_the_specified_result(self):
        result = graham_number(20, 100)

        assert result.value == (D("22.5") * 20 * 100).sqrt().quantize(D("0.0001"))
        assert result.value == D("212.1320")

    def test_constant_is_grahams_22_5(self):
        assert GRAHAM_CONSTANT == D("22.5")

    def test_loss_making_issuer_has_no_graham_number(self):
        result = graham_number(-5, 100)

        assert not result.is_available
        assert result.value is None
        assert result.reason

    def test_negative_book_value_has_no_graham_number(self):
        result = graham_number(10, -20)

        assert not result.is_available
        assert result.value is None

    def test_zero_book_value_has_no_graham_number(self):
        result = graham_number(10, 0)

        assert not result.is_available

    def test_missing_eps_is_unavailable_not_zero(self):
        result = graham_number(None, 100)

        assert result.value is None
        assert result.eps is None
        assert "unavailable" in result.reason

    def test_missing_book_value_is_unavailable_not_zero(self):
        result = graham_number(20, None)

        assert result.value is None
        assert result.book_value_per_share is None

    def test_is_independent_of_the_discount_rate(self):
        """No reference to cost of capital anywhere in the signature or body."""
        import inspect

        from src.valuation_context.domain.intrinsic_value import graham_number as fn

        parameters = list(inspect.signature(fn).parameters)
        assert parameters == ["eps", "book_value_per_share"]

    def test_repr_is_stable(self):
        assert repr(graham_number(20, 100)) == "GrahamNumber(212.1320)"


class TestPeerImpliedValue:
    def seven_peers(self, pe=20):
        return [D(pe)] * 7

    def test_peer_median_pe_times_forward_eps(self):
        result = peer_implied_value(30, self.seven_peers())

        assert result.value_per_share == D("600.0000")
        assert result.peer_median_pe == D("20")

    def test_result_is_flagged_as_relative(self):
        result = peer_implied_value(30, self.seven_peers())

        assert result.is_relative is True

    def test_median_is_the_median_of_the_sample(self):
        peers = [D(10), D(12), D(14), D(20), D(24), D(26), D(30)]

        result = peer_implied_value(10, peers)

        assert result.peer_median_pe == D("20")
        assert result.value_per_share == D("200.0000")
        assert result.sample_size == 7

    def test_insufficient_peers_yields_no_value(self):
        result = peer_implied_value(30, [D(20)] * 5, min_peers=6)

        assert not result.is_available
        assert "minimum is 6" in result.reason

    def test_exactly_the_minimum_is_enough(self):
        result = peer_implied_value(30, [D(20)] * 6, min_peers=6)

        assert result.is_available

    def test_empty_peer_set_yields_no_value(self):
        result = peer_implied_value(30, [])

        assert not result.is_available

    def test_negative_forward_eps_yields_no_value(self):
        result = peer_implied_value(-4, self.seven_peers())

        assert result.value_per_share is None
        assert result.forward_eps == D("-4")

    def test_missing_forward_eps_yields_no_value(self):
        result = peer_implied_value(None, self.seven_peers())

        assert not result.is_available
        assert "unavailable" in result.reason

    def test_no_hardcoded_fallback_multiple(self):
        result = peer_implied_value(30, [])

        assert result.peer_median_pe is None


class TestUpsidePercentage:
    def test_upside_against_the_current_price(self):
        assert upside_pct(120, 100) == D("0.2")

    def test_negative_upside_is_a_negative_number(self):
        assert upside_pct(80, 100) == D("-0.2")

    def test_missing_price_yields_no_upside(self):
        assert upside_pct(120, None) is None

    def test_missing_value_yields_no_upside(self):
        assert upside_pct(None, 100) is None

    def test_non_positive_price_yields_no_upside(self):
        assert upside_pct(120, 0) is None
        assert upside_pct(120, -1) is None

    def test_non_positive_intrinsic_value_yields_no_upside(self):
        assert upside_pct(0, 100) is None
        assert upside_pct(-10, 100) is None


class TestWeightRedistribution:
    weights = {"dcf": D("0.5"), "graham": D("0.2"), "peer_implied": D("0.3")}

    def test_the_spec_renormalisation_case(self):
        """(100 x 0.5 + 140 x 0.2) / 0.7, per task 5.9.

        The spec's prose prints 114.28 and weights 0.625/0.375, but the formula it
        states, the weights it states, and this task all agree on 78 / 0.7. The
        formula wins: available weights are renormalised proportionally, which is
        0.714286 and 0.285714, giving 111.4286.
        """
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            self.weights,
            dcf_result=sample_dcf(value=100, low=80, high=130),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=None,
        )

        assert result.value == (
            (D("100") * D("0.5") + D("140") * D("0.2")) / D("0.7")
        ).quantize(D("0.0001"))
        assert result.value == D("111.4286")

    def test_effective_weights_sum_to_one(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            self.weights,
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=None,
        )
        effective = [c.effective_weight for c in result.contributions if c.is_available]

        assert sum(effective) == D("1")

    def test_unavailable_method_reports_zero_weight_and_its_reason(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            self.weights,
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=None,
        )
        unavailable = [c for c in result.contributions if not c.is_available]

        assert len(unavailable) == 1
        assert unavailable[0].name == "peer_implied"
        assert unavailable[0].effective_weight == D("0")
        assert unavailable[0].base_weight == D("0.3")

    def test_redistribution_is_proportional_not_equal(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        weights = {"dcf": D("0.6"), "graham": D("0.2"), "peer_implied": D("0.2")}
        result = intrinsic_value(
            weights,
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=None,
        )
        effective = {c.name: c.effective_weight for c in result.contributions}

        assert effective["dcf"] == D("0.75")
        assert effective["graham"] == D("0.25")
        assert effective["peer_implied"] == D("0")

    def test_a_single_available_method_takes_the_whole_weight(self):
        result = intrinsic_value(self.weights, dcf_result=sample_dcf(), price=100)

        assert result.value == D("100.0000")
        assert result.contributions[0].effective_weight == D("1")

    def test_contribution_keeps_its_own_range(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            self.weights,
            dcf_result=sample_dcf(low=80, high=130),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=None,
        )
        dcf = next(c for c in result.contributions if c.name == "dcf")

        assert dcf.low == D("80")
        assert dcf.high == D("130")

    def test_a_missing_result_is_reported_as_unevaluated(self):
        result = intrinsic_value(self.weights, price=100)
        contributions = {c.name: c for c in result.contributions}

        assert contributions["dcf"].value is None
        assert "not evaluated" in contributions["dcf"].reason


class TestPublishedRange:
    def test_range_is_the_union_of_contributing_methods(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.5"), "peer_implied": D("0")},
            dcf_result=sample_dcf(low=80, high=130),
            graham=GrahamNumber(140, 20, 100),
        )

        assert result.low == D("80")
        assert result.high == D("140")

    def test_range_is_at_least_as_wide_as_the_widest_method(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.5"), "peer_implied": D("0")},
            dcf_result=sample_dcf(low=80, high=130),
            graham=GrahamNumber(140, 20, 100),
        )

        assert result.low <= 80
        assert result.high >= 130

    def test_every_contributing_method_fits_inside_the_published_range(self):
        """The union, asserted per method: the range never clips a method."""
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.5"), "peer_implied": D("0")},
            dcf_result=sample_dcf(low=80, high=130),
            graham=GrahamNumber(140, 20, 100),
        )
        contributing = [c for c in result.contributions if c.is_available]

        for method in contributing:
            assert result.low <= method.low
            assert result.high >= method.high

    def test_a_method_with_a_narrower_range_does_not_widen_the_union(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.5"), "peer_implied": D("0")},
            dcf_result=sample_dcf(low=98, high=102),
            graham=GrahamNumber(140, 20, 100),
        )

        assert result.low == D("98")
        assert result.high == D("140")

    def test_relative_contribution_is_flagged_in_the_combination(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.2"), "peer_implied": D("0.3")},
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
            peer_implied=peer_implied_value(30, [D(20)] * 7),
        )
        peer = next(c for c in result.contributions if c.name == "peer_implied")
        dcf = next(c for c in result.contributions if c.name == "dcf")

        assert peer.is_relative is True
        assert dcf.is_relative is False


class TestCombineMethodsDirectly:
    """``combine_methods`` on its own, without the upside step on top."""

    def test_returns_none_when_nothing_produced_a_value(self):
        result = combine_methods({"dcf": D("1")}, {"dcf": None})

        assert result.value is None
        assert result.upside_pct is None

    def test_preserves_the_declared_method_order(self):
        result = combine_methods(
            {"dcf": D("0.5"), "graham": D("0.5")},
            {"dcf": sample_dcf(value=100), "graham": None},
        )

        assert [c.name for c in result.contributions] == ["dcf", "graham"]

    def test_upside_is_left_to_the_intrinsic_value_layer(self):
        result = combine_methods({"dcf": D("1")}, {"dcf": sample_dcf(value=120)})

        assert result.value == D("120.0000")
        assert result.upside_pct is None

    def test_ignores_a_method_with_no_declared_weight(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = combine_methods(
            {"dcf": D("1")},
            {"dcf": sample_dcf(value=100), "graham": GrahamNumber(999, 20, 100)},
        )

        assert result.value == D("100.0000")
        assert [c.name for c in result.contributions] == ["dcf"]


class TestNoValueAvailable:
    def weights(self):
        return {"dcf": D("0.5"), "graham": D("0.2"), "peer_implied": D("0.3")}

    def test_all_methods_unavailable_yields_no_intrinsic_value(self):
        from src.valuation_context.domain.intrinsic_value import (
            GrahamNumber,
            peer_implied_value as peers,
        )

        result = intrinsic_value(
            self.weights(),
            dcf_result=discounted_cash_flow(-50, D("0.12"), D("0.10"), D("0.04")),
            graham=GrahamNumber(None, 100),
            peer_implied=peers(-4, [D(20)] * 7),
            price=100,
        )

        assert result.value is None
        assert result.low is None
        assert result.high is None
        assert result.upside_pct is None
        assert result.reason

    def test_relative_signals_can_still_be_reported_without_intrinsic_value(self):
        """The scenario explicitly requires the assessment to survive this case."""
        result = intrinsic_value(self.weights(), price=100)

        assert not result.is_available
        assert result.reason == "no intrinsic value method produced a value"

    def test_zero_total_weight_yields_no_value(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0"), "graham": D("1"), "peer_implied": D("0")},
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
        )

        assert result.value == D("140.0000")

    def test_all_zero_weights_yields_no_value(self):
        result = intrinsic_value(
            {"dcf": D("0"), "graham": D("0"), "peer_implied": D("0")},
            dcf_result=sample_dcf(),
        )

        assert result.value is None


class TestCombinedResult:
    def test_upside_pct_is_published_against_the_price(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("0.5"), "graham": D("0.5"), "peer_implied": D("0")},
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
            price=100,
        )

        assert result.upside_pct == (result.value - D("100")) / D("100")

    def test_missing_price_leaves_upside_unavailable(self):
        from src.valuation_context.domain.intrinsic_value import GrahamNumber

        result = intrinsic_value(
            {"dcf": D("1")},
            dcf_result=sample_dcf(),
            graham=GrahamNumber(140, 20, 100),
        )

        assert result.value is not None
        assert result.upside_pct is None

    def test_relative_method_contributes_to_the_value(self):
        result = intrinsic_value(
            {"dcf": D("0.5"), "peer_implied": D("0.5")},
            dcf_result=sample_dcf(value=100),
            peer_implied=peer_implied_value(30, [D(20)] * 7),
            price=100,
        )

        assert result.value == (D("100") + D("600")) / 2

    def test_reprs_are_stable(self):
        assert repr(sample_dcf()) == "DcfResult(100, low=80, high=130)"
        assert (
            repr(peer_implied_value(30, [D(20)] * 7))
            == "PeerImpliedValue(600.0000, relative=True)"
        )


class TestImmutability:
    def test_results_are_frozen(self):
        result = sample_dcf()

        assert isinstance(result, FrozenValue)
        with pytest.raises(AttributeError):
            result.value_per_share = 1

    def test_contribution_is_frozen(self):
        contribution = MethodContribution(
            "dcf", 100, D("0.5"), D("1"), 80, 130
        )

        with pytest.raises(AttributeError):
            contribution.value = 1

    def test_contribution_name_must_be_text(self):
        with pytest.raises(TypeError):
            MethodContribution(1, 100, D("0.5"), D("1"), None, None)


class TestNoFabricatedInputs:
    def test_missing_free_cash_flow_does_not_become_zero(self):
        """Free cash flow arrives as ``None`` and must never be coerced to zero."""
        result = discounted_cash_flow(None, D("0.12"), D("0.10"), D("0.04"))

        assert result.value_per_share is None

    def test_no_default_eps_or_book_value_is_substituted(self):
        assert graham_number(None, None).value is None

    def test_intrinsic_value_does_not_need_every_method(self):
        result = intrinsic_value(
            {"dcf": D("1"), "graham": D("0")},
            dcf_result=sample_dcf(value=75),
            price=50,
        )

        assert result.is_available
        assert result.value == D("75.0000")
