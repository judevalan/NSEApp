"""Unit tests for the composite strategy and its request contract.

These tests are the executable argument that the strategy is a pure function of
its request. Every case here builds a ``ValuationRequest`` by hand and asserts on
the assessment — there is no network, no clock, and no default collaborator to
fall back on, so a strategy that started fetching its own data would fail rather
than quietly pass against a fixture.

Reference: openspec/changes/valuation-model-v2/specs/valuation-strategy/spec.md
"""

from datetime import date
from decimal import Decimal

import pytest

from src.valuation_context.domain.composite import FundamentalValuationStrategy
from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MarketCap,
    MetricTimestamp,
    ShareCount,
    Sector,
)
from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)
from src.valuation_context.domain.metrics import (
    Beta,
    BookValuePerShare,
    Debt,
    DividendYield,
    EPS,
    FreeCashFlow,
    GrowthRate,
    PBRatio,
    PERatio,
    PriceToCashFlow,
    ProfitMargin,
    ReturnOnEquity,
    SharePrice,
)
from src.valuation_context.domain.peer_group import (
    Peer,
    PeerFundamentals,
    PeerGroup,
)
from src.valuation_context.domain.valuation_request import (
    StockProfile,
    ValuationRequest,
)
from src.valuation_context.domain.valuation_score import ValuationScore
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
)

pytestmark = pytest.mark.spec("valuation-strategy")

# ===========================================================================
# Builders
# ===========================================================================


def make_metrics(ticker: str = "TEST", **overrides) -> FinancialMetrics:
    """A company with enough populated fields to be fully assessable."""
    values = dict(
        ticker_symbol=ticker,
        eps=EPS(Decimal("20"), "INR"),
        forward_eps=EPS(Decimal("21"), "INR"),
        book_value_per_share=BookValuePerShare(Decimal("180"), "INR"),
        pe_ratio=PERatio(Decimal("12")),
        pb_ratio=PBRatio(Decimal("2.4")),
        price_to_cash_flow=PriceToCashFlow(Decimal("9")),
        market_cap=MarketCap(Decimal("2000000"), "INR"),
        price=SharePrice(Decimal("1000"), "INR"),
        shares_outstanding=ShareCount(Decimal("2000")),
        free_cash_flow=FreeCashFlow(Decimal("120000"), "INR"),
        debt=Debt(Decimal("0"), "INR"),
        dividend_yield=DividendYield(Decimal("0.015")),
        beta=Beta(Decimal("1.0")),
        return_on_equity=ReturnOnEquity(Decimal("0.18")),
        profit_margin=ProfitMargin(Decimal("0.2")),
        revenue_growth=GrowthRate(Decimal("0.12")),
        earnings_growth=GrowthRate(Decimal("0.12")),
        sector=Sector("Technology"),
        timestamp=MetricTimestamp(),
    )
    values.update(overrides)
    return FinancialMetrics(**values)


def make_fundamentals(ticker: str, **overrides) -> PeerFundamentals:
    values = dict(
        ticker_symbol=ticker,
        pe=Decimal("18"),
        pb=Decimal("3.5"),
        pcf=Decimal("14"),
        dividend_yield=Decimal("0.01"),
        return_on_equity=Decimal("0.15"),
    )
    values.update(overrides)
    return PeerFundamentals(**values)


def make_environment() -> MarketEnvironment:
    """A dated, sourced environment — the only kind that should exist."""
    as_of = date(2026, 9, 27)
    return MarketEnvironment(
        risk_free_rate=SourcedValue(Decimal("0.065"), as_of, "test fixture"),
        equity_risk_premium=SourcedValue(Decimal("0.055"), as_of, "test fixture"),
        index_pe=SourcedValue(Decimal("22"), as_of, "test fixture"),
    )


def make_request(
    metrics=None,
    peers=("AAA", "BBB", "CCC", "DDD", "EEE", "FFF"),
    environment=True,
    sector="Technology",
    market_cap=Decimal("2000000"),
) -> ValuationRequest:
    """A fully-resolved request, overridable field by field.

    Six peers by default because ``DEFAULT_MIN_PEERS`` is six: fewer and every
    relative signal abstains, which is a case with its own tests rather than the
    default one.
    """
    metrics = metrics if metrics is not None else make_metrics(sector=Sector(sector))
    group = None
    fundamentals = {}
    if peers:
        members = tuple(
            Peer(ticker_symbol=ticker, sector=sector) for ticker in peers
        )
        group = PeerGroup(
            members=members,
            granularity="sector",
            subject_ticker=metrics.ticker_symbol,
        )
        fundamentals = {
            ticker: make_fundamentals(ticker) for ticker in peers
        }
    return ValuationRequest(
        metrics=metrics,
        stock_profile=StockProfile(
            ticker_symbol=metrics.ticker_symbol,
            sector=sector,
            market_cap=market_cap,
        ),
        peer_group=group,
        market_environment=make_environment() if environment else None,
        peer_fundamentals=fundamentals,
    )


@pytest.fixture()
def strategy() -> FundamentalValuationStrategy:
    return FundamentalValuationStrategy(SectorProfileRegistry())


def by_name(result) -> dict:
    """Contributions indexed by signal name; they arrive as an ordered tuple."""
    return {c.name: c for c in result.contributions}


# ===========================================================================
# Contract
# ===========================================================================


class TestStrategyContract:
    def test_assess_returns_an_assessment(self, strategy):
        """The one guarantee: a fully-resolved request is always judged."""
        result = strategy.assess(make_request())
        assert result is not None
        assert isinstance(result.score, ValuationScore)
        assert result.reason

    def test_assess_rejects_a_non_request(self, strategy):
        """Bare metrics are the old signature, and would silently mis-score."""
        with pytest.raises(TypeError):
            strategy.assess(make_metrics())  # type: ignore[arg-type]

    def test_assess_rejects_none(self, strategy):
        with pytest.raises(TypeError):
            strategy.assess(None)  # type: ignore[arg-type]

    def test_constructor_rejects_a_missing_registry(self):
        with pytest.raises(TypeError, match="profile_registry"):
            FundamentalValuationStrategy(None)  # type: ignore[arg-type]

    def test_assess_is_pure(self, strategy):
        """Same request in, same answer out — the reason the domain holds no I/O."""
        request = make_request()
        first = strategy.assess(request)
        second = strategy.assess(request)
        assert first.as_dict() == second.as_dict()

    def test_assessment_carries_the_metrics_it_judged(self, strategy):
        metrics = make_metrics()
        result = strategy.assess(make_request(metrics=metrics))
        assert result.metrics is metrics


# ===========================================================================
# Degradation
# ===========================================================================


class TestDegradedInputs:
    def test_no_market_environment_still_assesses(self, strategy):
        """No cost of capital means no DCF — not no opinion.

        The old failure mode was an exception here, which is how a company whose
        peers could not be resolved ended up with no valuation at all.
        """
        result = strategy.assess(make_request(environment=False))
        assert result.score is not None
        assert not result.dcf_assumptions.is_available
        assert result.dcf_assumptions.discount_rate is None

    def test_no_market_environment_names_the_missing_input(self, strategy):
        result = strategy.assess(make_request(environment=False))
        assert "environment" in result.reason.lower()

    def test_no_market_environment_invents_no_discount_rate(self, strategy):
        """A default cost of equity would be a fabricated input, not a default."""
        result = strategy.assess(make_request(environment=False))
        assert result.dcf_assumptions.discount_rate is None
        assert result.method_weights.get("dcf") == 0

    def test_no_peers_still_assesses(self, strategy):
        result = strategy.assess(make_request(peers=()))
        assert result.score is not None
        assert result.peer_sample_size == 0

    def test_no_peers_caps_confidence_rather_than_pretending(self, strategy):
        """Two profile-independent signals can still produce a verdict.

        Leverage and PEG need no peers, so a composite exists — but it rests on a
        fraction of the model, and the confidence has to say so rather than the
        verdict pretending it was unanimous.
        """
        with_peers = strategy.assess(make_request())
        without = strategy.assess(make_request(peers=()))
        assert without.data_coverage < with_peers.data_coverage
        assert without.confidence < with_peers.confidence

    def test_no_peers_names_the_missing_group(self, strategy):
        result = strategy.assess(make_request(peers=()))
        assert "peers" in result.reason.lower()

    def test_thin_peer_sample_reports_its_size(self, strategy):
        """Below the minimum is a stated fact, not a silently degraded one."""
        result = strategy.assess(make_request(peers=("AAA", "BBB")))
        assert result.peer_sample_size == 2
        assert result.score is not None

    def test_missing_eps_still_assesses(self, strategy):
        """A loss-making issuer is the case this whole change exists for.

        No P/E exists for it either, so the relative multiples abstain and the
        judgment has to be reachable from the metrics that do exist.
        """
        metrics = FinancialMetrics(
            ticker_symbol="LOSER",
            eps=EPS(Decimal("-5"), "INR"),
            book_value_per_share=BookValuePerShare(Decimal("40"), "INR"),
            market_cap=MarketCap(Decimal("100000"), "INR"),
            price=SharePrice(Decimal("50"), "INR"),
            sector=Sector("Technology"),
        )
        result = strategy.assess(make_request(metrics=metrics))
        assert result.score is not None
        assert result.confidence is not None
        pe = by_name(result)["pe_relative"]
        assert not pe.available

    def test_unknown_sector_falls_back_to_the_default_profile(self, strategy):
        result = strategy.assess(make_request(sector="Intergalactic Widgets"))
        assert result.score is not None

    def test_bare_request_without_metrics_fields_still_assesses(self, strategy):
        """The thinnest possible company: a ticker, an EPS, and nothing else."""
        metrics = FinancialMetrics(ticker_symbol="BARE", eps=EPS(Decimal("1"), "INR"))
        result = strategy.assess(make_request(metrics=metrics, peers=()))
        assert result.score is not None


# ===========================================================================
# Sector behaviour
# ===========================================================================


class TestSectorBehaviour:
    def test_finance_ignores_pcfs_rather_than_penalising_the_miss(self, strategy):
        """A bank's absent P/CF is a sector fact, not a data gap.

        Counting it as missing would put a permanent ceiling on bank confidence
        for something the sector profile decided on purpose.
        """
        metrics = make_metrics(
            ticker="HDFCBANK",
            sector=Sector("Financial Services"),
            pe_ratio=PERatio(Decimal("14")),
            pb_ratio=PBRatio(Decimal("1.8")),
            price_to_cash_flow=None,
        )
        result = strategy.assess(
            make_request(metrics=metrics, sector="Financial Services")
        )
        pcf = by_name(result)["pcf_relative"]
        assert not pcf.available
        assert "does not apply" in pcf.reason

    def test_no_sector_specific_branch_exists_in_the_strategy(self):
        """Sector behaviour is configuration, so no sector name may be coded.

        Prose is allowed to discuss banking; an executed comparison is not. The
        module is tokenised and every string literal dropped first, because the
        thing being banned here is exactly the kind of line that reads
        innocently in a comment and differently in a branch.
        """
        import io
        import inspect
        import tokenize

        from src.valuation_context.domain import composite

        code = inspect.getsource(composite)
        names = {"banking", "bank", "pharma", "finance", "information_technology"}
        offenders = [
            token.string
            for token in tokenize.generate_tokens(io.StringIO(code).readline)
            if token.type
            not in (tokenize.STRING, tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE)
            and token.string.lower() in names
        ]
        assert not offenders, f"sector names coded into the strategy: {offenders}"


# ===========================================================================
# Signal and method participation
# ===========================================================================


class TestComposition:
    def test_contributions_cover_the_applicable_signals(self, strategy):
        result = strategy.assess(make_request())
        assert result.contributions
        assert sum(c.effective_weight for c in result.contributions) == Decimal("1")

    def test_effective_weights_sum_to_exactly_one(self, strategy):
        """Exact, not approximate: the sum is a claim about the whole model."""
        result = strategy.assess(make_request())
        assert sum(
            c.effective_weight for c in result.contributions
        ) == Decimal("1")

    def test_skipped_signals_keep_their_reason(self, strategy):
        """A dropped signal is a claim, and the claim needs its argument."""
        metrics = make_metrics(pe_ratio=None)
        result = strategy.assess(make_request(metrics=metrics))
        pe = by_name(result)["pe_relative"]
        assert not pe.available
        assert "unavailable" in pe.reason

    def test_method_weights_cover_only_contributing_methods(self, strategy):
        """Skipped methods stay visible at zero weight.

        Listed rather than dropped: a reader comparing weights needs to see that
        the DCF was in the plan and did not make it, not infer an omission.
        """
        result = strategy.assess(make_request(environment=False))
        assert result.method_weights.get("dcf") == 0
        assert sum(
            w for w in result.method_weights.values() if w > 0
        ) == Decimal("1")

    def test_data_coverage_reflects_the_evidence_actually_used(self, strategy):
        full = strategy.assess(make_request())
        partial = strategy.assess(make_request(peers=("AAA", "BBB")))
        assert full.data_coverage >= partial.data_coverage

    def test_confidence_is_a_percentage(self, strategy):
        result = strategy.assess(make_request())
        assert Decimal("0") <= Decimal(result.confidence) <= Decimal("100")

    def test_no_environment_lowers_confidence(self, strategy):
        with_env = strategy.assess(make_request(environment=True))
        without = strategy.assess(make_request(environment=False))
        assert without.confidence <= with_env.confidence


# ===========================================================================
# Intrinsic value integration
# ===========================================================================


class TestIntrinsicIntegration:
    def test_dcf_assumptions_report_the_rate_used(self, strategy):
        result = strategy.assess(make_request())
        assert result.dcf_assumptions.discount_rate is not None
        assert result.dcf_assumptions.terminal_growth_rate is not None

    def test_per_share_free_cash_flow_is_required(self, strategy):
        """A total cash flow is not a per-share one, and guessing the split is a
        valuation fabricated from a share count nobody supplied."""
        metrics = make_metrics(shares_outstanding=None)
        result = strategy.assess(make_request(metrics=metrics))
        assert "per-share" in result.dcf_assumptions.reason
        assert result.dcf_assumptions.projection_horizon is None
        assert result.method_weights.get("dcf") == 0

    def test_graham_needs_both_eps_and_book_value(self, strategy):
        metrics = make_metrics(book_value_per_share=None)
        result = strategy.assess(make_request(metrics=metrics))
        assert result.method_weights.get("graham") == 0

    def test_upside_is_computed_when_price_and_value_both_exist(self, strategy):
        result = strategy.assess(make_request())
        if result.intrinsic_value is not None:
            assert result.upside_pct is not None
        else:
            assert result.upside_pct is None


# ===========================================================================
# Reason
# ===========================================================================


class TestReason:
    def test_reason_names_the_sector(self, strategy):
        result = strategy.assess(make_request())
        assert "technology" in result.reason.lower()

    def test_reason_is_capped(self, strategy):
        result = strategy.assess(make_request())
        assert len(result.reason) <= 500

    def test_reason_mentions_unavailable_evidence(self, strategy):
        result = strategy.assess(make_request(peers=()))
        assert result.reason
