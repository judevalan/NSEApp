"""Optional ticker -> industry index, kept local on purpose.

Industry is *finer* than sector, and finer peers are better peers: a bank is
not a life insurer, even though both sit in the catalog's "Finance" sector. But
industry classification is a data problem, not a code problem, and the bundled
catalog carries only ticker, company and sector. So industry membership lives
here as a small, explicit, hand-maintained index.

Two properties matter and both are deliberate:

* It is local. Resolving *membership* must never need a network call, because
  membership resolution sits on the request path inside a 500ms budget.
* It is optional. A ticker absent from the index is not an error; the resolver
  simply stays at sector granularity. This keeps the index from becoming a
  mandatory data dependency that has to be complete before anything works.

Every ticker listed here is present in ``NSE_TICKERS``: an index entry pointing
at a ticker the catalog does not know would be a peer that can never be labelled
with a sector, so a test keeps the two lists in agreement.

Reference: openspec/changes/valuation-model-v2/design.md (decision D10)
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Dict, Iterator, Mapping, Optional, Tuple

# The first index covers Finance, because that is the sector whose peers differ
# most within the sector label: a deposit-taking bank, a life insurer and a
# leasing company do not share a multiple. Sectors outside this table resolve at
# sector granularity, which is correct rather than degraded.
_TICKER_INDUSTRY: Mapping[str, str] = MappingProxyType(
    {
        # Deposits-taking and universal banks
        "SBIN": "Banks",
        "HDFCBANK": "Banks",
        "ICICIBANK": "Banks",
        "AXISBANK": "Banks",
        "KOTAKBANK": "Banks",
        "PNB": "Banks",
        "BANKBARODA": "Banks",
        "CANBK": "Banks",
        "UNIONBANK": "Banks",
        "INDUSINDBK": "Banks",
        "FEDERALBNK": "Banks",
        "IDFCFIRSTB": "Banks",
        "BANDHANBNK": "Banks",
        "AUBANK": "Banks",
        # Life and general insurance
        "HDFCLIFE": "Insurance",
        "SBILIFE": "Insurance",
        "ICICIPRULI": "Insurance",
        "LICI": "Insurance",
        # Non-banking finance: leasing, housing finance, retail lending
        "BAJFINANCE": "Non-Banking Finance",
        "CHOLAFIN": "Non-Banking Finance",
        "MUTHOOTFIN": "Non-Banking Finance",
        "MANAPPURAM": "Non-Banking Finance",
        "SRTRANSFIN": "Non-Banking Finance",
        "HDFC": "Non-Banking Finance",
        # Holding companies: a financial conglomerate is neither a bank nor an
        # insurer, and its multiple is a blend of the two.
        "BAJAJFINSV": "Financial Conglomerates",
        "CRISIL": "Financial Conglomerates",
        # Exchanges, clearing and broking
        "BSE": "Exchanges & Broking",
        "IEX": "Exchanges & Broking",
        "CDSL": "Exchanges & Broking",
        "MCX": "Exchanges & Broking",
    }
)


class IndustryIndex:
    """Read-only lookups over the hand-maintained ticker -> industry mapping.

    Deliberately not thread-safe with a lock: reads of an immutable mapping need
    none, and a peer resolver is on the hot path.
    """

    def __init__(self, mapping: Optional[Mapping[str, str]] = None) -> None:
        source = _TICKER_INDUSTRY if mapping is None else mapping
        self._by_ticker: Mapping[str, str] = MappingProxyType(
            {ticker.strip().upper(): industry for ticker, industry in source.items()}
        )
        grouped: Dict[str, list] = {}
        display: Dict[str, str] = {}
        for ticker, industry in self._by_ticker.items():
            key = industry.strip().casefold()
            grouped.setdefault(key, []).append(ticker)
            display.setdefault(key, industry.strip())
        # Keyed casefolded so lookups tolerate spelling, with the display name
        # kept alongside it so callers still get a readable label.
        self._by_industry: Mapping[str, Tuple[str, ...]] = MappingProxyType(
            {industry: tuple(sorted(tickers)) for industry, tickers in grouped.items()}
        )
        self._industry_names: Mapping[str, str] = MappingProxyType(display)

    def industry_for(self, ticker_symbol: Optional[str]) -> Optional[str]:
        """The industry for a ticker, or ``None`` when it is not indexed."""
        if not ticker_symbol or not isinstance(ticker_symbol, str):
            return None
        return self._by_ticker.get(ticker_symbol.strip().upper())

    def tickers_in(self, industry: Optional[str]) -> Tuple[str, ...]:
        """Index members of an industry, sorted, empty when unknown."""
        if not industry or not isinstance(industry, str):
            return ()
        return self._by_industry.get(industry.strip().casefold(), ())

    def industry_name(self, industry: Optional[str]) -> Optional[str]:
        """The canonical spelling of an industry, or ``None`` if unknown."""
        if not industry or not isinstance(industry, str):
            return None
        return self._industry_names.get(industry.strip().casefold())

    @property
    def industries(self) -> Tuple[str, ...]:
        return tuple(
            self._industry_names[key] for key in self._by_industry  # noqa: SIM118
        )

    def __len__(self) -> int:
        return len(self._by_ticker)

    def __contains__(self, ticker_symbol: object) -> bool:
        return isinstance(ticker_symbol, str) and ticker_symbol.strip().upper() in (
            self._by_ticker
        )

    def __iter__(self) -> Iterator[str]:
        return iter(self._by_ticker)

    def __repr__(self) -> str:
        return (
            f"IndustryIndex(tickers={len(self._by_ticker)}, "
            f"industries={len(self._by_industry)})"
        )


# The shared instance. The resolver holds one of these rather than a copy per
# request; a caller with a different mapping can construct its own.
DEFAULT_INDUSTRY_INDEX = IndustryIndex()
