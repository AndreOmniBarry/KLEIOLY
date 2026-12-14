"""Small-sample rigor: empirical-Bayes beta-binomial shrinkage for rate stats (ADR-0016).

A player who goes 4/12 has not shown that they are a 33% shooter. We fit a Beta(alpha, beta) prior
to a *cohort* (same level, rule-set and shot type) by maximum likelihood on the beta-binomial
marginal, then report each player's posterior mean and a central credible interval.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.stats import beta as beta_dist
from scipy.stats import betabinom


@dataclass(frozen=True, slots=True)
class BetaPrior:
    alpha: float
    beta: float

    def __post_init__(self) -> None:
        if self.alpha <= 0 or self.beta <= 0:
            raise ValueError("Beta prior parameters must be positive")

    @property
    def mean(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def strength(self) -> float:
        """Prior weight in attempts: how many attempts it takes to move halfway to the data."""
        return self.alpha + self.beta


@dataclass(frozen=True, slots=True)
class ShrunkRate:
    makes: int
    attempts: int
    raw: float | None
    posterior_mean: float
    lower: float
    upper: float
    credibility: float
    """Share of the estimate that comes from the player's own data: n / (n + alpha + beta)."""


def fit_beta_prior(makes: Sequence[int], attempts: Sequence[int]) -> BetaPrior:
    """Maximum-likelihood Beta prior from a cohort of (makes, attempts) pairs.

    Needs at least two cohort members with attempts. If the cohort shows no extra-binomial
    spread (the MLE strength runs to infinity), the strength is capped at 1e6 attempts, which
    pools everyone to the cohort mean, as it should.
    """
    k = np.asarray(makes, dtype=np.int64)
    n = np.asarray(attempts, dtype=np.int64)
    if k.shape != n.shape or k.ndim != 1:
        raise ValueError("makes and attempts must be equal-length sequences")
    if np.any(n < 0) or np.any(k < 0) or np.any(k > n):
        raise ValueError("need 0 <= makes <= attempts")
    keep = n > 0
    k, n = k[keep], n[keep]
    if k.size < 2:
        raise ValueError("need at least two cohort members with attempts to fit a prior")
    pooled = float(np.clip(k.sum() / n.sum(), 1e-6, 1 - 1e-6))
    max_log_strength = np.log(1e6)

    def nll(params: np.ndarray) -> float:
        logit_mu, log_s = params
        mu = 1.0 / (1.0 + np.exp(-logit_mu))
        s = np.exp(min(log_s, max_log_strength))
        return float(-betabinom.logpmf(k, n, mu * s, (1.0 - mu) * s).sum())

    x0 = np.array([np.log(pooled / (1 - pooled)), np.log(20.0)])
    res = minimize(
        nll, x0, method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-10, "maxiter": 10_000}
    )
    logit_mu, log_s = res.x
    mu = 1.0 / (1.0 + np.exp(-logit_mu))
    s = float(np.exp(min(log_s, max_log_strength)))
    return BetaPrior(alpha=float(mu * s), beta=float((1.0 - mu) * s))


def shrink(makes: int, attempts: int, prior: BetaPrior, credible: float = 0.9) -> ShrunkRate:
    """Posterior Beta(alpha + k, beta + n - k): mean and central ``credible`` interval."""
    if not 0 <= makes <= attempts:
        raise ValueError("need 0 <= makes <= attempts")
    if not 0.0 < credible < 1.0:
        raise ValueError("credible must be in (0, 1)")
    a = prior.alpha + makes
    b = prior.beta + attempts - makes
    tail = (1.0 - credible) / 2.0
    return ShrunkRate(
        makes=makes,
        attempts=attempts,
        raw=None if attempts == 0 else makes / attempts,
        posterior_mean=a / (a + b),
        lower=float(beta_dist.ppf(tail, a, b)),
        upper=float(beta_dist.ppf(1.0 - tail, a, b)),
        credibility=attempts / (attempts + prior.strength),
    )
