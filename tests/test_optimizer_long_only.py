# -*- coding: utf-8 -*-
"""v15: exact long-only optimizer (support enumeration) vs brute force."""

import itertools
import math
import random

import pytest

from augur.optimizer import MAX_ASSETS, PortfolioOptimizer

_DAILY_RF = 0.02 / 252


def _stats(opt, returns, w):
    _, mu, cov = opt._prepare(returns)
    ret = sum(wi * m for wi, m in zip(w, mu))
    var = opt.portfolio_variance(w, cov)
    return ret, var


def _grid_weights(n, steps):
    for combo in itertools.product(range(steps + 1), repeat=n - 1):
        if sum(combo) <= steps:
            yield [c / steps for c in combo] + [(steps - sum(combo)) / steps]


def _brute_max_sharpe(opt, returns, steps):
    best = -math.inf
    for w in _grid_weights(len(returns), steps):
        ret, var = _stats(opt, returns, w)
        if var <= 0:
            continue
        best = max(best, (ret - _DAILY_RF) / math.sqrt(var))
    return best


def _sharpe(opt, returns, weights):
    w = [weights[t] for t in returns]
    ret, var = _stats(opt, returns, w)
    return (ret - _DAILY_RF) / math.sqrt(var)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_negative_sum_regression_keeps_the_positive_asset(seed):
    """A has +0.0004 mean, B -0.0010, highly correlated: hold A, not B.

    sum(Cov^-1 (mu - rf)) < 0 here; v14 divided by it, flipping the signs,
    and its clamp kept B at 100% for all these seeds.
    """
    rng = random.Random(seed)
    common = [rng.gauss(0, 0.02) for _ in range(250)]
    a = [c + rng.gauss(0, 0.002) for c in common]
    b = [c + rng.gauss(0, 0.002) for c in common]
    a = [x - sum(a) / len(a) + 0.0004 for x in a]
    b = [x - sum(b) / len(b) - 0.0010 for x in b]
    result = PortfolioOptimizer().optimize({"A": a, "B": b})
    assert result.weights["A"] == pytest.approx(1.0)
    assert result.weights["B"] == pytest.approx(0.0)
    assert result.sharpe_ratio > 0


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("n", [2, 3, 4])
def test_max_sharpe_matches_brute_force(seed, n):
    rng = random.Random(seed * 10 + n)
    factor = [rng.gauss(0, 0.015) for _ in range(120)]
    returns = {}
    for k in range(n):
        beta = rng.uniform(-0.5, 1.5)
        drift = rng.uniform(-0.0015, 0.0015)
        returns[f"T{k}"] = [drift + beta * f + rng.gauss(0, 0.01) for f in factor]
    opt = PortfolioOptimizer()
    result = opt.optimize(returns)
    assert all(w >= -1e-9 for w in result.weights.values())
    assert sum(result.weights.values()) == pytest.approx(1.0, abs=1e-5)
    steps = {2: 400, 3: 120, 4: 40}[n]
    brute = _brute_max_sharpe(opt, returns, steps)
    got = _sharpe(opt, returns, result.weights)
    # The exact optimum can never lose to a grid point, and the grid gets close.
    assert got >= brute - 1e-6
    assert got == pytest.approx(brute, abs=0.02)


def test_all_negative_excess_picks_best_single_asset():
    rng = random.Random(3)
    returns = {
        t: [m + rng.gauss(0, s) for _ in range(200)]
        for t, m, s in (("A", -0.001, 0.01), ("B", -0.002, 0.03), ("C", -0.0005, 0.02))
    }
    opt = PortfolioOptimizer()
    result = opt.optimize(returns)
    held = [t for t, w in result.weights.items() if w > 1e-9]
    assert len(held) == 1
    singles = {t: _sharpe(opt, returns, {u: float(u == t) for u in returns}) for t in returns}
    assert held[0] == max(singles, key=singles.get)


@pytest.mark.parametrize("seed", range(6))
def test_frontier_points_are_min_variance(seed):
    rng = random.Random(100 + seed)
    factor = [rng.gauss(0, 0.015) for _ in range(120)]
    returns = {
        f"T{k}": [rng.uniform(-0.001, 0.002) + rng.uniform(0, 1.2) * f + rng.gauss(0, 0.01)
                  for f in factor]
        for k in range(3)
    }
    opt = PortfolioOptimizer()
    tickers, mu, cov = opt._prepare(returns)
    grid = [(_stats(opt, returns, w), w) for w in _grid_weights(3, 150)]
    gmv_ret = min(grid, key=lambda g: g[0][1])[0][0]
    solvers = opt._frontier_solvers(mu, cov)
    for i in range(7):
        # efficient part only: from the min-variance return to the max mean
        target = gmv_ret + (max(mu) - gmv_ret) * i / 6
        w = opt._min_var_from_solvers(solvers, target, 3)
        assert w is not None
        assert all(x >= -1e-12 for x in w)
        assert sum(w) == pytest.approx(1.0)
        ret, var = _stats(opt, returns, w)
        assert ret == pytest.approx(target, abs=1e-9)
        cands = [v for (r, v), _ in grid if r >= target]
        if cands:  # exact optimum is never beaten by a grid portfolio
            assert var <= min(cands) + 1e-12
    # the public frontier stays long-only and fully invested
    for pt in opt.efficient_frontier(returns, n_points=8):
        assert all(x >= 0 for x in pt.weights.values())
        assert sum(pt.weights.values()) == pytest.approx(1.0, abs=1e-3)


def test_mean_and_cov_use_the_same_window():
    """Unequal lengths: the most recent common window is used for both."""
    opt = PortfolioOptimizer()
    long = [0.05] * 50 + [0.01, -0.01] * 10
    short = [0.002, -0.002] * 10
    tickers, mu, cov = opt._prepare({"L": long, "S": short})
    assert mu[0] == pytest.approx(0.0, abs=1e-12)  # old full-series mean was ~0.036
    assert cov[0][0] == pytest.approx(sum(x * x for x in long[-20:]) / 19)


def test_too_many_assets_raises():
    data = {f"T{i}": [0.01, -0.01, 0.02] for i in range(MAX_ASSETS + 1)}
    with pytest.raises(ValueError):
        PortfolioOptimizer().optimize(data)
