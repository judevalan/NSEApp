"""ValuationScore enum for Valuation context

Reference: spec.md:3.3 (ValuationAssessment)
"""

from enum import Enum


class ValuationScore(str, Enum):
    """Three possible valuation outcomes."""

    UNDERVALUED = "UNDERVALUED"
    FAIRLY_VALUED = "FAIRLY_VALUED"
    OVERVALUED = "OVERVALUED"

    def __str__(self) -> str:
        return self.value
