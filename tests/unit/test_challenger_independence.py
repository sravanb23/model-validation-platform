"""
Guard for CLAUDE.md rule 1: challengers never reuse primary pricing code.

Every module in validators/benchmarking/ is treated as a challenger unless
it is on COMPARISON_MODULES. Comparison modules are allowed to call the
primary model, because their job is to fetch its output and compare it. New
modules are therefore guarded by default.

A challenger violates the rule if it:
- imports from a primary package (analytics_engine, risk), or
- calls a function/method that is defined in primary code
  (analytics_engine/, instruments/) on anything other than self/cls,
  e.g. bond.cash_flows(...), curve.discount_factor(...),
  FixedRateBond._shift_months(...).
Reading data fields (bond.face_value, curve.points) is allowed.
"""

import ast
from pathlib import Path

import pytest


PACKAGE_ROOT = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "model_validation_platform"
)

CHALLENGER_DIR = PACKAGE_ROOT / "validators" / "benchmarking"

# Modules that compare primary output with challenger output.
COMPARISON_MODULES = {
    "__init__.py",
    "bond_validation.py",
    "curve_validation.py",
}

PRIMARY_IMPORT_PREFIXES = (
    "model_validation_platform.analytics_engine",
    "model_validation_platform.risk",
)

PRIMARY_CODE_DIRS = (
    PACKAGE_ROOT / "analytics_engine",
    PACKAGE_ROOT / "instruments",
)


def primary_callable_names() -> set[str]:
    """Names of every non-dunder function or method defined in primary code."""

    names: set[str] = set()

    for directory in PRIMARY_CODE_DIRS:
        for path in directory.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))

            for node in ast.walk(tree):
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not node.name.startswith("__"):
                    names.add(node.name)

    return names


def find_violations(
    source: str,
    primary_names: set[str],
) -> list[str]:
    tree = ast.parse(source)
    violations: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith(PRIMARY_IMPORT_PREFIXES):
                violations.append(
                    f"line {node.lineno}: imports {node.module}"
                )

        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(PRIMARY_IMPORT_PREFIXES):
                    violations.append(
                        f"line {node.lineno}: imports {alias.name}"
                    )

        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in primary_names
        ):
            receiver = node.func.value

            if isinstance(receiver, ast.Name) and receiver.id in (
                "self",
                "cls",
            ):
                continue

            violations.append(
                f"line {node.lineno}: calls primary "
                f"method .{node.func.attr}()"
            )

    return violations


def challenger_modules() -> list[Path]:
    return sorted(
        path
        for path in CHALLENGER_DIR.glob("*.py")
        if path.name not in COMPARISON_MODULES
    )


def test_guard_covers_known_challengers():
    names = {path.name for path in challenger_modules()}

    assert {"quantlib_bond.py", "quantlib_curve.py"} <= names


def test_primary_names_include_known_methods():
    names = primary_callable_names()

    assert {
        "cash_flows",
        "coupon_dates",
        "discount_factor",
        "zero_rate",
        "price_from_curve",
        "_shift_months",
    } <= names


@pytest.mark.parametrize(
    "path",
    challenger_modules(),
    ids=lambda path: path.name,
)
def test_challenger_does_not_reuse_primary_code(path):
    violations = find_violations(
        path.read_text(encoding="utf-8"),
        primary_callable_names(),
    )

    assert violations == [], f"{path.name}: {violations}"


@pytest.mark.parametrize(
    "planted",
    [
        "from model_validation_platform.analytics_engine.curves.zero_curve "
        "import ZeroRateCurve",
        "import model_validation_platform.risk.var.historical",
        "def f(bond, d):\n    return bond.cash_flows(d)",
        "def f(curve):\n    return curve.discount_factor(1.0)",
        "def f(d):\n    return FixedRateBond._shift_months(d, 6, True)",
    ],
)
def test_guard_catches_planted_violation(planted):
    assert find_violations(planted, primary_callable_names()) != []


@pytest.mark.parametrize(
    "allowed",
    [
        "class C:\n    def f(self, d):\n        return self._is_month_end(d)",
        "def f(bond):\n    return bond.face_value * bond.coupon_rate",
        "def f(curve):\n    return [p.rate for p in curve.points]",
        "def f(ts, d):\n    return ts.discount(d)",
    ],
)
def test_guard_allows_data_access_and_own_methods(allowed):
    assert find_violations(allowed, primary_callable_names()) == []
