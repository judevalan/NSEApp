"""Unit tests for sector valuation profiles.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from datetime import date
from decimal import Decimal

import pytest

from src.valuation_context.domain.sector_profile import (
    BENCHMARK_PB,
    BENCHMARK_PE,
    METHOD_DCF,
    SIGNAL_FCF_YIELD,
    SIGNAL_PCF,
    SIGNAL_PE,
    BenchmarkMultiple,
    SectorValuationProfile,
)
from src.valuation_context.infrastructure.sector_profile_registry import (
    DEFAULT_PROFILE,
    FINANCIAL_SERVICES_PROFILE,
)

pytestmark = pytest.mark.spec("sector-benchmarking")


def make_profile(**overrides) -> SectorValuationProfile:
    """A valid profile, with any field overridable for a focused test."""
    kwargs = {
        "sector": "Technology",
        "benchmarks": {BENCHMARK_PE: BenchmarkMultiple(median=24, p25=18, p75=32)},
        "expected_growth": 0.12,
        "cost_of_equity_adjustment": 0.0,
        "signal_weights": {SIGNAL_PE: 0.6, SIGNAL_PCF: 0.4},
        "method_weights": {METHOD_DCF: 0.6, "graham": 0.4},
        "leverage_benchmark": 0.3,
        "peg_benchmark": 1.0,
        "default_payout_ratio": 0.35,
        "undervalued_band": 0.25,
        "overvalued_band": -0.25,
        "required_applicable_signals": (SIGNAL_PE, SIGNAL_PCF),
        "source": "test fixture",
        "as_of": date(2026, 9, 27),
    }
    kwargs.update(overrides)
    return SectorValuationProfile(**kwargs)


class TestBenchmarkMultiple:
    def test_median_must_be_positive(self):
        with pytest.raises(ValueError, match="positive"):
            BenchmarkMultiple(median=0)
        with pytest.raises(ValueError, match="positive"):
            BenchmarkMultiple(median=-4)

    def test_missing_quartiles_default_to_median(self):
        benchmark = BenchmarkMultiple(median=12)
        assert benchmark.p25 == Decimal("12")
        assert benchmark.p75 == Decimal("12")
        assert benchmark.iqr == Decimal("0")

    def test_iqr_is_the_spread(self):
        benchmark = BenchmarkMultiple(median=12, p25=9, p75=18)
        assert benchmark.iqr == Decimal("9")

    def test_inverted_quartiles_rejected(self):
        with pytest.raises(ValueError, match="exceeds"):
            BenchmarkMultiple(median=12, p25=20, p75=10)

    def test_is_immutable(self):
        benchmark = BenchmarkMultiple(median=12)
        with pytest.raises(AttributeError):
            benchmark.median = Decimal("99")

    def test_equality_and_hash(self):
        assert BenchmarkMultiple(12, 9, 18) == BenchmarkMultiple(12, 9, 18)
        assert BenchmarkMultiple(12, 9, 18) != BenchmarkMultiple(12, 9, 19)
        assert len({BenchmarkMultiple(12), BenchmarkMultiple(12)}) == 1


class TestSectorValuationProfileValidation:
    def test_valid_profile_exposes_its_configuration(self):
        profile = make_profile()
        assert profile.sector == "Technology"
        assert profile.key == "technology"
        assert profile.benchmark(BENCHMARK_PE).median == Decimal("24")
        assert profile.expected_growth == Decimal("0.12")
        assert profile.source == "test fixture"
        assert profile.as_of == date(2026, 9, 27)

    def test_sector_must_be_non_empty(self):
        with pytest.raises(ValueError, match="non-empty"):
            make_profile(sector="   ")

    def test_benchmarks_must_be_a_non_empty_mapping(self):
        with pytest.raises(ValueError, match="non-empty"):
            make_profile(benchmarks={})

    def test_benchmarks_must_be_benchmark_multiples(self):
        with pytest.raises(TypeError, match="BenchmarkMultiple"):
            make_profile(benchmarks={BENCHMARK_PE: Decimal("20")})

    def test_source_must_be_non_empty(self):
        with pytest.raises(ValueError, match="non-empty"):
            make_profile(source="")

    def test_as_of_must_be_a_date(self):
        with pytest.raises(TypeError, match="as_of"):
            make_profile(as_of="2026-09-27")

    def test_min_peers_floor_is_enforced(self):
        with pytest.raises(ValueError, match="at least 2"):
            make_profile(min_peers=1)
        with pytest.raises(TypeError, match="min_peers"):
            make_profile(min_peers=6.5)

    def test_bands_must_be_ordered_and_inside_the_composite_range(self):
        with pytest.raises(ValueError, match="undervalued_band must lie"):
            make_profile(undervalued_band=1.2, overvalued_band=-0.9)
        with pytest.raises(ValueError, match="overvalued_band must lie"):
            make_profile(undervalued_band=0.25, overvalued_band=1.5)
        with pytest.raises(ValueError, match="must exceed"):
            make_profile(undervalued_band=0.1, overvalued_band=0.4)

    def test_required_signals_must_carry_weight(self):
        with pytest.raises(ValueError, match="no signal weight"):
            make_profile(required_applicable_signals=(SIGNAL_PE, "unweighted"))

    def test_negative_weights_rejected(self):
        with pytest.raises(ValueError, match="non-negative"):
            make_profile(signal_weights={SIGNAL_PE: 1.5, SIGNAL_PCF: -0.5})

    def test_weights_mapping_is_read_only(self):
        profile = make_profile()
        with pytest.raises(TypeError):
            profile.signal_weights[SIGNAL_PE] = Decimal("0.9")
        with pytest.raises(TypeError):
            profile.benchmarks[BENCHMARK_PE] = BenchmarkMultiple(median=1)

    def test_unknown_signal_weight_is_zero(self):
        profile = make_profile()
        assert profile.signal_weight("not_a_signal") == Decimal("0")
        assert profile.is_applicable("not_a_signal") is False

    def test_zero_weight_signal_is_not_applicable(self):
        profile = make_profile(signal_weights={SIGNAL_PE: 1.0, SIGNAL_PCF: 0.0})
        assert profile.is_applicable(SIGNAL_PE) is True
        assert profile.is_applicable(SIGNAL_PCF) is False

    def test_profile_is_immutable(self):
        profile = make_profile()
        with pytest.raises(AttributeError, match="immutable"):
            profile.sector = "Energy"
        with pytest.raises(AttributeError, match="immutable"):
            profile.expected_growth = Decimal("0.5")


class TestSeededProfiles:
    """Task 2.9: both seeded profiles' validation and immutability."""

    def test_default_profile_carries_generic_multiples(self):
        assert DEFAULT_PROFILE.sector == "DEFAULT"
        assert DEFAULT_PROFILE.benchmark(BENCHMARK_PE).median > 0
        assert DEFAULT_PROFILE.benchmark(BENCHMARK_PB).median > 0
        assert DEFAULT_PROFILE.signal_weight(SIGNAL_PE) > 0
        assert DEFAULT_PROFILE.leverage_benchmark > 0
        assert DEFAULT_PROFILE.min_peers >= 6
        assert DEFAULT_PROFILE.source
        assert isinstance(DEFAULT_PROFILE.as_of, date)

    def test_default_profile_weights_sum_to_one(self):
        assert sum(DEFAULT_PROFILE.signal_weights.values()) == Decimal("1")
        assert sum(DEFAULT_PROFILE.method_weights.values()) == Decimal("1")

    def test_financial_profile_excludes_cash_flow_signals(self):
        """Task 2.8: P/CF and free-cash-flow signals are out for a bank."""
        assert FINANCIAL_SERVICES_PROFILE.is_applicable(SIGNAL_PCF) is False
        assert FINANCIAL_SERVICES_PROFILE.is_applicable(SIGNAL_FCF_YIELD) is False
        required = FINANCIAL_SERVICES_PROFILE.required_applicable_signals
        assert SIGNAL_PCF not in required
        assert SIGNAL_FCF_YIELD not in required
        # And it is a policy decision, not an omission: the multiples and
        # weights exist and are zeroed.
        assert FINANCIAL_SERVICES_PROFILE.signal_weight(SIGNAL_PCF) == Decimal("0")
        assert FINANCIAL_SERVICES_PROFILE.benchmark("pcf") is None

    def test_financial_profile_weights_out_the_dcf(self):
        """Task 2.8: free cash flow is not a bank cash flow."""
        assert FINANCIAL_SERVICES_PROFILE.method_weight(METHOD_DCF) == Decimal("0")
        assert (
            sum(FINANCIAL_SERVICES_PROFILE.method_weights.values()) == Decimal("1")
        )

    def test_financial_profile_leverage_benchmark_is_balance_sheet_scale(self):
        """Task 2.8: bank leverage is the business model, not a risk flag."""
        assert FINANCIAL_SERVICES_PROFILE.leverage_benchmark > (
            DEFAULT_PROFILE.leverage_benchmark
        )
        assert FINANCIAL_SERVICES_PROFILE.leverage_benchmark > 0.5

    def test_financial_profile_cross_checks_pb_against_roe(self):
        """Task 2.8: P/B is only interpretable next to ROE for a financial."""
        assert FINANCIAL_SERVICES_PROFILE.pb_roe_cross_check is True
        assert DEFAULT_PROFILE.pb_roe_cross_check is False
        assert (
            FINANCIAL_SERVICES_PROFILE.signal_weight("quality")
            > Decimal("0")
        )

    def test_financial_profile_bands_are_wider_than_generic(self):
        """Bank multiples cluster, so a narrow band would over-read noise."""
        assert (
            FINANCIAL_SERVICES_PROFILE.undervalued_band
            > DEFAULT_PROFILE.undervalued_band
        )

    def test_both_profiles_are_immutable(self):
        for profile in (DEFAULT_PROFILE, FINANCIAL_SERVICES_PROFILE):
            with pytest.raises(AttributeError, match="immutable"):
                profile.expected_growth = Decimal("0.5")
            with pytest.raises(AttributeError, match="immutable"):
                profile.sector = "Other"

    def test_both_profiles_record_provenance(self):
        for profile in (DEFAULT_PROFILE, FINANCIAL_SERVICES_PROFILE):
            assert profile.source
            assert isinstance(profile.as_of, date)
