"""ValuationService: resolve everything, then hand the strategy one request.

This is the boundary where the model stops doing its own research. The service
looks up the metrics snapshot, asks the peer resolver for a sector group, asks
the market-environment provider for a cost-of-capital input, and packs the
results into a ``ValuationRequest``. The strategy that follows touches no I/O at
all, which is what makes its output reproducible and its tests fast.

Every collaborator is optional. A service constructed with only a repository
still answers — peers, macro inputs and the profile all degrade to unavailable,
and the assessment says which of them were missing and what that cost.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from typing import Mapping, Optional

from .domain.composite import FundamentalValuationStrategy
from .domain.exceptions import MetricsNotFoundError
from .domain.financial_metrics import FinancialMetrics
from .domain.market_environment import MarketEnvironment
from .domain.peer_group import PeerFundamentals
from .domain.valuation_assessment import ValuationAssessment
from .domain.valuation_request import StockProfile, ValuationRequest
from .domain.valuation_strategy import ValuationStrategy
from .infrastructure.sector_profile_registry import SectorProfileRegistry
from .repository import MetricsRepository


class ValuationService:
    """Orchestrates: fetch metrics → resolve inputs → assess → return assessment.

    Args:
        repository: MetricsRepository to fetch metrics from
        strategy: ValuationStrategy to apply; defaults to the single
            ``FundamentalValuationStrategy`` over the bundled sector profiles
        profile_registry: sector profile registry, used by the default strategy
        peer_resolver: optional peer resolver; without one, no peer group is
            resolved and every relative signal abstains with that reason
        market_environment_provider: optional provider; without one, no discount
            rate exists and the DCF and justified-multiple methods are skipped
    """

    def __init__(
        self,
        repository: MetricsRepository,
        strategy: Optional[ValuationStrategy] = None,
        profile_registry: Optional[SectorProfileRegistry] = None,
        peer_resolver=None,
        market_environment_provider=None,
    ) -> None:
        if repository is None:
            raise TypeError("repository cannot be None")
        self._repository = repository
        self._profiles = profile_registry or SectorProfileRegistry()
        self._peer_resolver = peer_resolver
        self._environments = market_environment_provider
        self._strategy = strategy or FundamentalValuationStrategy(self._profiles)

    @property
    def repository(self):
        """The metrics repository this service reads from."""
        return self._repository

    @property
    def strategy(self):
        """The strategy this service assesses through.

        Exposed because a caller that injected one needs to know it is the one
        in use, and a caller that did not needs to see that a default was built
        instead. ``StockQueryService`` exposes its collaborators for the same
        reason.
        """
        return self._strategy

    @property
    def profile_registry(self):
        """The sector profiles this service resolves against."""
        return self._profiles

    @property
    def peer_resolver(self):
        """The injected peer resolver, or None when the caller resolves peers.

        None is a real state, not a gap: the API layer assembles the request
        itself so it can hold the request to a latency budget, and in that
        arrangement the service is handed peers it did not look up.
        """
        return self._peer_resolver

    @property
    def market_environment_provider(self):
        """The injected macro provider, or None under the same arrangement."""
        return self._environments

    def assess_stock(self, ticker_symbol: str) -> ValuationAssessment:
        """Fetch the latest metrics for a ticker and return its assessment.

        Args:
            ticker_symbol: Stock ticker string (e.g. "SBIN")

        Returns:
            ValuationAssessment produced by the injected strategy

        Raises:
            MetricsNotFoundError: If no metrics exist for the ticker
        """
        metrics = self._repository.get_latest(ticker_symbol)
        if metrics is None:
            raise MetricsNotFoundError(ticker_symbol)
        return self._strategy.assess(self.build_request(metrics))

    def assess(self, metrics: FinancialMetrics) -> ValuationAssessment:
        """Assess an already-fetched metrics snapshot."""
        return self.assess_request(self.build_request(metrics))

    def assess_request(self, request: ValuationRequest) -> ValuationAssessment:
        """Assess a request the caller assembled.

        The orchestrating layer uses this when it resolved the inputs itself —
        the API layer does, because it has the stock aggregate and a latency
        budget, and only the caller can decide whether peer resolution was worth
        the time it cost.
        """
        if not isinstance(request, ValuationRequest):
            raise TypeError(
                f"request must be ValuationRequest, got {type(request).__name__}"
            )
        return self._strategy.assess(request)

    def build_request(self, metrics: FinancialMetrics) -> ValuationRequest:
        """Resolve the inputs the strategy needs and package them.

        The resolution is deliberately fault-tolerant. A resolver that raises, a
        provider with no environment behind it, an unknown sector — none of
        these should cost the caller their assessment, and each of them
        degrades to an unavailable input that the reason string can name.
        """
        if metrics is None:
            raise TypeError("metrics cannot be None")
        profile = self._stock_profile(metrics)
        group = self._peer_group(profile)
        return ValuationRequest(
            stock_profile=profile,
            metrics=metrics,
            market_environment=self._market_environment(),
            peer_group=group,
            peer_fundamentals=self._peer_fundamentals(group),
        )

    def _stock_profile(self, metrics: FinancialMetrics) -> StockProfile:
        """The subject as the model needs to see it.

        Market capitalisation comes from the metrics snapshot rather than from
        the price, because the price is a point in time and the cap is what the
        per-share and leverage calculations are denominated in.
        """
        return StockProfile(
            ticker_symbol=metrics.ticker_symbol,
            sector=_text(metrics.sector),
            industry=_text(metrics.industry),
            market_cap=_number(metrics.market_cap),
        )

    def _peer_group(self, profile: StockProfile):
        if self._peer_resolver is None:
            return None
        return _safely(
            self._peer_resolver.resolve,
            profile.sector,
            profile.industry,
            profile.ticker_symbol,
        )

    def _peer_fundamentals(self, group) -> dict:
        """Fundamentals for the peers that were actually resolved.

        Read from the group rather than re-resolving it, so the sample the
        strategy scores is the same group that was asked for. A peer whose
        fundamentals cannot be fetched is simply absent, which thins the sample
        and lowers confidence rather than being filled in with a zero.
        """
        if self._peer_resolver is None or group is None:
            return {}
        getter = getattr(self._peer_resolver, "peer_fundamentals", None)
        if getter is None:
            return {}
        resolved = _safely(getter, group)
        if isinstance(resolved, Mapping):
            return {
                ticker: value
                for ticker, value in resolved.items()
                if isinstance(value, PeerFundamentals)
            }
        return {}

    def _market_environment(self) -> Optional[MarketEnvironment]:
        if self._environments is None:
            return None
        value = _safely(self._environments.get)
        return value if isinstance(value, MarketEnvironment) else None

    def get_metrics(self, ticker_symbol: str) -> FinancialMetrics:
        """Return the latest metrics snapshot for a ticker."""
        metrics = self._repository.get_latest(ticker_symbol)
        if metrics is None:
            raise MetricsNotFoundError(ticker_symbol)
        return metrics

    def get_latest_with_quality(self, ticker_symbol: str):
        """Return repository data-quality info when the repository supports it.

        Live repositories surface degraded fetches (metrics=None with
        ``missing_fields``/``confidence``) through this method so the API can
        report partial data honestly instead of dropping it.
        """
        fetcher = getattr(self._repository, "get_latest_with_quality", None)
        if fetcher is None:
            return None
        return fetcher(ticker_symbol)


def _safely(call, *args):
    """Call a collaborator, treating any failure as an unavailable input."""
    try:
        return call(*args)
    except Exception:  # noqa: BLE001 - see _peer_group
        return None


def _text(field) -> Optional[str]:
    if field is None:
        return None
    value = getattr(field, "value", field)
    return None if value is None else str(value)


def _number(field):
    if field is None:
        return None
    return getattr(field, "value", field)
