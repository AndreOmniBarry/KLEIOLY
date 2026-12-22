"""Compare auto events from the pipeline with a scorer's log, per event type.

Predictions are KLEIOLY event JSON (``{"video_start": iso, "events": [...]}``, as written by the
shot demo). Ground truth is a scorer log from the scorer page (``format: kleioly-scorer-log/1``) or
events reviewed on the review page (same event JSON; rejected and superseded events are dropped).
Both are put on one timeline: seconds since the video started. The scorer's sync tap marks the
video start; ``offset_s`` corrects a known lag between them.

This tool reports; it does not certify. With fewer than two games the game-clustered bootstrap
cannot express between-game variance, so a Wilson interval (events treated as independent) is
shown instead and labelled as such.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from kleioly_eval.intervals import Interval, wilson_interval
from kleioly_eval.matching import EvalEvent, match_events
from kleioly_eval.metrics import EventTypeReport, evaluate
from kleioly_schema.log import effective_events

SCORER_FORMAT = "kleioly-scorer-log/1"


class InputError(ValueError):
    """An input file is not in the expected shape."""


def load_predictions(doc: Mapping[str, Any], game_id: str) -> list[EvalEvent]:
    """Event JSON -> EvalEvents on the video timeline (capture_ts minus video_start)."""
    try:
        start = datetime.fromisoformat(doc["video_start"])
        raw = doc["events"]
    except (KeyError, TypeError, ValueError) as exc:
        raise InputError("predictions need 'video_start' (ISO time) and 'events'") from exc
    out = []
    for ev in effective_events(raw):
        ts = datetime.fromisoformat(ev["wall_time"]["capture_ts"])
        outcome = ev.get("outcome") or {}
        team, label = ev.get("team_side"), outcome.get("shooter_label")
        out.append(
            EvalEvent(
                game_id=game_id,
                event_type=ev["event_type"],
                t_s=(ts - start).total_seconds(),
                actor=f"{team}:{label}" if team and label else None,
                outcome=outcome.get("made"),
            )
        )
    return out


def load_truth(doc: Mapping[str, Any], game_id: str, offset_s: float = 0.0) -> list[EvalEvent]:
    """Ground truth: a scorer log, or reviewed event JSON (whose clock is the video's already)."""
    if doc.get("format") == SCORER_FORMAT:
        return load_scorer_log(doc, game_id, offset_s)
    if "video_start" in doc and "events" in doc:
        return load_predictions(doc, game_id)
    raise InputError(f"truth must be a scorer log ({SCORER_FORMAT!r}) or reviewed event JSON")


def load_scorer_log(doc: Mapping[str, Any], game_id: str, offset_s: float = 0.0) -> list[EvalEvent]:
    """Scorer log -> EvalEvents. Deleted entries are skipped; team/player are kept as the actor."""
    if doc.get("format") != SCORER_FORMAT:
        raise InputError(f"truth must be a scorer log with format {SCORER_FORMAT!r}")
    out = []
    for e in doc.get("events", []):
        if e.get("deleted"):
            continue
        team, player = e.get("team"), e.get("player")
        actor = f"{team}:{player}" if team and player else team
        out.append(
            EvalEvent(
                game_id=game_id,
                event_type=e["event_type"],
                t_s=float(e["t_s"]) + offset_s,
                actor=actor,
                outcome=e.get("made"),
            )
        )
    return out


def _fmt(iv: Interval | None) -> str:
    if iv is None:
        return "n/a"
    return f"{iv.estimate:.0%} [{iv.lower:.0%}, {iv.upper:.0%}]"


def _single_game(num: int, den: int) -> str:
    return "n/a" if den == 0 else _fmt(wilson_interval(num, den))


def render(
    reports: Mapping[str, EventTypeReport], outcome_counts: Mapping[str, tuple[int, int]]
) -> str:
    """Plain-text report, one block per event type (never blended)."""
    lines = []
    for etype in sorted(reports):
        r = reports[etype]
        tp, fp, fn = r.true_positives, r.false_positives, r.false_negatives
        lines.append(f"{etype}  (games={r.games})")
        lines.append(f"  found {tp} of {tp + fn} real events; {fp} false alarms")
        if r.games >= 2:
            lines.append(f"  precision  {_fmt(r.precision)}")
            lines.append(f"  recall     {_fmt(r.recall)}")
            lines.append(f"  outcome    {_fmt(r.outcome_accuracy)}")
            ci = "95% CI, game-clustered bootstrap"
        else:
            ok, n = outcome_counts.get(etype, (0, 0))
            lines.append(f"  precision  {_single_game(tp, tp + fp)}")
            lines.append(f"  recall     {_single_game(tp, tp + fn)}")
            lines.append(f"  outcome    {_single_game(ok, n)}")
            ci = "95% Wilson CI, ONE game: events treated as independent, not for certification"
        if r.timing_error_s is not None:
            q = r.timing_error_s
            lines.append(f"  timing     median {q.median:.2f}s, p90 {q.p90:.2f}s")
        lines.append(f"  ({ci})")
    return "\n".join(lines)


def _outcome_counts(
    pred: Sequence[EvalEvent], truth: Sequence[EvalEvent]
) -> dict[str, tuple[int, int]]:
    counts: dict[str, tuple[int, int]] = {}
    for etype, per_game in match_events(pred, truth).items():
        pairs = [
            (m.predicted.outcome, m.truth.outcome)
            for r in per_game.values()
            for m in r.matches
            if m.truth.outcome is not None
        ]
        counts[etype] = (sum(p == t for p, t in pairs), len(pairs))
    return counts


def compare(
    pred_doc: Mapping[str, Any],
    truth_doc: Mapping[str, Any],
    *,
    game_id: str = "game",
    offset_s: float = 0.0,
    n_boot: int = 10_000,
) -> str:
    pred = load_predictions(pred_doc, game_id)
    truth = load_truth(truth_doc, game_id, offset_s)
    reports = evaluate(pred, truth, n_boot=n_boot)
    return render(reports, _outcome_counts(pred, truth))


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pred", required=True, help="events.json from the pipeline")
    ap.add_argument("--truth", required=True, help="scorer log, or events saved by the review page")
    ap.add_argument("--offset", type=float, default=0.0, help="seconds added to scorer times")
    ap.add_argument("--game-id", default="game")
    ap.add_argument("--n-boot", type=int, default=10_000)
    args = ap.parse_args(argv)
    try:
        with open(args.pred) as fh:
            pred_doc = json.load(fh)
        with open(args.truth) as fh:
            truth_doc = json.load(fh)
        print(
            compare(
                pred_doc, truth_doc, game_id=args.game_id, offset_s=args.offset, n_boot=args.n_boot
            )
        )
    except (OSError, json.JSONDecodeError, InputError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
