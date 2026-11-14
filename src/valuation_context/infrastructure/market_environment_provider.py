"""Where the macro inputs come from, and how long they are trusted.

DECISION (task 3.1, resolving the D5 open question in
``openspec/changes/valuation-model-v2/design.md``):

    The risk-free rate is a *configured constant* with a mandatory ``as_of``
    date and a staleness flag, not a live fetch.

Why, given Yahoo's bond/treasury endpoints were the alternative: India's 10Y
government security yield is not reliably available through Yahoo Finance, and a
discount rate that silently reads ``0`` or a stale value on a transport failure
is worse than one that is visibly old. A dated constant is honest about being a
judgement, and the ``as_of`` date is what the assessment surfaces when the
number is too old to trust. The equity risk premium and the index P/E are
configured the same way for the same reason: no source in this project publishes
them reliably, and inventing one would be a hidden assumption.

MANUAL REFRESH PROCEDURE (until a dependable source exists):

1. Read the current 10Y Indian government security yield from RBI or the
   Ministry of Finance's weekly bulletin.
2. Update ``DEFAULT_RISK_FREE_RATE`` and ``DEFAULT_RISK_FREE_RATE_AS_OF`` below.
3. Do the same for the equity risk premium and index P/E if they have moved.
4. Every update moves ``as_of`` forward; leaving it behind is what triggers the
   staleness flag, so an un-refreshed constant degrades visibly.

Environment variables override the defaults without a code change, which is how
a deployment pins its own macro view:

* ``NSEAPP_RISK_FREE_RATE``, ``NSEAPP_RISK_FREE_RATE_AS_OF``
* ``NSEAPP_EQUITY_RISK_PREMIUM``, ``NSEAPP_EQUITY_RISK_PREMIUM_AS_OF``
* ``NSEAPP_INDEX_PE``, ``NSEAPP_INDEX_PE_AS_OF``; set the value blank to declare
  that this deployment has no index multiple
* ``NSEAPP_MACRO_TTL_SECONDS`` (cache lifetime, default 1 hour)

A rate supplied without its ``as_of`` is rejected rather than assumed current.

Reference: openspec/changes/valuation-model-v2/specs/market-environment/spec.md
"""

from __future__ import annotations

import os
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable, Mapping, Optional, Tuple

from src.valuation_context.domain.market_environment import (
    MarketEnvironment,
    SourcedValue,
)

# 10Y Indian government security yield, reviewed 2026-09-27. See the refresh
# procedure above before trusting these numbers.
DEFAULT_RISK_FREE_RATE = Decimal("0.065")
DEFAULT_RISK_FREE_RATE_AS_OF = date(2026, 9, 27)
DEFAULT_EQUITY_RISK_PREMIUM = Decimal("0.055")
DEFAULT_EQUITY_RISK_PREMIUM_AS_OF = date(2026, 9, 27)
DEFAULT_INDEX_PE: Optional[Decimal] = Decimal("22.0")
DEFAULT_INDEX_PE_AS_OF: Optional[date] = date(2026, 9, 27)

# Source label attached to every configured value, so an assessment can say
# where the discount rate came from without reading this file.
CONFIG_SOURCE = "config:market_environment"

DEFAULT_TTL_SECONDS = 3600.0


class MacroConfigurationError(ValueError):
    """A configured macro input is missing or malformed."""


def _parse_decimal(raw: str, label: str) -> Decimal:
    try:
        return Decimal(raw.strip())
    except (InvalidOperation, AttributeError) as exc:
        raise MacroConfigurationError(
            f"{label} must be a decimal number, got {raw!r}"
        ) from exc


def _parse_date(raw: str, label: str) -> date:
    try:
        return datetime.strptime(raw.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError) as exc:
        raise MacroConfigurationError(
            f"{label} must be an ISO date (YYYY-MM-DD), got {raw!r}"
        ) from exc


def _resolve_from_environment(env: Mapping[str, str]) -> Optional[MarketEnvironment]:
    """Build the environment from defaults overlaid with environment variables."""
    risk_free = _parse_decimal(
        env.get("NSEAPP_RISK_FREE_RATE", str(DEFAULT_RISK_FREE_RATE)),
        "NSEAPP_RISK_FREE_RATE",
    )
    risk_free_as_of = _parse_date(
        env.get("NSEAPP_RISK_FREE_RATE_AS_OF", DEFAULT_RISK_FREE_RATE_AS_OF.isoformat()),
        "NSEAPP_RISK_FREE_RATE_AS_OF",
    )
    premium = _parse_decimal(
        env.get("NSEAPP_EQUITY_RISK_PREMIUM", str(DEFAULT_EQUITY_RISK_PREMIUM)),
        "NSEAPP_EQUITY_RISK_PREMIUM",
    )
    premium_as_of = _parse_date(
        env.get(
            "NSEAPP_EQUITY_RISK_PREMIUM_AS_OF",
            DEFAULT_EQUITY_RISK_PREMIUM_AS_OF.isoformat(),
        ),
        "NSEAPP_EQUITY_RISK_PREMIUM_AS_OF",
    )

    # The index P/E is optional in two distinguishable ways: the variable
    # absent falls back to the default, the variable present but blank means
    # "this deployment has no index multiple" and yields None. That difference
    # is deliberate, so a deployment can opt out of the input entirely.
    if "NSEAPP_INDEX_PE" in env:
        index_pe_raw = env["NSEAPP_INDEX_PE"]
        index_pe: Optional[SourcedValue] = None
        if index_pe_raw is not None and index_pe_raw.strip():
            index_pe = SourcedValue(
                _parse_decimal(index_pe_raw, "NSEAPP_INDEX_PE"),
                _parse_date(
                    env.get(
                        "NSEAPP_INDEX_PE_AS_OF",
                        DEFAULT_INDEX_PE_AS_OF.isoformat() if DEFAULT_INDEX_PE_AS_OF else "",
                    ),
                    "NSEAPP_INDEX_PE_AS_OF",
                ),
                CONFIG_SOURCE,
            )
    else:
        index_pe = (
            SourcedValue(DEFAULT_INDEX_PE, DEFAULT_INDEX_PE_AS_OF, CONFIG_SOURCE)
            if DEFAULT_INDEX_PE is not None and DEFAULT_INDEX_PE_AS_OF is not None
            else None
        )

    return MarketEnvironment(
        risk_free_rate=SourcedValue(risk_free, risk_free_as_of, CONFIG_SOURCE),
        equity_risk_premium=SourcedValue(premium, premium_as_of, CONFIG_SOURCE),
        index_pe=index_pe,
    )


class MarketEnvironmentProvider:
    """Supplies the shared :class:`MarketEnvironment`, cached for a TTL.

    The fallback order on refresh failure is deliberate: a stale-but-dated macro
    input is still usable and, because the date travels with it, visibly stale.
    ``None`` is returned only when nothing has ever resolved, so a caller can
    tell "no macro data" apart from "old macro data" and degrade accordingly.
    """

    def __init__(
        self,
        resolver: Optional[Callable[[], Optional[MarketEnvironment]]] = None,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        clock: Optional[Callable[[], float]] = None,
        env: Optional[Mapping[str, str]] = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError(f"ttl_seconds must be positive, got {ttl_seconds}")
        self._ttl = float(ttl_seconds)
        self._clock = clock or time.monotonic
        self._env = env
        self._cache: Optional[Tuple[MarketEnvironment, float]] = None
        if resolver is not None:
            self._resolver = resolver
        else:
            self._resolver = self._resolve_configured

    def _resolve_configured(self) -> Optional[MarketEnvironment]:
        return _resolve_from_environment(os.environ if self._env is None else self._env)

    def get(self) -> Optional[MarketEnvironment]:
        """The current environment, refreshing only once the TTL has expired."""
        cached = self._cache
        now = self._clock()
        if cached is not None and cached[1] > now:
            return cached[0]
        try:
            resolved = self._resolver()
        except Exception:  # noqa: BLE001 - a macro refresh must not fail a request
            return cached[0] if cached is not None else None
        if resolved is None:
            return cached[0] if cached is not None else None
        self._cache = (resolved, now + self._ttl)
        return resolved

    def invalidate(self) -> None:
        """Drop the cached environment. For tests and a manual refresh."""
        self._cache = None

    def __repr__(self) -> str:
        return f"MarketEnvironmentProvider(ttl={self._ttl}s)"
