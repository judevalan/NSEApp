"""Catalog-first, bounded, cached peer resolution.

The resolver answers "who is this stock compared against", and the answer comes
from the bundled catalog rather than from an upstream search. That is a
performance decision as much as a design one: membership resolution sits on the
request path inside a 500ms budget, and it can be a local lookup because the
catalog is already a static, in-process list.

What is *not* local is the peers' multiples. Those come from the shared
:class:`YahooFinanceClient`, which already does single-flight fetching with a
300s TTL, so a warm cache makes a peer fan-out free and a cold one costs a
bounded number of upstream calls. Peer fundamentals are therefore fetched
best-effort: a peer that fails is absent from one distribution, not a failed
request.

Reference: openspec/changes/valuation-model-v2/design.md (decision D10)
"""

from __future__ import annotations

import time
from types import MappingProxyType
from typing import Callable, Dict, Iterable, List, Mapping, Optional, Tuple

from src.catalog.ticker_seed import NSE_TICKERS
from src.valuation_context.domain.peer_group import (
    GRANULARITY_INDUSTRY,
    GRANULARITY_SECTOR,
    Peer,
    PeerFundamentals,
    PeerGroup,
)
from src.valuation_context.infrastructure.peer_industries import (
    DEFAULT_INDUSTRY_INDEX,
    IndustryIndex,
)
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
    normalize_sector,
)

# Cap on peer count. Capping bounds both the latency of the fundamentals fan-out
# and the influence of an outlier on a percentile; 12 is enough for a stable
# interquartile range without inviting a fan-out the budget cannot absorb.
DEFAULT_MAX_PEERS = 12

# Membership is static, so it is cached generously. The TTL exists to bound
# memory and to pick up catalog changes, not because peers move by the minute.
DEFAULT_TTL_SECONDS = 900.0


class _CacheEntry:
    __slots__ = ("group", "expires_at")

    def __init__(self, group: PeerGroup, expires_at: float) -> None:
        self.group = group
        self.expires_at = expires_at


def _default_sector_index(
    entries: Iterable[Mapping[str, str]],
) -> Dict[str, Tuple[str, ...]]:
    """Group catalog tickers by sector in the catalog's own vocabulary.

    Built once at construction. The catalog is a module-level list, so this is
    a one-off linear pass and every later resolution is a dict lookup.
    """
    grouped: Dict[str, List[str]] = {}
    for entry in entries:
        ticker = entry.get("ticker")
        sector = entry.get("sector")
        if not ticker or not sector:
            continue
        grouped.setdefault(sector.strip().casefold(), []).append(ticker.strip().upper())
    return {
        sector: tuple(sorted(tickers)) for sector, tickers in grouped.items()
    }


def _default_ticker_sectors(
    entries: Iterable[Mapping[str, str]],
) -> Dict[str, str]:
    """Ticker -> sector, for labelling peers with their own sector."""
    return {
        entry["ticker"].strip().upper(): entry["sector"]
        for entry in entries
        if entry.get("ticker") and entry.get("sector")
    }


class PeerGroupResolver:
    """Resolves a stock to a bounded peer group, and peers to their multiples.

    Resolution widens from industry to sector: industry peers are better peers
    but a small industry yields a noisy percentile, so below the profile's
    ``min_peers`` the group falls back to the sector and says so via
    ``granularity``. An unresolvable stock yields an *empty* group rather than an
    exception, because a stock with no peers is a normal, reportable condition.
    """

    def __init__(
        self,
        profile_registry: Optional[SectorProfileRegistry] = None,
        industry_index: Optional[IndustryIndex] = None,
        fundamentals_provider: Optional[Callable[[str], object]] = None,
        max_peers: int = DEFAULT_MAX_PEERS,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if not isinstance(max_peers, int) or isinstance(max_peers, bool):
            raise TypeError("max_peers must be an int")
        if max_peers < 1:
            raise ValueError(f"max_peers must be positive, got {max_peers}")
        if ttl_seconds < 0:
            raise ValueError(f"ttl_seconds must be non-negative, got {ttl_seconds}")
        self._registry = profile_registry or SectorProfileRegistry()
        self._industries = industry_index or DEFAULT_INDUSTRY_INDEX
        self._sector_tickers = _default_sector_index(NSE_TICKERS)
        self._ticker_sector = _default_ticker_sectors(NSE_TICKERS)
        self._max_peers = max_peers
        self._ttl = float(ttl_seconds)
        self._clock = clock or time.monotonic
        self._cache: Dict[Tuple[str, str, str], _CacheEntry] = {}
        # Injected in tests, or by a caller with a pre-warmed client. Left unset
        # the resolver builds its own lazily, so constructing one performs no I/O.
        self._fundamentals_provider = fundamentals_provider
        self._yahoo: Optional[object] = None

    @property
    def max_peers(self) -> int:
        return self._max_peers

    def resolve(
        self,
        sector: Optional[str],
        industry: Optional[str] = None,
        subject_ticker: Optional[str] = None,
    ) -> PeerGroup:
        """The peer group for a stock, or an empty group if there is none."""
        subject = (subject_ticker or "").strip().upper()
        sector_key = normalize_sector(sector)
        industry_key = (industry or "").strip().casefold()
        cache_key = (sector_key, industry_key, subject)
        entry = self._cache.get(cache_key)
        now = self._clock()
        if entry is not None and entry.expires_at > now:
            return entry.group

        group = self._resolve_uncached(sector_key, industry, industry_key, subject)
        if self._ttl > 0:
            if len(self._cache) > 1024:
                self._prune(now)
            self._cache[cache_key] = _CacheEntry(group, now + self._ttl)
        return group

    def _resolve_uncached(
        self,
        sector_key: str,
        industry: Optional[str],
        industry_key: str,
        subject: str,
    ) -> PeerGroup:
        min_peers = self._registry.resolve(sector_key).min_peers

        # Industry first: a bank is not a life insurer even though the catalog
        # files both under "Finance".
        if industry_key:
            candidates = self._industries.tickers_in(industry_key)
            if len(candidates) >= min_peers:
                return self._build_group(
                    candidates,
                    GRANULARITY_INDUSTRY,
                    subject,
                    sector_key=sector_key,
                )

        # Widen to the sector, which is where a small industry ends up.
        candidates = self._sector_tickers.get(sector_key, ())
        if not candidates:
            # No catalog members for this sector. Reported as an empty group, so
            # every relative signal built on it can state that it had no peers
            # rather than failing the request.
            return PeerGroup(
                members=(),
                granularity=GRANULARITY_SECTOR,
                subject_ticker=subject,
            )
        return self._build_group(
            candidates, GRANULARITY_SECTOR, subject, sector_key=sector_key
        )

    def _build_group(
        self,
        candidates: Tuple[str, ...],
        granularity: str,
        subject: str,
        sector_key: str = "",
    ) -> PeerGroup:
        members: List[Peer] = []
        for ticker in candidates:
            if ticker == subject:
                continue
            sector = self._ticker_sector.get(ticker, "")
            if not sector:
                # In the industry index but not in the catalog: no sector to
                # compare against, so it is not a peer.
                continue
            if sector_key and normalize_sector(sector) != sector_key:
                # An industry is a subset of a sector, so a candidate from
                # another sector is not a peer however well its industry label
                # matches. Better a short group than a cross-sector one.
                continue
            members.append(
                Peer(
                    ticker_symbol=ticker,
                    sector=sector,
                    industry=self._industries.industry_for(ticker) or "",
                )
            )
            if len(members) >= self._max_peers:
                break
        return PeerGroup(
            members=tuple(members),
            granularity=granularity,
            subject_ticker=subject,
        )

    def peer_fundamentals(
        self, peer_group: PeerGroup
    ) -> Mapping[str, PeerFundamentals]:
        """Fetch what the given peers have, best-effort and bounded.

        Never raises: an upstream failure removes a peer from the comparison
        rather than failing the assessment, because a missing peer lowers
        confidence and a raised error lowers availability to nothing.
        """
        provider = self._fundamentals_provider
        if provider is None:
            provider = self._yahoo_fundamentals
        results: Dict[str, PeerFundamentals] = {}
        for member in peer_group:
            try:
                fundamentals = provider(member.ticker_symbol)
            except Exception:  # noqa: BLE001 - a peer must not break the request
                continue
            if fundamentals is not None:
                results[member.ticker_symbol] = fundamentals
        return MappingProxyType(results)

    def _yahoo_fundamentals(self, ticker_symbol: str) -> Optional[PeerFundamentals]:
        if self._yahoo is None:
            # Imported here rather than at module scope so a caller that injects
            # a provider never pays for loading the upstream client.
            from src.clients.yahoo_finance import YahooFinanceClient

            self._yahoo = YahooFinanceClient()
        quote = self._yahoo.fetch_quote(ticker_symbol)
        values = getattr(quote, "values", None)
        if values is None or getattr(quote, "source", "none") == "none":
            return None
        return PeerFundamentals(
            ticker_symbol=ticker_symbol,
            pe=values.trailing_pe,
            pb=values.price_to_book,
            pcf=values.price_to_free_cash_flow,
            dividend_yield=values.dividend_yield,
            return_on_equity=values.return_on_equity,
            market_cap=values.market_cap,
            total_debt=values.total_debt,
            beta=values.beta,
        )

    def _prune(self, now: float) -> None:
        for key in [k for k, v in self._cache.items() if v.expires_at <= now]:
            del self._cache[key]

    def clear_cache(self) -> None:
        """Drop cached peer groups. For tests and after a catalog change."""
        self._cache.clear()

    def __repr__(self) -> str:
        return (
            f"PeerGroupResolver(sectors={len(self._sector_tickers)}, "
            f"max_peers={self._max_peers}, cached={len(self._cache)})"
        )
