"""Unit tests for the leverage and PEG signals.

The absolute rupee debt threshold this replaces rated a INR 5,000 crore company
and a INR 5 lakh crore company with identical leverage as opposite risks,
because the threshold measured size and was read as risk (decision D6).

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from decimal import Decimal

import pytest

from src.valuation_context.domain.peer_group import PeerFundamentals
from src.valuation_context.domain.signals import (
    LeverageSignal,
    PegSignal,
    SignalDirection,
    peer_samples,
)

pytestmark = pytest.mark.spec("financial-metrics")


class TestLeverageScenarios:
    def test_identical_leverage_on_different_sized_companies_scores_identically(self):
        """Company A: 500/1000. Company B: 50,000/100,000. Both are 0.5."""
        small = LeverageSignal(total_debt=500, market_capitalisation=1000, sector_benchmark=0.6)
        large = LeverageSignal(
            total_debt=50_000, market_capitalisation=100_000, sector_benchmark=0.6
        )
        assert small.ratio == large.ratio == Decimal("0.5")
        assert small.score == large.score
        assert small.direction is large.direction

    def test_benchmark_comes_from_the_sector_profile(self):
        """A 0.4 ratio against a 0.6 sector norm is conservative."""
        signal = LeverageSignal(
            total_debt=400, market_capitalisation=1000, sector_benchmark=0.6
        )
        assert signal.ratio == Decimal("0.4")
        assert signal.sector_benchmark == Decimal("0.6")
        assert signal.direction is SignalDirection.UNDERVALUED

    def test_the_same_ratio_reads_differently_against_a_different_norm(self):
        """0.5 is conservative for a bank and aggressive for an industrial."""
        as_bank = LeverageSignal(
            total_debt=500, market_capitalisation=1000, sector_benchmark=0.6
        )
        as_industrial = LeverageSignal(
            total_debt=500, market_capitalisation=1000, sector_benchmark=0.35
        )
        assert as_bank.direction is SignalDirection.UNDERVALUED
        assert as_industrial.direction is SignalDirection.OVERVALUED

    def test_missing_market_capitalisation_yields_no_signal(self):
        signal = LeverageSignal(
            total_debt=500, market_capitalisation=None, sector_benchmark=0.6
        )
        assert signal.is_available is False
        assert signal.ratio is None
        assert signal.direction is SignalDirection.UNAVAILABLE
        assert "unavailable" in signal.reason

    def test_missing_debt_is_unavailable_not_zero(self):
        signal = LeverageSignal(
            total_debt=None, market_capitalisation=1000, sector_benchmark=0.6
        )
        assert signal.is_available is False

    def test_debt_free_issuer_is_maximally_favourable(self):
        signal = LeverageSignal(
            total_debt=0, market_capitalisation=1000, sector_benchmark=0.6
        )
        assert signal.ratio == Decimal("0")
        assert signal.score == Decimal("1")
        assert signal.direction is SignalDirection.UNDERVALUED

    def test_non_positive_market_capitalisation_is_unavailable(self):
        for capitalisation in (0, -1000):
            signal = LeverageSignal(
                total_debt=500,
                market_capitalisation=capitalisation,
                sector_benchmark=0.6,
            )
            assert signal.is_available is False
            assert "not positive" in signal.reason

    def test_ratio_equal_to_the_benchmark_is_neutral(self):
        signal = LeverageSignal(
            total_debt=600, market_capitalisation=1000, sector_benchmark=0.6
        )
        assert signal.ratio == signal.sector_benchmark
        assert signal.direction is SignalDirection.NEUTRAL
        assert signal.score == Decimal("0")

    def test_score_is_bounded(self):
        assert LeverageSignal(
            total_debt=10_000, market_capitalisation=1000, sector_benchmark=0.5
        ).score == Decimal("-1")

    def test_zero_benchmark_treats_any_leverage_as_unfavourable(self):
        debt_free = LeverageSignal(
            total_debt=0, market_capitalisation=1000, sector_benchmark=0
        )
        levered = LeverageSignal(
            total_debt=1, market_capitalisation=1000, sector_benchmark=0
        )
        assert debt_free.score == Decimal("0")
        assert levered.score == Decimal("-1")

    def test_negative_benchmark_rejected(self):
        with pytest.raises(ValueError, match="leverage benchmark"):
            LeverageSignal(total_debt=1, market_capitalisation=10, sector_benchmark=-1)

    def test_no_absolute_rupee_figure_is_consulted(self):
        """Debt alone cannot move the direction; the ratio must move with it."""
        tiny_low = LeverageSignal(
            total_debt=1, market_capitalisation=2, sector_benchmark=0.6
        )
        huge_low = LeverageSignal(
            total_debt=1_000_000, market_capitalisation=2_000_000, sector_benchmark=0.6
        )
        assert tiny_low.direction is huge_low.direction is SignalDirection.UNDERVALUED
        assert tiny_low.score == huge_low.score

    def test_signal_is_immutable(self):
        signal = LeverageSignal(
            total_debt=500, market_capitalisation=1000, sector_benchmark=0.6
        )
        with pytest.raises(AttributeError, match="immutable"):
            signal.ratio = Decimal("0")


class TestPeerSamples:
    def test_only_peers_carrying_the_multiple_are_included(self):
        peers = [
            PeerFundamentals(ticker_symbol="A", pe=10),
            PeerFundamentals(ticker_symbol="B", pe=None),
            PeerFundamentals(ticker_symbol="C", pe=20),
        ]
        assert peer_samples(peers, "pe") == (Decimal("10"), Decimal("20"))

    def test_an_absent_multiple_yields_no_sample(self):
        assert peer_samples([PeerFundamentals(ticker_symbol="A")], "pe") == ()

    def test_a_zero_multiple_is_kept(self):
        """Zero is a real reading; only ``None`` means unavailable."""
        assert peer_samples(
            [PeerFundamentals(ticker_symbol="A", dividend_yield=0)],
            "dividend_yield",
        ) == (Decimal("0"),)


class TestPegSignalAggregation:
    def test_peg_sits_alongside_the_other_signals(self):
        signals = {
            "pe": LeverageSignal(
                total_debt=1, market_capitalisation=10, sector_benchmark=0.6
            ),
            "peg": PegSignal(pe_ratio=15, growth_rate=0.20, sector_benchmark=1.0),
        }
        assert signals["pe"].is_available and signals["peg"].is_available
        assert signals["peg"].peg == Decimal("0.75")
        assert signals["pe"].direction is SignalDirection.UNDERVALUED
        assert signals["peg"].direction is SignalDirection.UNDERVALUED
