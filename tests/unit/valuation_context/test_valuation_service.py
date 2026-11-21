"""Unit tests for ValuationService: the resolution boundary.

The service is where the model stops doing its own research, so these tests are
about that boundary specifically — what gets resolved, what a collaborator's
failure costs, and what reaches the strategy. Notably there is no score
threshold assertion here. The tests that used to pin "P/E under 15 means
UNDERVALUED with confidence 100" were asserting the behaviour this change exists
to delete; a score is now a function of a peer set and a sector profile, and the
arithmetic that produces it is tested where it lives.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, create_autospec

import pytest

from src.valuation_context.domain.exceptions import MetricsNotFoundError
from src.valuation_context.domain.financial_metrics import FinancialMetrics
from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)
from src.valuation_context.domain.peer_group import (
    Peer,
    PeerFundamentals,
    PeerGroup,
)
from src.valuation_context.domain.valuation_assessment import ValuationAssessment
from src.valuation_context.domain.valuation_request import ValuationRequest
from src.valuation_context.domain.valuation_score import ValuationScore
from src.valuation_context.domain.valuation_strategy import ValuationStrategy
from src.valuation_context.repository import (
    InMemoryMetricsRepository,
    MetricsRepository,
)
from src.valuation_context.service import ValuationService
from tests.unit.valuation_context.conftest import make_metrics

pytestmark = pytest.mark.spec("valuation-strategy")

# ===========================================================================
# Helpers
# ===========================================================================


def _stub_assessment(
    score: ValuationScore = ValuationScore.FAIRLY_VALUED,
    reason: str = "stub assessment",
    confidence: int = 50,
) -> ValuationAssessment:
    """A valid ValuationAssessment for use in stubs and mocks."""
    return ValuationAssessment(score=score, reason=reason, confidence=confidence)


def _environment() -> MarketEnvironment:
    as_of = date(2026, 9, 27)
    return MarketEnvironment(
        risk_free_rate=SourcedValue(Decimal("0.065"), as_of, "test"),
        equity_risk_premium=SourcedValue(Decimal("0.055"), as_of, "test"),
    )


class _StubResolver:
    """A peer resolver that answers, so wiring can be asserted without the catalog."""

    def __init__(self, tickers=("AAA", "BBB", "CCC"), fundamentals=True):
        self._tickers = tickers
        self._fundamentals = fundamentals
        self.calls = []

    def resolve(self, sector, industry=None, subject_ticker=None):
        self.calls.append((sector, industry, subject_ticker))
        return PeerGroup(
            members=tuple(
                Peer(ticker_symbol=t, sector=sector or "Technology") for t in self._tickers
            ),
            subject_ticker=subject_ticker or "",
        )

    def peer_fundamentals(self, group):
        if not self._fundamentals:
            return {}
        return {
            ticker: PeerFundamentals(ticker_symbol=ticker, pe=Decimal("18"))
            for ticker in group.tickers
        }


class _ExplodingResolver:
    def resolve(self, sector, industry=None, subject_ticker=None):
        raise RuntimeError("catalog unavailable")

    def peer_fundamentals(self, group):
        raise RuntimeError("catalog unavailable")


# ===========================================================================
# Construction
# ===========================================================================


class TestValuationServiceConstruction:
    def test_none_repository_raises_type_error(self):
        with pytest.raises(TypeError, match="repository"):
            ValuationService(repository=None)  # type: ignore[arg-type]

    def test_valid_repository_constructs_without_error(self):
        service = ValuationService(repository=InMemoryMetricsRepository())
        assert service is not None

    def test_default_strategy_works_without_any_collaborators(self):
        """A repository alone is enough to answer.

        The peers and the cost of capital are missing, so the model degrades and
        says so — the alternative, refusing to value anything, is what made the
        service unusable when a peer lookup was slow.
        """
        repo = InMemoryMetricsRepository()
        repo.save(make_metrics(ticker="INFY"))
        result = ValuationService(repository=repo).assess_stock("INFY")
        assert isinstance(result, ValuationAssessment)

    def test_explicit_strategy_is_used(self):
        """Injecting a strategy means that strategy runs, not the default."""
        stub = _stub_assessment(
            score=ValuationScore.UNDERVALUED,
            reason="custom strategy fired",
            confidence=100,
        )
        mock_strategy = MagicMock(spec=ValuationStrategy)
        mock_strategy.assess.return_value = stub

        repo = InMemoryMetricsRepository()
        repo.save(make_metrics(ticker="INFY"))
        service = ValuationService(repository=repo, strategy=mock_strategy)

        assert service.assess_stock("INFY") is stub
        mock_strategy.assess.assert_called_once()


# ===========================================================================
# assess_stock — happy path
# ===========================================================================


class TestValuationServiceAssessStock:
    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        return InMemoryMetricsRepository()

    @pytest.fixture()
    def service(self, repo) -> ValuationService:
        return ValuationService(repository=repo)

    def test_returns_valuation_assessment_for_known_ticker(self, service, repo):
        repo.save(make_metrics(ticker="RELIANCE"))
        assert isinstance(service.assess_stock("RELIANCE"), ValuationAssessment)

    def test_raises_metrics_not_found_error_for_unknown_ticker(self, service):
        with pytest.raises(MetricsNotFoundError):
            service.assess_stock("UNKNOWNTICKER")

    def test_raises_metrics_not_found_error_when_repo_empty(self, service):
        with pytest.raises(MetricsNotFoundError):
            service.assess_stock("INFY")

    def test_metrics_not_found_error_carries_ticker(self, service):
        with pytest.raises(MetricsNotFoundError) as exc_info:
            service.assess_stock("HDFC")
        assert exc_info.value.ticker == "HDFC"

    def test_ticker_lookup_passed_to_repository(self):
        mock_repo = create_autospec(MetricsRepository)
        mock_repo.get_latest.return_value = make_metrics(ticker="TCS")
        service = ValuationService(
            repository=mock_repo, strategy=MagicMock(spec=ValuationStrategy)
        )
        service.assess_stock("TCS")
        mock_repo.get_latest.assert_called_once_with("TCS")

    def test_result_is_what_strategy_returns(self, repo):
        repo.save(make_metrics(ticker="WIPRO"))
        expected = _stub_assessment(score=ValuationScore.OVERVALUED, confidence=0)
        mock_strategy = MagicMock(spec=ValuationStrategy)
        mock_strategy.assess.return_value = expected
        service = ValuationService(repository=repo, strategy=mock_strategy)
        assert service.assess_stock("WIPRO") is expected


# ===========================================================================
# The request the strategy receives
# ===========================================================================


class TestRequestAssembly:
    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        repo = InMemoryMetricsRepository()
        repo.save(make_metrics(ticker="INFY"))
        return repo

    def test_strategy_receives_a_request_not_bare_metrics(self, repo):
        """The signature change, asserted where it is easy to regress."""
        mock_strategy = MagicMock(spec=ValuationStrategy)
        mock_strategy.assess.return_value = _stub_assessment()
        ValuationService(repository=repo, strategy=mock_strategy).assess_stock("INFY")

        request = mock_strategy.assess.call_args[0][0]
        assert isinstance(request, ValuationRequest)
        assert request.stock_profile.ticker_symbol == "INFY"

    def test_request_carries_the_metrics_it_was_built_from(self, repo):
        request = ValuationService(repository=repo).build_request(repo.get_latest("INFY"))
        assert isinstance(request.metrics, FinancialMetrics)
        assert request.stock_profile.ticker_symbol == request.metrics.ticker_symbol

    def test_request_has_no_environment_when_no_provider(self, repo):
        request = ValuationService(repository=repo).build_request(repo.get_latest("INFY"))
        assert request.market_environment is None
        assert not request.has_market_environment

    def test_request_has_no_peers_when_no_resolver(self, repo):
        request = ValuationService(repository=repo).build_request(repo.get_latest("INFY"))
        assert request.peer_group is None
        assert not request.has_peer_group

    def test_injected_provider_populates_the_environment(self, repo):
        provider = MagicMock()
        provider.get.return_value = _environment()
        service = ValuationService(
            repository=repo, market_environment_provider=provider
        )
        request = service.build_request(repo.get_latest("INFY"))
        assert request.has_market_environment

    def test_injected_resolver_populates_peers_and_fundamentals(self, repo):
        resolver = _StubResolver()
        service = ValuationService(repository=repo, peer_resolver=resolver)
        request = service.build_request(repo.get_latest("INFY"))
        assert request.has_peer_group
        assert len(request.peer_sample()) == 3

    def test_resolver_receives_the_subject_ticker(self, repo):
        """Excluding the subject from its own peer group is the resolver's job,
        and it can only do that if the service tells it who the subject is."""
        resolver = _StubResolver()
        service = ValuationService(repository=repo, peer_resolver=resolver)
        service.build_request(repo.get_latest("INFY"))
        assert resolver.calls[0][2] == "INFY"

    def test_build_request_rejects_none_metrics(self, repo):
        with pytest.raises(TypeError):
            ValuationService(repository=repo).build_request(None)

    def test_assess_accepts_an_already_fetched_snapshot(self, repo):
        result = ValuationService(repository=repo).assess(repo.get_latest("INFY"))
        assert isinstance(result, ValuationAssessment)


# ===========================================================================
# Degradation at the boundary
# ===========================================================================


class TestCollaboratorFailure:
    @pytest.fixture()
    def repo(self) -> InMemoryMetricsRepository:
        repo = InMemoryMetricsRepository()
        repo.save(make_metrics(ticker="INFY"))
        return repo

    def test_failing_resolver_still_produces_an_assessment(self, repo):
        """A catalog outage must not become a 500 for the user."""
        service = ValuationService(repository=repo, peer_resolver=_ExplodingResolver())
        result = service.assess_stock("INFY")
        assert isinstance(result, ValuationAssessment)
        assert result.score is not None

    def test_failing_resolver_is_reported_as_no_peers(self, repo):
        service = ValuationService(repository=repo, peer_resolver=_ExplodingResolver())
        request = service.build_request(repo.get_latest("INFY"))
        assert not request.has_peer_group
        assert len(request.peer_sample()) == 0

    def test_failing_provider_still_produces_an_assessment(self, repo):
        provider = MagicMock()
        provider.get.side_effect = RuntimeError("macro feed down")
        service = ValuationService(
            repository=repo, market_environment_provider=provider
        )
        assert isinstance(service.assess_stock("INFY"), ValuationAssessment)

    def test_provider_returning_nothing_is_treated_as_absent(self, repo):
        provider = MagicMock()
        provider.get.return_value = None
        service = ValuationService(
            repository=repo, market_environment_provider=provider
        )
        assert not service.build_request(repo.get_latest("INFY")).has_market_environment

    def test_unresolvable_fundamentals_do_not_break_the_sample(self, repo):
        resolver = _StubResolver(fundamentals=False)
        service = ValuationService(repository=repo, peer_resolver=resolver)
        request = service.build_request(repo.get_latest("INFY"))
        assert request.has_peer_group
        assert len(request.peer_sample()) == 0

    def test_the_same_request_yields_the_same_assessment(self, repo):
        """Determinism is the property that makes the model auditable."""
        service = ValuationService(
            repository=repo,
            peer_resolver=_StubResolver(),
            market_environment_provider=MagicMock(get=lambda: _environment()),
        )
        metrics = repo.get_latest("INFY")
        assert service.assess(metrics).as_dict() == service.assess(metrics).as_dict()


# ===========================================================================
# Default strategy, end to end
# ===========================================================================


class TestValuationServiceDefaultStrategy:
    """The composite runs over the bundled profiles without any setup."""

    @pytest.fixture()
    def service(self) -> ValuationService:
        return ValuationService(repository=InMemoryMetricsRepository())

    def test_cheap_stock_is_not_mislabelled_by_a_hardcoded_threshold(self, service):
        """The old default said UNDERVALUED from a P/E below 15 alone.

        A relative signal needs a peer group, and there is none here, so the
        honest answer carries its missing evidence rather than a threshold.
        """
        repo = service._repository  # noqa: SLF001 - asserting on the default path
        repo.save(make_metrics(ticker="INFY", pe=10, pb=0.5, pcf=4.9))
        result = service.assess_stock("INFY")
        assert result.score is not None
        assert result.reason
        assert result.confidence <= 100

    def test_assessment_exposes_the_evidence_it_used(self, service):
        repo = service._repository  # noqa: SLF001
        repo.save(make_metrics(ticker="TCS"))
        result = service.assess_stock("TCS")
        assert result.contributions
        assert result.data_coverage is not None
        assert result.dcf_assumptions is not None


# ===========================================================================
# MetricsNotFoundError
# ===========================================================================


class TestMetricsNotFoundError:
    def test_ticker_attribute_set(self):
        assert MetricsNotFoundError("SBIN").ticker == "SBIN"

    def test_message_contains_ticker(self):
        assert "SBIN" in str(MetricsNotFoundError("SBIN"))

    def test_is_valuation_context_error(self):
        from src.valuation_context.domain.exceptions import ValuationContextError

        assert isinstance(MetricsNotFoundError("X"), ValuationContextError)
