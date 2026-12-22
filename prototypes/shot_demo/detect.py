"""Stage 1: per-frame detections, resumable.

Players and ball come from RF-DETR (COCO person / sports ball). Hoop and rim come from OWLv2
zero-shot on keyframes. Uses a GPU when one is present (Colab/Kaggle), else CPU.

    python detect.py VIDEO OUT.json [--fps 15] [--batch 8] [--work DIR]

Progress is saved in chunks to WORK (default OUT.json.parts). If the run stops (a Colab session
times out, the laptop sleeps), run the same command again and it carries on from the last chunk.
Put WORK and the video on Google Drive in Colab so they survive a disconnect. When every frame is
done the chunks are merged into OUT.json and deleted (keep them with --keep-parts).
"""

from __future__ import annotations

import argparse
import contextlib
import glob
import json
import os
import shutil
import time
from collections.abc import Iterator
from typing import Any

import cv2
import numpy as np
import torch
from PIL import Image
from rfdetr import RFDETRMedium
from transformers import Owlv2ForObjectDetection, Owlv2Processor

PERSON, BALL = 1, 37  # COCO ids used by RF-DETR
QUERIES = [["basketball hoop", "basketball rim"]]
OWL_ID = "google/owlv2-base-patch16-ensemble"
PART_FORMAT = "kleioly-detect-part/1"


def _args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("--fps", type=float, default=15.0, help="frames per second to analyse (15)")
    ap.add_argument("--rim-hz", type=float, default=3.0, help="most rim checks per second (3)")
    ap.add_argument(
        "--rim-every-s", type=float, default=2.0, help="rim check at least this often, seconds (2)"
    )
    ap.add_argument("--batch", type=int, default=8, help="frames per GPU batch (8; CPU uses 1)")
    ap.add_argument("--chunk", type=int, default=300, help="frames per saved chunk (300)")
    ap.add_argument("--work", default=None, help="folder for chunks (default OUT.parts)")
    ap.add_argument("--no-fp16", action="store_true", help="full precision on the GPU")
    ap.add_argument("--keep-parts", action="store_true", help="keep chunks after merging")
    return ap.parse_args(argv)


def load_parts(work: str, meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Frames already saved for this video and settings, in order. Mismatched chunks are refused."""
    frames: list[dict[str, Any]] = []
    for path in sorted(glob.glob(os.path.join(work, "part_*.json"))):
        with open(path) as fh:
            part = json.load(fh)
        if part.get("format") != PART_FORMAT or part.get("meta") != meta:
            raise SystemExit(
                f"{path} was made from a different video or settings; delete {work} to start over"
            )
        frames.extend(part["frames"])
    return frames


def save_part(work: str, meta: dict[str, Any], frames: list[dict[str, Any]], first_k: int) -> None:
    """Write atomically, so a crash mid-write never leaves a broken chunk."""
    path = os.path.join(work, f"part_{first_k:07d}.json")
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump({"format": PART_FORMAT, "meta": meta, "frames": frames}, fh)
    os.replace(tmp, path)


class CameraMotion:
    """Has the camera moved since the last rim check? Corner points on a small grey copy are
    tracked from the last check; if fewer than half are still in place, it moved. Most points sit
    on still things (lines, stands, rim), so players running do not trip it; a pan or a knocked
    tripod does. Too few points counts as moved."""

    SIZE = (320, 180)

    def __init__(self, threshold_px: float = 2.0, max_err: float = 12.0) -> None:
        self.max_err = max_err  # LK patch mismatch above this means the point was not found
        self.ref: np.ndarray | None = None
        self.pts: np.ndarray | None = None
        self.threshold = threshold_px  # in pixels of the 320-wide copy (about 12 px at 1080p)

    def _small(self, img: np.ndarray) -> np.ndarray:
        small = cv2.resize(img, self.SIZE, interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)

    def moved(self, img: np.ndarray) -> bool:
        if self.ref is None or self.pts is None or len(self.pts) < 20:
            return True
        # Fine levels only: coarse levels average over whole regions, players included.
        nxt, ok, err = cv2.calcOpticalFlowPyrLK(
            self.ref, self._small(img), self.pts, None, winSize=(15, 15), maxLevel=1
        )
        shift = np.hypot(*(nxt - self.pts).reshape(-1, 2).T)
        stayed = (ok.ravel() == 1) & (shift <= self.threshold) & (err.ravel() < self.max_err)
        return bool(stayed.mean() < 0.5)

    def reset(self, img: np.ndarray) -> None:
        self.ref = self._small(img)
        self.pts = cv2.goodFeaturesToTrack(
            self.ref, maxCorners=300, qualityLevel=0.01, minDistance=6
        )


def sampled_frames(
    cap: cv2.VideoCapture, step: int, start_idx: int
) -> Iterator[tuple[int, np.ndarray]]:
    """(source frame index, RGB image) for every step-th frame from start_idx; others are skipped
    with grab(), which avoids the colour conversion of frames we do not use."""
    idx = 0
    while True:
        if idx < start_idx or idx % step:
            if not cap.grab():
                return
            idx += 1
            continue
        ok, f = cap.read()
        if not ok:
            return
        yield idx, cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
        idx += 1


class Detector:
    def __init__(self, device: str, fp16: bool, batch: int) -> None:
        self.device, self.fp16, self.batch = device, fp16 and device == "cuda", batch
        self.det = RFDETRMedium()
        self.fast: Any = None
        try:  # compiled snapshot for a fixed batch size: much faster, falls back if unsupported
            self.fast = self.det.inference(
                compile=True, batch_size=batch, dtype=torch.float16 if self.fp16 else torch.float32
            )
        except Exception as exc:
            print(f"optimised detector unavailable ({exc}); using the standard one", flush=True)
        self.proc = Owlv2Processor.from_pretrained(OWL_ID)
        self.owl = Owlv2ForObjectDetection.from_pretrained(OWL_ID).to(device).eval()

    def _amp(self) -> contextlib.AbstractContextManager[Any]:
        if self.fp16:
            return torch.autocast(device_type="cuda", dtype=torch.float16)
        return contextlib.nullcontext()

    def _predict(self, imgs: list[np.ndarray]) -> Any:
        if self.fast is not None:
            n = len(imgs)
            padded = imgs + [imgs[-1]] * (self.batch - n)  # compiled for a fixed batch size
            try:
                out = self.fast.predict(padded, threshold=0.25)
                return (out if isinstance(out, list) else [out])[:n]
            except Exception as exc:
                print(f"optimised detector failed ({exc}); using the standard one", flush=True)
                self.fast = None
        with torch.inference_mode():
            return self.det.predict(imgs, threshold=0.25)

    def players_and_ball(self, imgs: list[np.ndarray]) -> list[tuple[list[Any], list[Any]]]:
        out = self._predict(imgs)
        dets = out if isinstance(out, list) else [out]
        res = []
        for d in dets:
            persons, balls = [], []
            for box, cid, conf in zip(
                d.xyxy.tolist(), d.class_id.tolist(), d.confidence.tolist(), strict=True
            ):
                if cid == PERSON:
                    persons.append([*box, conf])
                elif cid == BALL:
                    balls.append([*box, conf])
            res.append((persons, balls))
        return res

    def hoops(self, img: np.ndarray) -> list[list[Any]]:
        pil = Image.fromarray(img)
        inp = self.proc(text=QUERIES, images=pil, return_tensors="pt").to(self.device)
        with torch.inference_mode(), self._amp():
            out = self.owl(**inp)
        s = max(pil.size)  # OWLv2 pads to a square
        r = self.proc.post_process_grounded_object_detection(
            out, threshold=0.1, target_sizes=torch.tensor([[s, s]], device=self.device)
        )[0]
        return [
            [*b.float().tolist(), float(c), QUERIES[0][int(lab)]]
            for b, c, lab in zip(r["boxes"], r["scores"], r["labels"], strict=True)
        ]


def _progress(k: int, k_run: int, secs: float, n_total: int, n_rim: int) -> None:
    rate = k_run / max(secs, 1e-6)
    left = f", about {(n_total - k) / rate / 60:.0f} min left" if n_total else ""
    pct = f" ({100 * k / n_total:.0f}%)" if n_total else ""
    print(f"{k} frames{pct}, {rate:.1f} frames/s{left}, rim checks {n_rim}", flush=True)


def merge(work: str, meta: dict[str, Any], out: str, keep: bool) -> int:
    """Join the chunks into one detections file; delete them unless asked to keep them."""
    frames = load_parts(work, meta)
    with open(out, "w") as fh:
        json.dump({**meta, "frames": frames}, fh)
    if not keep:
        shutil.rmtree(work)
    return len(frames)


def video_meta(cap: cv2.VideoCapture, a: argparse.Namespace) -> tuple[dict[str, Any], int, int]:
    """Settings saved with every chunk (a resume must match them), and the rim-check spacing."""
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, round(fps / a.fps))
    rim_min = max(1, round(fps / step / a.rim_hz))  # frames between rim checks, at least
    rim_max = max(rim_min, round(fps / step * a.rim_every_s))  # and at most
    meta = {
        "src_fps": fps,
        "step": step,
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0),
        "rim_hz": a.rim_hz,
        "rim_max_gap_s": rim_max * step / fps,
    }
    return meta, rim_min, rim_max


def main(argv: list[str] | None = None) -> None:
    a = _args(argv)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    batch = max(1, a.batch) if device == "cuda" else 1
    work = a.work or a.out + ".parts"
    os.makedirs(work, exist_ok=True)

    cap = cv2.VideoCapture(a.video)
    if not cap.isOpened():
        raise SystemExit(f"cannot open {a.video}")
    meta, rim_min, rim_max = video_meta(cap, a)
    fps, step, total = meta["src_fps"], meta["step"], meta["frame_count"]
    done = load_parts(work, meta)
    k = len(done)
    start_idx = done[-1]["frame"] + step if done else 0
    n_total = (total + step - 1) // step if total else 0
    if done:
        print(f"resuming: {k} of {n_total or '?'} frames already done", flush=True)

    det = Detector(device, not a.no_fp16, batch)
    print(f"{device}, analysing {fps / step:.1f} fps, batch {batch}", flush=True)
    pending: list[dict[str, Any]] = []
    first_k, t0, k0 = k, time.time(), k
    buf: list[tuple[int, np.ndarray]] = []
    motion, last_rim, n_rim = CameraMotion(), -(10**9), 0

    def flush_batch() -> None:
        nonlocal k, last_rim, n_rim
        found = det.players_and_ball([im for _, im in buf])
        for (idx, img), (persons, balls) in zip(buf, found, strict=True):
            gap = k - last_rim
            check = gap >= rim_max or (gap >= rim_min and motion.moved(img))
            hoops = None
            if check:
                hoops, last_rim, n_rim = det.hoops(img), k, n_rim + 1
                motion.reset(img)
            pending.append(
                {"frame": idx, "t": idx / fps, "persons": persons, "balls": balls, "hoops": hoops}
            )
            k += 1
        buf.clear()

    for item in sampled_frames(cap, step, start_idx):
        buf.append(item)
        if len(buf) >= batch:
            flush_batch()
        if len(pending) >= a.chunk:
            save_part(work, meta, pending, first_k)
            first_k += len(pending)
            pending = []
            _progress(k, k - k0, time.time() - t0, n_total, n_rim)
    if buf:
        flush_batch()
    if pending:
        save_part(work, meta, pending, first_k)
    cap.release()

    n = merge(work, meta, a.out, keep=a.keep_parts)
    print(f"done: {n} frames in {time.time() - t0:.0f}s on {device} -> {a.out}")


if __name__ == "__main__":
    main()
