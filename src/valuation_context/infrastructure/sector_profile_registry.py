"""Sector profile registry: sector name in, valuation configuration out.

Profiles are registered here rather than subclassed anywhere. Adding a sector is
adding a profile (decision D1), and the registry resolves a sector
case-insensitively because Yahoo spells sectors inconsistently ("Financial
Services", "finance", "Financial Services ").

The two seeded profiles are starting configuration, not measured fact. They are
deliberately conservative, they record the population they were derived from so
they can be audited, and they are the thing to correct when observed peer
distributions disagree — which is why they are data.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from __future__ import annotations

from datetime import date
from typing import Dict, Iterable, Mapping, Optional, Tuple

from src.valuation_context.domain.sector_profile import (
    BENCHMARK_PB,
    BENCHMARK_PCF,
    BENCHMARK_PE,
    BenchmarkMultiple,
    METHOD_DCF,
    METHOD_GRAHAM,
    METHOD_PEER_IMPLIED,
    SIGNAL_DIVIDEND,
    SIGNAL_FCF_YIELD,
    SIGNAL_JUSTIFIED_PE,
    SIGNAL_LEVERAGE,
    SIGNAL_PB,
    SIGNAL_PCF,
    SIGNAL_PE,
    SIGNAL_PEG,
    SIGNAL_QUALITY,
    SectorValuationProfile,
)

# When the seeded benchmarks were last reviewed. Benchmarks are a judgement
# that will be wrong sometimes; a date makes that reviewable.
PROFILE_AS_OF = date(2026, 9, 27)

# The peer population each seeded benchmark was derived from. Recorded so a
# profile can be audited against the data that justified it rather than trusted.
_BENCHMARK_SOURCE = (
    "curated sector benchmarks; peer population is the bundled NSE ticker "
    "catalog, reviewed 2026-09"
)

# Smallest peer sample that yields a usable interquartile range. Six is the
# smallest sample for which P25 and P75 differ meaningfully.
MIN_PEERS = 6

# The generic profile. Applies to any sector without a dedicated profile, and
# carries the multiples a diversified NSE large-cap is judged against.
DEFAULT_PROFILE = SectorValuationProfile(
    sector="DEFAULT",
    benchmarks={
        BENCHMARK_PE: BenchmarkMultiple(median=22, p25=16, p75=30),
        BENCHMARK_PB: BenchmarkMultiple(median=3.2, p25=2.1, p75=4.6),
        BENCHMARK_PCF: BenchmarkMultiple(median=18, p25=12, p75=26),
    },
    expected_growth=0.09,
    # No adjustment: the generic profile has no view beyond the market's own.
    cost_of_equity_adjustment=0.0,
    signal_weights={
        SIGNAL_PE: 0.25,
        SIGNAL_PB: 0.10,
        SIGNAL_PCF: 0.10,
        SIGNAL_FCF_YIELD: 0.10,
        SIGNAL_LEVERAGE: 0.15,
        SIGNAL_JUSTIFIED_PE: 0.15,
        SIGNAL_PEG: 0.05,
        SIGNAL_DIVIDEND: 0.05,
        SIGNAL_QUALITY: 0.05,
    },
    method_weights={
        METHOD_DCF: 0.5,
        METHOD_GRAHAM: 0.2,
        METHOD_PEER_IMPLIED: 0.3,
    },
    # 0.35 is a moderate industrial norm: half a rupee of debt per rupee of
    # equity market value.
    leverage_benchmark=0.35,
    peg_benchmark=1.0,
    default_payout_ratio=0.35,
    undervalued_band=0.25,
    overvalued_band=-0.25,
    required_applicable_signals=(
        SIGNAL_PE,
        SIGNAL_PB,
        SIGNAL_PCF,
        SIGNAL_LEVERAGE,
    ),
    source=_BENCHMARK_SOURCE,
    as_of=PROFILE_AS_OF,
    min_peers=MIN_PEERS,
)

# Financial services. A deposit-taking balance sheet breaks most of the generic
# rules: free cash flow is a meaningless concept for a bank, leverage is the
# business model rather than a risk, and price-to-book only says something next
# to return on equity.
FINANCIAL_SERVICES_PROFILE = SectorValuationProfile(
    # Named in the bundled catalog's vocabulary; Yahoo's "Financial Services"
    # resolves here through the alias table.
    sector="Finance",
    benchmarks={
        BENCHMARK_PE: BenchmarkMultiple(median=13, p25=9.5, p75=17),
        BENCHMARK_PB: BenchmarkMultiple(median=1.7, p25=1.15, p75=2.4),
        # No P/CF benchmark: including one would suggest the multiple applies.
    },
    expected_growth=0.10,
    # Zero, deliberately. A bank's leverage is already inside its observed beta,
    # so a sector adjustment here would double-count the same fact.
    cost_of_equity_adjustment=0.0,
    signal_weights={
        SIGNAL_PE: 0.30,
        SIGNAL_PB: 0.20,
        # Zero weight marks these as not applicable to a balance-sheet business,
        # so they are reported as skipped rather than scored on noise.
        SIGNAL_PCF: 0.0,
        SIGNAL_FCF_YIELD: 0.0,
        SIGNAL_LEVERAGE: 0.25,
        SIGNAL_JUSTIFIED_PE: 0.05,
        SIGNAL_PEG: 0.05,
        SIGNAL_DIVIDEND: 0.05,
        SIGNAL_QUALITY: 0.10,
    },
    method_weights={
        # Free cash flow is not a bank cash flow; the DCF is weighted out.
        METHOD_DCF: 0.0,
        METHOD_GRAHAM: 0.4,
        METHOD_PEER_IMPLIED: 0.6,
    },
    # Banks run structurally higher debt-to-market-cap than industrials, so the
    # benchmark is a balance-sheet norm rather than a conservatism knob.
    leverage_benchmark=0.60,
    # Banks grow book value faster than industrials, so a PEG above 1 is not
    # automatically expensive.
    peg_benchmark=0.8,
    default_payout_ratio=0.30,
    # Wider bands: bank multiples cluster tightly, so a narrow band would
    # over-read small differences.
    undervalued_band=0.30,
    overvalued_band=-0.30,
    required_applicable_signals=(
        SIGNAL_PE,
        SIGNAL_PB,
        SIGNAL_LEVERAGE,
        SIGNAL_QUALITY,
    ),
    source=_BENCHMARK_SOURCE,
    as_of=PROFILE_AS_OF,
    # P/B is only interpretable next to ROE for a financial.
    pb_roe_cross_check=True,
    min_peers=MIN_PEERS,
)

# Yahoo's sector vocabulary and the bundled catalog's do not match, so aliases
# bridge the spellings that actually appear in the wild. Keys are
# case-insensitive and values are *catalog* sector names, which is the
# vocabulary peer resolution speaks.
_SECTOR_ALIASES: Mapping[str, str] = {
    "financial services": "Finance",
    "financial": "Finance",
    "banking": "Finance",
    "banks": "Finance",
    "insurance": "Finance",
    "capital markets": "Finance",
    "pharmaceuticals": "Pharma",
    "pharmaceutical": "Pharma",
    "drugs": "Pharma",
    "biotechnology": "Pharma",
    "healthcare": "Pharma",
    "it": "Technology",
    "technology services": "Technology",
    "software": "Technology",
    "auto": "Automobile",
    "autos": "Automobile",
    "automotive": "Automobile",
    "consumer goods": "FMCG",
    "consumer durables": "FMCG",
    "food": "FMCG",
    "beverage": "FMCG",
    "personal products": "FMCG",
    "metals & mining": "Metals",
    "mining": "Metals",
    "steel": "Metals",
    "basic materials": "Metals",
    "oil & gas": "Energy",
    "oil": "Energy",
    "power": "Energy",
    "utilities": "Infrastructure",
    "construction": "Infrastructure",
    "transportation": "Logistics",
    "shipping": "Logistics",
    "retailing": "Retail",
    "telecommunications": "Telecom",
    "telecommunication": "Telecom",
    "communication services": "Telecom",
    "media & entertainment": "Media",
    "entertainment": "Media",
    "realty": "Real Estate",
    "chemicals": "Chemicals",
    "aerospace": "Aviation",
    "airlines": "Aviation",
}


def normalize_sector(sector: Optional[str]) -> str:
    """Map any sector string onto the bundled catalog's vocabulary.

    Returns the cleaned, case-folded sector when it is already in the catalog's
    vocabulary, the aliased equivalent when Yahoo's spelling is recognised, and
    an empty string when the input is unusable. The result is always
    case-folded so it can be used directly as a lookup key. Exposed as a module
    function so peer resolution and profile lookup normalise sectors through one
    table rather than two that can drift apart.
    """
    if sector is None or not isinstance(sector, str) or not sector.strip():
        return ""
    cleaned = " ".join(sector.split()).casefold()
    return _SECTOR_ALIASES.get(cleaned, cleaned).casefold()


class SectorProfileRegistry:
    """Resolves a sector to the profile that governs its valuation.

    Lookup is case-insensitive and tolerates the sector strings Yahoo and the
    bundled catalog actually produce. Anything unregistered resolves to
    :data:`DEFAULT_PROFILE`, so a new sector is never left unassessable.
    """

    def __init__(
        self,
        profiles: Optional[Iterable[SectorValuationProfile]] = None,
        default_profile: SectorValuationProfile = DEFAULT_PROFILE,
    ) -> None:
        if default_profile is None:
            raise ValueError("a default profile is required")
        self._default = default_profile
        self._profiles: Dict[str, SectorValuationProfile] = {}
        seeded: Iterable[SectorValuationProfile] = (
            (FINANCIAL_SERVICES_PROFILE,) if profiles is None else profiles
        )
        for profile in seeded:
            self.register(profile)

    def register(self, profile: SectorValuationProfile) -> None:
        """Register (or replace) the profile for a sector."""
        if not isinstance(profile, SectorValuationProfile):
            raise TypeError(
                f"profile must be SectorValuationProfile, "
                f"got {type(profile).__name__}"
            )
        self._profiles[profile.key] = profile

    def resolve(self, sector: Optional[str]) -> SectorValuationProfile:
        """The profile for ``sector``, falling back to the default profile.

        Resolution order is direct match, then a spelling alias from Yahoo's
        sector vocabulary to the catalog's, then the default profile. Nothing
        about the aliases can resurrect a profile that was never registered.
        """
        if sector is None or not isinstance(sector, str) or not sector.strip():
            return self._default
        cleaned = " ".join(sector.split()).casefold()
        if cleaned in self._profiles:
            return self._profiles[cleaned]
        normalized = normalize_sector(cleaned)
        if normalized in self._profiles:
            return self._profiles[normalized]
        return self._default

    @property
    def default_profile(self) -> SectorValuationProfile:
        return self._default

    @property
    def sectors(self) -> Tuple[str, ...]:
        """Registered sector names, in registration order."""
        return tuple(profile.sector for profile in self._profiles.values())

    def __repr__(self) -> str:
        return f"SectorProfileRegistry(sectors={list(self.sectors)})"
