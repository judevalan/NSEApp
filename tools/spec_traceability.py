"""Capability-level requirement traceability for the OpenSpec spec set.

The report maps every capability in ``openspec/specs/`` to the pytest modules
that declare it with ``pytestmark = pytest.mark.spec("<capability>")``. It is
deliberately capability-level: a module may cover several requirements, and
requirement-level mapping is future work.

Usage:
    python tools/spec_traceability.py            # write openspec/TRACEABILITY.md
    python tools/spec_traceability.py --check    # fail if problems or stale

Exit codes:
    0  report is healthy (and up to date, in --check mode)
    1  unknown capability marker, unallowlisted gap, or stale report
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS_DIR = ROOT / "openspec" / "specs"
TESTS_DIR = ROOT / "tests"
REPORT_PATH = ROOT / "openspec" / "TRACEABILITY.md"

# Capabilities with no pytest surface. The allowlist must shrink, never grow
# silently: every entry needs a reason and a replacing signal.
ALLOWLIST = {
    "backend-containerization": "Validated by container build, not pytest",
    "local-stack-orchestration": "Validated by compose smoke checks, not pytest",
    "metrics-cache": "Caching wrapper has no dedicated test module yet",
    "release-pipeline": "CI workflow configuration, no pytest surface",
    "ticker-search-ui": "Frontend capability, covered by Vitest",
    "valuation-context-errors": "Exercised indirectly by service tests",
    "web-ui-delivery": "Frontend capability, covered by Vitest",
}


def capability_names() -> list[str]:
    return sorted(path.name for path in SPECS_DIR.iterdir() if path.is_dir())


def requirement_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    for capability in capability_names():
        spec = SPECS_DIR / capability / "spec.md"
        text = spec.read_text(encoding="utf-8") if spec.exists() else ""
        counts[capability] = sum(
            1 for line in text.splitlines() if line.startswith("### Requirement:")
        )
    return counts


def test_modules() -> list[Path]:
    return sorted(
        path
        for path in TESTS_DIR.rglob("*.py")
        if path.name.startswith("test_") or path.name.endswith("_test.py")
    )


def declared_markers(tree: ast.Module) -> list[str]:
    markers: list[str] = []
    for node in tree.body:
        candidates: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            candidates = node.value.elts if isinstance(node.value, ast.List) else [node.value]
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            candidates = node.value.elts if isinstance(node.value, ast.List) else [node.value]
        for candidate in candidates:
            if not isinstance(candidate, ast.Call):
                continue
            func = candidate.func
            if not isinstance(func, ast.Attribute) or func.attr != "spec":
                continue
            if not isinstance(func.value, ast.Attribute):
                continue
            if func.value.attr != "mark":
                continue
            if candidate.args and isinstance(candidate.args[0], ast.Constant):
                value = candidate.args[0].value
                if isinstance(value, str):
                    markers.append(value)
    return markers


def count_tests(tree: ast.Module) -> int:
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    )


def collect_mappings() -> tuple[dict[str, list[Path]], list[Path], list[str]]:
    mapping: dict[str, list[Path]] = {}
    unmapped: list[Path] = []
    errors: list[str] = []
    known = set(capability_names())
    for path in test_modules():
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as error:  # pragma: no cover - defensive
            errors.append(f"{path.relative_to(ROOT)}: cannot parse ({error})")
            continue
        markers = declared_markers(tree)
        if not markers:
            unmapped.append(path)
            continue
        for marker in markers:
            if marker not in known:
                errors.append(
                    f"{path.relative_to(ROOT)}: unknown capability marker '{marker}'"
                )
                continue
            mapping.setdefault(marker, []).append(path)
    return mapping, unmapped, errors


def test_counts(mapping: dict[str, list[Path]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for capability, paths in mapping.items():
        total = 0
        for path in paths:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            total += count_tests(tree)
        counts[capability] = total
    return counts


def build_report() -> tuple[str, list[str]]:
    requirements = requirement_counts()
    mapping, unmapped, errors = collect_mappings()
    tests = test_counts(mapping)

    gaps = [
        capability
        for capability in requirements
        if capability not in mapping and capability not in ALLOWLIST
    ]
    for capability in gaps:
        errors.append(f"capability '{capability}' has no spec-marked test module")

    lines = [
        "# Requirement Traceability",
        "",
        "Generated by `tools/spec_traceability.py`. Do not edit by hand.",
        "",
        "Capability-level mapping: each capability links to the pytest modules that",
        'declare `pytestmark = pytest.mark.spec("<capability>")`. Gherkin scenarios',
        "remain the normative acceptance criteria; this table only proves that a",
        "capability has executable coverage.",
        "",
        "| Capability | Requirements | Test modules | Tests | Status |",
        "|---|---:|---:|---:|---|",
    ]
    for capability in sorted(requirements):
        modules = len(mapping.get(capability, []))
        if capability in mapping:
            status = "covered"
        elif capability in ALLOWLIST:
            status = "allowlisted"
        else:
            status = "**gap**"
        lines.append(
            f"| `{capability}` | {requirements[capability]} | {modules} | "
            f"{tests.get(capability, 0)} | {status} |"
        )

    lines.extend(["", "## Allowlist", ""])
    lines.append("Capabilities without a pytest surface, and the reason:")
    lines.append("")
    for capability in sorted(ALLOWLIST):
        if capability in requirements:
            lines.append(f"- `{capability}` - {ALLOWLIST[capability]}")

    lines.extend(["", "## Unmapped test modules", ""])
    if unmapped:
        for path in unmapped:
            lines.append(f"- `{path.relative_to(ROOT).as_posix()}`")
    else:
        lines.append("None.")

    return "\n".join(lines) + "\n", errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail instead of writing when the report is stale or has gaps",
    )
    args = parser.parse_args()

    report, errors = build_report()
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    if args.check:
        if not REPORT_PATH.exists():
            print(f"ERROR: {REPORT_PATH.name} is missing; run the tool", file=sys.stderr)
            return 1
        if REPORT_PATH.read_text(encoding="utf-8") != report:
            print(
                f"ERROR: {REPORT_PATH.name} is out of date; run "
                "python tools/spec_traceability.py",
                file=sys.stderr,
            )
            return 1
        print("Traceability check passed")
        return 0

    REPORT_PATH.write_text(report, encoding="utf-8", newline="\n")
    print(f"Wrote {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
