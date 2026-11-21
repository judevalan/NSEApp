"""Unit tests for the sector profile registry.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

import pytest

from src.valuation_context.infrastructure.sector_profile_registry import (
    DEFAULT_PROFILE,
    FINANCIAL_SERVICES_PROFILE,
    SectorProfileRegistry,
    normalize_sector,
)

pytestmark = pytest.mark.spec("sector-benchmarking")


class TestNormalizeSector:
    def test_maps_yahoo_spellings_onto_the_catalog_vocabulary(self):
        for spelling in ("Financial Services", "financial services", "BANKING"):
            assert normalize_sector(spelling) == "finance"

    def test_canonical_names_pass_through_casefolded(self):
        assert normalize_sector("  Finance  ") == "finance"
        assert normalize_sector("Energy") == "energy"

    def test_unusable_input_normalises_to_empty(self):
        for value in (None, "", "   ", 42):
            assert normalize_sector(value) == ""

    def test_unknown_sector_is_kept_as_given(self):
        assert normalize_sector("Underwater Basket Weaving") == (
            "underwater basket weaving"
        )


class TestSectorProfileRegistry:
    def test_lookup_is_case_insensitive(self):
        registry = SectorProfileRegistry()
        for spelling in ("Finance", "finance", "  FINANCE  "):
            assert registry.resolve(spelling) is FINANCIAL_SERVICES_PROFILE

    def test_yahoo_spelling_resolves_through_the_alias_table(self):
        registry = SectorProfileRegistry()
        assert registry.resolve("Financial Services") is FINANCIAL_SERVICES_PROFILE

    def test_unregistered_sector_falls_back_to_default(self):
        registry = SectorProfileRegistry()
        assert registry.resolve("Technology") is DEFAULT_PROFILE
        assert registry.resolve("Nonexistent Sector") is DEFAULT_PROFILE

    def test_missing_sector_falls_back_to_default(self):
        registry = SectorProfileRegistry()
        for value in (None, "", "   "):
            assert registry.resolve(value) is DEFAULT_PROFILE

    def test_default_fallback_is_itself_a_usable_profile(self):
        assert DEFAULT_PROFILE.sector == "DEFAULT"
        assert DEFAULT_PROFILE.min_peers >= 2

    def test_registers_a_new_profile_for_a_new_sector(self):
        """Decision D1: adding a sector is adding a profile."""
        registry = SectorProfileRegistry()
        registry.register(FINANCIAL_SERVICES_PROFILE)
        assert "Finance" in registry.sectors
        assert registry.sectors == ("Finance",)

    def test_registering_a_non_profile_is_rejected(self):
        with pytest.raises(TypeError, match="SectorValuationProfile"):
            SectorProfileRegistry().register({"sector": "Energy"})

    def test_a_default_profile_is_required(self):
        with pytest.raises(ValueError, match="default profile"):
            SectorProfileRegistry(profiles=[], default_profile=None)

    def test_seeds_only_the_financial_profile(self):
        """The default is a fallback, not a registered sector."""
        assert SectorProfileRegistry().sectors == ("Finance",)
