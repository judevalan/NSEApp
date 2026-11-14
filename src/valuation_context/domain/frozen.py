"""Shared primitives for immutable valuation domain value objects.

Every value object in this context is frozen at the end of its constructor:
after that, any attribute assignment raises ``AttributeError``. The behaviour
lives here so the rule is stated once rather than copied into every class, and
so every object freezes the same way.
"""

from __future__ import annotations

from decimal import Decimal
from types import MappingProxyType
from typing import Any, Dict, Mapping, Optional


class FrozenValue:
    """Mixin that freezes an instance once construction completes."""

    def __setattr__(self, name: str, value: object) -> None:
        if getattr(self, "_frozen", False):
            raise AttributeError(f"{type(self).__name__} is immutable")
        object.__setattr__(self, name, value)

    def _freeze(self, **attributes: Any) -> None:
        """Assign every attribute, then seal the instance.

        Names are stored private (``sector`` -> ``_sector``) so the public name
        stays a read-only property. Storing under the public name would collide
        with that property, which has no setter.
        """
        for name, value in attributes.items():
            object.__setattr__(self, name if name.startswith("_") else f"_{name}", value)
        object.__setattr__(self, "_frozen", True)


def decimal(value: object, label: str) -> Decimal:
    """Coerce to ``Decimal``, rejecting ``bool`` and non-numeric input."""
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError(f"{label} must be numeric, not {type(value).__name__}")
    return Decimal(str(value))


def rate(value: object, label: str) -> Decimal:
    """A ``Decimal`` rate. Callers decide whether negatives are meaningful."""
    return decimal(value, label)


def optional_decimal(value: object, label: str) -> Optional[Decimal]:
    """``None`` stays ``None``; anything else is coerced to ``Decimal``.

    Unavailable is a value in this codebase, not an absence of one, so it has to
    survive the same normalisation as every other input rather than being a hole
    that leaks a raw type into later arithmetic.
    """
    if value is None:
        return None
    return decimal(value, label)


def read_only(mapping: Mapping[str, Any]) -> Mapping[str, Any]:
    """A read-only view of a mapping, copied so later edits cannot leak in."""
    if not isinstance(mapping, Mapping):
        raise TypeError(f"expected a mapping, got {type(mapping).__name__}")
    return MappingProxyType(dict(mapping))


def decimal_weights(
    mapping: Mapping[str, object], label: str
) -> Mapping[str, Decimal]:
    """A read-only ``str -> Decimal`` weight vector with non-negative entries."""
    if not mapping:
        raise ValueError(f"{label} must not be empty")
    weights: Dict[str, Decimal] = {}
    for name, value in mapping.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{label} keys must be non-empty strings")
        weight = decimal(value, f"{label}[{name}]")
        if weight < 0:
            raise ValueError(f"{label}[{name}] must be non-negative, got {weight}")
        weights[name] = weight
    return MappingProxyType(weights)


def non_empty_text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{label} must be a string, not {type(value).__name__}")
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{label} must be a non-empty string")
    return stripped
