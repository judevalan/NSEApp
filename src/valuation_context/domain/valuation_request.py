"""Everything a strategy is allowed to see, gathered before it is called.

The strategy used to receive a ``FinancialMetrics`` and nothing else, which is
why it had to hardcode thresholds: the sector, the peer set and the cost of
capital were all resolved somewhere it could not reach, so the only inputs
available were the ones a fixed threshold could be applied to.

Everything the model needs is in this object. It is built by the orchestrating
service — peers and macro resolved there, injected, not fetched here — so
``assess`` stays a pure function of its argument. That is the whole point of the
split: a valuation that is a function of its inputs can be reasoned about and
tested, and one that reaches out for data cannot.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from __future__ import annotations

from decimal import Decimal
from types import MappingProxyType
from typing import Mapping, Optional

from .frozen import FrozenValue, non_empty_text, optional_decimal
from .financial_metrics import FinancialMetrics
from .market_environment import MarketEnvironment
from .peer_group import PeerFundamentals, PeerGroup


class StockProfile(FrozenValue):
    """Who the company is, in the terms the model compares on.

    Carries its own market capitalisation rather than reading it from the metrics
    snapshot, so the profile stays a statement about identity and classification
    instead of becoming a second path to the same measurement.
    """

    def __init__(
        self,
        ticker_symbol: str,
        sector: Optional[str] = None,
        industry: Optional[str] = None,
        market_cap: Optional[object] = None,
    ) -> None:
        self._freeze(
            ticker_symbol=non_empty_text(ticker_symbol, "ticker symbol").upper(),
            sector=sector.strip() if isinstance(sector, str) and sector.strip() else None,
            industry=(
                industry.strip()
                if isinstance(industry, str) and industry.strip()
                else None
            ),
            market_cap=optional_decimal(market_cap, "market cap"),
        )

    @property
    def ticker_symbol(self) -> str:
        return self._ticker_symbol

    @property
    def sector(self) -> Optional[str]:
        return self._sector

    @property
    def industry(self) -> Optional[str]:
        return self._industry

    @property
    def market_cap(self) -> Optional[Decimal]:
        return self._market_cap

    @property
    def has_sector(self) -> bool:
        return self._sector is not None

    def __repr__(self) -> str:
        return (
            f"StockProfile({self._ticker_symbol}, sector={self._sector!r}, "
            f"industry={self._industry!r})"
        )


class ValuationRequest(FrozenValue):
    """The complete, already-resolved input to a valuation judgment.

    ``market_environment`` and ``peer_group`` are both optional. An assessment is
    still produced without either: the discount-rate-dependent methods are
    skipped and the relative signals report a thin sample. Degrading is the
    designed behaviour, because a company whose peers cannot be resolved is a
    company that still has a price.
    """

    def __init__(
        self,
        metrics: FinancialMetrics,
        stock_profile: StockProfile,
        peer_group: Optional[PeerGroup] = None,
        market_environment: Optional[MarketEnvironment] = None,
        peer_fundamentals: Optional[Mapping[str, PeerFundamentals]] = None,
    ) -> None:
        if not isinstance(metrics, FinancialMetrics):
            raise TypeError(
                f"metrics must be FinancialMetrics, got {type(metrics).__name__}"
            )
        if not isinstance(stock_profile, StockProfile):
            raise TypeError(
                f"stock_profile must be StockProfile, got {type(stock_profile).__name__}"
            )
        if peer_group is not None and not isinstance(peer_group, PeerGroup):
            raise TypeError(
                f"peer_group must be PeerGroup or None, got {type(peer_group).__name__}"
            )
        if market_environment is not None and not isinstance(
            market_environment, MarketEnvironment
        ):
            raise TypeError(
                "market_environment must be MarketEnvironment or None, got "
                f"{type(market_environment).__name__}"
            )
        self._freeze(
            metrics=metrics,
            stock_profile=stock_profile,
            peer_group=peer_group,
            market_environment=market_environment,
            peer_fundamentals=MappingProxyType(dict(peer_fundamentals or {})),
        )

    @property
    def metrics(self) -> FinancialMetrics:
        return self._metrics

    @property
    def stock_profile(self) -> StockProfile:
        return self._stock_profile

    @property
    def peer_group(self) -> Optional[PeerGroup]:
        return self._peer_group

    @property
    def market_environment(self) -> Optional[MarketEnvironment]:
        return self._market_environment

    @property
    def peer_fundamentals(self) -> Mapping[str, PeerFundamentals]:
        return self._peer_fundamentals

    @property
    def has_market_environment(self) -> bool:
        return self._market_environment is not None

    @property
    def has_peer_group(self) -> bool:
        return self._peer_group is not None and not self._peer_group.is_empty

    def peer_sample(self) -> list:
        """The fundamentals for the resolved peers, in peer order.

        The order follows the peer group rather than the fundamentals mapping,
        so a caller that compares sample sizes is comparing like with like.
        """
        if self._peer_group is None:
            return []
        return [
            self._peer_fundamentals[ticker]
            for ticker in self._peer_group.tickers
            if ticker in self._peer_fundamentals
        ]

    def __repr__(self) -> str:
        peers = self._peer_group.size if self._peer_group is not None else 0
        return (
            f"ValuationRequest({self._stock_profile.ticker_symbol}, "
            f"peers={peers}, environment={'yes' if self.has_market_environment else 'no'})"
        )
