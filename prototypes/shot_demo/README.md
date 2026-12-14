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
- **Local CPU:** about 25× slower than real time.

```bash
pip install torch -r requirements.txt -e ../../packages/kleioly_schema
python detect.py VIDEO dets.json && python analyze.py dets.json VIDEO out.mp4 events.json
```

## Assumptions and limits
- Handheld or edited footage, so there is no court homography and no 2/3-point decision (doc 00 §3 court questions are still open).
- No re-identification: track ids restart at camera cuts. No jersey-number reading. No face or skin-tone signal is used.
- Pretrained COCO and OWLv2 weights only. Nothing has been fine-tuned yet.

## First spot check (not an accuracy claim)
This is a manual frame-by-frame check on one 49 s highlight clip (owner's relative's footage, shared for this demo).
It is **demo-only, never training or test data, and never committed**.
- 9 of 10 attempts found. The miss is a shot where the camera pans away before the rim.
- Outcome correct on 9 of 9.
- Shooter plausible on 7 of 9: one tip-in is credited to the first shooter, and one is ambiguous at a cut.

The clip has no misses, so miss detection is untested. Accuracy claims come only from the evaluation harness on
the frozen test set (CLAUDE.md).
