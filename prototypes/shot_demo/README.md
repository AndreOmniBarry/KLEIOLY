# Shot demo prototype (Phase 1, uncertified)

From a basketball video, this produces an annotated MP4 (players, ball, rim, shot made/missed, shooter
highlight, running count) and KLEIOLY `Event` records (`source: auto`, `status: needs_review`,
`certification: uncertified`).

This is a prototype. It is outside the uv workspace and outside the mypy/coverage gates, and it is not the production pipeline.

## Pipeline
1. `detect.py`:
   - RF-DETR Medium (COCO person and sports ball) on every frame at about 30 fps.
   - OWLv2 zero-shot "basketball hoop/rim" on every 10th frame.
2. `analyze.py`: rim track (keyframe interpolation), ball track (gated, with a static-logo filter), IoU +
   Hungarian player tracker, then image-space shot logic:
   - **Attempt:** ball above the rim.
   - **Made:** downward pass through the rim span.
   - **Miss:** ball exits, or the outcome stays unresolved.
   - **Shooter:** the last ball holder in the preceding 2.5 s.

## Run
- **Free GPU (recommended):** open `colab_shot_demo.ipynb` in Google Colab, select a T4 GPU, and Run all.
- **Local CPU:** works, but slow (several times longer than the video).

`detect.py` saves progress in chunks (`OUT.parts/`, or `--work DIR`) and resumes if re-run after a
stop. In Colab, keep the video and chunks on Google Drive so a disconnect loses nothing. Speed-ups:
- `--fps 15` (default) analyses every 2nd frame of a 30 fps video. The ball thresholds in `analyze.py`
  scale with the rate.
- The rim is re-found every 2 s (`--rim-every-s`), or at once when the camera moves (corner-point
  tracking), instead of 3 times a second. On a tripod that cuts the rim model, the slowest part, by
  about 6x.
- On a GPU: batches of frames (`--batch 8`), half precision, and RF-DETR's compiled predictor when
  the installed PyTorch supports it (it falls back otherwise).

```bash
pip install torch -r requirements.txt -e ../../packages/kleioly_schema -e ../../packages/kleioly_vision
python detect.py VIDEO dets.json            # resumable; --fps 15 --batch 8
python analyze.py dets.json VIDEO out.mp4 events.json --regime colour_only --teams "white tops|black tops"
# fixed camera only: add --calibration court-calibration.json (from apps/calibrate-web)
# check and fix the shots first: apps/review-web -> events-reviewed.json
python -m kleioly_report events.json report.html   # also: pip install -e ../../packages/kleioly_report
```

`--regime` and `--teams` are optional: the identity regime, and the team looks as "A|B". The older
positional form (`... events.json colour_only "white|black"`) still works.
`--calibration` adds each shot's court position and a 2-or-3 estimate from the shooter's feet, and
the report then shows points. `--rules` overrides the calibration's rule set.
Team split (`kleioly_vision.split_teams`) clusters kit colour from the torso band for `numbered`,
`colour_only` and `pinnies`. It refuses `shirts_skins`, which needs a garment-presence model and never
uses skin tone, and `mixed`, which needs play direction. Players it can't place stay unassigned.

Possession (`kleioly_vision.possession`) turns who holds the ball into control spells, ignoring a
ball that only flies past someone, and derives rebounds (offensive or defensive), assists,
turnovers and steals as `needs_review` events. The shooter is now the last player in control.
Turnovers, steals and assists need teams, so `mixed` and `shirts_skins` games get only rebounds.
The time limits (pass up to 1.5 s, shot within 3 s of the catch, steal within 1 s) are heuristics
to tune on reviewed games. The review page checks shots only for now.

## Assumptions and limits
- Handheld or edited footage cannot be calibrated, so it gets no 2/3-point decision. A fixed camera can be (apps/calibrate-web). The court questions in doc 00 §3 are still open, so the key and free-throw sizes are unverified.
- Shot position uses the shooter's feet at the last frame they held the ball, not the release frame. Jump shots and hidden feet make it less reliable.
- No re-identification: track ids restart at camera cuts, which can fake a pass (flagged `id_switch_risk` on assists). No jersey-number reading. No face or skin-tone signal is used.
- Pretrained COCO and OWLv2 weights only. Nothing has been fine-tuned yet.

## First spot check (not an accuracy claim)
This is a manual frame-by-frame check on one 49 s highlight clip (owner's relative's footage, shared for this demo).
It is **demo-only, never training or test data, and never committed**.
- 9 of 10 attempts found. The miss is a shot where the camera pans away before the rim.
- Outcome correct on 9 of 9.
- Shooter plausible on 7 of 9: one tip-in is credited to the first shooter, and one is ambiguous at a cut.

The clip has no misses, so miss detection is untested. Accuracy claims come only from the evaluation harness on
the frozen test set (CLAUDE.md).
