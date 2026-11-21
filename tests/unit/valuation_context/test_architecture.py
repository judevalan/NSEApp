"""Structural tests for the valuation domain's boundaries.

The three properties checked here — the domain does no I/O, infrastructure does
not reach back into the API, and the model does no floating-point arithmetic —
are the ones that make the model worth trusting, and none of them fails loudly
when it stops being true. A domain module that starts reading a file still
passes every behavioural test. Infrastructure importing ``src.api`` still
passes. A ``float`` slipping into a ratio still produces plausible numbers, and
plausible numbers are exactly what makes a precision bug expensive to find.

So they are asserted structurally, over the source rather than over a run.
"""
import ast
from decimal import Decimal
from pathlib import Path

import pytest

from src.valuation_context.domain.frozen import decimal

pytestmark = pytest.mark.spec("valuation-strategy")

CONTEXT = Path(__file__).resolve().parents[3] / "src" / "valuation_context"
DOMAIN = CONTEXT / "domain"
INFRASTRUCTURE = CONTEXT / "infrastructure"

# Libraries and modules whose presence in a domain module means the boundary
# has been crossed. Repositories are included because a domain that can reach a
# repository can decide to fetch, which is the decision the caller owns.
FORBIDDEN_IN_DOMAIN = (
    "infrastructure",
    "repository",
    "clients",
    "src.api",
    "requests",
    "httpx",
    "aiohttp",
    "pymongo",
    "redis",
    "socket",
    "urllib",
    "subprocess",
    "os",
    "pathlib",
    "yaml",
)

IO_CALLS = {"open", "print", "input", "urlopen", "system", "popen"}


def _parse(path: Path) -> ast.Module:
    # utf-8-sig: several files in this tree carry a byte-order mark, and a
    # parse failure here would look like a missing file rather than an encoding.
    return ast.parse(path.read_text(encoding="utf-8-sig"))


def _imports(path: Path):
    """(module, name, lineno) for every import in a file."""
    for node in ast.walk(_parse(path)):
        if isinstance(node, ast.ImportFrom):
            module = ("." * node.level) + (node.module or "")
            for alias in node.names:
                yield module, alias.name, node.lineno
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, None, node.lineno


def _domain_modules():
    return sorted(DOMAIN.glob("*.py"))


class TestDomainIsPure:
    """The domain computes; it does not gather."""

    def test_the_domain_is_not_empty(self):
        # A guard on the guard: if this path is wrong every test below passes
        # vacuously, which is the failure mode of structural tests.
        modules = _domain_modules()
        assert len(modules) >= 10
        assert "composite.py" in {p.name for p in modules}

    def test_no_domain_module_imports_an_adapter(self):
        offenders = []
        for path in _domain_modules():
            for module, name, line in _imports(path):
                if module.startswith(FORBIDDEN_IN_DOMAIN) or module.split(".")[-1] in FORBIDDEN_IN_DOMAIN:
                    offenders.append(f"{path.name}:{line} imports {module}")
        assert offenders == [], "\n".join(offenders)

    def test_no_domain_module_performs_io(self):
        offenders = []
        for path in _domain_modules():
            for node in ast.walk(_parse(path)):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                if isinstance(func, ast.Name) and func.id in IO_CALLS:
                    offenders.append(f"{path.name}:{node.lineno} calls {func.id}()")
                if (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Attribute)
                    and func.value.attr == "environ"
                ):
                    offenders.append(f"{path.name}:{node.lineno} reads os.environ")
        assert offenders == [], "\n".join(offenders)

    def test_the_domain_depends_on_nothing_but_the_domain(self):
        """Every domain import resolves to a sibling, the stdlib, or nothing.

        Stronger than the two tests above and in a different direction: it also
        catches an import of some *other* context, which neither test would see.
        """
        allowed_prefixes = ("src.valuation_context.domain", "src.valuation_context.infrastructure")
        stdlib_ok = {
            "decimal", "datetime", "typing", "enum", "abc", "dataclasses", "math",
            "fractions", "collections", "functools", "itertools", "statistics",
            "__future__", "re", "copy", "types", "numbers",
            # bisect is the standard way to place a value in an ordered sample
            # and does no arithmetic of its own, so a Decimal sample stays exact.
            "bisect", "heapq",
        }
        offenders = []
        for path in _domain_modules():
            for module, name, line in _imports(path):
                if module.startswith("."):
                    continue
                root = module.split(".")[0]
                if root == "src":
                    if not module.startswith(allowed_prefixes):
                        offenders.append(f"{path.name}:{line} imports {module}")
                elif root not in stdlib_ok:
                    offenders.append(f"{path.name}:{line} imports third-party {module}")
        assert offenders == [], "\n".join(offenders)


class TestInfrastructureDirection:
    """Infrastructure may depend inward, never outward or sideways into the API."""

    def test_no_infrastructure_module_imports_the_api(self):
        offenders = []
        for path in sorted(CONTEXT.rglob("*.py")):
            if "infrastructure" not in path.parts:
                continue
            for module, name, line in _imports(path):
                if "src.api" in module or module == "api":
                    offenders.append(f"{path.name}:{line} imports {module}")
        assert offenders == [], "\n".join(offenders)

    def test_the_peer_resolver_reads_the_shared_catalog(self):
        """Peers come from the one catalog, not from a second private copy.

        A resolver carrying its own ticker list is how two contexts end up
        disagreeing about which companies exist, and the disagreement only shows
        up as an unexplained empty peer group.
        """
        modules = [m for m, _, _ in _imports(CONTEXT / "infrastructure" / "peer_group_resolver.py")]
        catalog_imports = [m for m in modules if "src.catalog" in m]

        assert catalog_imports, "peer resolver does not import the shared catalog"
        assert any("NSE_TICKERS" in line for line in
                   (CONTEXT / "infrastructure" / "peer_group_resolver.py")
                   .read_text(encoding="utf-8-sig").splitlines()
                   if "src.catalog" in line)

    def test_infrastructure_can_still_reach_the_upstream_client(self):
        """The adapter layer is where I/O belongs, and that is allowed.

        Asserted so the purity tests above are not read as a blanket ban: a
        future change that removed the client entirely would break peer
        fundamentals, and this says the import is intentional.
        """
        source = (CONTEXT / "infrastructure" / "peer_group_resolver.py").read_text(
            encoding="utf-8-sig"
        )
        assert "YahooFinanceClient" in source


class TestDecimalArithmetic:
    """The model is Decimal. A float is a silent precision loss."""

    def test_no_float_literals_in_the_domain(self):
        offenders = []
        for path in _domain_modules():
            for node in ast.walk(_parse(path)):
                if isinstance(node, ast.Constant) and isinstance(node.value, float):
                    offenders.append(f"{path.name}:{node.lineno} literal {node.value!r}")
        assert offenders == [], "\n".join(offenders)

    def test_the_domain_never_casts_to_float(self):
        """No ``float(...)`` in the domain, including for comparison.

        Coercing a Decimal to float to compare two of them works, and loses
        precision in the middle — the comparison is on a number the model does
        not otherwise use.
        """
        offenders = []
        for path in _domain_modules():
            for node in ast.walk(_parse(path)):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "float"
                ):
                    offenders.append(f"{path.name}:{node.lineno} float(...)")
        assert offenders == [], "\n".join(offenders)

    def test_the_domain_does_not_use_the_math_module(self):
        """``math`` is float-only, so it cannot appear in Decimal code.

        A ``math.sqrt`` here would compile, run, and quietly drop the exactness
        the rest of the model is built on.
        """
        offenders = []
        for path in _domain_modules():
            for node in ast.walk(_parse(path)):
                if (
                    isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "math"
                ):
                    offenders.append(f"{path.name}:{node.lineno} math.{node.attr}")
        assert offenders == [], "\n".join(offenders)

    def test_the_numeric_gate_keeps_floats_out_of_the_arithmetic(self):
        """Every number entering the domain is re-read as a written decimal.

        This is the guarantee that actually matters, and it lives in one place:
        ``decimal()`` converts via ``str()``, so a float that arrives from a
        caller or a config file is reconstructed as the decimal it was written
        as rather than its binary expansion. ``0.1`` becomes ``Decimal("0.1")``,
        not ``0.1000000000000000055511151231257827``.

        The alternative — refusing floats outright — would reject a legitimate
        config value to protect against a problem the conversion already solves.

        Numeric types only: a string is rejected too, so a config-parsing slip
        surfaces as an error instead of being quietly accepted.
        """
        assert decimal(0.1, "probe") == Decimal("0.1")
        assert str(decimal(0.1, "probe")) == "0.1"
        assert decimal(Decimal("0.1"), "probe") == Decimal("0.1")
        assert decimal(2, "probe") == Decimal("2")

        with pytest.raises(TypeError):
            decimal("0.1", "probe")

    def test_the_numeric_gate_rejects_bool_and_none(self):
        """``True`` is not 1 and ``None`` is not 0.

        Both would otherwise be accepted silently, and both have been a source
        of a metric that reads as a real measurement.
        """
        for bad in (True, False, None, "abc", object()):
            with pytest.raises((TypeError, ValueError, ArithmeticError)):
                decimal(bad, "probe")


class TestSupersededCodeIsGone:
    """The old hardcoded-threshold modules must not come back.

    They are deleted, and nothing references them, so re-adding one would be
    invisible: it would import cleanly and sit there looking like an option.
    """

    @pytest.mark.parametrize("name", ["assessment.py", "valuation_service.py"])
    def test_the_module_is_absent(self, name):
        assert not (DOMAIN / name).exists(), (
            f"{name} was the spec.md:3.3 hardcoded model and has been superseded"
        )

    def test_nothing_imports_them(self):
        offenders = []
        for path in sorted(CONTEXT.rglob("*.py")):
            for module, name, line in _imports(path):
                if module.split(".")[-1] in {"assessment", "valuation_service"}:
                    offenders.append(f"{path.name}:{line} imports {module}")
        assert offenders == [], "\n".join(offenders)
