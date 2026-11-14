"""Financial metric value objects for Valuation Analysis context

Two families live here:

* Absolute multiples and amounts — ``PERatio``, ``PBRatio``,
  ``PriceToCashFlow``, ``EPS``, ``Debt`` — carried by the original metrics
  aggregate.
* Relative statistics — ``MarketCap``, ``SharePrice``, ``ShareCount``,
  ``FreeCashFlow``, ``BookValuePerShare``, ``DividendYield``, ``Beta``,
  ``ReturnOnEquity``, ``ProfitMargin``, ``GrowthRate`` — required by intrinsic
  value, growth adjustment and sector benchmarking, plus the ``Sector`` and
  ``Industry`` classification objects used for peer resolution.

Rules that are shared by every object here:

* Immutable after construction; assignment raises ``AttributeError``.
* Rates and yields are stored as ``Decimal`` *fractions* (0.15 == 15%), which
  is the unit Yahoo Finance publishes.
* An absent measurement is never modelled as zero. Objects that have a
  meaningful "absent" state expose it explicitly; everything else rejects the
  value at construction and the calling aggregate records a reason instead.

Reference: spec.md:3.2 (Financial Metrics Aggregate)
openspec/changes/valuation-model-v2/specs/financial-metrics/spec.md
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional, Tuple, Union

from .frozen import FrozenValue

Numeric = Union[int, float, Decimal]

PE_OUTLIER_LIMIT = Decimal("500")
PB_OUTLIER_LIMIT = Decimal("100")
PCF_OUTLIER_LIMIT = Decimal("100")

PE_UNAVAILABLE_REASON = "P/E is not meaningful: earnings are zero or negative"


def _to_decimal(value: object, label: str) -> Decimal:
    """Coerce a numeric input to ``Decimal``, rejecting non-numeric and bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{label} must be numeric, not {type(value).__name__}")
    try:
        return Decimal(str(value))
    except InvalidOperation as exc:  # pragma: no cover - guarded by isinstance
        raise TypeError(f"{label} must be numeric, not {value!r}") from exc


def _normalise_currency(currency: object) -> str:
    if not isinstance(currency, str) or not currency.strip():
        raise ValueError("currency must be non-empty string")
    return currency.strip().upper()


class _Immutable(FrozenValue):
    """Alias kept for readability: these objects are frozen after build."""


class _Money(_Immutable):
    """Base class for currency-tagged amounts."""

    def __init__(self, value: Numeric, currency: str = "INR") -> None:
        object.__setattr__(self, "_value", _to_decimal(value, type(self).__name__))
        object.__setattr__(self, "_currency", _normalise_currency(currency))
        object.__setattr__(self, "_frozen", True)

    @property
    def value(self) -> Decimal:
        return self._value

    @property
    def amount(self) -> Decimal:
        """Alias for :attr:`value`."""
        return self._value

    @property
    def currency(self) -> str:
        return self._currency

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return self._value == other._value and self._currency == other._currency

    def __hash__(self) -> int:
        return hash((type(self).__name__, self._value, self._currency))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._value} {self._currency})"

    def __str__(self) -> str:
        return f"{self._currency} {self._value}"


class _SignedAmount(_Money):
    """Currency amount where a negative value is valid data, not an error."""

    def __init__(self, value: Numeric, currency: str = "INR") -> None:
        super().__init__(value, currency)


class _NonNegativeAmount(_Money):
    """Currency amount that rejects negative values."""

    def __init__(self, value: Numeric, currency: str = "INR") -> None:
        super().__init__(value, currency)
        if self._value < 0:
            raise ValueError(
                f"{type(self).__name__} must be non-negative, got {self._value}"
            )


class _SignedRate(_Immutable):
    """Base class for rates stored as ``Decimal`` fractions (0.15 == 15%)."""

    def __init__(self, value: Numeric) -> None:
        object.__setattr__(self, "_value", _to_decimal(value, type(self).__name__))
        object.__setattr__(self, "_frozen", True)

    @property
    def value(self) -> Decimal:
        return self._value

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        return hash((type(self).__name__, self._value))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._value})"

    def __str__(self) -> str:
        return str(self._value)


class _NonNegativeRate(_SignedRate):
    """Rate that rejects negative values but accepts zero."""

    def __init__(self, value: Numeric) -> None:
        super().__init__(value)
        if self._value < 0:
            raise ValueError(
                f"{type(self).__name__} must be non-negative, got {self._value}"
            )


# ===========================================================================
# Absolute multiples and amounts
# ===========================================================================


class PERatio(_Immutable):
    """Price-to-Earnings ratio value object.

    Immutable. A positive value is the meaningful state. A non-positive value
    is *not* an invalid multiple — it means the issuer has no meaningful P/E —
    so it is modelled as unavailable rather than raising: ``value`` is then
    ``None`` and :attr:`reason` explains why (decision D9). Constructing a
    ``PERatio`` with a non-positive value must never cause a caller to discard
    an otherwise usable metrics snapshot.

    Values at or above :data:`PE_OUTLIER_LIMIT` are implausible and rejected.

    The ``is_undervalued`` / ``is_acceptable`` predicates remain as convenience
    accessors over the legacy absolute thresholds; the valuation model does not
    use them and decides everything against sector profile benchmarks.
    """

    def __init__(self, value: Numeric) -> None:
        decimal_value = _to_decimal(value, "P/E ratio")

        if decimal_value > 0 and decimal_value >= PE_OUTLIER_LIMIT:
            raise ValueError(
                f"P/E ratio outlier exceeds {PE_OUTLIER_LIMIT}, got {decimal_value}"
            )

        if decimal_value > 0:
            object.__setattr__(self, "_value", decimal_value)
            object.__setattr__(self, "_reason", None)
        else:
            object.__setattr__(self, "_value", None)
            object.__setattr__(self, "_reason", PE_UNAVAILABLE_REASON)
        object.__setattr__(self, "_frozen", True)

    @classmethod
    def unavailable(
        cls, reason: Optional[str] = None
    ) -> Tuple[Optional["PERatio"], str]:
        """Return ``(None, reason)`` for an issuer with no meaningful P/E.

        Lets callers write ``pe, reason = PERatio.unavailable()`` and store the
        absence explicitly instead of coercing it to a value.
        """
        return (None, reason or PE_UNAVAILABLE_REASON)

    @property
    def value(self) -> Optional[Decimal]:
        """The P/E value, or ``None`` when the multiple is not meaningful."""
        return self._value

    @property
    def reason(self) -> Optional[str]:
        """Why the multiple is unavailable, or ``None`` when it is available."""
        return self._reason

    @property
    def is_available(self) -> bool:
        return self._value is not None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PERatio):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        return hash(self._value)

    def is_undervalued(self) -> bool:
        return self._value is not None and self._value < Decimal("15")

    def is_acceptable(self) -> bool:
        return self._value is not None and self._value < Decimal("25")

    def __repr__(self) -> str:
        if self._value is None:
            return f"PERatio(unavailable: {self._reason})"
        return f"PERatio({self._value})"

    def __str__(self) -> str:
        return str(self._value) if self._value is not None else "unavailable"


class _PositiveRatio(_Immutable):
    """Base class for positive absolute multiples with an outlier ceiling."""

    _label = "ratio"
    _outlier_limit: Decimal = Decimal("100")

    def __init__(self, value: Numeric) -> None:
        decimal_value = _to_decimal(value, self._label)

        if decimal_value <= 0:
            raise ValueError(f"{self._label} must be positive, got {decimal_value}")

        if decimal_value >= self._outlier_limit:
            raise ValueError(
                f"{self._label} outlier exceeds {self._outlier_limit}, "
                f"got {decimal_value}"
            )

        object.__setattr__(self, "_value", decimal_value)
        object.__setattr__(self, "_frozen", True)

    @property
    def value(self) -> Decimal:
        return self._value

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        return hash((type(self).__name__, self._value))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self._value})"

    def __str__(self) -> str:
        return str(self._value)


class PBRatio(_PositiveRatio):
    """Price-to-Book ratio value object. Immutable, positive, < 100."""

    _label = "P/B ratio"
    _outlier_limit = PB_OUTLIER_LIMIT

    def is_undervalued(self) -> bool:
        return self._value < Decimal("1")

    def is_acceptable_for_banking(self) -> bool:
        return self._value < Decimal("1.5")


class PriceToCashFlow(_PositiveRatio):
    """Price-to-Cash Flow ratio value object. Immutable, positive, < 100."""

    _label = "P/CF ratio"
    _outlier_limit = PCF_OUTLIER_LIMIT

    def is_undervalued(self) -> bool:
        return self._value < Decimal("5")

    def is_highly_undervalued(self) -> bool:
        return self.is_undervalued()


class EPS(_Money):
    """Earnings Per Share value object.

    Immutable. Signed: a negative value is a loss, which the valuation model
    must be able to represent.
    """

    def is_profitable(self) -> bool:
        return self._value > 0


class Debt(_NonNegativeAmount):
    """Total debt value object. Immutable, non-negative, currency-tagged."""

    def is_zero(self) -> bool:
        return self._value == 0

    def is_low(self, threshold: Numeric) -> bool:
        """True when debt is strictly below ``threshold``."""
        return self._value < Decimal(str(threshold))

    def is_low_debt(self) -> bool:
        return self.is_low(Decimal("5000000000"))


# ===========================================================================
# Size, price and per-share statistics
# ===========================================================================


class MarketCap(_NonNegativeAmount):
    """Market capitalisation. Non-negative; required by the leverage signal."""


class SharePrice(_Money):
    """Per-share market price. Must be strictly positive.

    A zero price makes upside undefined, so it is rejected rather than stored.
    """

    def __init__(self, value: Numeric, currency: str = "INR") -> None:
        super().__init__(value, currency)
        if self._value <= 0:
            raise ValueError(f"SharePrice must be positive, got {self._value}")


class ShareCount(_Immutable):
    """Shares outstanding. Non-negative count; may carry a fractional value."""

    def __init__(self, value: Numeric) -> None:
        decimal_value = _to_decimal(value, "ShareCount")
        if decimal_value < 0:
            raise ValueError(f"ShareCount must be non-negative, got {decimal_value}")
        object.__setattr__(self, "_value", decimal_value)
        object.__setattr__(self, "_frozen", True)

    @property
    def value(self) -> Decimal:
        return self._value

    def __eq__(self, other: object) -> bool:
        if type(other) is not type(self):
            return NotImplemented
        return self._value == other._value

    def __hash__(self) -> int:
        return hash(("ShareCount", self._value))

    def __repr__(self) -> str:
        return f"ShareCount({self._value})"

    def __str__(self) -> str:
        return str(self._value)


class FreeCashFlow(_SignedAmount):
    """Free cash flow. Signed: a negative value is cash burn, valid data.

    Required by the DCF, which is reported unavailable for a zero or negative
    free cash flow rather than projecting a negative enterprise value.
    """


class BookValuePerShare(_SignedAmount):
    """Book value per share. Signed: negative equity is valid data.

    Required by the Graham number, which is unavailable for a non-positive
    book value rather than reporting a meaningless anchor.
    """


# ===========================================================================
# Rates and returns
# ===========================================================================


class DividendYield(_NonNegativeRate):
    """Dividend yield as a ``Decimal`` fraction. Zero is valid (non-payer)."""


class Beta(_NonNegativeRate):
    """Equity beta. Non-negative volatility measure used by CAPM."""


class ReturnOnEquity(_SignedRate):
    """Return on equity as a ``Decimal`` fraction. Signed.

    A negative or zero return is a legitimate observation; the quality gate
    that consumes it performs the comparison, and an issuer that publishes no
    return at all is represented by ``None`` on the aggregate.
    """


class ProfitMargin(_SignedRate):
    """Net profit margin as a ``Decimal`` fraction. Signed."""


class GrowthRate(_SignedRate):
    """Revenue or earnings growth as a ``Decimal`` fraction.

    Signed on purpose: an 8% contraction is a meaningful fact the model must
    represent, not an invalid input.
    """


# ===========================================================================
# Classification
# ===========================================================================


class Sector(_Immutable):
    """Sector classification. Non-empty, case-insensitive equality."""

    def __init__(self, value: str) -> None:
        object.__setattr__(self, "_name", _normalise_label(value, "Sector"))
        object.__setattr__(self, "_frozen", True)

    @property
    def name(self) -> str:
        return self._name

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Sector):
            return NotImplemented
        return self._name.casefold() == other._name.casefold()

    def __hash__(self) -> int:
        return hash(("Sector", self._name.casefold()))

    def __repr__(self) -> str:
        return f"Sector({self._name!r})"

    def __str__(self) -> str:
        return self._name


class Industry(_Immutable):
    """Industry classification. Non-empty, case-insensitive equality."""

    def __init__(self, value: str) -> None:
        object.__setattr__(self, "_name", _normalise_label(value, "Industry"))
        object.__setattr__(self, "_frozen", True)

    @property
    def name(self) -> str:
        return self._name

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Industry):
            return NotImplemented
        return self._name.casefold() == other._name.casefold()

    def __hash__(self) -> int:
        return hash(("Industry", self._name.casefold()))

    def __repr__(self) -> str:
        return f"Industry({self._name!r})"

    def __str__(self) -> str:
        return self._name


def _normalise_label(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{label} must be a string, not {type(value).__name__}")
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{label} must be a non-empty string")
    return stripped
