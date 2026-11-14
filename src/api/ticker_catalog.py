"""
TickerCatalog — offline-first ticker search and retrieval service.

Primary source: the bundled seed catalog (200+ NSE tickers). MongoDB is
optional and only acts as a cache layer; search and listing MUST work even
when MongoDB is unavailable. Search results are ranked deterministically:

1. exact ticker match
2. ticker prefix matches
3. company-name matches (prefix, then substring)
4. alphabetical order within each group

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/ticker-catalog/spec.md
Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/rest-api-endpoint/spec.md
"""

import logging
from dataclasses import dataclass
from typing import Optional

from .models import TickerSuggestion, TickerListResponse
from .ticker_seed import NSE_TICKERS, POPULAR_TICKERS

logger = logging.getLogger(__name__)

# MongoDB collection name (optional cache layer only)
TICKERS_COLLECTION = "tickers"

# Default search result limit
DEFAULT_SEARCH_LIMIT = 20

# Rank scores (higher = more relevant)
SCORE_EXACT_TICKER = 100
SCORE_PREFIX_TICKER = 80
SCORE_PREFIX_NAME = 60
SCORE_SUBSTRING_NAME = 30
SCORE_SUBSTRING_TICKER = 40


@dataclass
class SearchResult:
    """Internal search result with relevance scoring."""
    ticker: str
    company_name: str
    sector: str
    exchange: str
    source: str
    score: int = 0  # Higher = more relevant


def relevance_score(ticker: str, company_name: str, query: str) -> int:
    """Deterministic relevance score for a catalog entry against a query.

    Ranking (higher is more relevant):
    - exact ticker match: 100
    - ticker starts with query: 80
    - company name starts with query: 60
    - ticker contains query: 40
    - company name contains query: 30
    - otherwise: 0
    """
    q = query.upper()
    ticker_u = ticker.upper()
    name_u = company_name.upper()
    if ticker_u == q:
        return SCORE_EXACT_TICKER
    if ticker_u.startswith(q):
        return SCORE_PREFIX_TICKER
    if name_u.startswith(q):
        return SCORE_PREFIX_NAME
    if q in ticker_u:
        return SCORE_SUBSTRING_TICKER
    if q in name_u:
        return SCORE_SUBSTRING_NAME
    return 0


class TickerCatalog:
    """Offline-first ticker search and retrieval service.

    Features:
    - Seed-catalog-backed search and listing (works without MongoDB/network)
    - Deterministic, case-insensitive, relevance-ranked search
    - Optional MongoDB cache: seeded entries are upserted when available
    - Paginated listing with sector filtering
    - Empty search returns popular tickers alphabetically
    """

    def __init__(self, mongo_db=None, yahoo_adapter=None):
        """Initialize TickerCatalog.

        Args:
            mongo_db: Optional pymongo Database instance (cache layer only)
            yahoo_adapter: Kept for interface compatibility; not required.
        """
        self._db = mongo_db
        self._collection = (
            mongo_db[TICKERS_COLLECTION] if mongo_db is not None else None
        )
        self._yahoo = yahoo_adapter
        self._seeded = False

    # ── Public API ──────────────────────────────────────────────

    async def search(
        self,
        query: str,
        limit: int = DEFAULT_SEARCH_LIMIT,
    ) -> list[TickerSuggestion]:
        """Search tickers by name or symbol.

        Args:
            query: Search text (ticker or company name, case-insensitive)
            limit: Maximum results to return (default 20)

        Returns:
            List of TickerSuggestion sorted by relevance (best match first).
            Empty list if no matches found.

        Behavior:
            - Empty/whitespace query → popular tickers, alphabetical
            - Matches are ranked: exact ticker > ticker prefix > name prefix
              > ticker substring > name substring, alphabetical within rank
        """
        q = query.strip() if query else ""

        # Empty query → popular tickers (alphabetical)
        if not q:
            return self._get_popular_tickers()

        results = self._search_seed(q, limit)
        return [self._to_suggestion(r) for r in results[:limit]]

    async def list_all(
        self,
        sector: Optional[str] = None,
        exchange: str = "NSE",
        page: int = 1,
        page_size: int = 50,
        q: Optional[str] = None,
        sort: str = "ticker",
    ) -> TickerListResponse:
        """List tickers with optional query, sector filter, sorting, and pagination.

        Args:
            sector: Filter by sector (e.g., "Finance", "Technology"). None = all.
            exchange: Exchange filter (default "NSE")
            page: Page number (1-based)
            page_size: Items per page (default 50)
            q: Optional search text (substring match on ticker or company name)
            sort: ``"ticker"`` (alphabetical, default) or ``"relevance"``
                (relevance-ranked; only differs from alphabetical when ``q`` is set)

        Returns:
            TickerListResponse with items, total count, and pagination info
        """
        page = max(1, int(page))
        page_size = max(1, int(page_size))
        query = (q or "").strip()

        entries = [e for e in NSE_TICKERS if e.get("exchange", "NSE") == exchange]
        if sector:
            entries = [e for e in entries if e.get("sector", "").lower() == sector.lower()]
        if query:
            qu = query.upper()
            entries = [
                e for e in entries
                if qu in e["ticker"].upper() or qu in e["company_name"].upper()
            ]

        if sort == "relevance" and query:
            entries = sorted(
                entries,
                key=lambda e: (
                    -relevance_score(e["ticker"], e["company_name"], query),
                    e["ticker"],
                ),
            )
        else:
            entries = sorted(entries, key=lambda e: e["ticker"])

        total = len(entries)
        total_pages = max(1, (total + page_size - 1) // page_size)
        start = (page - 1) * page_size
        chunk = entries[start : start + page_size]

        items = [
            TickerSuggestion(
                ticker=e["ticker"],
                company_name=e["company_name"],
                sector=e.get("sector", ""),
                exchange=e.get("exchange", "NSE"),
                source="catalog",
            )
            for e in chunk
        ]

        return TickerListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    async def seed_if_empty(self) -> int:
        """Seed the (optional) MongoDB tickers collection if it's empty.

        Never required: the seed catalog is always available in-memory.

        Returns:
            Number of documents inserted (0 if unavailable/already seeded).
        """
        if self._collection is None:
            return 0
        if self._seeded:
            return 0
        try:
            existing = self._collection.count_documents({})
            if existing > 0:
                self._seeded = True
                return 0
            docs = [
                {
                    "ticker": entry["ticker"],
                    "company_name": entry["company_name"],
                    "sector": entry["sector"],
                    "exchange": "NSE",
                }
                for entry in NSE_TICKERS
            ]
            if docs:
                self._collection.insert_many(docs)
            self._seeded = True
            logger.info("Seeded %d tickers into MongoDB.", len(docs))
            return len(docs)
        except Exception as exc:
            logger.debug("MongoDB seeding unavailable (%s); using seed catalog.", exc)
            return 0

    async def ensure_indexes(self) -> None:
        """Create MongoDB indexes for the tickers collection (optional)."""
        if self._collection is None:
            return
        try:
            from pymongo import ASCENDING, TEXT  # type: ignore

            self._collection.create_index(
                [("ticker", ASCENDING), ("exchange", ASCENDING)],
                unique=True,
                name="idx_ticker_exchange_unique",
            )
            self._collection.create_index(
                [("company_name", TEXT)],
                name="idx_company_name_text",
            )
            self._collection.create_index(
                [("sector", ASCENDING)],
                name="idx_sector",
            )
            logger.info("TickerCatalog indexes ensured.")
        except Exception as exc:
            logger.debug("MongoDB indexes unavailable (%s); skipping.", exc)

    # ── Internal Methods ────────────────────────────────────────

    def _search_seed(self, query: str, limit: int) -> list[SearchResult]:
        """Search the in-memory seed catalog with deterministic ranking.

        Ranking (score, descending):
        - exact ticker match: 100
        - ticker starts with query: 80
        - company name starts with query: 60
        - ticker contains query: 40
        - company name contains query: 30

        Within each rank group results are alphabetical by ticker.
        """
        scored = [
            (relevance_score(e["ticker"], e["company_name"], query), e)
            for e in NSE_TICKERS
        ]
        scored = [(s, e) for s, e in scored if s > 0]
        scored.sort(key=lambda pair: (-pair[0], pair[1]["ticker"]))
        return [
            SearchResult(
                ticker=e["ticker"],
                company_name=e["company_name"],
                sector=e.get("sector", ""),
                exchange=e.get("exchange", "NSE"),
                source="catalog",
                score=s,
            )
            for s, e in scored
        ]

    def _get_popular_tickers(self) -> list[TickerSuggestion]:
        """Return popular/blue-chip tickers for an empty query, alphabetically."""
        by_ticker = {entry["ticker"]: entry for entry in NSE_TICKERS}
        items = []
        for ticker in POPULAR_TICKERS:
            entry = by_ticker.get(ticker)
            if entry is not None:
                items.append(TickerSuggestion(
                    ticker=entry["ticker"],
                    company_name=entry["company_name"],
                    sector=entry.get("sector", ""),
                    exchange=entry.get("exchange", "NSE"),
                    source="catalog",
                ))
        items.sort(key=lambda s: s.ticker)
        return items

    @staticmethod
    def _to_suggestion(r: SearchResult) -> TickerSuggestion:
        return TickerSuggestion(
            ticker=r.ticker,
            company_name=r.company_name,
            sector=r.sector,
            exchange=r.exchange,
            source=r.source,
        )