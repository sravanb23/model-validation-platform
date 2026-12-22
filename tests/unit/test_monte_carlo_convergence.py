"""
Monte Carlo VaR / ES vs parametric (task 1.4).

Both engines estimate the same normal model from the same window (sample
mean and covariance), so the parametric values are the exact answer the
Monte Carlo estimates converge to. The tolerance is the Monte Carlo
standard error, derived below, not a guessed number.

Derivation (L = loss = -P&L ~ Normal(-mu, sigma^2), q = confidence level,
z = Phi^-1(q), N = number of simulations):

* VaR. The sample q-quantile of N i.i.d. draws is asymptotically normal
  with standard error sqrt(q (1 - q) / N) / f(VaR), where f is the loss
  density at VaR. For the normal, f(VaR) = phi(z) / sigma, so

      SE_VaR = sigma * sqrt(q (1 - q) / N) / phi(z).

* ES. The tail-mean estimator has asymptotic variance
  [Var(L | L > VaR) + q (ES - VaR)^2] / (N (1 - q))   (Manistre & Hancock,
  2005). For the normal, with lambda = phi(z) / (1 - q):
  ES - VaR = sigma (lambda - z) and Var(L | L > VaR) = sigma^2 (1 + z lambda
  - lambda^2), so

      SE_ES = sigma * sqrt((1 + z lambda - lambda^2 + q (lambda - z)^2)
                           / (N (1 - q))).

* Tolerance K = 4 standard errors: a correct engine lands outside it with
  probability 2 (1 - Phi(4)) = 6.3e-5 per comparison. Seeds are fixed, so
  each test is deterministic; K only says how surprising a failure would be.

* The engine takes the "higher" order statistic, a bias of at most one
  order-statistic spacing, 1 / (N f(VaR)), i.e. 1 / sqrt(N q (1 - q)) SEs
  (0.03 SE at N = 100,000 and q = 0.99). It is included in K.

The calibration test checks the SE formulas themselves: over many seeds,
the standardized errors must have mean ~0 and standard deviation ~1, with
tolerances set by the sampling error of those two statistics.

All returns here are SYNTHETIC (labelled i.i.d. normal draws).
"""

import numpy as np
import pytest
from scipy.stats import norm

from model_validation_platform.instruments.portfolio import (
    Portfolio,
    Position,
)
from model_validation_platform.market_data.synthetic import (
    synthetic_normal_returns,
)
from model_validation_platform.risk.var.monte_carlo import (
    MonteCarloVaREngine,
)
from model_validation_platform.risk.var.parametric import (
    ParametricVaREngine,
)


K = 4.0  # standard errors; see the module docstring


def se_var(sigma, q, n):
    z = norm.ppf(q)
    return sigma * np.sqrt(q * (1 - q) / n) / norm.pdf(z)


def se_es(sigma, q, n):
    z = norm.ppf(q)
    lam = norm.pdf(z) / (1 - q)
    variance = 1 + z * lam - lam**2 + q * (lam - z) ** 2
    return sigma * np.sqrt(variance / (n * (1 - q)))


def _portfolio(values):
    return Portfolio(
        portfolio_id="PORT_SYNTHETIC",
        positions=[
            Position(
                position_id=f"POS_{name}",
                instrument_id=name,
                quantity=1,
                market_value=value,
            )
            for name, value in values.items()
        ],
    )


CASES = {
    "two_long": (
        {"A": (0.0002, 0.010), "B": (0.0001, 0.015)},
        {"A": 1_000_000.0, "B": 750_000.0},
    ),
    "long_short": (
        {"A": (0.0003, 0.012), "B": (-0.0001, 0.020), "C": (0.0, 0.008)},
        {"A": 2_000_000.0, "B": -500_000.0, "C": 1_200_000.0},
    ),
}


def _window(assets, seed=101, observations=250):
    return synthetic_normal_returns(
        assets=assets, observations=observations, seed=seed,
        start="2024-01-02",
    )


def test_standard_error_formulas_known_values():
    # Unit sigma, N = 100,000.
    # 99%:  z = 2.326348, phi(z) = 0.026652 -> SE_VaR = 0.0118055
    # 97.5%: z = 1.959964, phi(z) = 0.058445 -> SE_VaR = 0.0084474
    assert se_var(1.0, 0.99, 100_000) == pytest.approx(0.0118055, abs=1e-6)
    assert se_var(1.0, 0.975, 100_000) == pytest.approx(0.0084475, abs=1e-6)

    # ES at 99%: lambda = 2.665214; 1 + z*lambda - lambda^2 = 0.096849;
    # q (lambda - z)^2 = 0.113682; total 0.210531 -> SE = 0.0145097.
    assert se_es(1.0, 0.99, 100_000) == pytest.approx(0.0145097, abs=1e-6)


@pytest.mark.parametrize("case", sorted(CASES))
@pytest.mark.parametrize("q", [0.99, 0.975])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_monte_carlo_within_k_standard_errors_of_parametric(case, q, seed):
    assets, values = CASES[case]
    returns = _window(assets)
    portfolio = _portfolio(values)

    parametric = ParametricVaREngine().calculate(
        portfolio=portfolio, returns=returns, confidence_level=q
    )
    monte_carlo = MonteCarloVaREngine().calculate(
        portfolio=portfolio,
        returns=returns,
        confidence_level=q,
        simulation_count=100_000,
        random_seed=seed,
    )

    sigma = parametric.portfolio_volatility
    n = monte_carlo.simulation_count

    assert n == 100_000
    assert abs(monte_carlo.var - parametric.var) <= K * se_var(sigma, q, n)
    assert abs(
        monte_carlo.expected_shortfall - parametric.expected_shortfall
    ) <= K * se_es(sigma, q, n)


@pytest.mark.parametrize("q", [0.99, 0.975])
def test_standard_errors_are_calibrated_across_seeds(q):
    """
    R = 400 independent runs at N = 20,000. If SE is right, the
    standardized errors e = (MC - parametric) / SE have mean 0 and sd 1.
    Sampling error of the mean is 1/sqrt(R) = 0.05 and of the sd is
    1/sqrt(2R) = 0.035; tolerances are 4 of those (0.20 and 0.14). The
    "higher" order-statistic bias is at most 1/sqrt(N q (1-q)) = 0.07
    (q = 0.99) or 0.045 (q = 0.975) SE, inside the mean tolerance.
    """

    runs = 400
    n = 20_000

    assets, values = CASES["two_long"]
    returns = _window(assets)
    portfolio = _portfolio(values)

    parametric = ParametricVaREngine().calculate(
        portfolio=portfolio, returns=returns, confidence_level=q
    )
    sigma = parametric.portfolio_volatility

    engine = MonteCarloVaREngine()
    var_errors = []
    es_errors = []

    for seed in range(runs):
        result = engine.calculate(
            portfolio=portfolio,
            returns=returns,
            confidence_level=q,
            simulation_count=n,
            random_seed=10_000 + seed,
        )
        var_errors.append((result.var - parametric.var) / se_var(sigma, q, n))
        es_errors.append(
            (result.expected_shortfall - parametric.expected_shortfall)
            / se_es(sigma, q, n)
        )

    for errors in (np.array(var_errors), np.array(es_errors)):
        assert abs(errors.mean()) <= 4 / np.sqrt(runs)
        assert abs(errors.std(ddof=1) - 1.0) <= 4 / np.sqrt(2 * runs)


def test_resolution_of_the_check():
    """
    What K = 4 SE can detect. At 99% and N = 100,000, 4 SE of VaR equals a
    relative volatility error of 4 * SE_VaR / (z * sigma) = 2.03%. So the
    check catches a Monte Carlo engine whose effective volatility is off by
    3%, but not one that is off by 1% (about 2 SE).
    """

    q, n = 0.99, 100_000
    sigma = 1.0
    z = norm.ppf(q)

    resolution = K * se_var(sigma, q, n) / (z * sigma)

    assert resolution == pytest.approx(0.020299, abs=1e-6)
    assert 0.03 * z * sigma > K * se_var(sigma, q, n)
    assert 0.01 * z * sigma < K * se_var(sigma, q, n)
