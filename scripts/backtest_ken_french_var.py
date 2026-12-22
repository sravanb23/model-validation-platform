"""
VaR method comparison on real history: Ken French daily industry portfolios
(task 1.6).

DATA: real daily value-weighted returns of the Ken French 10 Industry
Portfolios. PORTFOLIO: hypothetical, $1,000,000 held in each industry,
position values fixed (decision 3 of task 1.1).

Terms (DATA.md): local use and summary statistics are allowed; the data must
not be redistributed. The file is downloaded into data/raw/ken_french/ with a
manifest, and forecasts are cached in data/cache/ken_french/ (both
gitignored). **Results from this source are not for publication until the
owner approves it in DATA.md.**

Choices fixed before any result was seen:
- full available history; 250-row window; 99% and 97.5%;
- Monte Carlo 100,000 simulations, per-date seeds, base seed 0;
- periods: full history, 2008-09-01..2008-12-31, 2020-02-19..2020-04-30
  (the crisis windows of ROADMAP task 7.7);
- 5% significance.

Runtime on the full history: about 40 minutes, mostly Monte Carlo (cached
per method afterwards).

Usage:
    .venv/Scripts/python.exe scripts/backtest_ken_french_var.py
Options: --raw-root, --cache-root, --simulations, --no-download, --refresh.
"""

import argparse
import sys
import time
from pathlib import Path

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.market_data.downloads import (
    CACHE_DIR,
    RAW_DIR,
    RawDataStore,
)
from model_validation_platform.market_data.providers import ken_french
from model_validation_platform.risk.var.rolling import (
    DEFAULT_SIMULATION_COUNT,
    VAR_METHODS,
    RollingVaRForecaster,
    RollingVaRRun,
)
from model_validation_platform.validators.backtesting.periods import (
    backtest_by_period,
)


POSITION_VALUE = 1_000_000.0
SIGNIFICANCE_LEVEL = 0.05

PERIODS = {
    "full history": (None, None),
    "2008 crisis": ("2008-09-01", "2008-12-31"),
    "March 2020": ("2020-02-19", "2020-04-30"),
}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--raw-root", default=str(RAW_DIR))
    parser.add_argument("--cache-root", default=str(CACHE_DIR))
    parser.add_argument(
        "--simulations", type=int, default=DEFAULT_SIMULATION_COUNT
    )
    parser.add_argument(
        "--no-download", action="store_true",
        help="fail instead of downloading when the file is missing",
    )
    parser.add_argument(
        "--refresh", action="store_true",
        help="download the file again even if it exists",
    )
    return parser.parse_args(argv)


def ensure_file(store: RawDataStore, *, no_download: bool, refresh: bool):
    try:
        if refresh:
            raise FileNotFoundError
        return store.read_manifest(ken_french.SOURCE, ken_french.INDUSTRY_10_DAILY)
    except FileNotFoundError:
        if no_download:
            raise
        print("Downloading from the Ken French Data Library ...", file=sys.stderr)
        return ken_french.download(store=store)


def rolling_run(method, forecaster, portfolio, returns, cache, sha256):
    path = cache.path_for(
        ken_french.SOURCE,
        f"rolling_{method}_{sha256[:12]}_w{forecaster.window}"
        f"_n{forecaster.simulation_count}_s{forecaster.base_seed}.json",
    )

    if path.exists():
        print(f"{method}: using cached forecasts {path.name}", file=sys.stderr)
        return RollingVaRRun.model_validate_json(path.read_text("utf-8")), True

    started = time.time()
    print(f"{method}: forecasting ...", file=sys.stderr)

    run = forecaster.run(portfolio=portfolio, returns=returns, method=method)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(run.model_dump_json(), encoding="utf-8")

    print(f"{method}: done in {time.time() - started:.0f} s", file=sys.stderr)
    return run, False


def main(argv=None):
    args = parse_args(argv)

    store = RawDataStore(args.raw_root)
    cache = RawDataStore(args.cache_root)

    ensure_file(store, no_download=args.no_download, refresh=args.refresh)
    returns, record = ken_french.load_industry_daily(store=store)

    portfolio = Portfolio(
        portfolio_id="HYPOTHETICAL_KF10_EQUAL_DOLLAR",
        positions=[
            Position(
                position_id=f"POS_{name}",
                instrument_id=name,
                quantity=1,
                market_value=POSITION_VALUE,
            )
            for name in returns.columns
        ],
    )

    forecaster = RollingVaRForecaster(simulation_count=args.simulations)

    print("=" * 78)
    print("REAL DATA: Ken French 10 Industry Portfolios, daily, value-weighted")
    print(f"  {ken_french.ATTRIBUTION}")
    print(f"  File {record.filename}, SHA-256 {record.sha256}")
    print(f"  Retrieved {record.retrieved_at_utc:%Y-%m-%d %H:%M} UTC")
    print(
        f"  {len(returns)} days, {returns.index[0]:%Y-%m-%d} to "
        f"{returns.index[-1]:%Y-%m-%d}; {int(returns.isna().any(axis=1).sum())}"
        " rows with missing values"
    )
    print(
        f"PORTFOLIO: hypothetical, ${POSITION_VALUE:,.0f} fixed in each of "
        f"{len(returns.columns)} industries"
    )
    print(
        f"Window {forecaster.window} rows | Monte Carlo "
        f"{forecaster.simulation_count:,} simulations, base seed "
        f"{forecaster.base_seed} | {SIGNIFICANCE_LEVEL:.0%} significance"
    )
    print("NOT FOR PUBLICATION until approved in DATA.md (no redistribution).")
    print("=" * 78)
    print()

    header = (
        f"{'Period':<13} {'Method':<12} {'Level':>6} {'Obs':>6} {'Exp':>7} "
        f"{'Exc':>5} {'Kupiec LR':>10} {'p':>7} {'':>4} {'Ind LR':>9} "
        f"{'p':>7} {'':>4} {'CC LR':>9} {'p':>7} {'':>4} {'Warn':>4}"
    )

    rows = []

    for method in VAR_METHODS:
        run, _ = rolling_run(
            method, forecaster, portfolio, returns, cache, record.sha256
        )

        for result in run.results:
            by_period = backtest_by_period(
                model_name=method,
                realized_pnl=result.realized_pnl_series(),
                var_forecasts=result.var_series(),
                confidence_level=result.confidence_level,
                periods=PERIODS,
                significance_level=SIGNIFICANCE_LEVEL,
            )

            es_ok = bool(
                (result.expected_shortfall_series() >= result.var_series()).all()
            )

            for period, backtest in by_period.items():
                rows.append((period, method, result.confidence_level,
                             backtest, es_ok))

    print(header)
    print("-" * len(header))

    for period in PERIODS:
        for name, method, level, backtest, _ in rows:
            if name != period:
                continue

            if backtest is None:
                print(f"{period:<13} {method:<12} {level:>6.1%}  no forecasts "
                      "in this period")
                continue

            e = backtest.exceptions
            k = backtest.kupiec
            c = backtest.christoffersen
            cc = backtest.conditional_coverage

            def verdict(passed):
                return "PASS" if passed else "FAIL"

            print(
                f"{period:<13} {method:<12} {level:>6.1%} "
                f"{e.observation_count:>6} {e.expected_exception_count:>7.2f} "
                f"{e.actual_exception_count:>5} "
                f"{k.likelihood_ratio:>10.4f} {k.p_value:>7.4f} "
                f"{verdict(k.passed):>4} "
                f"{c.likelihood_ratio:>9.4f} {c.p_value:>7.4f} "
                f"{verdict(c.passed):>4} "
                f"{cc.likelihood_ratio:>9.4f} {cc.p_value:>7.4f} "
                f"{verdict(cc.passed):>4} "
                f"{'yes' if backtest.conditional_coverage_warning else '-':>4}"
            )
        print()

    all_es_ok = all(es_ok for *_, es_ok in rows)
    print(f"ES >= VaR on every date, all methods and levels: "
          f"{'yes' if all_es_ok else 'NO'}")
    print(
        "Kupiec: exception count vs expected (1 df). Ind: Christoffersen "
        "independence (1 df). CC: conditional coverage (2 df). Warn: CC fails "
        "while both others pass."
    )

    return 0


if __name__ == "__main__":
    sys.exit(main())
