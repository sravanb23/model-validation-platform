"""
Runs scripts/backtest_var_methods.py end to end (task 1.5) and checks the
table it prints.

The script uses SYNTHETIC data (i.i.d. normal returns, seed 42, made-up
2-asset portfolio) and must say so. It runs the full Monte Carlo setting
(100,000 simulations per date), so this test takes about 20 seconds. It
makes no network calls.

Expected values are the script's own output, pinned so that the README
table traces to a test. Historical 99% matches the pre-library script
(10 exceptions, Kupiec 0.762068, Christoffersen 0.270644).
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "backtest_var_methods.py"

# (method, level) -> exceptions, Kupiec LR, Christoffersen LR, CC LR, CC p
EXPECTED = {
    ("historical", "99.0%"): (10, 0.762068, 0.270644, 1.032713, 0.5967),
    ("historical", "97.5%"): (20, 0.083679, 0.345433, 0.429112, 0.8069),
    ("parametric", "99.0%"): (13, 3.342046, 0.459263, 3.801309, 0.1495),
    ("parametric", "97.5%"): (23, 0.922570, 0.115948, 1.038518, 0.5950),
    ("monte_carlo", "99.0%"): (13, 3.342046, 0.459263, 3.801309, 0.1495),
    ("monte_carlo", "97.5%"): (23, 0.922570, 0.115948, 1.038518, 0.5950),
}


@pytest.fixture(scope="module")
def script_output():
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)

    completed = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )

    assert completed.returncode == 0, completed.stderr

    return completed.stdout


def _rows(output):
    rows = {}
    for line in output.splitlines():
        fields = line.split()
        if fields and fields[0] in {"historical", "parametric", "monte_carlo"}:
            rows[(fields[0], fields[1])] = fields
    return rows


def test_script_labels_its_data_as_synthetic(script_output):
    assert "SYNTHETIC DATA" in script_output
    assert "SYNTHETIC: i.i.d. normal daily returns, seed=42" in script_output
    assert "100,000 simulations" in script_output


def test_script_prints_all_six_cases(script_output):
    assert set(_rows(script_output)) == set(EXPECTED)


def test_script_reports_no_conditional_coverage_warnings(script_output):
    assert "Warnings: none" in script_output


@pytest.mark.parametrize("case", sorted(EXPECTED))
def test_script_table_values(script_output, case):
    fields = _rows(script_output)[case]

    # Method Level Obs Exp Exc | Kupiec LR p v | Christ LR p v | CC LR p v |
    # Mean VaR, Mean ES, ES>=VaR
    exceptions, kupiec_lr, christ_lr, cc_lr, cc_p = EXPECTED[case]

    assert int(fields[2]) == 750
    assert float(fields[3]) == pytest.approx(7.50 if case[1] == "99.0%" else 18.75)
    assert int(fields[4]) == exceptions

    assert float(fields[5]) == pytest.approx(kupiec_lr, abs=5e-7)
    assert float(fields[8]) == pytest.approx(christ_lr, abs=5e-7)
    assert float(fields[11]) == pytest.approx(cc_lr, abs=5e-7)
    assert float(fields[12]) == pytest.approx(cc_p, abs=5e-5)

    # CC LR is the sum of the two printed statistics (to print rounding).
    assert float(fields[11]) == pytest.approx(
        float(fields[5]) + float(fields[8]), abs=2e-6
    )

    assert fields[7] == fields[10] == fields[13] == "PASS"
    assert fields[16] == "yes"  # ES >= VaR on every date
