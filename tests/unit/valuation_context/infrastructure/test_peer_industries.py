"""Unit tests for the optional local ticker -> industry index.

Reference: openspec/changes/valuation-model-v2/design.md (decision D10)
"""

import pytest

from src.valuation_context.infrastructure.peer_industries import (
    DEFAULT_INDUSTRY_INDEX,
    IndustryIndex,
)

pytestmark = pytest.mark.spec("sector-benchmarking")


class TestIndustryIndex:
    def test_looks_up_a_ticker_case_insensitively(self):
        index = IndustryIndex()
        assert index.industry_for("sbin") == index.industry_for("SBIN")
        assert index.industry_for("  HDFCBANK  ") is not None

    def test_unindexed_ticker_is_none_not_an_error(self):
        """The index is optional, so absence is a normal answer."""
        index = IndustryIndex()
        assert index.industry_for("ZZZZ") is None
        assert index.industry_for(None) is None
        assert index.industry_for("") is None

    def test_members_of_an_industry_are_sorted(self):
        members = IndustryIndex().tickers_in("Banks")
        assert members == tuple(sorted(members))
        assert "SBIN" in members
        assert "HDFCLIFE" not in members  # an insurer is not a bank

    def test_industry_lookup_tolerates_spelling(self):
        index = IndustryIndex()
        assert index.tickers_in("banks") == index.tickers_in("BANKS")
        assert index.industry_name("banks") == "Banks"

    def test_unknown_industry_yields_no_members(self):
        index = IndustryIndex()
        assert index.tickers_in("Time Travel") == ()
        assert index.tickers_in(None) == ()
        assert index.industry_name("Time Travel") is None

    def test_supports_container_protocols(self):
        index = IndustryIndex({"SBIN": "Banks"})
        assert len(index) == 1
        assert "SBIN" in index
        assert "TCS" not in index
        assert 42 not in index
        assert list(index) == ["SBIN"]

    def test_is_read_only(self):
        index = IndustryIndex({"SBIN": "Banks"})
        with pytest.raises(TypeError):
            index._by_ticker["TCS"] = "IT"

    def test_default_index_covers_finance_granularities(self):
        assert "Banks" in DEFAULT_INDUSTRY_INDEX.industries
        assert "Insurance" in DEFAULT_INDUSTRY_INDEX.industries
        assert len(DEFAULT_INDUSTRY_INDEX) > 6

    def test_sectors_outside_the_index_are_simply_absent(self):
        """A missing industry is a fallback to sector granularity, not a gap."""
        assert DEFAULT_INDUSTRY_INDEX.industry_for("TCS") is None
        assert DEFAULT_INDUSTRY_INDEX.industry_for("RELIANCE") is None

    def test_indexed_tickers_are_real_catalog_tickers(self):
        """An index entry pointing nowhere in the catalog is a dead peer."""
        from src.catalog.ticker_seed import NSE_TICKERS

        catalog = {entry["ticker"] for entry in NSE_TICKERS}
        for ticker in DEFAULT_INDUSTRY_INDEX:
            assert ticker in catalog, ticker
