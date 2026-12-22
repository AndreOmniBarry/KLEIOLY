import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from kleioly_eval.compare import (
    SCORER_FORMAT,
    InputError,
    compare,
    load_predictions,
    load_scorer_log,
    load_truth,
    main,
    render,
)
from kleioly_eval.matching import EvalEvent
from kleioly_eval.metrics import evaluate

START = datetime(2026, 12, 14, tzinfo=UTC)


def _pred(times_made: list[tuple[float, bool]]) -> dict[str, object]:
    return {
        "video_start": START.isoformat(),
        "events": [
            {
                "event_type": "shot_attempt",
                "wall_time": {"capture_ts": (START + timedelta(seconds=t)).isoformat()},
                "outcome": {"made": made, "tracker_id": 3},
            }
            for t, made in times_made
        ],
    }


def _truth(rows: list[dict[str, object]]) -> dict[str, object]:
    return {"format": SCORER_FORMAT, "events": rows}


def _shot(t: float, made: bool, **kw: object) -> dict[str, object]:
    return {"event_type": "shot_attempt", "t_s": t, "made": made, **kw}


def test_load_predictions_puts_events_on_video_timeline() -> None:
    ev = load_predictions(_pred([(2.5, True)]), "g")
    assert ev[0].t_s == pytest.approx(2.5)
    assert ev[0].outcome is True
    assert ev[0].actor is None
    assert ev[0].game_id == "g"


def test_load_predictions_rejects_missing_start() -> None:
    with pytest.raises(InputError):
        load_predictions({"events": []}, "g")


def test_scorer_log_offset_actor_and_deleted() -> None:
    rows = [
        _shot(10, True, team="A", player="12"),
        _shot(20, False, team="B"),
        _shot(30, True, deleted=True),
        _shot(40, False),
    ]
    ev = load_scorer_log(_truth(rows), "g", offset_s=1.5)
    assert [e.t_s for e in ev] == [11.5, 21.5, 41.5]
    assert [e.actor for e in ev] == ["A:12", "B", None]


def test_scorer_log_rejects_wrong_format() -> None:
    with pytest.raises(InputError):
        load_scorer_log({"format": "other", "events": []}, "g")


def test_compare_single_game_uses_wilson_and_counts() -> None:
    pred = _pred([(2.7, True), (6.2, True), (50.0, True)])
    truth = _truth([_shot(3.0, True), _shot(6.0, False), _shot(15.5, True)])
    out = compare(pred, truth, n_boot=200)
    assert "found 2 of 3 real events; 1 false alarms" in out
    assert "outcome    50%" in out
    assert "ONE game" in out
    assert "timing" in out


def test_compare_two_games_uses_bootstrap() -> None:
    truth = [EvalEvent(g, "shot_attempt", t, outcome=True) for g in ("g1", "g2") for t in (1, 5)]
    pred = [
        EvalEvent(g, "shot_attempt", t + 0.2, outcome=True) for g in ("g1", "g2") for t in (1, 5)
    ]
    out = render(evaluate(pred, truth, n_boot=200), {})
    assert "game-clustered bootstrap" in out
    assert "precision  100%" in out


def test_compare_no_matches_reports_na() -> None:
    out = compare(_pred([]), _truth([_shot(3.0, True)]), n_boot=50)
    assert "found 0 of 1 real events" in out
    assert "precision  n/a" in out
    assert "timing" not in out


def test_main_ok_and_errors(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    p, t = tmp_path / "p.json", tmp_path / "t.json"
    p.write_text(json.dumps(_pred([(1.0, True)])))
    t.write_text(json.dumps(_truth([_shot(1.2, True)])))
    assert main(["--pred", str(p), "--truth", str(t), "--n-boot", "50"]) == 0
    assert "found 1 of 1" in capsys.readouterr().out
    t.write_text(json.dumps({"format": "nope"}))
    assert main(["--pred", str(p), "--truth", str(t)]) == 2
    assert "error:" in capsys.readouterr().err
    assert main(["--pred", str(tmp_path / "missing.json"), "--truth", str(t)]) == 2


def test_reviewed_events_as_truth() -> None:
    reviewed = _pred([(1.0, True), (5.0, False), (9.0, True)])
    evs = reviewed["events"]
    assert isinstance(evs, list)
    evs[0] |= {"event_id": "r0", "status": "rejected"}
    evs[1] |= {"event_id": "r1"}
    evs[2] |= {"team_side": "A", "outcome": {"made": True, "shooter_label": "12"}}
    evs.append(evs[1] | {"event_id": "r2", "supersedes": "r1", "outcome": {"made": True}})
    truth = load_truth(reviewed, "g")
    assert [(e.t_s, e.outcome, e.actor) for e in truth] == [(9.0, True, "A:12"), (5.0, True, None)]
    out = compare(_pred([(1.0, True), (5.0, True), (9.0, True)]), reviewed)
    assert "found 2 of 2 real events; 1 false alarms" in out
    with pytest.raises(InputError, match="reviewed event JSON"):
        load_truth({"events": []}, "g")
