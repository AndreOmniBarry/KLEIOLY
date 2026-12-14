"""Confidence intervals for evaluation metrics.

* :func:`wilson_interval`: binomial interval, used for sample-size planning (doc 08 §3).
* :func:`cluster_bootstrap_ratio`: game-level cluster bootstrap for ratio metrics such as precision
  and recall. Events inside one game are correlated (same venue, lighting, players), so treating
  them as independent understates uncertainty; resampling whole games does not.
* :func:`paired_regression_probability`: probability that a candidate is worse than production by
  more than a margin, from a paired game-level bootstrap (release gate, doc 07 §6).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.stats import norm


@dataclass(frozen=True, slots=True)
class Interval:
    estimate: float
    lower: float
    upper: float
    n: int
    """Number of trials (binomial) or number of clusters (bootstrap)."""

    def __post_init__(self) -> None:
        if not self.lower <= self.estimate <= self.upper:
            raise ValueError(f"interval must contain its estimate: {self}")


def _z(confidence: float) -> float:
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    return float(norm.ppf(0.5 + confidence / 2.0))


def _wilson_bounds(p: float, n: int, z: float) -> tuple[float, float]:
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def wilson_interval(successes: int, trials: int, confidence: float = 0.95) -> Interval:
    """Wilson score interval for a binomial proportion."""
    if trials <= 0:
        raise ValueError("trials must be positive")
    if not 0 <= successes <= trials:
        raise ValueError("successes must be between 0 and trials")
    p = successes / trials
    lower, upper = _wilson_bounds(p, trials, _z(confidence))
    # Clamp to the estimate to absorb floating-point error at p = 0 or p = 1.
    return Interval(p, min(max(0.0, lower), p), max(min(1.0, upper), p), trials)


def min_trials_for_lower_bound(
    threshold: float, true_rate: float, confidence: float = 0.95, max_trials: int = 10_000_000
) -> int:
    """Smallest n whose Wilson lower bound clears ``threshold`` when the observed rate equals
    ``true_rate`` exactly. Planning aid for test-set sizes (doc 08 §3); it ignores the cluster
    design effect, so real requirements are larger."""
    if not 0.0 < threshold < true_rate < 1.0:
        raise ValueError("need 0 < threshold < true_rate < 1")
    z = _z(confidence)

    def clears(n: int) -> bool:
        return _wilson_bounds(true_rate, n, z)[0] >= threshold

    if not clears(max_trials):
        raise ValueError("threshold not reachable within max_trials")
    lo, hi = 1, max_trials  # the lower bound increases monotonically in n for fixed p
    while lo < hi:
        mid = (lo + hi) // 2
        if clears(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


def _as_arrays(
    numerators: Sequence[float], denominators: Sequence[float]
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    num = np.asarray(numerators, dtype=np.float64)
    den = np.asarray(denominators, dtype=np.float64)
    if num.shape != den.shape or num.ndim != 1 or num.size == 0:
        raise ValueError("need equal-length, non-empty per-cluster numerators and denominators")
    if np.any(den < 0) or np.any(num < 0) or np.any(num > den):
        raise ValueError("per-cluster counts must satisfy 0 <= numerator <= denominator")
    if den.sum() == 0:
        raise ValueError("total denominator is zero; the metric is undefined")
    return num, den


def cluster_bootstrap_ratio(
    numerators: Sequence[float],
    denominators: Sequence[float],
    *,
    confidence: float = 0.95,
    n_boot: int = 10_000,
    seed: int = 0,
) -> Interval:
    """Percentile bootstrap CI of ``sum(num) / sum(den)``, resampling clusters (games).

    Resamples whose total denominator is zero are discarded (they carry no information about the
    ratio); this only happens when most clusters have no events of the type.
    """
    num, den = _as_arrays(numerators, denominators)
    _z(confidence)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, num.size, size=(n_boot, num.size))
    boot_num = num[idx].sum(axis=1)
    boot_den = den[idx].sum(axis=1)
    keep = boot_den > 0
    ratios = boot_num[keep] / boot_den[keep]
    alpha = 1.0 - confidence
    lower, upper = np.quantile(ratios, [alpha / 2, 1 - alpha / 2])
    estimate = float(num.sum() / den.sum())
    return Interval(estimate, min(float(lower), estimate), max(float(upper), estimate), num.size)


def paired_regression_probability(
    candidate_num: Sequence[float],
    production_num: Sequence[float],
    denominators: Sequence[float],
    *,
    margin: float,
    n_boot: int = 10_000,
    seed: int = 0,
) -> float:
    """P(candidate rate < production rate - margin) under a paired game-level bootstrap.

    Both systems are evaluated on the same games against the same ground truth, so games are
    resampled jointly; this removes between-game variance from the comparison.
    """
    if margin < 0:
        raise ValueError("margin must be non-negative")
    cand, den = _as_arrays(candidate_num, denominators)
    prod, _ = _as_arrays(production_num, denominators)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, den.size, size=(n_boot, den.size))
    d = den[idx].sum(axis=1)
    keep = d > 0
    diff = (cand[idx].sum(axis=1)[keep] - prod[idx].sum(axis=1)[keep]) / d[keep]
    return float(np.mean(diff < -margin))
