"""Unit tests for the market environment provider: cache, expiry, fallback.

Reference: openspec/changes/valuation-model-v2/specs/market-environment/spec.md
"""

from datetime import date

import pytest

from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)
from src.valuation_context.infrastructure.market_environment_provider import (
    CONFIG_SOURCE,
    DEFAULT_EQUITY_RISK_PREMIUM,
    DEFAULT_RISK_FREE_RATE,
    DEFAULT_RISK_FREE_RATE_AS_OF,
    MarketEnvironmentProvider,
    MacroConfigurationError,
    _resolve_from_environment,
)

pytestmark = pytest.mark.spec("market-environment")

AS_OF = date(2026, 9, 27)


def make_environment(risk_free: object = 0.065) -> MarketEnvironment:
    return MarketEnvironment(
        risk_free_rate=SourcedValue(risk_free, AS_OF, "test"),
        equity_risk_premium=SourcedValue(0.055, AS_OF, "test"),
    )


class TestConfiguredResolution:
    def test_defaults_are_dated_and_sourced(self):
        """Task 3.1: a rate without an ``as_of`` would be a hidden assumption."""
        environment = _resolve_from_environment({})
        assert environment is not None
        assert environment.risk_free_rate.value == DEFAULT_RISK_FREE_RATE
        assert environment.risk_free_rate.as_of == DEFAULT_RISK_FREE_RATE_AS_OF
        assert environment.risk_free_rate.source == CONFIG_SOURCE
        assert environment.equity_risk_premium.value == DEFAULT_EQUITY_RISK_PREMIUM
        assert environment.index_pe is not None

    def test_environment_variables_override_the_defaults(self):
        environment = _resolve_from_environment(
            {
                "NSEAPP_RISK_FREE_RATE": "0.0712",
                "NSEAPP_RISK_FREE_RATE_AS_OF": "2026-10-01",
                "NSEAPP_EQUITY_RISK_PREMIUM": "0.06",
                "NSEAPP_EQUITY_RISK_PREMIUM_AS_OF": "2026-10-01",
                "NSEAPP_INDEX_PE": "20.5",
                "NSEAPP_INDEX_PE_AS_OF": "2026-10-01",
            }
        )
        assert environment.risk_free_rate.value.as_tuple().exponent == -4
        assert float(environment.risk_free_rate.value) == 0.0712
        assert environment.risk_free_rate.as_of == date(2026, 10, 1)
        assert float(environment.equity_risk_premium.value) == 0.06
        assert float(environment.index_pe.value) == 20.5

    def test_index_pe_defaults_when_the_variable_is_absent(self):
        assert _resolve_from_environment({}).index_pe is not None

    def test_blank_index_pe_declares_no_index_multiple(self):
        """Absent means "use the default"; present-but-blank means "I have none"."""
        assert _resolve_from_environment({"NSEAPP_INDEX_PE": "   "}).index_pe is None

    def test_malformed_rate_rejected(self):
        with pytest.raises(MacroConfigurationError, match="decimal"):
            _resolve_from_environment({"NSEAPP_RISK_FREE_RATE": "six and a half"})

    def test_malformed_date_rejected(self):
        with pytest.raises(MacroConfigurationError, match="ISO date"):
            _resolve_from_environment(
                {"NSEAPP_RISK_FREE_RATE_AS_OF": "27/09/2026"}
            )

    def test_rate_without_a_date_is_rejected_not_assumed_current(self):
        with pytest.raises(MacroConfigurationError):
            _resolve_from_environment(
                {"NSEAPP_RISK_FREE_RATE": "0.07", "NSEAPP_RISK_FREE_RATE_AS_OF": " "}
            )


class TestCacheHit:
    def test_repeat_call_hits_the_cache(self):
        calls = []

        def resolver():
            calls.append(1)
            return make_environment()

        provider = MarketEnvironmentProvider(resolver=resolver, ttl_seconds=3600.0)
        first = provider.get()
        second = provider.get()
        assert first is second
        assert len(calls) == 1

    def test_environment_is_none_before_anything_resolves(self):
        assert MarketEnvironmentProvider(resolver=lambda: None).get() is None


class TestCacheExpiryAndRefresh:
    def test_expired_entry_is_refreshed(self):
        now = [1000.0]
        values = [make_environment(0.065), make_environment(0.07)]

        def resolver():
            return values.pop(0)

        provider = MarketEnvironmentProvider(
            resolver=resolver, ttl_seconds=60.0, clock=lambda: now[0]
        )
        first = provider.get()
        now[0] += 30.0
        assert provider.get() is first  # still inside the TTL
        now[0] += 31.0
        refreshed = provider.get()
        assert refreshed is not first
        assert float(refreshed.risk_free_rate.value) == 0.07

    def test_invalidate_forces_a_refresh(self):
        calls = []

        def resolver():
            calls.append(1)
            return make_environment()

        provider = MarketEnvironmentProvider(resolver=resolver, ttl_seconds=3600.0)
        first = provider.get()
        provider.invalidate()
        assert provider.get() is not first
        assert len(calls) == 2

    def test_ttl_must_be_positive(self):
        with pytest.raises(ValueError, match="ttl_seconds"):
            MarketEnvironmentProvider(ttl_seconds=0)


class TestRefreshFailure:
    def test_failure_falls_back_to_the_last_cached_value(self):
        state = {"calls": 0}

        def resolver():
            state["calls"] += 1
            if state["calls"] == 1:
                return make_environment(0.065)
            raise RuntimeError("macro source unavailable")

        now = [1000.0]
        provider = MarketEnvironmentProvider(
            resolver=resolver, ttl_seconds=60.0, clock=lambda: now[0]
        )
        first = provider.get()
        now[0] += 61.0
        fallback = provider.get()
        assert fallback is first  # stale but dated, and still usable
        assert float(fallback.risk_free_rate.value) == 0.065

    def test_a_none_result_also_falls_back(self):
        state = {"calls": 0}

        def resolver():
            state["calls"] += 1
            return make_environment() if state["calls"] == 1 else None

        now = [1000.0]
        provider = MarketEnvironmentProvider(
            resolver=resolver, ttl_seconds=60.0, clock=lambda: now[0]
        )
        first = provider.get()
        now[0] += 61.0
        assert provider.get() is first

    def test_total_failure_returns_none(self):
        """No cached value and no source: the caller must degrade, not guess."""

        def resolver():
            raise RuntimeError("macro source unavailable")

        assert MarketEnvironmentProvider(resolver=resolver).get() is None

    def test_a_failed_refresh_is_not_cached_as_a_success(self):
        state = {"calls": 0}

        def resolver():
            state["calls"] += 1
            if state["calls"] == 1:
                raise RuntimeError("down")
            return make_environment()

        now = [1000.0]
        provider = MarketEnvironmentProvider(
            resolver=resolver, ttl_seconds=60.0, clock=lambda: now[0]
        )
        assert provider.get() is None
        now[0] += 61.0
        assert provider.get() is not None  # recovers once the source does

    def test_a_malformed_configured_value_degrades_to_none(self):
        provider = MarketEnvironmentProvider(env={"NSEAPP_RISK_FREE_RATE": "nope"})
        assert provider.get() is None


class TestStalenessIsVisible:
    def test_a_stale_value_reports_its_own_age(self):
        """Stale-but-dated is usable; what it must not be is silently trusted."""
        old = date(2025, 1, 1)
        environment = MarketEnvironment(
            risk_free_rate=SourcedValue(0.06, old, "test"),
            equity_risk_premium=SourcedValue(0.055, old, "test"),
        )
        assert environment.is_stale(AS_OF) is True
        assert environment.as_of == old
        assert environment.risk_free_rate.age_days(AS_OF) > 600

    def test_the_default_configuration_is_not_stale_today(self):
        environment = _resolve_from_environment({})
        assert environment.is_stale(DEFAULT_RISK_FREE_RATE_AS_OF) is False
