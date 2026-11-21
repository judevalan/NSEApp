"""Unit tests for peer groups and peer fundamentals.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from decimal import Decimal

import pytest

from src.valuation_context.domain.peer_group import (
    GRANULARITY_INDUSTRY,
    GRANULARITY_SECTOR,
    Peer,
    PeerFundamentals,
    PeerGroup,
)

pytestmark = pytest.mark.spec("sector-benchmarking")


def make_members(*tickers: str) -> tuple:
    return tuple(Peer(ticker_symbol=t, sector="Finance") for t in tickers)


class TestPeer:
    def test_ticker_is_normalised(self):
        peer = Peer(ticker_symbol="  hdfcbank ", sector="Finance")
        assert peer.ticker_symbol == "HDFCBANK"

    def test_industry_is_optional(self):
        assert Peer(ticker_symbol="SBIN", sector="Finance").industry == ""

    def test_rejects_empty_ticker_or_sector(self):
        with pytest.raises(ValueError, match="non-empty"):
            Peer(ticker_symbol="  ", sector="Finance")
        with pytest.raises(ValueError, match="non-empty"):
            Peer(ticker_symbol="SBIN", sector="")

    def test_is_immutable(self):
        peer = Peer(ticker_symbol="SBIN", sector="Finance")
        with pytest.raises(AttributeError, match="immutable"):
            peer.ticker_symbol = "TCS"

    def test_identity_is_the_ticker(self):
        assert Peer("SBIN", "Finance") == Peer("SBIN", "Other")
        assert len({Peer("SBIN", "Finance"), Peer("SBIN", "Finance")}) == 1


class TestPeerGroup:
    def test_exposes_members_tickers_and_size(self):
        group = PeerGroup(make_members("SBIN", "HDFCBANK"), subject_ticker="ICICIBANK")
        assert group.size == 2
        assert group.tickers == ("SBIN", "HDFCBANK")
        assert len(group) == 2
        assert "HDFCBANK" in group
        assert "TCS" not in group
        assert [p.ticker_symbol for p in group] == ["SBIN", "HDFCBANK"]

    def test_granularity_defaults_to_sector(self):
        group = PeerGroup(make_members("SBIN"))
        assert group.granularity == GRANULARITY_SECTOR
        assert group.is_industry_granular is False

    def test_industry_granularity_is_recorded(self):
        group = PeerGroup(make_members("SBIN"), granularity=GRANULARITY_INDUSTRY)
        assert group.granularity == GRANULARITY_INDUSTRY
        assert group.is_industry_granular is True

    def test_unknown_granularity_rejected(self):
        with pytest.raises(ValueError, match="granularity"):
            PeerGroup(make_members("SBIN"), granularity="global")

    def test_duplicate_members_rejected(self):
        with pytest.raises(ValueError, match="duplicate peer"):
            PeerGroup(make_members("SBIN", "SBIN"))

    def test_members_must_be_peers(self):
        with pytest.raises(TypeError, match="members must be Peer"):
            PeerGroup(("SBIN",))

    def test_empty_group_is_a_valid_group(self):
        """A stock with no peers is a reportable condition, not an error."""
        group = PeerGroup(members=(), subject_ticker="ZZZ")
        assert group.is_empty is True
        assert group.size == 0
        assert group.tickers == ()
        assert group.subject_ticker == "ZZZ"
        assert len(group) == 0

    def test_is_immutable(self):
        group = PeerGroup(make_members("SBIN"))
        with pytest.raises(AttributeError, match="immutable"):
            group.granularity = GRANULARITY_INDUSTRY
        with pytest.raises(AttributeError, match="immutable"):
            group.members = ()

    def test_equality_includes_granularity_and_subject(self):
        members = make_members("SBIN")
        assert PeerGroup(members, subject_ticker="TCS") == PeerGroup(
            members, subject_ticker="TCS"
        )
        assert PeerGroup(members, subject_ticker="TCS") != PeerGroup(members)


class TestPeerFundamentals:
    def test_every_field_is_optional(self):
        fundamentals = PeerFundamentals(ticker_symbol="SBIN")
        assert fundamentals.pe is None
        assert fundamentals.pb is None
        assert fundamentals.leverage is None
        assert fundamentals.available_multiples() == {}

    def test_multiples_are_decimalised(self):
        fundamentals = PeerFundamentals(ticker_symbol="SBIN", pe=13, pb=1.7)
        assert fundamentals.pe == Decimal("13")
        assert fundamentals.pb == Decimal("1.7")
        assert fundamentals.multiple("pe") == Decimal("13")
        assert dict(fundamentals.available_multiples()) == {
            "pe": Decimal("13"),
            "pb": Decimal("1.7"),
        }

    def test_leverage_is_debt_over_market_cap(self):
        fundamentals = PeerFundamentals(
            ticker_symbol="SBIN", total_debt=300, market_cap=1000
        )
        assert fundamentals.leverage == Decimal("0.3")

    def test_leverage_unavailable_without_market_cap(self):
        """Absent debt or cap is unknown; only both present gives a ratio."""
        assert PeerFundamentals(ticker_symbol="A", total_debt=300).leverage is None
        assert PeerFundamentals(ticker_symbol="A", market_cap=1000).leverage is None
        assert PeerFundamentals(ticker_symbol="A", total_debt=1, market_cap=0).leverage is None

    def test_zero_debt_is_a_real_low_leverage_reading(self):
        fundamentals = PeerFundamentals(
            ticker_symbol="A", total_debt=0, market_cap=1000
        )
        assert fundamentals.leverage == Decimal("0")

    def test_rejects_non_numeric_values(self):
        with pytest.raises(TypeError, match="pe"):
            PeerFundamentals(ticker_symbol="SBIN", pe="thirteen")

    def test_is_immutable(self):
        fundamentals = PeerFundamentals(ticker_symbol="SBIN", pe=13)
        with pytest.raises(AttributeError, match="immutable"):
            fundamentals.pe = Decimal("20")
