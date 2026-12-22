import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kleioly_report import (
    Game,
    ReportInputError,
    Shot,
    box,
    load,
    other_counts,
    points_known,
    render,
    shooters,
    windows,
)
from kleioly_report.__main__ import main

START = datetime(2026, 12, 14, tzinfo=UTC)


def _scorer() -> dict[str, object]:
    ev = [
        {"event_type": "shot_attempt", "t_s": 12.0, "made": True, "team": "A", "player": "12"},
        {"event_type": "shot_attempt", "t_s": 40.0, "made": False, "team": "B", "player": None},
        {
            "event_type": "shot_attempt",
            "t_s": 330.0,
            "made": True,
            "team": "B",
            "player": "<b>7</b>",
        },
        {
            "event_type": "free_throw",
            "t_s": 335.0,
            "made": False,
            "team": "B",
            "player": "<b>7</b>",
        },
        {"event_type": "shot_attempt", "t_s": 50.0, "made": True, "team": "A", "deleted": True},
        {"event_type": "rebound", "t_s": 41.0, "team": "A"},
    ]
    return {
        "format": "kleioly-scorer-log/1",
        "teams": {"A": "White", "B": "Black & Co"},
        "events": ev,
    }


def _events(cert: str = "uncertified") -> dict[str, object]:
    ev = [
        {
            "event_type": "shot_attempt",
            "certification": cert,
            "wall_time": {"capture_ts": (START + timedelta(seconds=t)).isoformat()},
            "outcome": {"made": m},
        }
        for t, m in [(5.0, True), (2.0, False)]
    ] + [{"event_type": "foul", "wall_time": {"capture_ts": START.isoformat()}}]
    return {"video_start": START.isoformat(), "events": ev}


def test_scorer_log_skips_deleted_and_other_types() -> None:
    g = load(_scorer())
    assert g.source == "scorer"
    assert len(g.shots) == 4
    assert [s.t_s for s in g.shots] == sorted(s.t_s for s in g.shots)
    b = box(g.shots)
    assert (b.fgm, b.fga, b.ftm, b.fta) == (2, 3, 0, 1)


def test_events_source_sorted_and_uncertified() -> None:
    g = load(_events())
    assert g.source == "auto"
    assert [s.t_s for s in g.shots] == [2.0, 5.0]
    assert g.shots[0].team == "?"
    assert not g.certified
    assert load(_events("certified")).certified


def test_load_rejects_unknown() -> None:
    with pytest.raises(ReportInputError):
        load({"something": 1})


def test_windows_and_shooters() -> None:
    g = load(_scorer())
    w = windows(g)
    assert [round(s) for s, _ in w] == [0, 300]
    assert (w[0][1].fgm, w[0][1].fga) == (1, 2)
    rows = shooters(g)
    assert rows[0][1] == "<b>7</b>"
    assert (rows[0][2].fga, rows[0][2].fta) == (1, 1)
    assert windows(Game("scorer", (), {})) == []


def test_render_escapes_and_labels_source() -> None:
    html = render(load(_scorer()), title="Final <x>", subtitle="Rec centre")
    assert "&lt;b&gt;7&lt;/b&gt;" in html
    assert "<b>7</b>" not in html
    assert "Black &amp; Co" in html
    assert "Final &lt;x&gt;" in html
    assert "courtside scorer log" in html
    assert "2 of 3 shots made (67%)" in html
    assert "Named shooters" in html


def test_render_auto_and_empty() -> None:
    html = render(load(_events()))
    assert "uncertified, needs review" in html
    assert "Team not identified" in html
    assert "Named shooters" not in html
    assert "certified" in render(load(_events("certified")))
    empty = render(Game("auto", (), {}))
    assert "0 of 0 shots made (–)" in empty


def test_render_long_game_axis() -> None:
    shots = tuple(
        Shot(t_s=float(t), made=t % 2 == 0, kind="fg", team="A") for t in range(0, 2400, 60)
    )
    html = render(Game("scorer", shots, {"A": "White"}))
    assert "40:00" in html or "35:00" in html


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src, out = tmp_path / "log.json", tmp_path / "r.html"
    src.write_text(json.dumps(_scorer()))
    assert main([str(src), str(out), "--title", "T"]) == 0
    assert out.read_text().startswith("<!doctype html>")
    assert "4 shots" in capsys.readouterr().out
    src.write_text("{}")
    assert main([str(src), str(out)]) == 2


def test_points_only_when_every_field_goal_is_located() -> None:
    doc = _events()
    evs = doc["events"]
    assert isinstance(evs, list)
    evs[0]["outcome"] |= {"points_value": 3}
    g = load(doc)
    assert not points_known(g)
    assert "points" not in render(g).split("<main")[0]
    evs[1]["outcome"] |= {"points_value": 2}
    evs.append(
        {
            "event_type": "free_throw",
            "wall_time": {"capture_ts": START.isoformat()},
            "outcome": {"made": True, "points_value": 9},
        }
    )
    g = load(doc)
    assert points_known(g)
    assert [s.value for s in g.shots] == [None, 2, 3]
    b = box(g.shots)
    assert (b.long_m, b.long_a, b.points()) == (1, 1, 4)
    html = render(g)
    assert "4 points" in html
    assert "3-pointers" in html
    assert not points_known(Game("auto", (), {}))


def test_reviewed_events_use_corrections_names_and_labels() -> None:
    doc = _events()
    evs = doc["events"]
    assert isinstance(evs, list)
    evs[0] |= {"event_id": "x1", "status": "rejected"}
    evs[1] |= {"event_id": "x2"}
    evs.append(
        {
            "event_id": "x3",
            "supersedes": "x2",
            "event_type": "shot_attempt",
            "team_side": "B",
            "wall_time": {"capture_ts": START.isoformat()},
            "outcome": {"made": True, "shooter_label": "12"},
        }
    )
    doc["review"] = {"teams": {"A": "White", "B": "Black", "C": ""}}
    g = load(doc)
    assert [(s.made, s.team, s.player) for s in g.shots] == [(True, "B", "12")]
    assert dict(g.teams) == {"A": "White", "B": "Black"}
    assert "Black" in render(g)


def test_possession_events_counted_per_team() -> None:
    doc = _events()
    evs = doc["events"]
    assert isinstance(evs, list)
    ts = START.isoformat()

    def ev(kind: str, team: str, **kw: object) -> dict[str, object]:
        return {"event_type": kind, "team_side": team, "wall_time": {"capture_ts": ts}, **kw}

    evs += [
        ev("rebound", "A", outcome={"offensive": True}, status="confirmed"),
        ev("rebound", "B", outcome={"offensive": False}),
        ev("rebound", "B"),
        ev("assist", "A"),
        ev("steal", "B"),
        ev("turnover", "A"),
        ev("turnover", "C", event_id="t9", status="rejected"),
    ]
    g = load(doc)
    assert len(g.others) == 7  # the fixture already has a foul with no team
    a = {"oreb": 1, "dreb": 0, "reb": 1, "ast": 1, "stl": 0, "tov": 1, "pf": 0}
    assert other_counts(g, "A") == a
    b = {"oreb": 0, "dreb": 1, "reb": 2, "ast": 0, "stl": 1, "tov": 0, "pf": 0}
    assert other_counts(g, "B") == b
    html = render(g)
    assert "Rebounds, assists, steals, turnovers, fouls" in html
    assert "6 of 7 are automatic estimates" in html
    assert "Team C" not in html
    g2 = load({"video_start": ts, "events": [ev("steal", "A", status="confirmed")]})
    assert "All logged or checked by a person." in render(g2)
    no_others = _events()
    assert isinstance(no_others["events"], list)
    no_others["events"] = no_others["events"][:2]  # shots only
    assert "Rebounds, assists" not in render(load(no_others))


def test_scorer_fouls_in_report() -> None:
    doc = _scorer()
    evs = doc["events"]
    assert isinstance(evs, list)
    evs += [
        {"event_type": "foul", "t_s": 60.0, "team": "A", "player": "12"},
        {"event_type": "foul", "t_s": 61.0, "team": "A"},
        {"event_type": "foul", "t_s": 62.0, "team": "B", "deleted": True},
    ]
    g = load(doc)
    assert [o.kind for o in g.others] == ["rebound", "foul", "foul"]  # fixture has a rebound
    assert other_counts(g, "A")["pf"] == 2
    assert other_counts(g, "B")["pf"] == 0
    html = render(g)
    assert "<th>Fouls</th>" in html
    assert "All logged or checked by a person." in html


def test_player_movement_section() -> None:
    doc = _events()
    doc["players"] = {
        "4": {
            "tracker_id": 4,
            "team_side": "A",
            "seconds_on_court": 90.0,
            "distance_m": 310.4,
            "avg_speed_mps": 3.45,
            "peak_speed_mps": 6.1,
            "sprints": 3,
            "glitches": 0,
            "heatmap_s": [[0.0, 2.5], [10.0, 0.0]],
        },
        "9": {
            "tracker_id": 9,
            "team_side": None,
            "seconds_on_court": 30.0,
            "distance_m": 400.0,
            "avg_speed_mps": 1.0,
            "peak_speed_mps": 2.0,
            "sprints": 0,
            "heatmap_s": [],
        },
    }
    g = load(doc)
    assert [p.label for p in g.players] == ["P9", "P4"]  # most distance first
    html = render(g)
    assert "Player movement" in html
    assert "<td>P4</td>" in html
    assert "<td>310</td><td>22.0</td><td>3</td><td>1.5</td>" in html
    assert html.count("class='heat'") == 1  # no grid for P9
    assert "fill-opacity='1.00'" in html
    assert "Player movement" not in render(load(_events()))
