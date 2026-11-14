"""The peer group a stock is compared against.

Peer *membership* is a property of the bundled catalog, so resolving it costs
no network at all; only the peers' multiples need live data, and those reuse the
client cache. Granularity is recorded because a stock ranked 5th out of 7 banks
is a stronger statement than one ranked 5th out of 30 financial-services names,
and a consumer of the percentile needs to be able to tell.

Reference: openspec/changes/valuation-model-v2/specs/sector-benchmarking/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from types import MappingProxyType
from typing import Mapping, Optional, Tuple

from .frozen import FrozenValue, decimal, non_empty_text

GRANULARITY_INDUSTRY = "industry"
GRANULARITY_SECTOR = "sector"


class Peer(FrozenValue):
    """One comparable company."""

    def __init__(self, ticker_symbol: str, sector: str, industry: str = "") -> None:
        self._freeze(
            ticker_symbol=non_empty_text(ticker_symbol, "peer ticker").upper(),
            sector=non_empty_text(sector, "peer sector"),
            industry=industry.strip() if isinstance(industry, str) else "",
        )

    @property
    def ticker_symbol(self) -> str:
        return self._ticker_symbol

    @property
    def sector(self) -> str:
        return self._sector

    @property
    def industry(self) -> str:
        return self._industry

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Peer):
            return NotImplemented
        return self._ticker_symbol == other._ticker_symbol

    def __hash__(self) -> int:
        return hash(("Peer", self._ticker_symbol))

    def __repr__(self) -> str:
        return f"Peer({self._ticker_symbol})"


class PeerGroup(FrozenValue):
    """An ordered, bounded set of comparables plus how it was chosen.

    An empty group is a valid, non-exceptional outcome: an unknown sector, or a
    sector the catalog does not cover, yields a group with no members, and every
    relative signal built on it is reported unavailable rather than scored
    against nothing.
    """

    def __init__(
        self,
        members: Tuple[Peer, ...],
        granularity: str = GRANULARITY_SECTOR,
        subject_ticker: str = "",
    ) -> None:
        seen = set()
        for member in members:
            if not isinstance(member, Peer):
                raise TypeError(
                    f"members must be Peer instances, got {type(member).__name__}"
                )
            if member.ticker_symbol in seen:
                raise ValueError(f"duplicate peer {member.ticker_symbol}")
            seen.add(member.ticker_symbol)
        if granularity not in (GRANULARITY_INDUSTRY, GRANULARITY_SECTOR):
            raise ValueError(
                "granularity must be 'industry' or 'sector', "
                f"got {granularity!r}"
            )
        self._freeze(
            members=tuple(members),
            granularity=granularity,
            subject_ticker=subject_ticker.strip().upper() if subject_ticker else "",
        )

    @property
    def members(self) -> Tuple[Peer, ...]:
        return self._members

    @property
    def tickers(self) -> Tuple[str, ...]:
        return tuple(member.ticker_symbol for member in self._members)

    @property
    def granularity(self) -> str:
        return self._granularity

    @property
    def subject_ticker(self) -> str:
        return self._subject_ticker

    @property
    def size(self) -> int:
        return len(self._members)

    @property
    def is_empty(self) -> bool:
        return not self._members

    @property
    def is_industry_granular(self) -> bool:
        return self._granularity == GRANULARITY_INDUSTRY

    def __len__(self) -> int:
        return len(self._members)

    def __iter__(self):
        return iter(self._members)

    def __contains__(self, ticker_symbol: object) -> bool:
        return any(member.ticker_symbol == ticker_symbol for member in self._members)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PeerGroup):
            return NotImplemented
        return (
            self._members == other._members
            and self._granularity == other._granularity
            and self._subject_ticker == other._subject_ticker
        )

    def __hash__(self) -> int:
        return hash((self._members, self._granularity, self._subject_ticker))

    def __repr__(self) -> str:
        return (
            f"PeerGroup(size={self.size}, granularity={self._granularity!r}, "
            f"subject={self._subject_ticker or '?'})"
        )


class PeerFundamentals(FrozenValue):
    """The peer inputs a relative signal needs, all of them optional.

    Every field is optional because a peer is not the subject: a peer missing
    earnings is simply dropped from that particular distribution rather than
    blocking the whole comparison. A peer with a P/E but no book value still
    contributes to the P/E percentile.

    The absolute inputs are kept alongside the multiples because the score
    needs the *scale* too. A leverage comparison is a ratio of the subject's
    debt to its own market cap, and a percentile among peers of the same ratio
    means something different when one peer is a tenth the size.
    """

    def __init__(
        self,
        ticker_symbol: str,
        pe: Optional[object] = None,
        pb: Optional[object] = None,
        pcf: Optional[object] = None,
        dividend_yield: Optional[object] = None,
        return_on_equity: Optional[object] = None,
        market_cap: Optional[object] = None,
        total_debt: Optional[object] = None,
        beta: Optional[object] = None,
    ) -> None:
        def optional(value: object, label: str) -> Optional[Decimal]:
            return None if value is None else decimal(value, label)

        self._freeze(
            ticker_symbol=non_empty_text(ticker_symbol, "peer ticker").upper(),
            pe=optional(pe, "pe"),
            pb=optional(pb, "pb"),
            pcf=optional(pcf, "pcf"),
            dividend_yield=optional(dividend_yield, "dividend_yield"),
            return_on_equity=optional(return_on_equity, "return_on_equity"),
            market_cap=optional(market_cap, "market_cap"),
            total_debt=optional(total_debt, "total_debt"),
            beta=optional(beta, "beta"),
        )

    @property
    def ticker_symbol(self) -> str:
        return self._ticker_symbol

    @property
    def pe(self) -> Optional[Decimal]:
        return self._pe

    @property
    def pb(self) -> Optional[Decimal]:
        return self._pb

    @property
    def pcf(self) -> Optional[Decimal]:
        return self._pcf

    @property
    def dividend_yield(self) -> Optional[Decimal]:
        return self._dividend_yield

    @property
    def return_on_equity(self) -> Optional[Decimal]:
        return self._return_on_equity

    @property
    def market_cap(self) -> Optional[Decimal]:
        return self._market_cap

    @property
    def total_debt(self) -> Optional[Decimal]:
        return self._total_debt

    @property
    def beta(self) -> Optional[Decimal]:
        return self._beta

    @property
    def leverage(self) -> Optional[Decimal]:
        """``total_debt / market_cap``, or ``None`` when not computable.

        Debt of zero is a real, low-leverage reading; absent debt is not, which
        is why the market cap has to be present and non-zero.
        """
        if self._total_debt is None or not self._market_cap:
            return None
        return self._total_debt / self._market_cap

    def multiple(self, name: str) -> Optional[Decimal]:
        """Look up a multiple by the name the signals use."""
        return {
            "pe": self._pe,
            "pb": self._pb,
            "pcf": self._pcf,
        }.get(name)

    def available_multiples(self) -> Mapping[str, Decimal]:
        return MappingProxyType(
            {
                name: value
                for name, value in (
                    ("pe", self._pe),
                    ("pb", self._pb),
                    ("pcf", self._pcf),
                )
                if value is not None
            }
        )

    def __repr__(self) -> str:
        return f"PeerFundamentals({self._ticker_symbol})"
