"""Unit tests for peer group resolution: catalog-first, bounded, cached.

Reference: openspec/changes/valuation-model-v2/design.md (decision D10)
"""

import pytest

from src.valuation_context.domain.peer_group import (
    GRANULARITY_INDUSTRY,
    GRANULARITY_SECTOR,
    Peer,
    PeerFundamentals,
    PeerGroup,
)
from src.valuation_context.infrastructure.peer_group_resolver import (
    PeerGroupResolver,
)
from src.valuation_context.infrastructure.peer_industries import IndustryIndex

pytestmark = pytest.mark.spec("sector-benchmarking")


def make_resolver(**kwargs) -> PeerGroupResolver:
    """A resolver with a deterministic clock and no upstream client."""
    kwargs.setdefault("fundamentals_provider", lambda ticker: None)
    return PeerGroupResolver(**kwargs)


class TestIndustryGranularity:
    def test_industry_peers_are_preferred_when_the_sample_is_large_enough(
        self,
    ):
        resolver = make_resolver()
        group = resolver.resolve("Finance", industry="Banks", subject_ticker="SBIN")
        assert group.granularity == GRANULARITY_INDUSTRY
        assert group.size >= 6
        assert "SBIN" not in group
        assert all(member.industry == "Banks" for member in group)
        assert all(member.sector == "Finance" for member in group)

    def test_narrow_industry_widens_to_the_sector(self):
        """Aviation has 2 catalog members, so a percentile there is noise."""
        resolver = make_resolver()
        group = resolver.resolve("Aviation", industry="Regional Airlines")
        assert group.granularity == GRANULARITY_SECTOR
        assert group.size == 2

    def test_small_industry_sample_is_below_the_profile_floor(self):
        """The widened group is still below ``min_peers``, so signals abstain."""
        group = make_resolver().resolve("Aviation", subject_ticker="INDIGO")
        assert group.size < 6
        assert group.granularity == GRANULARITY_SECTOR

    def test_industry_widening_keeps_the_whole_sector(self):
        resolver = make_resolver(max_peers=50)
        group = resolver.resolve("Finance", industry="Banks", subject_ticker="SBIN")
        sector_group = resolver.resolve("Finance", subject_ticker="SBIN")
        industry_members = set(group.tickers)
        sector_members = set(sector_group.tickers)
        assert industry_members < sector_members
        assert "BAJFINANCE" in sector_members  # a non-bank finance peer
        assert "BAJFINANCE" not in industry_members

    def test_unknown_industry_falls_back_to_the_sector(self):
        resolver = make_resolver()
        group = resolver.resolve("Finance", industry="Time Travel")
        assert group.granularity == GRANULARITY_SECTOR

    def test_absent_industry_resolves_at_sector_granularity(self):
        resolver = make_resolver()
        assert resolver.resolve("Finance").granularity == GRANULARITY_SECTOR


class TestSubjectExclusionAndCap:
    def test_subject_is_never_its_own_peer(self):
        resolver = make_resolver()
        for subject in ("SBIN", "HDFCBANK", "BAJFINANCE"):
            group = resolver.resolve("Finance", subject_ticker=subject)
            assert subject not in group
        assert "SBIN" not in resolver.resolve("Finance", subject_ticker="sbin ")

    def test_group_is_capped_at_max_peers(self):
        resolver = make_resolver(max_peers=5)
        group = resolver.resolve("Finance", subject_ticker="SBIN")
        assert group.size == 5

    def test_default_cap_bounds_the_fan_out(self):
        assert make_resolver().resolve("Finance", subject_ticker="SBIN").size == 12

    def test_cap_must_be_positive(self):
        with pytest.raises(ValueError, match="max_peers"):
            make_resolver(max_peers=0)
        with pytest.raises(TypeError, match="max_peers"):
            make_resolver(max_peers=6.5)

    def test_members_are_deterministically_ordered(self):
        first = make_resolver().resolve("Finance", subject_ticker="SBIN")
        second = make_resolver().resolve("Finance", subject_ticker="SBIN")
        assert first.tickers == second.tickers == tuple(sorted(first.tickers))


class TestEmptyAndUnresolvableSectors:
    def test_sector_with_no_catalog_members_yields_an_empty_group(self):
        """Task 2.5: an unresolvable sector is reported, never raised."""
        resolver = make_resolver()
        group = resolver.resolve("Underwater Basket Weaving", subject_ticker="ZZZ")
        assert group.is_empty is True
        assert group.size == 0
        assert group.subject_ticker == "ZZZ"

    def test_missing_sector_yields_an_empty_group(self):
        resolver = make_resolver()
        assert resolver.resolve(None).is_empty is True
        assert resolver.resolve("").is_empty is True

    def test_empty_group_is_not_an_error(self):
        resolver = make_resolver()
        assert resolver.resolve("Nonexistent", subject_ticker="ZZZ") is not None

    def test_industry_with_no_catalog_members_is_skipped(self):
        """An industry in the index but absent from the catalog is not a peer."""
        resolver = make_resolver(
            industry_index=IndustryIndex({"FAKE": "Ghost Sector"}),
        )
        group = resolver.resolve("Finance", industry="Ghost Sector")
        assert group.granularity == GRANULARITY_SECTOR
        assert group.size > 0


class TestCaching:
    def test_repeat_request_performs_no_resolution_work(self):
        class CountingResolver(PeerGroupResolver):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.resolutions = 0

            def _resolve_uncached(self, *args, **kwargs):
                self.resolutions += 1
                return super()._resolve_uncached(*args, **kwargs)

        resolver = CountingResolver(fundamentals_provider=lambda t: None)
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        second = resolver.resolve("Finance", subject_ticker="SBIN")
        third = resolver.resolve("Finance", subject_ticker="SBIN")
        assert first is second is third
        assert resolver.resolutions == 1

    def test_cache_is_keyed_by_sector_industry_and_subject(self):
        resolver = make_resolver()
        bank = resolver.resolve("Finance", industry="Banks", subject_ticker="SBIN")
        same = resolver.resolve("Finance", industry="Banks", subject_ticker="SBIN")
        other_subject = resolver.resolve(
            "Finance", industry="Banks", subject_ticker="HDFCBANK"
        )
        other_sector = resolver.resolve("Energy", industry="Banks", subject_ticker="SBIN")
        assert bank is same
        assert bank is not other_subject
        # HDFCBANK is excluded from its own group, and SBIN is now a peer of it.
        assert "HDFCBANK" not in other_subject
        assert "SBIN" in other_subject
        assert other_sector.is_empty is True

    def test_an_industry_never_crosses_the_subject_sector(self):
        """An industry is a subset of a sector; a cross-sector peer is not a peer."""
        group = make_resolver().resolve("Energy", industry="Banks", subject_ticker="RELIANCE")
        assert group.is_empty is True
        assert group.granularity == GRANULARITY_INDUSTRY

    def test_yahoo_sector_spelling_shares_the_cache_entry(self):
        resolver = make_resolver()
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        second = resolver.resolve("Financial Services", subject_ticker="SBIN")
        assert first is second

    def test_entry_expires_after_the_ttl(self):
        now = [1000.0]
        resolver = PeerGroupResolver(
            fundamentals_provider=lambda t: None,
            ttl_seconds=60.0,
            clock=lambda: now[0],
        )
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        now[0] += 30.0
        assert resolver.resolve("Finance", subject_ticker="SBIN") is first
        now[0] += 31.0
        assert resolver.resolve("Finance", subject_ticker="SBIN") is not first

    def test_zero_ttl_disables_caching(self):
        resolver = PeerGroupResolver(
            fundamentals_provider=lambda t: None,
            ttl_seconds=0.0,
        )
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        second = resolver.resolve("Finance", subject_ticker="SBIN")
        assert first is not second
        assert first == second

    def test_negative_ttl_rejected(self):
        with pytest.raises(ValueError, match="ttl_seconds"):
            PeerGroupResolver(ttl_seconds=-1.0)

    def test_clear_cache_forces_reresolution(self):
        resolver = make_resolver()
        first = resolver.resolve("Finance", subject_ticker="SBIN")
        resolver.clear_cache()
        assert resolver.resolve("Finance", subject_ticker="SBIN") is not first


class TestPeerFundamentalsFanOut:
    def test_fundamentals_are_collected_for_members_only(self):
        def provider(ticker):
            if ticker != "SBIN":
                raise AssertionError("unexpected peer fetch")
            return PeerFundamentals(ticker_symbol=ticker, pe=13)

        resolver = PeerGroupResolver(fundamentals_provider=provider)
        group = PeerGroup(
            members=(Peer(ticker_symbol="SBIN", sector="Finance"),),
            subject_ticker="TCS",
        )
        fundamentals = resolver.peer_fundamentals(group)
        assert list(fundamentals) == ["SBIN"]
        assert fundamentals["SBIN"].pe == 13

    def test_a_failing_peer_is_skipped_not_raised(self):
        def provider(ticker):
            if ticker == "BAD":
                raise RuntimeError("upstream is down")
            return PeerFundamentals(ticker_symbol=ticker, pe=10)

        group = PeerGroup(
            members=(
                Peer(ticker_symbol="BAD", sector="Finance"),
                Peer(ticker_symbol="GOOD", sector="Finance"),
            )
        )
        fundamentals = PeerGroupResolver(
            fundamentals_provider=provider
        ).peer_fundamentals(group)
        assert list(fundamentals) == ["GOOD"]

    def test_absent_fundamentals_are_omitted(self):
        resolver = PeerGroupResolver(fundamentals_provider=lambda ticker: None)
        assert resolver.peer_fundamentals(PeerGroup(members=())) == {}

    def test_fundamentals_mapping_is_read_only(self):
        resolver = PeerGroupResolver(
            fundamentals_provider=lambda t: PeerFundamentals(t, pe=1)
        )
        fundamentals = resolver.peer_fundamentals(
            PeerGroup(members=(Peer(ticker_symbol="SBIN", sector="Finance"),))
        )
        with pytest.raises(TypeError):
            fundamentals["X"] = None

    def test_constructing_a_resolver_performs_no_upstream_call(self):
        """Membership resolution must not need a network round trip."""
        resolver = PeerGroupResolver()
        assert resolver.resolve("Finance", subject_ticker="SBIN").size > 0
