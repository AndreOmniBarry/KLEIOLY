from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from statsmodels.stats.proportion import proportion_confint

from kleioly_eval import (
    EvalEvent,
    EventThresholds,
    State,
    cluster_bootstrap_ratio,
    decide,
    evaluate,
    load_thresholds,
    match_events,
    min_trials_for_lower_bound,
    paired_regression_probability,
    wilson_interval,
)
from kleioly_eval.intervals import Interval
from kleioly_eval.metrics import EventTypeReport, Quantiles

THRESHOLDS = Path(__file__).resolve().parents[2] / "thresholds" / "certification-v1.yaml"

# --- intervals -------------------------------------------------------------------------------


@settings(max_examples=300)
@given(
    st.integers(min_value=1, max_value=5000).flatmap(
        lambda n: st.tuples(st.integers(min_value=0, max_value=n), st.just(n))
    )
)
def test_wilson_matches_statsmodels(kn: tuple[int, int]) -> None:
    k, n = kn
    ours = wilson_interval(k, n)
    lo, hi = proportion_confint(k, n, alpha=0.05, method="wilson")
    assert ours.lower == pytest.approx(lo, abs=1e-12)
    assert ours.upper == pytest.approx(hi, abs=1e-12)


def test_wilson_rejects_bad_input() -> None:
    with pytest.raises(ValueError, match="positive"):
        wilson_interval(0, 0)
    with pytest.raises(ValueError, match="between"):
        wilson_interval(5, 4)


@pytest.mark.parametrize(
    ("threshold", "true_rate", "expected"),
    [(0.95, 0.98, 203), (0.90, 0.93, 385), (0.75, 0.78, 801)],  # doc 08 §3 table
)
def test_sample_size_table_in_doc_08(threshold: float, true_rate: float, expected: int) -> None:
    assert min_trials_for_lower_bound(threshold, true_rate) == expected


def test_cluster_bootstrap_contains_estimate_and_is_reproducible() -> None:
    num, den = [9, 18, 7, 20], [10, 20, 10, 21]
    a = cluster_bootstrap_ratio(num, den, n_boot=2000, seed=7)
    b = cluster_bootstrap_ratio(num, den, n_boot=2000, seed=7)
    assert a == b
    assert a.estimate == pytest.approx(54 / 61)
    assert a.lower < a.estimate < a.upper
    assert a.n == 4


def test_cluster_bootstrap_is_wider_than_binomial_when_games_differ() -> None:
    # Two very different games: the naive binomial CI would ignore between-game variance.
    rng = np.random.default_rng(1)
    games = 30
    rates = np.where(np.arange(games) % 2 == 0, 0.98, 0.80)
    den = np.full(games, 40)
    num = rng.binomial(den, rates)
    boot = cluster_bootstrap_ratio(num.tolist(), den.tolist(), seed=3)
    naive = wilson_interval(int(num.sum()), int(den.sum()))
    assert (boot.upper - boot.lower) > (naive.upper - naive.lower)


def test_paired_regression_probability_detects_a_real_drop() -> None:
    den = [50] * 20
    prod = [48] * 20
    worse = [44] * 20  # 8 pp worse in every game
    same = [48] * 20
    assert paired_regression_probability(worse, prod, den, margin=0.01) == 1.0
    assert paired_regression_probability(same, prod, den, margin=0.01) == 0.0


# --- matching --------------------------------------------------------------------------------


def ev(t: float, etype: str = "shot_attempt", game: str = "g1", **kw: object) -> EvalEvent:
    return EvalEvent(game_id=game, event_type=etype, t_s=t, **kw)  # type: ignore[arg-type]


def test_hungarian_beats_greedy_on_close_events() -> None:
    # Greedy matching in time order pairs pred 1.0 with its nearest truth (1.4), leaving pred 1.6
    # unable to reach truth 0.2 (|1.6 - 0.2| > 1.0). The optimal assignment matches both.
    preds = [ev(1.0), ev(1.6)]
    truth = [ev(0.2), ev(1.4)]
    result = match_events(preds, truth)["shot_attempt"]["g1"]
    assert len(result.matches) == 2
    assert not result.false_positives
    assert not result.false_negatives


def test_events_beyond_tolerance_do_not_match() -> None:
    result = match_events([ev(10.0)], [ev(11.2)])["shot_attempt"]["g1"]
    assert not result.matches
    assert len(result.false_positives) == 1
    assert len(result.false_negatives) == 1


def test_matching_never_crosses_games_or_types() -> None:
    out = match_events([ev(1.0, game="g1"), ev(1.0, "rebound")], [ev(1.0, game="g2")])
    assert len(out["shot_attempt"]["g1"].false_positives) == 1
    assert len(out["shot_attempt"]["g2"].false_negatives) == 1
    assert len(out["rebound"]["g1"].false_positives) == 1


def test_unknown_event_type_needs_a_tolerance() -> None:
    with pytest.raises(KeyError, match="tolerance"):
        match_events([ev(1.0, "alley_oop")], [])


@settings(max_examples=200)
@given(
    st.lists(st.floats(min_value=0, max_value=60, allow_nan=False), max_size=12),
    st.lists(st.floats(min_value=0, max_value=60, allow_nan=False), max_size=12),
)
def test_matching_accounts_for_every_event(pred_t: list[float], truth_t: list[float]) -> None:
    out = match_events([ev(t) for t in pred_t], [ev(t) for t in truth_t])
    r = out.get("shot_attempt", {}).get("g1")
    if r is None:
        assert not pred_t
        assert not truth_t
        return
    assert len(r.matches) + len(r.false_positives) == len(pred_t)
    assert len(r.matches) + len(r.false_negatives) == len(truth_t)
    assert all(m.time_error_s <= 1.0 for m in r.matches)


# --- metrics ---------------------------------------------------------------------------------


def test_evaluate_reports_each_metric() -> None:
    truth = [
        ev(1.0, actor="p1", outcome="made", x_m=0.0, y_m=0.0),
        ev(5.0, actor="p2", outcome="missed", x_m=1.0, y_m=1.0),
        ev(9.0, actor="p3", outcome="made"),
    ]
    preds = [
        ev(1.2, actor="p1", outcome="made", x_m=0.3, y_m=0.4),  # correct, 0.5 m off
        ev(5.1, actor="p9", outcome="missed", x_m=1.0, y_m=1.0),  # wrong shooter
        ev(20.0, actor="p1", outcome="made"),  # false positive
    ]
    report = evaluate(preds, truth, n_boot=500)["shot_attempt"]
    assert (report.true_positives, report.false_positives, report.false_negatives) == (2, 1, 1)
    assert report.precision is not None
    assert report.precision.estimate == pytest.approx(2 / 3)
    assert report.recall is not None
    assert report.recall.estimate == pytest.approx(2 / 3)
    assert report.attribution_accuracy is not None
    assert report.attribution_accuracy.estimate == pytest.approx(0.5)
    assert report.outcome_accuracy is not None
    assert report.outcome_accuracy.estimate == pytest.approx(1.0)
    assert report.timing_error_s is not None
    assert report.timing_error_s.median == pytest.approx(0.15)
    assert report.location_error_m is not None
    assert report.location_error_m.median == pytest.approx(0.25)


# --- certification ---------------------------------------------------------------------------


def _report(est: float, lower: float, support: int, timing: float = 0.1) -> EventTypeReport:
    iv = Interval(est, lower, min(1.0, est + 0.01), 30)
    return EventTypeReport(
        event_type="free_throw",
        games=30,
        true_positives=support,
        false_positives=0,
        false_negatives=0,
        precision=iv,
        recall=iv,
        attribution_accuracy=iv,
        outcome_accuracy=iv,
        timing_error_s=Quantiles(timing, timing, support),
        location_error_m=None,
    )


@pytest.fixture
def ft() -> EventThresholds:
    return load_thresholds(THRESHOLDS)["free_throw"]


def test_thresholds_file_loads_every_event_type() -> None:
    loaded = load_thresholds(THRESHOLDS)
    assert {"shot_attempt", "free_throw", "rebound", "block", "steal"} <= set(loaded)


def test_certified_requires_bounds_support_shadow_and_sourced_rules(ft: EventThresholds) -> None:
    good = _report(0.995, 0.985, 400)
    assert decide(good, ft, shadow_gate_passed=True, rules_officially_sourced=True).state is (
        State.CERTIFIED
    )
    assert decide(good, ft, shadow_gate_passed=False, rules_officially_sourced=True).state is (
        State.PROVISIONAL
    )
    assert decide(good, ft, shadow_gate_passed=True, rules_officially_sourced=False).state is (
        State.PROVISIONAL
    )


def test_point_estimate_passing_but_bound_failing_is_provisional(ft: EventThresholds) -> None:
    d = decide(_report(0.99, 0.95, 400), ft, shadow_gate_passed=True, rules_officially_sourced=True)
    assert d.state is State.PROVISIONAL
    assert any("lower bound" in r for r in d.reasons)


def test_too_little_evidence_is_uncertified(ft: EventThresholds) -> None:
    d = decide(_report(0.999, 0.99, 10), ft, shadow_gate_passed=True, rules_officially_sourced=True)
    assert d.state is State.UNCERTIFIED


def test_failing_point_estimate_or_error_is_uncertified(ft: EventThresholds) -> None:
    assert (
        decide(
            _report(0.90, 0.85, 400), ft, shadow_gate_passed=True, rules_officially_sourced=True
        ).state
        is State.UNCERTIFIED
    )
    assert (
        decide(
            _report(0.995, 0.985, 400, timing=0.9),
            ft,
            shadow_gate_passed=True,
            rules_officially_sourced=True,
        ).state
        is State.UNCERTIFIED
    )


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (lambda: Interval(0.5, 0.6, 0.7, 10), "contain its estimate"),
        (lambda: wilson_interval(1, 2, confidence=1.0), "confidence"),
        (lambda: min_trials_for_lower_bound(0.9, 0.8), "threshold < true_rate"),
        (lambda: min_trials_for_lower_bound(0.98, 0.981, max_trials=10), "not reachable"),
        (lambda: cluster_bootstrap_ratio([1], [1, 2]), "equal-length"),
        (lambda: cluster_bootstrap_ratio([3], [2]), "numerator <= denominator"),
        (lambda: cluster_bootstrap_ratio([0], [0]), "undefined"),
        (lambda: paired_regression_probability([1], [1], [2], margin=-0.1), "non-negative"),
    ],
)
def test_interval_input_validation(call: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        call()  # type: ignore[operator]
