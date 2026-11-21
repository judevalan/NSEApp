"""The comparative check: every issuer gets an assessment.

The model this replaced decided by asking whether P/E was under 15, P/B under 1
and debt was low. A company with negative earnings has no P/E, so it failed the
first test by not having an answer, and was reported as unassessable. That was
the defect: a loss-making issuer is not an unknowable one, it is a company whose
cheapest valuation inputs are unavailable and whose more expensive ones — cash
flow, book value, sales — still say something.

So the set below is chosen to include the cases the old model could not answer,
and the bar is deliberately low: an assessment, a score or an honest refusal,
and a reason. What it must never be is a missing response, a raised error, or a
zero standing in for something unknown.
"""
from datetime import datetime, timezone
from decimal import Decimal

import pytest

from src.stock_context.domain import Exchange, Stock, Ticker
from src.stock_context.infrastructure.fake_repository import FakeStockRepository
from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)
from src.valuation_context.domain.metrics import (
    Beta,
    Debt,
    DividendYield,
    EPS,
    FreeCashFlow,
    GrowthRate,
    MarketCap,
    PBRatio,
    PERatio,
    PriceToCashFlow,
    ReturnOnEquity,
    Sector,
    ShareCount,
    SharePrice,
)
from src.valuation_context.domain.peer_group import Peer, PeerFundamentals, PeerGroup
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
)
from src.valuation_context.repository import InMemoryMetricsRepository
from src.valuation_context.service import ValuationService

pytestmark = pytest.mark.spec("valuation-assessment")

NOW = datetime(2026, 9, 27, tzinfo=timezone.utc)

# Ticker, company, sector, and the metrics that make it interesting. The
# "shape" column is the reason the row is here, not decoration.
FIXTURES = [
    # --- Finance: the sector with its own profile and its own exemptions ---
    ("SBIN", "State Bank of India", "Finance", "profitable bank", dict(
        eps="52.0", debt="0", pe="11.5", pb="1.6", roe="0.17", div="0.015", growth="0.12")),
    ("HDFCBANK", "HDFC Bank", "Finance", "profitable bank", dict(
        eps="92.0", debt="0", pe="14.0", pb="2.4", roe="0.15", div="0.013", growth="0.11")),
    ("BAJFINANCE", "Bajaj Finance", "Finance", "leveraged NBFC, not a bank", dict(
        eps="245.0", debt="4.2e12", pe="32.0", pb="6.1", roe="0.22", div="0.004", growth="0.18")),

    # --- IT: high P/E, high growth, thin capital ---
    ("TCS", "Tata Consultancy Services", "Technology", "premium multiple, high margin", dict(
        eps="104.0", debt="0", pe="28.0", pb="9.5", roe="0.44", div="0.018", growth="0.14")),
    ("INFY", "Infosys", "Technology", "cheaper than its sector", dict(
        eps="68.0", debt="0", pe="19.0", pb="5.2", roe="0.29", div="0.02", growth="0.09")),

    # --- Consumer: cyclical, and two loss-makers ---
    ("HINDUNILVR", "Hindustan Unilever", "Consumer", "defensive staple", dict(
        eps="95.0", debt="0", pe="42.0", pb="8.1", roe="0.38", div="0.019", growth="0.10")),
    ("TATACONSUM", "Tata Consumer Products", "Consumer", "loss-making: no P/E, no PEG", dict(
        eps="-8.5", debt="0", pe=None, pb="7.4", roe="-0.06", div=None, growth="0.04")),
    ("GODREJCP", "Godrej Consumer Products", "Consumer", "loss-making with debt", dict(
        eps="-12.0", debt="38000000000", pe=None, pb="4.2", roe="-0.15", div=None, growth=None)),

    # --- A sparse issuer: earnings and a price, and almost nothing else ---
    ("NEWCO", "New Listing With No History", "Technology", "no multiples at all", dict(
        eps="5.0", debt=None, pe=None, pb=None, roe=None, div=None, growth=None, fcf=False)),
]


def _metrics(ticker, spec, price="600.0", sector=None):
    """A metrics aggregate for one fixture.

    ``eps`` is required on the aggregate, so an issuer with no earnings at all
    has no metrics object rather than an empty one — the sparse row therefore
    keeps an EPS and drops everything that would need a history to compute.

    ``sector`` has to be set here, not just on the stock record: the service
    builds its ``StockProfile`` from the metrics alone, so a fixture that omits
    it silently gets the default profile and every sector-specific weight is
    bypassed. That is correct degradation, and it is also why the reason strings
    in a passing run should never mention a default profile.
    """
    cap = Decimal("1500000000000")
    return FinancialMetrics(
        ticker_symbol=ticker,
        sector=Sector(sector) if sector else None,
        eps=EPS(Decimal(spec["eps"]), "INR"),
        debt=(
            Debt(Decimal(spec["debt"]), "INR")
            if spec["debt"] is not None
            else None
        ),
        pe_ratio=PERatio(Decimal(spec["pe"])) if spec["pe"] else None,
        pb_ratio=PBRatio(Decimal(spec["pb"])) if spec["pb"] else None,
        price_to_cash_flow=PriceToCashFlow(Decimal("11")) if spec["pe"] else None,
        return_on_equity=(
            ReturnOnEquity(Decimal(spec["roe"])) if spec["roe"] is not None else None
        ),
        dividend_yield=(
            DividendYield(Decimal(spec["div"])) if spec["div"] is not None else None
        ),
        market_cap=MarketCap(cap, "INR"),
        price=SharePrice(Decimal(price), "INR"),
        shares_outstanding=ShareCount(Decimal("2500000000")),
        # Free cash flow and growth are supplied so the sweep exercises the
        # signals that need them. Leaving them out is a legitimate state — the
        # sparse row does exactly that — but a sweep where nothing but leverage
        # can score is not comparative.
        free_cash_flow=(
            FreeCashFlow(Decimal("18000000000"), "INR") if spec.get("fcf", True) else None
        ),
        earnings_growth=(
            GrowthRate(Decimal(spec["growth"]))
            if spec.get("growth") is not None
            else None
        ),
        beta=Beta(Decimal("0.9")),
        timestamp=MetricTimestamp(NOW),
    )


class _Resolver:
    """A peer group per sector, from memory, with fundamentals for each."""

    # Real peers are not identical. A sample where every peer reports the same
    # multiple is a zero-width distribution, so every subject lands at the
    # 50th percentile by convention and every relative signal scores exactly
    # neutral — the sweep would run, pass, and compare nothing.
    PEERS = {
        "Finance": (
            ("HDFCBANK", "14.0", "2.4", "0.15", "0.013"),
            ("ICICIBANK", "17.5", "3.1", "0.17", "0.010"),
            ("AXISBANK", "12.0", "2.2", "0.14", "0.014"),
            ("KOTAKBANK", "19.0", "2.9", "0.16", "0.009"),
            ("SBILIFE", "24.0", "1.8", "0.13", "0.011"),
            ("PNB", "8.5", "1.1", "0.09", "0.016"),
            ("BANDHANBNK", "11.0", "1.9", "0.15", "0.012"),
            ("INDUSINDBK", "16.0", "2.6", "0.12", "0.011"),
        ),
        "Technology": (
            ("TCS", "28.0", "9.5", "0.44", "0.018"),
            ("INFY", "19.0", "5.2", "0.29", "0.020"),
            ("WIPRO", "22.0", "4.1", "0.22", "0.015"),
            ("HCLTECH", "16.0", "4.8", "0.19", "0.021"),
            ("LTIM", "33.0", "11.0", "0.31", "0.009"),
            ("TECHM", "30.0", "7.5", "0.26", "0.012"),
            ("PERSISTENT", "38.0", "13.0", "0.34", "0.008"),
            ("COFORGE", "35.0", "10.5", "0.28", "0.010"),
        ),
        "Consumer": (
            ("HINDUNILVR", "42.0", "8.1", "0.38", "0.019"),
            ("DABUR", "48.0", "9.4", "0.32", "0.017"),
            ("MARICO", "38.0", "7.2", "0.36", "0.020"),
            ("COLPAL", "32.0", "6.0", "0.24", "0.016"),
            ("EMAMILTD", "18.0", "3.4", "0.11", "0.021"),
            ("TATACONSUM", "45.0", "7.4", "-0.06", None),
            ("GODREJCP", "36.0", "4.2", "-0.15", None),
            ("NESTLEIND", "55.0", "12.0", "0.48", "0.014"),
        ),
    }

    def __init__(self):
        # Eight names per sector: the subject is excluded, and the model refuses
        # a peer sample below six. A six-name list therefore leaves five and
        # every relative signal abstains — which is the model behaving correctly
        # and the fixture quietly testing nothing.
        self._by_sector = {
            sector: tuple(row[0] for row in rows)
            for sector, rows in self.PEERS.items()
        }
        self._fundamentals = {
            ticker: (pe, pb, roe, div)
            for rows in self.PEERS.values()
            for ticker, pe, pb, roe, div in rows
        }

    def resolve(self, sector, industry=None, subject_ticker=None):
        members = self._by_sector.get(
            sector, self._by_sector["Consumer"]
        )
        return PeerGroup(
            members=tuple(
                Peer(ticker_symbol=t, sector=sector or "Consumer")
                for t in members
                if t != subject_ticker
            ),
            subject_ticker=subject_ticker or "",
        )

    def peer_fundamentals(self, group):
        results = {}
        for member in group:
            row = self._fundamentals.get(member.ticker_symbol)
            if row is None:
                continue
            pe, pb, roe, div = row
            results[member.ticker_symbol] = PeerFundamentals(
                ticker_symbol=member.ticker_symbol,
                pe=Decimal(pe),
                pb=Decimal(pb),
                pcf=Decimal("18"),
                dividend_yield=Decimal(div) if div else None,
                return_on_equity=Decimal(roe),
            )
        return results


class _EnvironmentProvider:
    def get(self):
        as_of = NOW.date()
        return MarketEnvironment(
            risk_free_rate=SourcedValue(Decimal("0.065"), as_of, "comparative check"),
            equity_risk_premium=SourcedValue(Decimal("0.055"), as_of, "comparative check"),
            index_pe=SourcedValue(Decimal("22"), as_of, "comparative check"),
        )


def _service():
    stock_repo = FakeStockRepository()
    metrics_repo = InMemoryMetricsRepository()
    for ticker, name, sector, _shape, spec in FIXTURES:
        stock_repo.save(
            Stock(
                ticker=Ticker(ticker),
                exchange=Exchange.NSE,
                company_name=name,
                sector=sector,
                market_cap=Decimal("1500000000000"),
            )
        )
        metrics_repo.save(_metrics(ticker, spec))
    resolver = _Resolver()
    return ValuationService(
        repository=metrics_repo,
        profile_registry=SectorProfileRegistry(),
        peer_resolver=resolver,
        market_environment_provider=_EnvironmentProvider(),
    )


@pytest.fixture(scope="module")
def service():
    return _service()


@pytest.mark.parametrize(
    "ticker,name,sector,shape,spec", FIXTURES, ids=[f[0] for f in FIXTURES]
)
def test_every_issuer_yields_an_assessment(service, ticker, name, sector, shape, spec):
    """A score or a reason — never an absence of a response.

    ``loss-making`` and ``no multiples at all`` are the rows that the previous
    model could not answer. They are in the set precisely to be scored or
    refused, and a refusal must still come with a reason.
    """
    assessment = service.assess(_metrics(ticker, spec, sector=sector))

    assert assessment is not None, f"{ticker} ({shape}) produced no assessment"
    assert assessment.reason, f"{ticker} ({shape}) has no reason"
    # The fixture's sector must have reached the profile. A default profile here
    # would mean every sector-specific weight was bypassed while the sweep still
    # reported a pass.
    assert "DEFAULT" not in assessment.reason, (
        f"{ticker} ({sector}) fell back to the default profile: {assessment.reason}"
    )


@pytest.mark.parametrize(
    "ticker,name,sector,shape,spec", FIXTURES, ids=[f[0] for f in FIXTURES]
)
def test_no_unavailable_number_becomes_zero(service, ticker, name, sector, shape, spec):
    """The defect that survives a model rewrite if nobody checks.

    Zero is a claim — the company is worth nothing, has no peers, has no growth
    — and every one of those is falsifiable from the same data the response was
    built from.
    """
    metrics = _metrics(ticker, spec, sector=sector)
    assessment = service.assess(metrics)

    if assessment.intrinsic_value is None:
        # No value means no upside. An upside without a value would be a
        # percentage of nothing, which is the exact shape of a confident wrong
        # answer.
        assert assessment.upside_pct is None, (
            f"{ticker}: upside reported with no intrinsic value"
        )
    if assessment.upside_pct is not None:
        # A non-zero upside must be backed by a value to be upside against.
        assert assessment.intrinsic_value is not None
    if assessment.confidence is not None:
        assert 0 <= assessment.confidence <= 100
    if assessment.peer_sample_size is not None:
        assert assessment.peer_sample_size >= 0
    # A score is a claim about the whole picture, so it cannot rest on nothing.
    if assessment.score is not None:
        # With no signal available the score must be non-directional. The spec
        # allows FAIRLY_VALUED here on purpose — the enum keeps three members to
        # preserve the API contract — so the honesty has to live in
        # `score_basis`, the confidence and the reason instead of the score, and
        # this asserts exactly that.
        if not any(c.available for c in assessment.contributions):
            assert assessment.score not in ("UNDERVALUED", "OVERVALUED"), (
                f"{ticker}: reported a directional verdict with no signal available"
            )
            assert str(assessment.score_basis) == "insufficient_data"
            assert assessment.confidence == 0
            assert "insufficient data" in assessment.reason.lower()


@pytest.mark.parametrize(
    "ticker,name,sector,shape,spec", FIXTURES, ids=[f[0] for f in FIXTURES]
)
def test_contributions_account_for_every_signal(service, ticker, name, sector, shape, spec):
    """Each signal either scored with a weight, or is marked unavailable.

    A missing contribution is the failure mode: the weight silently vanishes,
    the composite renormalises over fewer inputs than the reader can see, and
    the confidence figure quietly describes something that did not happen.
    """
    assessment = service.assess(_metrics(ticker, spec, sector=sector))

    assert assessment.contributions, f"{ticker} reported no contributions at all"
    for contribution in assessment.contributions:
        if contribution.available:
            assert contribution.score is not None
            assert not contribution.reason, (
                f"{ticker}: {contribution.name} scored and also gave a reason"
            )
        else:
            assert contribution.reason, (
                f"{ticker}: {contribution.name} abstained without saying why"
            )


def test_the_sector_mix_is_represented(service):
    """A sweep that quietly only covered IT would pass every per-ticker test."""
    sectors = {sector for _, _, sector, _, _ in FIXTURES}

    assert {"Finance", "Technology", "Consumer"} <= sectors
    assert len(sectors) >= 3


def test_loss_making_issuers_are_actually_present():
    """Guard on the guard: the comparative set has only value if the rows it
    exists to exercise are still here."""
    loss_makers = [
        (t, spec)
        for t, _, _, shape, spec in FIXTURES
        if spec["eps"] is not None and Decimal(spec["eps"]) <= 0
    ]

    assert len(loss_makers) >= 2, "the comparative set has lost its loss-makers"


class TestScoreDirection:
    """The direction of the verdict, checked against unambiguous cases.

    Absolute scores depend on the peer sample, so they are weak evidence. What
    must hold regardless of configuration is ordering: two issuers identical but
    for their price must be ranked the same way by any model that means anything.
    A sign flip in one signal, or a percentile computed upside down, inverts
    every verdict at once and no single-issuer test would notice.
    """

    def _twin(self, sector, **overrides):
        """A baseline issuer with the given fields replaced."""
        spec = dict(
            eps="60.0", debt="0", pe="18.0", pb="3.0",
            roe="0.18", div="0.014", growth="0.12",
        )
        spec.update(overrides)
        return _metrics("TWIN", spec, price="600.0", sector=sector)

    def _composite(self, service, **overrides):
        return service.assess(self._twin("Technology", **overrides)).composite_score

    def test_a_cheaper_issuer_ranks_better_than_a_dearer_one(self, service):
        """Cheaper on P/E must not score worse.

        Both twins sit inside the Technology peer spread, so this is a real
        comparison rather than two saturated ends.
        """
        cheap = self._composite(service, pe="20.0")
        dear = self._composite(service, pe="30.0")

        assert cheap is not None and dear is not None
        assert cheap > dear, f"cheaper ({cheap}) did not outrank dearer ({dear})"

    def test_a_cheaper_issuer_on_book_ranks_better(self, service):
        cheap = self._composite(service, pb="5.0")
        dear = self._composite(service, pb="8.0")

        assert cheap > dear, f"cheaper on book ({cheap}) did not outrank dearer ({dear})"

    def test_more_leverage_ranks_worse(self, service):
        """The same enterprise with more debt must not look safer.

        The leverage signal is the one that can be inverted without any other
        test noticing, because a debt-free company scores 1 by definition.
        """
        unlevered = self._composite(service, debt="0")
        levered = self._composite(service, debt="2.5e12")

        assert unlevered > levered, (
            f"debt-free ({unlevered}) did not outrank levered ({levered})"
        )

    def test_higher_roe_ranks_better(self, service):
        weak = self._composite(service, roe="0.06")
        strong = self._composite(service, roe="0.34")

        assert strong > weak, f"higher ROE ({strong}) did not outrank lower ({weak})"

    def test_a_bigger_dividend_ranks_better(self, service):
        low = self._composite(service, div="0.002")
        high = self._composite(service, div="0.030")

        assert high > low, f"higher yield ({high}) did not outrank lower ({low})"

    def test_an_unambiguous_cheap_issuer_is_called_undervalued(self, service):
        """The one end-to-end direction claim worth making.

        A company at the very bottom of its peer spread on every multiple it
        reports is not a judgement call.
        """
        assessment = service.assess(
            self._twin("Technology", pe="8.0", pb="2.0", roe="0.30")
        )

        assert assessment.score == "UNDERVALUED", (
            f"deeply cheap issuer scored {assessment.score}: {assessment.reason}"
        )

    def test_an_unambiguous_expensive_issuer_is_called_overvalued(self, service):
        assessment = service.assess(
            self._twin("Technology", pe="60.0", pb="14.0", roe="0.28")
        )

        assert assessment.score == "OVERVALUED", (
            f"deeply expensive issuer scored {assessment.score}: {assessment.reason}"
        )

    def test_the_intrinsic_value_does_not_override_the_composite(self, service):
        """The composite takes precedence, and the tension that creates is real.

        The spec is explicit: the upside band is the fallback, used only when no
        composite score exists. So an issuer the model values far below its
        market price can still be reported as fairly valued, because the signals
        disagreed and the composite landed in the neutral band.

        That is the specified behaviour and it is not the same as the intrinsic
        value being irrelevant — it is why ``score_basis`` is on the assessment
        and on the response. Asserted here so that changing the precedence is a
        deliberate edit to the spec rather than a passing accident.
        """
        assessment = service.assess(
            _metrics("TCS", [f for f in FIXTURES if f[0] == "TCS"][0][4], sector="Technology")
        )

        assert assessment.intrinsic_value is not None
        assert assessment.upside_pct is not None
        assert assessment.upside_pct < 0, "expected the fixture to be overvalued on value"
        # The value says one thing and the score another; the basis is what
        # reconciles them for a reader.
        assert str(assessment.score_basis) == "composite"
        # A negative upside past the overvalued band would have been the verdict
        # had the composite been unavailable.
        assert assessment.upside_pct <= Decimal(assessment.overvalued_band)

    def test_low_confidence_means_the_signals_disagreed(self, service):
        """Confidence is a report on the evidence, not decoration.

        An issuer at a definite extreme is scored confidently; one whose signals
        point in opposite directions is not, and the reason should say so.
        """
        clear = service.assess(
            self._twin("Technology", pe="8.0", pb="2.0", roe="0.30")
        )
        mixed = service.assess(
            self._twin("Technology", pe="30.0", pb="11.0", roe="0.30")
        )

        assert clear.confidence is not None and mixed.confidence is not None
        assert clear.confidence > mixed.confidence
        assert "dispersion" in mixed.reason or "differ" in mixed.reason.lower() or (
            "coverage" in mixed.reason
        ), f"low confidence without a stated cause: {mixed.reason}"
