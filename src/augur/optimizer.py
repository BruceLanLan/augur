# -*- coding: utf-8 -*-
"""
augur.optimizer - Portfolio Optimization (Pure Python Markowitz)

Implements mean-variance optimization for portfolio allocation
using pure Python matrix operations (no numpy/scipy dependency).
Supports up to MAX_ASSETS (10) assets.

Architecture:
    - Matrix utilities: transpose, multiply, inverse (Gauss-Jordan), dot product
    - PortfolioOptimizer: Markowitz mean-variance optimization engine
    - Efficient frontier generation with analytical Lagrangian solution
    - Iterative long-only constraint enforcement (asset removal method)

Key Algorithms (v15):
    - Long-only problems are solved exactly by enumerating supports: the
      optimum of a long-only problem is the unconstrained (Lagrangian)
      solution on the set of assets it holds, so solving every non-empty
      subset (at most 2^10 - 1 = 1023 for 10 assets) and keeping the best
      feasible candidate gives the true optimum.
    - Maximum Sharpe ratio: on each subset z = Cov_S^-1 (mu_S - rf); kept
      when z / sum(z) is strictly positive; best Sharpe wins.  Single-asset
      portfolios are always candidates, so when no asset beats the risk-free
      rate the answer is the single asset with the least negative Sharpe
      (the Sharpe ratio is quasi-convex there, so its maximum is a vertex).
    - Minimum variance at target return: same enumeration with the
      two-constraint Lagrangian closed form per subset.
    - All series are cut to one common window (the most recent
      ``min(len)`` observations) before means and covariance are computed.
      Callers with calendar data should align on dates first.

Error Handling:
    - Singular subsets are skipped; equal weights only if no subset solves
    - Zero-variance assets: regularization epsilon added to diagonal
    - Single-asset portfolios: trivial solution without matrix ops
    - Empty portfolio: returns zero-valued OptimalPortfolio

Usage:
    optimizer = PortfolioOptimizer()
    result = optimizer.optimize({"AAPL": [...], "NVDA": [...]})
    frontier = optimizer.efficient_frontier(returns_data, n_points=20)
"""

import math
from dataclasses import dataclass
from typing import Dict, List

# returns_data is daily returns throughout this module; risk_free_rate
# arguments are annual, so they must be divided by this before combining.
_TRADING_DAYS = 252

# Exact long-only solutions enumerate asset subsets (2^n - 1 of them).
MAX_ASSETS = 10


# ============ Matrix Operations (Pure Python) ============

def matrix_transpose(m: List[List[float]]) -> List[List[float]]:
    """Transpose a matrix."""
    if not m:
        return []
    rows = len(m)
    cols = len(m[0])
    return [[m[i][j] for i in range(rows)] for j in range(cols)]


def matrix_multiply(a: List[List[float]], b: List[List[float]]) -> List[List[float]]:
    """Multiply two matrices."""
    rows_a = len(a)
    cols_a = len(a[0]) if a else 0
    cols_b = len(b[0]) if b else 0

    result = [[0.0] * cols_b for _ in range(rows_a)]
    for i in range(rows_a):
        for j in range(cols_b):
            s = 0.0
            for k in range(cols_a):
                s += a[i][k] * b[k][j]
            result[i][j] = s
    return result


def matrix_inverse(m: List[List[float]]) -> List[List[float]]:
    """Compute inverse of a square matrix using Gauss-Jordan elimination.

    Works for matrices up to 10x10.
    Raises ValueError if matrix is singular.
    """
    n = len(m)
    if n == 0:
        return []
    if n > 10:
        raise ValueError("Matrix too large (max 10x10)")

    # Create augmented matrix [m | I]
    aug = [[0.0] * (2 * n) for _ in range(n)]
    for i in range(n):
        for j in range(n):
            aug[i][j] = m[i][j]
        aug[i][n + i] = 1.0

    # Forward elimination with partial pivoting
    for col in range(n):
        # Find pivot
        max_row = col
        max_val = abs(aug[col][col])
        for row in range(col + 1, n):
            if abs(aug[row][col]) > max_val:
                max_val = abs(aug[row][col])
                max_row = row

        if max_val < 1e-12:
            raise ValueError("Matrix is singular or nearly singular")

        # Swap rows
        aug[col], aug[max_row] = aug[max_row], aug[col]

        # Eliminate column
        pivot = aug[col][col]
        for j in range(2 * n):
            aug[col][j] /= pivot

        for row in range(n):
            if row != col:
                factor = aug[row][col]
                for j in range(2 * n):
                    aug[row][j] -= factor * aug[col][j]

    # Extract inverse from augmented matrix
    inverse = [[aug[i][n + j] for j in range(n)] for i in range(n)]
    return inverse


def matrix_vector_multiply(m: List[List[float]], v: List[float]) -> List[float]:
    """Multiply matrix by vector."""
    return [sum(m[i][j] * v[j] for j in range(len(v))) for i in range(len(m))]


def vector_dot(a: List[float], b: List[float]) -> float:
    """Dot product of two vectors."""
    return sum(x * y for x, y in zip(a, b))


# ============ Portfolio Optimization ============

@dataclass
class OptimalPortfolio:
    """Result of portfolio optimization."""
    weights: Dict[str, float]  # ticker -> weight
    expected_return: float
    variance: float
    volatility: float
    sharpe_ratio: float

    def to_dict(self) -> Dict:
        return {
            "weights": self.weights,
            "expected_return": round(self.expected_return, 6),
            "variance": round(self.variance, 6),
            "volatility": round(self.volatility, 6),
            "sharpe_ratio": round(self.sharpe_ratio, 4),
        }


@dataclass
class EfficientFrontierPoint:
    """A single point on the efficient frontier."""
    expected_return: float
    volatility: float
    sharpe_ratio: float
    weights: Dict[str, float]


class PortfolioOptimizer:
    """Markowitz mean-variance portfolio optimizer (pure Python).

    Implements:
    - Expected return calculation
    - Covariance matrix estimation
    - Minimum variance portfolio
    - Maximum Sharpe ratio portfolio
    - Efficient frontier generation
    """

    def __init__(self):
        pass

    def calculate_returns(self, prices: List[List[float]]) -> List[List[float]]:
        """Calculate periodic returns from price series.

        Args:
            prices: List of price series per asset (each is a list of prices over time)

        Returns:
            List of return series per asset
        """
        returns = []
        for series in prices:
            if len(series) < 2:
                returns.append([])
                continue
            r = [(series[i] - series[i - 1]) / series[i - 1]
                 for i in range(1, len(series)) if series[i - 1] != 0]
            returns.append(r)
        return returns

    def mean_returns(self, returns: List[List[float]]) -> List[float]:
        """Calculate mean return for each asset."""
        means = []
        for r in returns:
            if not r:
                means.append(0.0)
            else:
                means.append(sum(r) / len(r))
        return means

    def covariance_matrix(self, returns: List[List[float]]) -> List[List[float]]:
        """Calculate sample covariance matrix from returns.

        Series of different lengths are cut to their common most recent
        window (the last ``min(len)`` observations), and the means used for
        the deviations come from that same window.  (Before v15 the window
        started at the beginning of each series while the means used the
        full series.)

        Handles zero-variance assets by adding a small regularization term
        to the diagonal to prevent singular matrices.
        """
        n = len(returns)
        min_len = min(len(r) for r in returns) if returns else 0
        if min_len < 2:
            return [[0.0] * n for _ in range(n)]

        window = [r[len(r) - min_len:] for r in returns]
        means = self.mean_returns(window)

        cov = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i, n):
                s = 0.0
                for t in range(min_len):
                    s += (window[i][t] - means[i]) * (window[j][t] - means[j])
                cov[i][j] = cov[j][i] = s / (min_len - 1)

        # Regularization: add small epsilon to diagonal for zero-variance assets
        for i in range(n):
            if abs(cov[i][i]) < 1e-12:
                cov[i][i] = 1e-8

        return cov

    def portfolio_return(self, weights: List[float], mean_rets: List[float]) -> float:
        """Calculate expected portfolio return."""
        return vector_dot(weights, mean_rets)

    def portfolio_variance(self, weights: List[float], cov: List[List[float]]) -> float:
        """Calculate portfolio variance."""
        # w^T * Cov * w
        cov_w = matrix_vector_multiply(cov, weights)
        return vector_dot(weights, cov_w)

    def sharpe_ratio(self, expected_return: float, volatility: float, risk_free_rate: float = 0.0) -> float:
        """Calculate Sharpe ratio."""
        if volatility <= 0:
            return 0.0
        return (expected_return - risk_free_rate) / volatility

    # ------------------------------------------------------------------
    # Shared preparation and subset enumeration
    # ------------------------------------------------------------------

    def _prepare(self, returns_data: Dict[str, List[float]]):
        """Tickers, means and covariance over one common window.

        Every series is cut to its most recent ``min(len)`` observations so
        the mean vector and the covariance matrix describe the same days.
        """
        tickers = list(returns_data.keys())
        if len(tickers) > MAX_ASSETS:
            raise ValueError(
                f"Portfolio optimizer supports at most {MAX_ASSETS} assets, got {len(tickers)}"
            )
        min_len = min((len(returns_data[t]) for t in tickers), default=0)
        window = [list(returns_data[t][len(returns_data[t]) - min_len:]) for t in tickers]
        mean_rets = self.mean_returns(window)
        cov = self.covariance_matrix(window)
        return tickers, mean_rets, cov

    @staticmethod
    def _subsets(n: int):
        """All non-empty index subsets of ``range(n)`` (n <= MAX_ASSETS)."""
        for mask in range(1, 1 << n):
            yield [i for i in range(n) if mask >> i & 1]

    def _max_sharpe_weights(self, mean_rets, cov, daily_rf) -> List[float]:
        """Exact long-only maximum-Sharpe weights by support enumeration."""
        n = len(mean_rets)
        excess = [m - daily_rf for m in mean_rets]
        best_w: List[float] = []
        best_key = None
        for sub in self._subsets(n):
            k = len(sub)
            if k == 1:
                w_sub = [1.0]
            else:
                sub_cov = [[cov[i][j] for j in sub] for i in sub]
                try:
                    inv = matrix_inverse(sub_cov)
                except ValueError:
                    continue
                z = matrix_vector_multiply(inv, [excess[i] for i in sub])
                z_sum = sum(z)
                if abs(z_sum) < 1e-18:
                    continue
                w_sub = [zi / z_sum for zi in z]
                if any(wi <= 1e-12 for wi in w_sub):
                    continue
            w = [0.0] * n
            for idx, wi in zip(sub, w_sub):
                w[idx] = wi
            var = self.portfolio_variance(w, cov)
            vol = math.sqrt(max(var, 0.0))
            ex = vector_dot(w, excess)
            if vol <= 0:
                continue
            sharpe = ex / vol
            # Ties (e.g. identical assets): keep the first, larger subsets
            # are visited later so a strict improvement is required.
            key = sharpe
            if best_key is None or key > best_key + 1e-12:
                best_key = key
                best_w = w
        if not best_w:
            best_w = [1.0 / n] * n
        return best_w

    def optimize(
        self,
        returns_data: Dict[str, List[float]],
        risk_free_rate: float = 0.02,
    ) -> OptimalPortfolio:
        """Find the long-only maximum-Sharpe portfolio.

        Args:
            returns_data: Dict of ticker -> list of daily returns.  Series
                should already be aligned on dates; if lengths differ, the
                most recent common window is used for every asset.
            risk_free_rate: Annual risk-free rate (default 2%)

        Returns:
            OptimalPortfolio with optimal weights and metrics

        Raises:
            ValueError: more than ``MAX_ASSETS`` tickers.
        """
        # returns_data holds daily returns, but risk_free_rate is annual;
        # convert to a daily rate so it's in the same units before combining.
        daily_rf = risk_free_rate / _TRADING_DAYS

        n = len(returns_data)
        if n == 0:
            return OptimalPortfolio(
                weights={}, expected_return=0.0, variance=0.0,
                volatility=0.0, sharpe_ratio=0.0
            )

        if n == 1:
            ticker = next(iter(returns_data))
            rets = returns_data[ticker]
            mean_r = sum(rets) / len(rets) if rets else 0.0
            var = sum((r - mean_r) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
            vol = math.sqrt(var)
            sr = self.sharpe_ratio(mean_r, vol, daily_rf)
            return OptimalPortfolio(
                weights={ticker: 1.0},
                expected_return=mean_r,
                variance=var,
                volatility=vol,
                sharpe_ratio=sr,
            )

        tickers, mean_rets, cov = self._prepare(returns_data)
        w = self._max_sharpe_weights(mean_rets, cov, daily_rf)

        port_ret = self.portfolio_return(w, mean_rets)
        port_var = self.portfolio_variance(w, cov)
        port_vol = math.sqrt(max(port_var, 0))
        sr = self.sharpe_ratio(port_ret, port_vol, daily_rf)

        return OptimalPortfolio(
            weights={tickers[i]: round(w[i], 6) for i in range(n)},
            expected_return=port_ret,
            variance=port_var,
            volatility=port_vol,
            sharpe_ratio=sr,
        )

    def efficient_frontier(
        self,
        returns_data: Dict[str, List[float]],
        risk_free_rate: float = 0.02,
        n_points: int = 20,
    ) -> List[EfficientFrontierPoint]:
        """Generate points on the long-only efficient frontier.

        Args:
            returns_data: Dict of ticker -> list of daily returns (aligned;
                see :meth:`optimize`)
            risk_free_rate: Annual risk-free rate
            n_points: Number of points to generate

        Returns:
            List of EfficientFrontierPoint objects
        """
        n = len(returns_data)
        if n < 2:
            return []

        # returns_data holds daily returns; risk_free_rate is annual.
        daily_rf = risk_free_rate / _TRADING_DAYS

        tickers, mean_rets, cov = self._prepare(returns_data)

        min_ret = min(mean_rets)
        max_ret = max(mean_rets)

        if abs(max_ret - min_ret) < 1e-10:
            return []

        solvers = self._frontier_solvers(mean_rets, cov)

        points = []
        for i in range(n_points):
            if n_points == 1:
                target_ret = min_ret
            else:
                target_ret = min_ret + (max_ret - min_ret) * i / (n_points - 1)

            best_w = self._min_var_from_solvers(solvers, target_ret, n)
            if best_w is None:
                best_w = self._min_var_for_return(tickers, mean_rets, cov, target_ret, n)

            port_ret = self.portfolio_return(best_w, mean_rets)
            port_var = self.portfolio_variance(best_w, cov)
            port_vol = math.sqrt(max(port_var, 0))
            sr = self.sharpe_ratio(port_ret, port_vol, daily_rf)

            points.append(EfficientFrontierPoint(
                expected_return=round(port_ret, 6),
                volatility=round(port_vol, 6),
                sharpe_ratio=round(sr, 4),
                weights={tickers[j]: round(best_w[j], 4) for j in range(n)},
            ))

        return points

    def _frontier_solvers(self, mean_rets, cov):
        """Per-subset Lagrangian pieces for the min-variance-at-target problem.

        For each subset S (with at least two distinct means and an
        invertible covariance) store Cov_S^-1 mu, Cov_S^-1 1 and the scalars
        A, B, C, D so any target return is solved in closed form.
        Single assets are stored with their mean (feasible only at that
        exact target).
        """
        n = len(mean_rets)
        solvers = []
        for sub in self._subsets(n):
            if len(sub) == 1:
                solvers.append((sub, None))
                continue
            mu = [mean_rets[i] for i in sub]
            if max(mu) - min(mu) < 1e-14:
                continue
            sub_cov = [[cov[i][j] for j in sub] for i in sub]
            try:
                inv = matrix_inverse(sub_cov)
            except ValueError:
                continue
            ones = [1.0] * len(sub)
            inv_ones = matrix_vector_multiply(inv, ones)
            inv_mu = matrix_vector_multiply(inv, mu)
            A = vector_dot(ones, inv_mu)
            B = vector_dot(mu, inv_mu)
            C = vector_dot(ones, inv_ones)
            D = B * C - A * A
            if abs(D) < 1e-18:
                continue
            solvers.append((sub, (inv_mu, inv_ones, A, B, C, D, min(mu), max(mu))))
        return solvers

    def _min_var_from_solvers(self, solvers, target_ret, n):
        """Best long-only candidate for ``target_ret`` or None."""
        best_w = None
        best_var = None
        span_tol = 1e-12
        for sub, piece in solvers:
            if piece is None:
                continue  # single assets are covered by the 2-asset subsets
            inv_mu, inv_ones, A, B, C, D, lo, hi = piece
            if target_ret < lo - span_tol or target_ret > hi + span_tol:
                continue
            lam = (C * target_ret - A) / D
            gam = (B - A * target_ret) / D
            w_sub = [lam * inv_mu[k] + gam * inv_ones[k] for k in range(len(sub))]
            if any(wi < -1e-9 for wi in w_sub):
                continue
            w = [0.0] * n
            for idx, wi in zip(sub, w_sub):
                w[idx] = max(wi, 0.0)
            var = (C * target_ret * target_ret - 2 * A * target_ret + B) / D
            if best_var is None or var < best_var - 1e-18:
                best_var = var
                best_w = w
        if best_w is not None:
            s = sum(best_w)
            if s > 0:
                best_w = [wi / s for wi in best_w]
        return best_w

    def _min_var_for_return(
        self,
        tickers: List[str],
        mean_rets: List[float],
        cov: List[List[float]],
        target_ret: float,
        n: int,
    ) -> List[float]:
        """Heuristic fallback for degenerate inputs (no subset solvable).

        Uses Lagrangian approach for 2 assets, analytical constrained
        optimization via Lagrange multipliers for n > 2 with iterative
        removal of the most negative weight.  Not guaranteed optimal;
        :meth:`efficient_frontier` only calls it when the exact subset
        enumeration found no candidate.
        """
        if n == 2:
            # Analytical solution for 2 assets
            if abs(mean_rets[0] - mean_rets[1]) < 1e-12:
                return [0.5, 0.5]
            w1 = (target_ret - mean_rets[1]) / (mean_rets[0] - mean_rets[1])
            w1 = max(0.0, min(1.0, w1))
            return [w1, 1.0 - w1]

        # For n > 2, use iterative Lagrangian with asset removal.
        # If a weight is negative, remove that asset and re-solve until all >= 0.
        active_indices = list(range(n))

        for _iteration in range(n):
            k = len(active_indices)
            if k < 2:
                # Only one asset left, give it all weight
                w_full = [0.0] * n
                if active_indices:
                    w_full[active_indices[0]] = 1.0
                return w_full

            # Build sub-matrices for active assets
            sub_mean = [mean_rets[i] for i in active_indices]
            sub_cov = [[cov[i][j] for j in active_indices] for i in active_indices]

            # Clamp target to achievable range for active assets
            sub_min_ret = min(sub_mean)
            sub_max_ret = max(sub_mean)
            clamped_target = max(sub_min_ret, min(sub_max_ret, target_ret))

            try:
                cov_inv = matrix_inverse(sub_cov)
            except ValueError:
                # Singular matrix - use equal weights among active
                w_full = [0.0] * n
                for idx in active_indices:
                    w_full[idx] = 1.0 / k
                return w_full

            ones = [1.0] * k
            mu = sub_mean

            cov_inv_ones = matrix_vector_multiply(cov_inv, ones)
            cov_inv_mu = matrix_vector_multiply(cov_inv, mu)

            A = vector_dot(ones, cov_inv_mu)
            B = vector_dot(mu, cov_inv_mu)
            C = vector_dot(ones, cov_inv_ones)

            denom = B * C - A * A
            if abs(denom) < 1e-12:
                w_full = [0.0] * n
                for idx in active_indices:
                    w_full[idx] = 1.0 / k
                return w_full

            lam = (C * clamped_target - A) / denom
            gam = (B - A * clamped_target) / denom

            w_sub = [lam * cov_inv_mu[i] + gam * cov_inv_ones[i] for i in range(k)]

            # Check for negative weights
            negative_indices = [i for i, wi in enumerate(w_sub) if wi < -1e-10]
            if not negative_indices:
                # All weights non-negative - we are done
                w_full = [0.0] * n
                for idx_local, idx_global in enumerate(active_indices):
                    w_full[idx_global] = max(0.0, w_sub[idx_local])
                # Renormalize to handle floating point
                w_sum = sum(w_full)
                if w_sum > 0:
                    w_full = [wi / w_sum for wi in w_full]
                return w_full

            # Remove the most negative asset and re-solve
            most_negative_local = min(negative_indices, key=lambda i: w_sub[i])
            active_indices = [
                idx for i, idx in enumerate(active_indices)
                if i != most_negative_local
            ]

        # Fallback: equal weight among remaining active
        w_full = [0.0] * n
        if active_indices:
            for idx in active_indices:
                w_full[idx] = 1.0 / len(active_indices)
        else:
            w_full = [1.0 / n] * n
        return w_full


# ============ Date alignment (dashboard / API callers) ============

# Fewer common return days than this and a mean/covariance estimate is noise.
MIN_COMMON_RETURNS = 20


def fetch_aligned_returns(tickers: List[str], period: str = "3mo"):
    """Fetch daily closes and return date-aligned daily returns.

    Closes are inner-joined on calendar date across all tickers that have
    data (US / CN / HK markets keep different holidays, so aligning by bar
    position would pair different days).  Returns are computed between
    consecutive common dates, so every series covers exactly the same days.

    A ticker whose fetch fails or returns too little history is *not*
    replaced by anything: it is listed in ``no_data`` and left out.

    Returns:
        (returns_data, no_data, common_dates) where ``returns_data`` maps
        ticker -> list of returns, ``no_data`` is a list of
        ``{"ticker", "reason"}`` and ``common_dates`` the joined dates.
    """
    from augur.data import fetch_history

    closes: Dict[str, Dict[str, float]] = {}
    no_data: List[Dict[str, str]] = []
    for ticker in tickers:
        try:
            hist = fetch_history(ticker, period=period)
        except Exception as exc:  # provider failure: report, never invent
            no_data.append({"ticker": ticker, "reason": f"fetch failed: {exc}"})
            continue
        series = {
            str(h.get("date"))[:10]: float(h["close"])
            for h in (hist or [])
            if h.get("date") and h.get("close") and h["close"] > 0
        }
        if len(series) < MIN_COMMON_RETURNS + 1:
            reason = getattr(hist, "data_error", None) or (
                f"only {len(series)} daily closes"
            )
            no_data.append({"ticker": ticker, "reason": str(reason)})
            continue
        closes[ticker] = series

    if not closes:
        return {}, no_data, []

    common = sorted(set.intersection(*(set(s) for s in closes.values())))
    if len(common) < MIN_COMMON_RETURNS + 1:
        return {}, no_data, common

    returns_data = {
        t: [
            (s[common[i]] - s[common[i - 1]]) / s[common[i - 1]]
            for i in range(1, len(common))
        ]
        for t, s in closes.items()
    }
    return returns_data, no_data, common
