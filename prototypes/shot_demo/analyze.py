"""Stage 2: tracking, rim/ball fusion, shot attempt + make/miss + shooter, annotated video, events.

Image-space baseline. With a court calibration from apps/calibrate-web (fixed camera only), each
shot also gets a court position from the shooter's feet and a 2-or-3 estimate. Every output is
uncertified and marked for review; this is a demonstration of the pipeline, not a measured result.

    python analyze.py DETS VIDEO OUT_VIDEO OUT_EVENTS [--regime colour_only --teams "white|black"]
                      [--calibration court-calibration.json]
"""

from __future__ import annotations

import argparse
import itertools
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import cv2
import numpy as np
import supervision as sv
from scipy.optimize import linear_sum_assignment

from kleioly_rules.ruleset import load as load_rules
from kleioly_schema import Event
from kleioly_vision import (
    Calibration,
    Frame,
    Obs,
    Player,
    ShotRef,
    chain_teams,
    controls,
    crop_descriptor,
    derive,
    locate_shot,
    movement,
    split_teams,
    stitch,
    track_descriptor,
)

_ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
for _name in ("dets", "video", "out_video", "out_events"):
    _ap.add_argument(_name)
# Older positional form: REGIME then "A|B" team words.
_ap.add_argument("legacy", nargs="*", help=argparse.SUPPRESS)
_ap.add_argument("--regime", default=None, help="identity regime (default mixed)")
_ap.add_argument("--teams", default=None, help='team looks as "A|B", e.g. "white tops|black tops"')
_ap.add_argument("--calibration", default=None, help="court-calibration.json (fixed camera)")
_ap.add_argument("--rules", default=None, help="rule set; default: the calibration's, else fiba")
_args = _ap.parse_args()
DETS, SRC, OUT_VIDEO, OUT_EVENTS = _args.dets, _args.video, _args.out_video, _args.out_events
REGIME = _args.regime or (_args.legacy[0] if _args.legacy else "mixed")
_teams = _args.teams or (_args.legacy[1] if len(_args.legacy) > 1 else None)
TEAM_WORDS = dict(zip("AB", _teams.split("|"), strict=False)) if _teams else None
CAL_DOC = None
if _args.calibration:
    with open(_args.calibration) as _fh:
        CAL_DOC = json.load(_fh)
RULES = load_rules(_args.rules or (CAL_DOC or {}).get("rule_set") or "fiba")
CAL = Calibration.from_json(CAL_DOC, RULES) if CAL_DOC else None
if CAL:
    print(f"court calibration: {CAL.n_landmarks} taps, residual {CAL.residual_m:.2f} m")

with open(DETS) as _fh:
    data = json.load(_fh)
frames = data["frames"]
fps = data["src_fps"] / data["step"]
N = len(frames)
if CAL:
    _cal_aspect = CAL.image_size[0] / CAL.image_size[1]
    _vid_aspect = data["width"] / data["height"]
    if abs(_cal_aspect / _vid_aspect - 1) > 0.02:
        # A phone screenshot has another shape (black bars), so every court position would be off.
        cw, ch = CAL.image_size
        print(
            f"WARNING: calibration frame is {cw}x{ch} but the video is "
            f"{data['width']}x{data['height']}: ignoring the calibration. Redo it on the "
            "court page by opening the video itself, not a screenshot."
        )
        CAL = None

# ---------------- rim track (keyframes -> per-frame, linear interpolation) ----------------


def rim_from_keyframe(hoops: list, prev: np.ndarray | None) -> np.ndarray | None:
    hoop = [h for h in hoops if h[5] == "basketball hoop" and h[4] >= 0.25]
    rims = [h for h in hoops if h[5] == "basketball rim" and h[4] >= 0.12]
    if not hoop:
        return None
    if prev is not None:  # temporal consistency: prefer the hoop near the previous rim
        pc = np.array([(prev[0] + prev[2]) / 2, prev[1]])
        hoop.sort(key=lambda h: -h[4] + 0.002 * np.hypot((h[0] + h[2]) / 2 - pc[0], h[1] - pc[1]))
    else:
        hoop.sort(key=lambda h: -h[4])
    hx1, hy1, hx2, hy2 = hoop[0][:4]
    hh = hy2 - hy1
    # Rim = a 'rim' box that sits in the top half of the hoop box; else the hoop's top 35 %.
    for r in sorted(rims, key=lambda r: -r[4]):
        cx, cy = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
        if hx1 <= cx <= hx2 and hy1 - 0.1 * hh <= cy <= hy1 + 0.5 * hh:
            return np.array([max(r[0], hx1), r[1], min(r[2], hx2), min(r[3], hy1 + 0.45 * hh)])
    return np.array([hx1, hy1, hx2, hy1 + 0.35 * hh])


keys: dict[int, np.ndarray] = {}
prev = None
for i, f in enumerate(frames):
    if f["hoops"] is not None:
        r = rim_from_keyframe(f["hoops"], prev)
        if r is not None:
            keys[i] = r
            prev = r
rim = np.full((N, 4), np.nan)
kidx = sorted(keys)
# Hold the rim between checks; a fixed camera is checked less often (detect.py --rim-every-s).
max_gap = int(max(1.5, 1.25 * data.get("rim_max_gap_s", 0.0)) * fps)
for a, b in zip(kidx, [*kidx[1:], None], strict=False):
    rim[a] = keys[a]
    if b is not None and b - a <= max_gap:
        for j in range(a + 1, b):
            w = (j - a) / (b - a)
            rim[j] = (1 - w) * keys[a] + w * keys[b]

# ---------------- ball track (gated selection + short-gap interpolation) ----------------
H = data["height"]
PER30 = 30.0 / fps  # thresholds below were tuned at 30 analysed frames per second


def _iou1(a: list, b: list) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


# Drop static low-confidence "balls" (printed logos on the backboard/banner): a real ball in play
# does not sit in the same image box for about 0.2 s at low confidence.
STATIC_W = max(2, round(6 / PER30))
STATIC_NEED = -(-5 * 2 * STATIC_W // 12)
for i, f in enumerate(frames):
    keep = []
    for b in f["balls"]:
        if b[4] < 0.5:
            same = sum(
                any(_iou1(b, o) > 0.8 for o in frames[j]["balls"])
                for j in range(max(0, i - STATIC_W), min(N, i + STATIC_W + 1))
                if j != i
            )
            if same >= STATIC_NEED:
                continue
        keep.append(b)
    f["balls"] = keep
ball = np.full((N, 3), np.nan)  # cx, cy, conf
last = None
for i, f in enumerate(frames):
    cands = [((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[4]) for b in f["balls"]]
    if not cands:
        continue
    if last is not None and i - last[2] <= max(2, round(10 / PER30)):
        gate = 0.08 * H * PER30 * (i - last[2])
        near = [c for c in cands if np.hypot(c[0] - last[0], c[1] - last[1]) <= gate]
        cands = near or ([max(cands, key=lambda c: c[2])] if max(c[2] for c in cands) > 0.6 else [])
    if not cands:
        continue
    best = max(cands, key=lambda c: c[2])
    ball[i] = best
    last = (best[0], best[1], i)
seen = np.where(~np.isnan(ball[:, 0]))[0]
for a, b in itertools.pairwise(seen):
    if 1 < b - a <= max(2, round(6 / PER30)):
        for j in range(a + 1, b):
            w = (j - a) / (b - a)
            ball[j, :2] = (1 - w) * ball[a, :2] + w * ball[b, :2]
            ball[j, 2] = 0.0  # interpolated

# ---------------- player tracks ----------------


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    aa = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    bb = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (aa[:, None] + bb[None, :] - inter + 1e-9)


class Track:
    def __init__(self, tid: int, box: np.ndarray, k: int) -> None:
        self.tid, self.box, self.last, self.hits = tid, box, k, 1


live: list[Track] = []
next_id = 1
max_age = int(1.0 * fps)
tracks: list[sv.Detections] = []
for k, f in enumerate(frames):
    p = np.array(f["persons"], dtype=float).reshape(-1, 5)
    p = p[p[:, 4] >= 0.35]
    live = [t for t in live if k - t.last <= max_age]
    assigned: dict[int, int] = {}
    if live and len(p):
        m = iou(np.array([t.box for t in live]), p[:, :4])
        r, c = linear_sum_assignment(-m)
        for ri, ci in zip(r, c, strict=True):
            if m[ri, ci] >= 0.25:
                assigned[ci] = ri
    out_boxes, out_ids = [], []
    for j in range(len(p)):
        if j in assigned:
            t = live[assigned[j]]
            t.box, t.last, t.hits = p[j, :4], k, t.hits + 1
        else:
            t = Track(next_id, p[j, :4], k)
            next_id += 1
            live.append(t)
        if t.hits >= 2:
            out_boxes.append(p[j, :4])
            out_ids.append(t.tid)
    xy = np.array(out_boxes, dtype=float).reshape(-1, 4)
    tracks.append(sv.Detections(xyxy=xy, tracker_id=np.array(out_ids, dtype=int)))

# ---------------- team split from kit colour (doc 04; never skin tone) ----------------
team_of: dict[int, str] = {}
team_note = f"regime={REGIME}: team split not attempted"
if REGIME in ("numbered", "colour_only", "pinnies"):
    descs: dict[int, list[np.ndarray]] = {}
    cap0 = cv2.VideoCapture(SRC)
    idx0 = k0 = 0
    while True:
        ok0, im0 = cap0.read()
        if not ok0:
            break
        if idx0 % data["step"] == 0:
            if k0 % 6 == 0 and k0 < N:  # 5 samples per second is plenty for a kit colour
                rgb = cv2.cvtColor(im0, cv2.COLOR_BGR2RGB)
                for (x1, y1, x2, y2), tid in zip(
                    tracks[k0].xyxy, tracks[k0].tracker_id, strict=True
                ):
                    crop = rgb[max(0, int(y1)) : int(y2), max(0, int(x1)) : int(x2)]
                    if crop.shape[0] >= 40 and crop.shape[1] >= 16:
                        descs.setdefault(int(tid), []).append(crop_descriptor(crop))
            k0 += 1
        idx0 += 1
    cap0.release()
    feats = {t: track_descriptor(d) for t, d in descs.items() if len(d) >= 3}
    split = split_teams(REGIME, feats, TEAM_WORDS)
    team_of = {t: a.team for t, a in split.assignments.items() if a.team}
    team_note = f"regime={REGIME}: {len(team_of)}/{len(feats)} tracks assigned"
print(team_note)

# ---------------- track joining (kleioly_vision.movement) ----------------
SX = CAL.image_size[0] / data["width"] if CAL else 1.0  # detections are in source pixels
SY = CAL.image_size[1] / data["height"] if CAL else 1.0


def observations() -> list[Obs]:
    out = []
    for k, det in enumerate(tracks):
        for (x1, y1, x2, y2), tid in zip(det.xyxy, det.tracker_id, strict=True):
            fx, fy = float(x1 + x2) / 2, float(y2)
            court = CAL.to_court(fx * SX, fy * SY) if CAL else None
            out.append(Obs(k, int(tid), (fx, fy), float(y2 - y1), court))
    return out


root = stitch(observations(), fps, team_of)
n_before, n_after = len(root), len(set(root.values()))
for det in tracks:
    if len(det):
        det.tracker_id = np.array([root.get(int(t), int(t)) for t in det.tracker_id], dtype=int)
team_of = chain_teams(root, team_of)
print(f"track joining: {n_before} tracks -> {n_after} players")

# ---------------- shot events ----------------


@dataclass
class Shot:
    start: int
    end: int = -1
    made: bool | None = None
    shooter: int | None = None
    foot: tuple[float, float] | None = None  # shooter's feet (box bottom-centre) when last holding
    reasons: list[str] = field(default_factory=list)


def rel(i: int) -> tuple[float, float, float] | None:
    """Ball position relative to rim: (dx, dy) in rim widths; positive dy is below the rim top."""
    if np.isnan(rim[i, 0]) or np.isnan(ball[i, 0]):
        return None
    w = rim[i, 2] - rim[i, 0]
    cx = (rim[i, 0] + rim[i, 2]) / 2
    return (ball[i, 0] - cx) / w, (ball[i, 1] - rim[i, 1]) / w, w


# What the possession logic sees per analysed frame (kleioly_vision.possession).
pframes = [
    Frame(
        None if np.isnan(ball[i, 0]) else (float(ball[i, 0]), float(ball[i, 1])),
        [
            Player(int(tid), tuple(map(float, box)))  # type: ignore[arg-type]
            for box, tid in zip(tracks[i].xyxy, tracks[i].tracker_id, strict=True)
        ],
    )
    for i in range(N)
]


# Control spells (teams added after the team split): a ball flying past someone is not control.
spells0 = controls(pframes, fps, {})


def last_control(i: int, within_s: float = 2.5) -> tuple[int, tuple[float, float]] | None:
    """Who last controlled the ball up to frame i (within within_s), and their feet then."""
    for c in reversed(spells0):
        if c.start <= i and c.end >= i - within_s * fps:
            x1, _, x2, y2 = c.end_box
            return c.tid, ((x1 + x2) / 2, y2)
        if c.end < i - within_s * fps:
            break
    return None


shots: list[Shot] = []
i, cooldown = 0, int(1.0 * fps)
while i < N:
    r = rel(i)
    if r and r[1] < -0.3 and abs(r[0]) < 2.5:  # ball above the rim, near it horizontally
        s = Shot(start=i)
        # Shooter: last player in control within 2.5 s before the ball went up.
        h = last_control(i)
        if h is not None:
            s.shooter, s.foot = h
        if s.shooter is None:
            s.reasons.append("shooter_not_seen")
        # Resolve within 3 s: a make is a downward pass through the rim's horizontal span.
        above_inside, last_above = False, i
        for j in range(i, min(N, i + int(3 * fps))):
            rj = rel(j)
            if rj is None:
                continue
            dx, dy, _ = rj
            if dy < 0 and abs(dx) < 0.6:
                above_inside, last_above = True, j
            if above_inside and dy > 0.6 and abs(dx) < 0.8 and j - last_above <= int(0.6 * fps):
                s.made, s.end = True, j
                break
            if abs(dx) > 3.0 or (dy > 2.0 and not (above_inside and abs(dx) < 0.8)):
                s.made, s.end = False, j
                break
        if s.made is None:
            s.made, s.end = False, min(N - 1, i + int(3 * fps))
            s.reasons.append("outcome_unresolved")
        shots.append(s)
        i = s.end + cooldown
        continue
    i += 1

# ---------------- events in the KLEIOLY schema ----------------
game_id, session_id = uuid.uuid4(), uuid.uuid4()
t0 = datetime(2026, 12, 14, tzinfo=UTC)  # nominal video start; capture_ts = t0 + video time
participants: dict[int, uuid.UUID] = {}
events: list[tuple[int, dict]] = []  # (analysed frame, event) to order by time
shot_ids = [uuid.uuid4() for _ in shots]
MODEL_VERSIONS = {
    "detector": "rfdetr-medium-coco",
    "rim": "owlv2-base-zero-shot",
    "tracker": "iou-hungarian-0.1",
    "shot_logic": "image-space-0.1",
    **({"court": "homography-dlt-0.1"} if CAL else {}),
}


def pid_of(tid: int | None) -> uuid.UUID | None:
    return participants.setdefault(tid, uuid.uuid4()) if tid is not None else None


def common(k: int, k_end: int) -> dict:
    """Fields every auto event shares; k and k_end are analysed-frame indices."""
    return {
        "game_id": str(game_id),
        "seq": 0,  # set once all events are in time order
        "game_time": {"period": 1, "clock_ms": 0},
        "wall_time": {
            "capture_ts": (t0 + timedelta(seconds=frames[k]["t"])).isoformat(),
            "session_id": str(session_id),
            "frame_index": frames[k]["frame"],
        },
        "source": "auto",
        "status": "needs_review",
        "actor": {"kind": "model", "id": "demo-baseline-0.1"},
        "rule_set": {"id": RULES.id, "version": RULES.version},
        "identity_regime": REGIME,
        "certification": "uncertified",
        "video_ref": {"segment_seq_range": [frames[k]["frame"], frames[k_end]["frame"]]},
    }


for n, s in enumerate(shots):
    pid = pid_of(s.shooter)
    reasons = ["occluded_release"] if "shooter_not_seen" in s.reasons else []
    outcome: dict[str, object] = {"made": s.made, "tracker_id": s.shooter}
    court_xy, conf = None, {"overall": 0.5}
    if CAL and s.foot:
        # Detections are in source pixels; the calibration frame may be a different size.
        fx = s.foot[0] * CAL.image_size[0] / data["width"]
        fy = s.foot[1] * CAL.image_size[1] / data["height"]
        loc = locate_shot(CAL, (fx, fy), RULES)
        if abs(loc.x_m) <= 16 and abs(loc.y_m) <= 9:
            court_xy = {"x_m": loc.x_m, "y_m": loc.y_m, "sigma_m": loc.sigma_m}
            p3 = loc.zone.p_long_range
            outcome |= {"points_value": 3 if p3 >= 0.5 else 2, "p_three": round(p3, 4)}
            conf["location"] = round(max(p3, 1 - p3), 4)
            if loc.zone.needs_review:
                reasons.append("foot_on_line")
    ev = Event.model_validate(
        {
            **common(s.start, s.end),
            "event_id": str(shot_ids[n]),
            "event_type": "shot_attempt",
            "outcome": outcome,
            "court_xy": court_xy,
            "team_side": team_of.get(s.shooter) if s.shooter is not None else None,
            "participant_id": str(pid) if pid else None,
            "confidence": conf,
            "model_versions": MODEL_VERSIONS,
            "review_reasons": [*reasons, "unbound_identity"],
        }
    )
    events.append((s.start, ev.to_json_dict()))

# ---------------- possession: rebounds, assists, turnovers, steals ----------------
spells = controls(pframes, fps, team_of)
refs = [
    ShotRef(str(shot_ids[n]), s.start, s.end, bool(s.made), s.shooter, team_of.get(s.shooter or -1))
    for n, s in enumerate(shots)
]
pevents = derive(spells, refs, fps)
ROLE = {"rebound": "rebounded_from", "assist": "shooter", "turnover": "stealer"}
for pe in pevents:
    outcome = {"tracker_id": pe.tid}
    if pe.shot_key:
        outcome["shot_event_id"] = pe.shot_key
    if pe.kind == "rebound":
        outcome["offensive"] = pe.offensive
    other = pid_of(pe.other_tid)
    related = (
        [{"participant_id": str(other), "role": ROLE[pe.kind]}] if other and pe.kind in ROLE else []
    )
    ev = Event.model_validate(
        {
            **common(pe.frame, pe.frame),
            "event_id": str(uuid.uuid4()),
            "event_type": pe.kind,
            "outcome": outcome,
            "team_side": pe.team,
            "participant_id": str(pid_of(pe.tid)),
            "related": related,
            "confidence": {"overall": 0.4},
            "model_versions": {**MODEL_VERSIONS, "possession": "control-spells-0.1"},
            "review_reasons": [*pe.reasons, "unbound_identity"],
        }
    )
    events.append((pe.frame, ev.to_json_dict()))
events.sort(key=lambda fe: fe[0])
for n, (_, e) in enumerate(events):
    e["seq"] = n
counts = {
    k: sum(pe.kind == k for pe in pevents) for k in ("rebound", "assist", "turnover", "steal")
}
print(
    f"possession: {len(spells)} control spells, "
    + ", ".join(f"{v} {k}s" for k, v in counts.items())
)
# ---------------- movement per player (calibrated fixed camera only) ----------------
players_out: dict[str, dict] = {}
if CAL:
    moves = movement(observations(), fps, {}, RULES.court.length_m.value, RULES.court.width_m.value)
    for pid, mv in sorted(moves.items(), key=lambda kv: -kv[1].distance_m):
        if mv.seconds_on_court < 10:  # too little to say anything
            continue
        players_out[str(pid)] = {
            "tracker_id": pid,
            "team_side": team_of.get(pid),
            "seconds_on_court": round(mv.seconds_on_court, 1),
            "distance_m": round(mv.distance_m, 1),
            "avg_speed_mps": round(mv.avg_speed_mps, 2),
            "peak_speed_mps": round(mv.peak_speed_mps, 2),
            "sprints": mv.sprints,
            "glitches": mv.glitches,
            "heatmap_s": [[round(v, 1) for v in row] for row in mv.heatmap],
        }
    print(f"movement: {len(players_out)} players with 10 s or more on court")

with open(OUT_EVENTS, "w") as _fh:
    json.dump(
        {
            "video_start": t0.isoformat(),
            "shots": [s.__dict__ for s in shots],
            "events": [e for _, e in events],
            **(
                {
                    "players": players_out,
                    "players_note": "tracked players (P = track after joining), not confirmed "
                    "identities; movement from a calibrated fixed camera; auto, unreviewed",
                }
                if players_out
                else {}
            ),
        },
        _fh,
        indent=1,
    )

# ---------------- render ----------------
_names: dict[int, int] = {}


def disp(tid: int) -> int:
    """Sequential label per track. Tracks restart at camera cuts: no re-identification yet."""
    return _names.setdefault(tid, len(_names) + 1)


cap = cv2.VideoCapture(SRC)
W0, H0 = data["width"], data["height"]
scale = 720 / W0
size = (720, int(H0 * scale) // 2 * 2)
vw = cv2.VideoWriter(OUT_VIDEO, cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
palette = sv.ColorPalette.DEFAULT
trail: list[tuple[int, int]] = []
banner_until, banner = -1, ""
idx = k = 0
made = att = 0
while True:
    ok, img = cap.read()
    if not ok:
        break
    if idx % data["step"]:
        idx += 1
        continue
    for s in shots:
        if s.end == k:
            att += 1
            made += int(bool(s.made))
            banner = f"SHOT {'MADE' if s.made else 'MISSED'}" + (
                "" if s.shooter is not None else " (shooter unclear)"
            )
            banner_until = k + int(2 * fps)
    for pe in pevents:
        if pe.frame == k:
            off = (
                {True: " (OFF)", False: " (DEF)"}.get(pe.offensive, "")
                if pe.kind == "rebound"
                else ""
            )
            banner = f"{pe.kind.upper()}{off} P{disp(pe.tid)}"
            banner_until = k + int(1.5 * fps)
    shooting = {
        s.shooter for s in shots if s.shooter is not None and s.start - int(1.2 * fps) <= k <= s.end
    }
    for (x1, y1, x2, y2), tid in zip(tracks[k].xyxy, tracks[k].tracker_id, strict=True):
        c = (200, 200, 200)
        th = 2
        if int(tid) in shooting:
            c, th = (60, 220, 60), 8
            cv2.putText(
                img, "SHOOTER", (int(x1), int(y1) - 50), cv2.FONT_HERSHEY_SIMPLEX, 1.4, c, 4
            )
        cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), c, th)
    if not np.isnan(rim[k, 0]):
        x1, y1, x2, y2 = rim[k].astype(int)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 255), 3)
        cv2.putText(
            img, "RIM", (x1, max(30, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 3
        )
    if not np.isnan(ball[k, 0]):
        trail.append((int(ball[k, 0]), int(ball[k, 1])))
    trail = trail[-15:]
    for a, b in itertools.pairwise(trail):
        cv2.line(img, a, b, (0, 140, 255), 4)
    if trail and not np.isnan(ball[k, 0]):
        cv2.circle(img, trail[-1], 22, (0, 140, 255), 4)
    img = cv2.resize(img, size)
    cv2.rectangle(img, (0, 0), (size[0], 70), (20, 20, 20), -1)
    pct = f"{100 * made / att:.0f}%" if att else "-"
    cv2.putText(
        img,
        f"SHOTS {att}   MADE {made}   FG {pct}",
        (14, 48),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.2,
        (255, 255, 255),
        3,
    )
    cv2.putText(
        img,
        "KLEIOLY demo - auto, uncertified",
        (14, size[1] - 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2,
    )
    if k <= banner_until:
        col = (
            (60, 200, 60)
            if "MADE" in banner
            else (60, 60, 230)
            if "SHOT" in banner
            else (200, 120, 30)
        )
        cv2.rectangle(img, (0, 80), (size[0], 140), col, -1)
        cv2.putText(img, banner, (14, 122), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 3)
    vw.write(img)
    idx += 1
    k += 1
vw.release()
rim_cov, ball_cov = np.mean(~np.isnan(rim[:, 0])), np.mean(~np.isnan(ball[:, 0]))
print(f"frames={N} rim_coverage={rim_cov:.2f} ball_coverage={ball_cov:.2f}")
for s in shots:
    who = f"P{disp(s.shooter)}" if s.shooter is not None else "unclear"
    t_a, t_b = frames[s.start]["t"], frames[s.end]["t"]
    print(f"shot t={t_a:.1f}s->{t_b:.1f}s made={s.made} shooter={who} {s.reasons}")
