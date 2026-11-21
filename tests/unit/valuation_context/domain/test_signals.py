"""Unit tests for relative multiple scoring: percentile and z-score.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from decimal import Decimal

import pytest

from src.valuation_context.domain.signals import (
    DEFAULT_MIN_PEERS,
    MultipleSignal,
    SignalDirection,
    interquartile_range,
    percentile_rank,
    population_stddev,
    quantile,
    sorted_decimals,
)

pytestmark = pytest.mark.spec("valuation-strategy")

# A peer distribution with a real spread, so every statistic is meaningful.
PEERS = sorted_decimals([10, 12, 15, 20, 25, 30])
PEER_MEDIAN = Decimal("17.5")

# The distribution the spec scenarios use, whose median is exactly 20.
PEERS_AROUND_20 = sorted_decimals([10, 14, 18, 22, 26, 30])


def pe_signal(value: object, peers=PEERS, **kwargs) -> MultipleSignal:
    return MultipleSignal(
        name="pe", value=Decimal(str(value)), peer_sample=peers, higher_is_better=False,
        **kwargs,
    )


class TestQuantiles:
    def test_median_of_an_even_sample_interpolates(self):
        """An interpolated median is what a benchmark of 13 is expected to mean."""
        assert quantile(PEERS, Decimal("0.5")) == PEER_MEDIAN

    def test_median_of_an_odd_sample_is_the_middle_value(self):
        assert quantile(sorted_decimals([1, 2, 3]), Decimal("0.5")) == Decimal("2")

    def test_quartiles_of_a_six_peer_sample(self):
        # position = 0.25 * 5 = 1.25 -> 12 + 0.25 * (15 - 12)
        assert quantile(PEERS, Decimal("0.25")) == Decimal("12.75")
        # position = 0.75 * 5 = 3.75 -> 20 + 0.75 * (25 - 20)
        assert quantile(PEERS, Decimal("0.75")) == Decimal("23.75")

    def test_interquartile_range(self):
        assert interquartile_range(PEERS) == Decimal("11")

    def test_single_observation_is_its_own_every_quantile(self):
        assert quantile(sorted_decimals([7]), Decimal("0.75")) == Decimal("7")

    def test_empty_sample_rejected(self):
        with pytest.raises(ValueError, match="empty"):
            quantile([], Decimal("0.5"))

    def test_fraction_outside_the_unit_interval_rejected(self):
        with pytest.raises(ValueError, match=r"\[0, 1\]"):
            quantile(PEERS, Decimal("1.5"))

    def test_non_numeric_fraction_rejected(self):
        with pytest.raises(TypeError):
            quantile(PEERS, "half")


class TestPopulationStddev:
    def test_matches_the_population_formula(self):
        mean = sum(PEERS, Decimal("0")) / Decimal(len(PEERS))
        variance = sum(
            ((value - mean) ** 2 for value in PEERS), Decimal("0")
        ) / Decimal(len(PEERS))
        assert population_stddev(PEERS) == variance.sqrt()
        assert mean == Decimal("112") / Decimal("6")

    def test_identical_observations_have_no_spread(self):
        assert population_stddev(sorted_decimals([4, 4, 4])) == Decimal("0")

    def test_empty_sample_has_no_spread(self):
        assert population_stddev([]) == Decimal("0")

    def test_two_observations(self):
        assert population_stddev(sorted_decimals([1, 3])) == Decimal("1")


class TestPercentileRank:
    def test_below_every_peer_is_zero(self):
        assert percentile_rank(PEERS, Decimal("5")) == Decimal("0")

    def test_above_every_peer_is_hundred(self):
        assert percentile_rank(PEERS, Decimal("99")) == Decimal("100")

    def test_exactly_on_the_median_is_fifty(self):
        assert percentile_rank(PEERS, PEER_MEDIAN) == Decimal("50")

    def test_a_value_on_a_tied_observation_takes_the_mid_rank(self):
        sample = sorted_decimals([10, 20, 20, 30])
        assert percentile_rank(sample, Decimal("20")) == Decimal("50")

    def test_interpolates_between_neighbours(self):
        # halfway between 15 and 20, i.e. rank position 2.5 of 0..5
        assert percentile_rank(PEERS, Decimal("17.5")) == Decimal("50")
        assert percentile_rank(PEERS, Decimal("15")) < Decimal("50")
        assert percentile_rank(PEERS, Decimal("20")) > Decimal("50")

    def test_degenerate_sample_is_neutral(self):
        assert percentile_rank(sorted_decimals([9, 9, 9]), Decimal("9")) == Decimal(
            "50"
        )

    def test_single_observation_is_neutral(self):
        assert percentile_rank(sorted_decimals([9]), Decimal("9")) == Decimal("50")


class TestMultipleSignalScenarios:
    """The scenarios named in the sector-benchmarking delta, one test each."""

    def test_cheap_multiple_relative_to_peers_scores_as_undervalued(self):
        """P/E 10 against a peer median of 20."""
        signal = pe_signal(10, peers=PEERS_AROUND_20)
        assert signal.peer_median == Decimal("20")
        assert signal.percentile < Decimal("50")
        assert signal.z_score < 0
        assert signal.direction is SignalDirection.UNDERVALUED

    def test_expensive_multiple_relative_to_peers_scores_as_overvalued(self):
        """P/E 35 against a peer median of 20."""
        signal = pe_signal(35, peers=PEERS_AROUND_20)
        assert signal.peer_median == Decimal("20")
        assert signal.percentile > Decimal("50")
        assert signal.z_score > 0
        assert signal.direction is SignalDirection.OVERVALUED

    def test_inversion_is_explicit_for_lower_is_better(self):
        signal = pe_signal(10)
        assert signal.higher_is_better is False
        assert signal.score > 0  # cheap is positive, not a penalty

    def test_higher_is_better_multiple_inverts_the_other_way(self):
        """A below-median yield is unattractive, where a below-median P/E is cheap."""
        low_yield = MultipleSignal(
            name="dividend_yield",
            value=Decimal("1.5"),
            peer_sample=PEERS,
            higher_is_better=True,
        )
        assert low_yield.higher_is_better is True
        assert low_yield.direction is SignalDirection.OVERVALUED
        assert low_yield.score < 0

    def test_higher_is_better_multiple_above_median_is_favourable(self):
        high_yield = MultipleSignal(
            name="dividend_yield",
            value=Decimal("35"),
            peer_sample=PEERS,
            higher_is_better=True,
        )
        assert high_yield.direction is SignalDirection.UNDERVALUED
        assert high_yield.score > 0

    def test_thin_peer_sample_yields_no_relative_score(self):
        signal = pe_signal(10, peers=sorted_decimals([10, 20, 25]))
        assert signal.is_available is False
        assert signal.percentile is None
        assert signal.z_score is None
        assert signal.direction is SignalDirection.UNAVAILABLE
        assert "below the minimum" in signal.reason
        assert signal.sample_size == 3

    def test_degenerate_peer_spread_does_not_divide_by_zero(self):
        """Every peer identical: z-score 0 and percentile 50 (decision D5)."""
        signal = pe_signal(20, peers=sorted_decimals([20, 20, 20, 20, 20, 20]))
        assert signal.peer_iqr == Decimal("0")
        assert signal.peer_stddev == Decimal("0")
        assert signal.z_score == Decimal("0")
        assert signal.percentile == Decimal("50")
        assert signal.direction is SignalDirection.NEUTRAL
        assert signal.is_available is True

    def test_score_is_bounded_and_oriented(self):
        assert pe_signal(1).score == Decimal("1")
        assert pe_signal(99).score == Decimal("-1")
        assert Decimal("-1") <= pe_signal(17).score <= Decimal("1")

    def test_min_peers_is_configurable(self):
        assert pe_signal(10, min_peers=3).is_available is True
        assert pe_signal(10, min_peers=7).is_available is False
        assert DEFAULT_MIN_PEERS == 6

    def test_exactly_min_peers_is_scored(self):
        assert pe_signal(10, min_peers=6).is_available is True

    def test_carries_the_published_distribution_statistics(self):
        signal = pe_signal(10)
        assert signal.sample_size == 6
        assert signal.peer_median == PEER_MEDIAN
        assert signal.peer_p25 == Decimal("12.75")
        assert signal.peer_p75 == Decimal("23.75")
        assert signal.peer_iqr == Decimal("11")

    def test_five_peer_sample_is_below_the_default_floor(self):
        assert pe_signal(10, peers=sorted_decimals([10, 12, 15, 20, 25])).is_available is False

    def test_higher_is_better_must_be_a_bool(self):
        with pytest.raises(TypeError, match="higher_is_better"):
            MultipleSignal(
                name="pe", value=Decimal("10"), peer_sample=PEERS, higher_is_better="no"
            )

    def test_non_numeric_values_rejected(self):
        with pytest.raises(TypeError):
            MultipleSignal(
                name="pe", value="cheap", peer_sample=PEERS, higher_is_better=False
            )

    def test_signal_is_immutable(self):
        signal = pe_signal(10)
        with pytest.raises(AttributeError, match="immutable"):
            signal.percentile = Decimal("50")
