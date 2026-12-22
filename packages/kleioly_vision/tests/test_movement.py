import math

import numpy as np
import pytest

from kleioly_vision.movement import Obs, chain_teams, movement, stitch, tracklets

FPS = 15.0
L, W = 28.0, 15.0


def _court_obs(tid: int, k0: int, pts: list[tuple[float, float]]) -> list[Obs]:
    return [Obs(k0 + i, tid, (0.0, 0.0), 100.0, p) for i, p in enumerate(pts)]


def _line(a: tuple[float, float], b: tuple[float, float], n: int) -> list[tuple[float, float]]:
    return [
        (a[0] + (b[0] - a[0]) * i / (n - 1), a[1] + (b[1] - a[1]) * i / (n - 1)) for i in range(n)
    ]


def test_tracklets_summarise_first_and_last() -> None:
    ts = tracklets(_court_obs(1, 5, [(0, 0), (1, 0), (2, 0)])[::-1])
    assert (ts[1].first.k, ts[1].last.k, ts[1].n) == (5, 7, 3)


def test_stitch_joins_reachable_same_team_continuations() -> None:
    a = _court_obs(1, 0, _line((0, 0), (3, 0), 15))
    b = _court_obs(2, 30, _line((5, 0), (8, 0), 15))  # 2 m in 1 s after a ends: easy
    c = _court_obs(3, 60, _line((9, 0), (9, 1), 5))  # continues b
    far = _court_obs(4, 30, _line((-13, 6), (-13, 5), 5))  # 16 m away in 1 s: impossible
    root = stitch([*a, *b, *c, *far], FPS, {1: "A", 2: "A", 3: "A"})
    assert root == {1: 1, 2: 1, 3: 1, 4: 4}
    assert chain_teams(root, {2: "A"}) == {1: "A"}


def test_stitch_respects_team_gap_and_one_successor() -> None:
    a = _court_obs(1, 0, [(0, 0)] * 5)
    b = _court_obs(2, 10, [(0.5, 0)] * 5)
    c = _court_obs(3, 10, [(1.0, 0)] * 5)  # both b and c could follow a; the nearer one wins
    assert stitch([*a, *b, *c], FPS, {}) == {1: 1, 2: 1, 3: 3}
    assert stitch([*a, *b], FPS, {1: "A", 2: "B"}) == {1: 1, 2: 2}
    late = _court_obs(2, 4 + int(3.5 * FPS), [(0.5, 0)] * 5)
    assert stitch([*a, *late], FPS, {}) == {1: 1, 2: 2}
    overlap = _court_obs(2, 2, [(0.5, 0)] * 5)
    assert stitch([*a, *overlap], FPS, {}) == {1: 1, 2: 2}


def test_stitch_in_pixels_without_calibration() -> None:
    a = [Obs(k, 1, (100.0, 500.0), 100.0) for k in range(5)]
    near = [Obs(k, 2, (300.0, 500.0), 100.0) for k in range(19, 24)]  # 200 px in 1 s: ok
    far = [Obs(k, 3, (1500.0, 500.0), 100.0) for k in range(19, 24)]
    assert stitch([*a, *near], FPS, {}) == {1: 1, 2: 1}
    assert stitch([*a, *far], FPS, {}) == {1: 1, 3: 3}


def test_standing_player_with_jitter_barely_moves() -> None:
    rng = np.random.default_rng(1)
    pts = [(2 + float(dx), 1 + float(dy)) for dx, dy in rng.normal(0, 0.15, (int(60 * FPS), 2))]
    m = movement(_court_obs(1, 0, pts), FPS, {1: 1}, L, W)[1]
    assert m.seconds_on_court == pytest.approx(60, abs=0.5)
    assert m.distance_m < 1  # naive frame-to-frame sum would be about 170 m
    assert m.sprints == 0
    assert sum(map(sum, m.heatmap)) == pytest.approx(m.seconds_on_court)


def test_sprint_distance_and_peak_speed() -> None:
    still = [(-10.0, 0.0)] * int(2 * FPS)
    run = _line((-10, 0), (10, 0), int(4 * FPS))  # 20 m in 4 s = 5 m/s
    m = movement(_court_obs(7, 0, still + run + [(10.0, 0.0)] * int(2 * FPS)), FPS, {}, L, W)[7]
    assert m.distance_m == pytest.approx(20, rel=0.08)
    assert m.peak_speed_mps == pytest.approx(5.0, rel=0.1)
    assert m.sprints == 1
    assert m.avg_speed_mps == pytest.approx(m.distance_m / m.seconds_on_court)
    walk = _line((-10, 0), (-4, 0), int(4 * FPS))  # 1.5 m/s
    assert movement(_court_obs(7, 0, walk), FPS, {}, L, W)[7].sprints == 0


def test_glitch_gap_and_off_court_are_not_distance() -> None:
    pts = [(0.0, 0.0)] * 15 + [(12.0, 0.0)] * 15  # 12 m jump in one bin: glitch
    m = movement(_court_obs(1, 0, pts), FPS, {}, L, W)[1]
    assert (m.distance_m, m.glitches) == (0.0, 1)
    gap = _court_obs(1, 0, [(0.0, 0.0)] * 15) + _court_obs(1, 15 + int(5 * FPS), [(5.0, 0.0)] * 15)
    assert movement(gap, FPS, {}, L, W)[1].distance_m == 0.0
    bench = _court_obs(9, 0, [(0.0, -W / 2 - 3)] * 30)
    assert movement([*bench, Obs(0, 5, (0, 0), 100.0)], FPS, {}, L, W) == {}


def test_heatmap_cells() -> None:
    m = movement(
        _court_obs(1, 0, [(-13.9, -7.4)] * 15 + [(13.9, 7.4)] * 15), FPS, {}, L, W, grid=(4, 2)
    )[1]
    assert m.heatmap[0][0] == pytest.approx(1.0)
    assert m.heatmap[1][3] == pytest.approx(1.0)
    assert math.isclose(sum(map(sum, m.heatmap)), 2.0)
