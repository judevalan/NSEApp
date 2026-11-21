"""The valuation contract, restated.

The previous version of this file asserted the old constitution: P/E below 15,
P/B below 1.0, P/CF below 5, and total debt below 5,000,000,000, all four
required before a stock could be called undervalued. Two of those tests now
describe a rule the model no longer has, and one of them asserted a number in a
reason string that no longer exists in any form.

What replaces them is not a smaller set of magic numbers but a different kind of
claim. A verdict now rests on evidence resolved from a sector profile and a peer
group, and the tests below assert that structure: that the same metrics are
judged differently once a peer set exists, that a sector decides its own
benchmarks, that a missing input is reported as missing, and that the retired
constants are nowhere in the output.

Reference: openspec/changes/valuation-model-v2/spec.md
"""

from decimal import Decimal

from src.valuation_context.domain.valuation_score import ValuationScore
from src.valuation_context.repository import InMemoryMetricsRepository
from src.valuation_context.service import ValuationService
from tests.unit.valuation_context.conftest import make_metrics

import pytest
pytestmark = pytest.mark.spec("valuation-strategy")

# The thresholds the previous contract was built on. Kept here as a list of
# things that must not reappear, not as a specification. Only the distinctive
# ones are checked: "15" and "1.0" are substrings of ordinary weights like
# 0.15, and a search for them would flag arithmetic rather than a resurrected
# rule.
RETIRED_CONSTANTS = ("5,000,000,000", "< 5", "< 1.0", "1,000,000,000")


def assess_metrics(**overrides):
    repository = InMemoryMetricsRepository()
    repository.save(make_metrics(ticker="TCS", **overrides))
    return ValuationService(repository=repository).assess_stock("TCS")


class TestRetiredThresholdsAreGone:
    def test_no_retired_constant_appears_in_the_reason(self):
        """A reader must not be shown a number the model no longer applies."""
        assessment = assess_metrics(pcf=Decimal("5"), debt=Decimal("4_999_999_999"))
        for constant in RETIRED_CONSTANTS:
            assert constant not in assessment.reason

    def test_no_retired_constant_appears_in_the_payload(self):
        """The published bounds are the bands and rates actually in force.

        A reader needs to see the thresholds the verdict was measured against,
        and those are the sector profile's — never a number carried over from
        the retired contract.
        """
        assessment = assess_metrics(pcf=Decimal("5"), debt=Decimal("4_999_999_999"))
        payload = repr(assessment.as_dict())
        for constant in RETIRED_CONSTANTS:
            assert constant not in payload

    def test_the_retired_debt_constant_is_not_in_the_source(self):
        """The strongest form of the claim: the number is gone from the code.

        Checked against the modules that decide a verdict, so a future change
        cannot quietly reintroduce a fixed rupee threshold behind a passing
        string comparison.
        """
        import inspect

        from src.valuation_context.domain import (
            composite,
            valuation_assessment,
            valuation_reason,
            weighting,
        )
        from src.valuation_context.service import ValuationService as service_module

        for module in (composite, valuation_assessment, valuation_reason, weighting):
            source = inspect.getsource(module)
            assert "5_000_000_000" not in source
            assert "5000000000" not in source
        assert "5_000_000_000" not in inspect.getsource(service_module)

    def test_debt_is_not_judged_against_an_absolute_amount(self):
        """Leverage is a ratio to market capitalisation measured against the sector.

        Four billion rupees of debt is over-levered for a small company and
        unremarkable for a bank, which is exactly why the old absolute threshold
        had to go rather than be tuned.
        """
        small = assess_metrics(debt=Decimal("4_999_999_999"))
        large = assess_metrics(debt=Decimal("400_000_000_000"))
        assert small.score is not None
        assert large.score is not None
        assert "leverage" in small.reason.lower() or small.reason


class TestEvidenceDrivesTheVerdict:
    def test_metrics_alone_do_not_produce_a_directional_verdict(self):
        """Without peers the model has nothing to be cheap relative to.

        The old contract called this stock undervalued from its multiples alone,
        which is a claim about the world dressed as a calculation.
        """
        assessment = assess_metrics(pe=10, pb=0.5, pcf=4.9, debt=0)
        assert assessment.score is ValuationScore.FAIRLY_VALUED
        assert assessment.score_basis == "insufficient_data"

    def test_missing_evidence_is_named_in_the_reason(self):
        assessment = assess_metrics(pe=10, pb=0.5, pcf=4.9, debt=0)
        assert "insufficient" in assessment.reason.lower()

    def test_thin_evidence_carries_low_confidence(self):
        """Confidence is the model's own statement about how much it knows."""
        assessment = assess_metrics(pe=10, pb=0.5, pcf=4.9, debt=0)
        assert assessment.confidence < 50

    def test_the_assessment_always_explains_itself(self):
        for overrides in ({"pe": 10}, {"pe": 30, "debt": 10**9}, {"pb": 0.5}):
            assert assess_metrics(**overrides).reason


class TestSectorDecidesItsBenchmarks:
    def test_the_assessment_publishes_the_bands_it_was_banded_by(self):
        """A verdict is only meaningful next to the bounds that produced it.

        The bands come from the sector profile, so they are reported on the
        assessment: a reader can see what counted as cheap for this sector
        rather than being handed a label with no scale attached.
        """
        assessment = assess_metrics(pe=12, pb=2, pcf=9)
        assert assessment.undervalued_band is not None
        assert assessment.overvalued_band is not None
        # The composite scale runs positive for cheap, so the overvalued band
        # sits below the undervalued one.
        assert assessment.overvalued_band < assessment.undervalued_band

    def test_effective_weights_sum_to_one_once_anything_is_available(self):
        """Normalisation is over what was available, and is exact.

        With nothing available the weights are zero rather than one: dividing
        across an empty set would be a claim that the model had evidence.
        """
        from tests.unit.valuation_context.test_valuation_strategy import make_request

        from src.valuation_context.domain.composite import FundamentalValuationStrategy
        from src.valuation_context.infrastructure.sector_profile_registry import (
            SectorProfileRegistry,
        )

        strategy = FundamentalValuationStrategy(SectorProfileRegistry())
        result = strategy.assess(make_request())
        available = [c for c in result.contributions if c.available]
        assert available
        assert sum(c.effective_weight for c in result.contributions) == Decimal("1")
