from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from kleioly_analytics import (
    THREE_X_THREE,
    BetaPrior,
    BoxLine,
    MetricNotApplicableError,
    efg_pct,
    estimated_possessions,
    fg_pct,
    fit_beta_prior,
    game_score,
    per_minutes,
    per_possessions,
    points_per_shot_attempt,
    shrink,
    ts_pct,
)

# Hand-verified reference line (arithmetic shown in docs/metrics/box-score.md).
LINE = BoxLine(
    fgm=10,
    fga=20,
    long_m=4,
    long_a=9,
    ftm=6,
    fta=8,
    orb=2,
    drb=5,
    ast=7,
    stl=2,
    blk=1,
    tov=3,
    pf=2,
    minutes=32.0,
)


def test_points_5x5() -> None:
    assert LINE.points() == 30


def test_shooting_percentages() -> None:
    assert fg_pct(LINE) == pytest.approx(0.5)
    assert efg_pct(LINE) == pytest.approx(0.6)
    assert ts_pct(LINE) == pytest.approx(30 / (2 * (20 + 0.44 * 8)))


def test_game_score() -> None:
    assert game_score(LINE) == pytest.approx(25.9)


def test_3x3_uses_its_own_scale() -> None:
    line = BoxLine(fgm=8, fga=15, long_m=3, long_a=7, ftm=2, fta=3)
    assert line.points(THREE_X_THREE) == 13
    assert efg_pct(line, THREE_X_THREE) == pytest.approx(11 / 15)
    with pytest.raises(MetricNotApplicableError):
        ts_pct(line, THREE_X_THREE)
    assert points_per_shot_attempt(line, THREE_X_THREE) == pytest.approx(13 / (15 + 0.44 * 3))


def test_undefined_metrics_are_none_not_zero() -> None:
    empty = BoxLine()
    assert fg_pct(empty) is None
    assert efg_pct(empty) is None
    assert ts_pct(empty) is None
    assert per_minutes(10, 0) is None
    assert per_possessions(10, 0) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"fgm": 3, "fga": 2},
        {"long_m": 2, "long_a": 1, "fgm": 2, "fga": 2},
        {"long_a": 5, "fga": 4},
        {"ftm": -1},
        {"minutes": -1.0},
    ],
)
def test_impossible_lines_rejected(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError, match=r"non-negative|exceed|subset"):
        BoxLine(**kwargs)  # type: ignore[arg-type]


def test_rates() -> None:
    assert per_minutes(30, 32.0) == pytest.approx(33.75)
    assert per_possessions(30, 60.0) == pytest.approx(50.0)
    team = BoxLine(fga=80, fta=20, orb=10, tov=12)
    assert estimated_possessions(team) == pytest.approx(80 + 8.8 - 10 + 12)


@given(
    fga=st.integers(min_value=1, max_value=40),
    data=st.data(),
)
def test_efg_bounded_by_points_per_shot(fga: int, data: st.DataObject) -> None:
    fgm = data.draw(st.integers(min_value=0, max_value=fga))
    long_a = data.draw(st.integers(min_value=0, max_value=fga))
    long_m = data.draw(st.integers(min_value=0, max_value=min(long_a, fgm)))
    line = BoxLine(fgm=fgm, fga=fga, long_m=long_m, long_a=long_a)
    efg = efg_pct(line)
    assert efg is not None
    assert 0.0 <= efg <= 1.5
    assert efg == pytest.approx(line.points() / (2 * fga))  # with no FTs, eFG = PTS / (2 FGA)


# --- shrinkage -------------------------------------------------------------------------------


def test_four_for_twelve_is_not_over_read() -> None:
    prior = BetaPrior(alpha=30.0, beta=70.0)  # cohort mean 30%, strength 100 attempts
    r = shrink(4, 12, prior)
    assert r.raw == pytest.approx(1 / 3)
    assert r.posterior_mean == pytest.approx(34 / 112)
    assert r.credibility == pytest.approx(12 / 112)
    assert r.lower < r.posterior_mean < r.upper


def test_zero_attempts_returns_the_prior() -> None:
    prior = BetaPrior(alpha=2.0, beta=3.0)
    r = shrink(0, 0, prior)
    assert r.raw is None
    assert r.posterior_mean == pytest.approx(0.4)
    assert r.credibility == 0.0


def test_fit_recovers_known_prior() -> None:
    rng = np.random.default_rng(2026)
    true = BetaPrior(alpha=20.0, beta=30.0)
    p = rng.beta(true.alpha, true.beta, size=600)
    n = np.full(600, 60)
    k = rng.binomial(n, p)
    fit = fit_beta_prior(k.tolist(), n.tolist())
    assert fit.mean == pytest.approx(true.mean, abs=0.01)
    assert 0.6 * true.strength < fit.strength < 1.6 * true.strength


def test_fit_pools_completely_without_extra_binomial_spread() -> None:
    rng = np.random.default_rng(7)
    n = np.full(400, 50)
    k = rng.binomial(n, 0.45)  # everyone truly identical
    fit = fit_beta_prior(k.tolist(), n.tolist())
    assert fit.mean == pytest.approx(0.45, abs=0.01)
    assert fit.strength > 500


def test_fit_needs_a_cohort() -> None:
    with pytest.raises(ValueError, match="two cohort members"):
        fit_beta_prior([3], [10])


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: BetaPrior(alpha=0.0, beta=1.0), "positive"),
        (lambda: fit_beta_prior([1, 2], [3]), "equal-length"),
        (lambda: fit_beta_prior([5, 1], [3, 3]), "makes <= attempts"),
        (lambda: shrink(5, 3, BetaPrior(1.0, 1.0)), "makes <= attempts"),
        (lambda: shrink(1, 3, BetaPrior(1.0, 1.0), credible=1.0), "credible"),
    ],
)
def test_shrinkage_input_validation(call: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()  # type: ignore[operator]
