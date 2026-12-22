import pytest

from kleioly_vision.possession import (
    Control,
    Frame,
    Player,
    ShotRef,
    controls,
    derive,
    holder,
)

FPS = 10.0
# Five players spread across the image; boxes 40 wide, 150 tall.
BOX = {t: (100.0 * t, 100.0, 100.0 * t + 40, 250.0) for t in range(1, 7)}
TEAM = {1: "A", 2: "A", 3: "A", 4: "B", 5: "B"}  # 6 has no team


def _hand(tid: int) -> tuple[float, float]:
    x1, y1, x2, _ = BOX[tid]
    return ((x1 + x2) / 2, y1 + 40)


def _play(script: list[tuple[int | None, int]]) -> list[Frame]:
    """(holder tid or None for ball in the air/out of view, number of frames)."""
    players = [Player(t, b) for t, b in BOX.items()]
    frames = []
    for tid, n in script:
        frames += [Frame(_hand(tid) if tid else None, players)] * n
    return frames


def test_holder_picks_upper_body_and_nearest() -> None:
    players = [Player(1, (0, 0, 40, 150)), Player(2, (30, 0, 70, 150))]
    assert holder(Frame((22, 40), players)) == players[0]
    assert holder(Frame((48, 40), players)) == players[1]
    assert holder(Frame((20, 140), players)) is None  # at the feet: a loose ball
    assert holder(Frame(None, players)) is None


def test_controls_drop_flickers_and_bridge_dribbles() -> None:
    frames = _play([(1, 5), (None, 3), (1, 4), (4, 1), (None, 2), (2, 6)])
    cs = controls(frames, FPS, TEAM)
    assert [(c.tid, c.team, c.start, c.end) for c in cs] == [(1, "A", 0, 11), (2, "A", 15, 20)]


def test_controls_merge_same_player_around_a_flicker() -> None:
    cs = controls(_play([(1, 4), (4, 1), (1, 4)]), FPS, TEAM)
    assert [(c.tid, c.start, c.end) for c in cs] == [(1, 0, 8)]


def _shot(release: int, end: int, made: bool, shooter: int | None, key: str = "s") -> ShotRef:
    return ShotRef(key, release, end, made, shooter, TEAM.get(shooter) if shooter else None)


def test_defensive_and_offensive_rebounds() -> None:
    frames = _play([(1, 6), (None, 15), (4, 6), (None, 2), (5, 6), (None, 15), (5, 5)])
    cs = controls(frames, FPS, TEAM)
    shots = [_shot(6, 16, False, 1, "s1"), _shot(35, 45, False, 5, "s2")]
    ev = derive(cs, shots, FPS)
    reb = [(e.tid, e.offensive, e.shot_key, e.other_tid) for e in ev if e.kind == "rebound"]
    assert reb == [(4, False, "s1", 1), (5, True, "s2", 5)]
    assert not [e for e in ev if e.kind in ("turnover", "steal")]  # shots in between


def test_rebound_needs_a_control_soon_after_and_team_for_off_def() -> None:
    frames = _play([(1, 6), (None, 80), (4, 5)])
    assert derive(controls(frames, FPS, TEAM), [_shot(6, 16, False, 1)], FPS) == []
    frames = _play([(1, 6), (None, 12), (6, 5)])
    (e,) = derive(controls(frames, FPS, TEAM), [_shot(6, 16, False, 1)], FPS)
    assert (e.kind, e.tid, e.offensive, e.reasons) == ("rebound", 6, None, ["low_attribution"])


def test_rebound_stops_at_the_next_shot() -> None:
    frames = _play([(1, 6), (None, 20), (2, 6)])
    shots = [_shot(6, 10, False, 1, "a"), _shot(20, 24, True, None, "b")]
    assert [e for e in derive(controls(frames, FPS, TEAM), shots, FPS) if e.kind == "rebound"] == []


def test_assist_from_teammate_pass() -> None:
    frames = _play([(2, 8), (None, 5), (1, 10), (None, 10)])
    cs = controls(frames, FPS, TEAM)
    (e,) = derive(cs, [_shot(23, 30, True, 1, "s")], FPS)
    assert (e.kind, e.tid, e.other_tid, e.team, e.shot_key, e.reasons) == (
        "assist",
        2,
        1,
        "A",
        "s",
        [],
    )


@pytest.mark.parametrize(
    ("script", "release"),
    [
        ([(4, 8), (None, 5), (1, 10)], 23),  # pass from the other team: no assist
        ([(2, 8), (None, 30), (1, 10)], 48),  # pass in the air too long
        ([(2, 8), (None, 5), (1, 50)], 63),  # held too long before the shot
        ([(1, 10)], 10),  # nobody passed
    ],
)
def test_no_assist(script: list[tuple[int | None, int]], release: int) -> None:
    cs = controls(_play(script), FPS, TEAM)
    assert [
        e for e in derive(cs, [_shot(release, release + 5, True, 1)], FPS) if e.kind == "assist"
    ] == []


def test_assist_flags_possible_id_switch() -> None:
    c1 = Control(2, "A", 0, 9, (0, 0, 40, 150), (100, 0, 140, 150))
    c2 = Control(1, "A", 11, 20, (102, 0, 142, 150), (102, 0, 142, 150))
    (e,) = derive([c1, c2], [_shot(20, 25, True, 1)], FPS)
    assert e.reasons == ["id_switch_risk"]


def test_steal_and_slow_turnover() -> None:
    frames = _play([(1, 6), (None, 3), (4, 6), (None, 30), (1, 5)])
    ev = derive(controls(frames, FPS, TEAM), [], FPS)
    got = [(e.kind, e.tid, e.team, e.other_tid, e.reasons) for e in ev]
    assert got == [
        ("turnover", 1, "A", 4, []),
        ("steal", 4, "B", 1, []),
        ("turnover", 4, "B", None, ["low_attribution"]),
    ]


def test_no_turnover_across_long_gaps_or_without_teams() -> None:
    assert derive(controls(_play([(1, 6), (None, 60), (4, 6)]), FPS, TEAM), [], FPS) == []
    assert derive(controls(_play([(1, 6), (None, 3), (6, 6)]), FPS, TEAM), [], FPS) == []
    assert derive(controls(_play([(1, 6), (None, 3), (4, 6)]), FPS, {}), [], FPS) == []


def test_ball_flying_past_a_player_is_not_control() -> None:
    players = [Player(t, b) for t, b in BOX.items()]
    x1, _, x2, _ = BOX[3]
    path = [Frame((x1 - 10 + 15 * i, 140.0), players) for i in range(4)]  # 0.4 s across player 3
    frames = _play([(2, 6)]) + path + _play([(None, 2), (4, 6)])
    assert [c.tid for c in controls(frames, FPS, TEAM)] == [2, 4]
    dribble = [Frame(((x1 + x2) / 2 + (6 if i % 2 else -6), 140.0), players) for i in range(8)]
    assert [c.tid for c in controls(dribble, FPS, TEAM)] == [3]
