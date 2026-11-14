"""The assessment interface: a pure function of a fully-resolved request.

An implementation receives everything it needs and fetches nothing. That is not
tidiness for its own sake — it is what makes a valuation reproducible. Given the
same request and the same sector profile, the answer is the same number, and a
test can assert that without a network, a clock, or a database.

The interface takes a ``ValuationRequest`` rather than a ``FinancialMetrics``
snapshot because the old signature was the reason a single hardcoded strategy was
forced: with only the metrics in hand, the sector, the peer set and the cost of
capital were all out of reach, so the only inputs available were the ones a
fixed threshold could be applied to.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from abc import ABC, abstractmethod

from .valuation_assessment import ValuationAssessment
from .valuation_request import ValuationRequest


class ValuationStrategy(ABC):
    """Abstract base for pluggable valuation assessment logic.

    Implementations MUST NOT fetch data. Peers, macro inputs and the sector
    profile are resolved by the orchestrating application service and arrive on
    the request.
    """

    @abstractmethod
    def assess(self, request: ValuationRequest) -> ValuationAssessment:
        """Assess a stock from a fully-resolved request.

        Args:
            request: every input the assessment may use

        Returns:
            ValuationAssessment — never None, even when every
            discount-rate-dependent input is missing
        """
