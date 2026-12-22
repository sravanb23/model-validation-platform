"""
Integration test of scripts/backtest_ken_french_var.py (task 1.6).

No real Ken French data is used (DATA.md: no redistribution). The input is a
SYNTHETIC file in the library's daily layout, made-up returns written in
percent, placed in a temporary raw store with a manifest. The script runs
with --no-download, so it makes no network calls.
"""

import os
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from model_validation_platform.market_data.downloads import RawDataStore
from model_validation_platform.market_data.providers import ken_french


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "backtest_ken_french_var.py"

SYNTHETIC_DATES = pd.bdate_range("2007-09-03", periods=330)
FORECAST_DATES = SYNTHETIC_DATES[250:]  # 251st row onwards


def _synthetic_zip_bytes(tmp_path):
    """SYNTHETIC: 330 business days from 2007-09-03 (forecasts then cover
    the 2008 crisis window), 3 industries, normal returns in percent."""

    dates = SYNTHETIC_DATES
    values = np.random.default_rng(5).normal(0.02, 1.2, (330, 3))

    lines = [
        "SYNTHETIC test file in the Ken French daily layout.",
        "",
        "Missing data are indicated by -99.99 or -999.",
        "",
        "  Average Value Weighted Returns -- Daily",
        ",NoDur,HiTec,Utils",
    ]
    lines += [
        f"{day:%Y%m%d}," + ",".join(f"{v:7.2f}" for v in row)
        for day, row in zip(dates, values)
    ]
    lines += ["", "  Average Equal Weighted Returns -- Daily", ",NoDur,HiTec,Utils"]
    lines += [f"{day:%Y%m%d},   0.00,   0.00,   0.00" for day in dates]
    lines += ["", "Copyright SYNTHETIC"]

    path = tmp_path / "synthetic.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("10_Industry_Portfolios_Daily.csv", "\n".join(lines))
    return path.read_bytes()


class FakeResponse:
    def __init__(self, content):
        self.content = content

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self, content):
        self.content = content

    def get(self, url, headers=None, timeout=None):
        return FakeResponse(self.content)


def _run(raw, cache, *extra):
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)

    return subprocess.run(
        [sys.executable, str(SCRIPT), "--raw-root", str(raw),
         "--cache-root", str(cache), "--simulations", "2000",
         "--no-download", *extra],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=600,
    )


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("kf")
    raw = tmp_path / "raw"
    cache = tmp_path / "cache"

    record = ken_french.download(
        store=RawDataStore(raw), session=FakeSession(_synthetic_zip_bytes(tmp_path))
    )

    first = _run(raw, cache)
    second = _run(raw, cache)

    return record, cache, first, second


def _rows(output):
    rows = {}
    for line in output.splitlines():
        for period in ("full history", "2008 crisis", "March 2020"):
            if line.startswith(period):
                fields = line[len(period):].split()
                rows[(period, fields[0], fields[1])] = fields
    return rows


def test_script_runs_and_states_source_and_terms(runs):
    record, _, first, _ = runs

    assert first.returncode == 0, first.stderr
    out = first.stdout
    assert "Kenneth R. French Data Library" in out
    assert record.sha256 in out
    assert "NOT FOR PUBLICATION" in out
    assert "PORTFOLIO: hypothetical" in out
    assert "330 days, 2007-09-03" in out
    assert "2,000 simulations" in out


def test_script_reports_every_method_level_and_period(runs):
    _, _, first, _ = runs
    rows = _rows(first.stdout)

    for method in ("historical", "parametric", "monte_carlo"):
        for level in ("99.0%", "97.5%"):
            full = rows[("full history", method, level)]
            crisis = rows[("2008 crisis", method, level)]
            covid = rows[("March 2020", method, level)]

            assert int(full[2]) == 330 - 250
            # Forecast dates inside 2008-09-01 .. 2008-12-31.
            in_window = (FORECAST_DATES >= "2008-09-01") & (
                FORECAST_DATES <= "2008-12-31"
            )
            assert int(crisis[2]) == int(in_window.sum()) > 0
            assert covid[2:] == ["no", "forecasts", "in", "this", "period"]

    assert "ES >= VaR on every date, all methods and levels: yes" in first.stdout


def test_forecasts_are_cached_and_reused(runs):
    _, cache, first, second = runs

    cached = sorted(p.name for p in (cache / "ken_french").glob("rolling_*.json"))
    assert len(cached) == 3
    assert all("_n2000_" in name for name in cached)

    assert "forecasting" in first.stderr
    assert second.returncode == 0, second.stderr
    assert second.stderr.count("using cached forecasts") == 3
    assert second.stdout == first.stdout


def test_script_fails_without_a_downloaded_file(tmp_path):
    completed = _run(tmp_path / "raw", tmp_path / "cache")

    assert completed.returncode != 0
    assert "download it first" in completed.stderr
