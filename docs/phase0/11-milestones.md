# 11 · Milestones and first-demo-game proposal

Milestones have **exit criteria**, not dates. Duration estimates assume one owner at about 25–30 h/week on
KLEIOLY with me doing the engineering, the working assumptions in doc 00, and no paid annotators. They are
ranges, revised at every milestone exit.

## M0: Phase 0 approval (this package)
**Exit:** owner approves or amends docs 00–11 and the ADRs; Q1–Q11 answered; counsel engaged for consent templates.

## M0.5: Data foundations (≈ 3–5 weeks, overlaps with M1)
- Provenance and consent registry; DPIA drafted; counsel-reviewed consent forms.
- CVAT self-hosted with SAM 2 assist; DVC + MLflow; empty evaluation harness with the matching and bootstrap code
  and its unit tests.
- **Record 4–6 self-recorded adult sessions (path B)**, across ≥ 2 venues and ≥ 2 identity regimes.
- Measure real annotation unit times on 2 sessions and update doc 07 §2.6.
**Exit:** first versioned dataset (v0) with provenance for every file; annotation times measured; partner pitch sent
to ≥ 5 prospects.

## M1: Capture, calibration and streaming spike (≈ 5–8 weeks)
- iOS capture app: setup wizard (uplink test, mounting guidance, court calibration via keypoints → homography),
  4K60 capture → 1080p60 main + detail crops, encrypted ring buffer, SRT, resumable backfill.
- Ingest + segmenter in the cloud; gap detection and splice.
- **Soak tests:** 2.5 h thermal/battery on 2 iPhone models; network-chaos test (drop for 10 min, resume).
**Exit:** 3 real sessions streamed with **zero lost segments** (verified by seq# and hash); measured
glass-to-ingest latency; thermal behaviour documented; calibration reprojection error ≤ 0.15 m median on the
annotated frames.

## M2: Perception v0 + identity (≈ 8–12 weeks)
- Fine-tuned detector (players, refs, ball, rim), online tracker, team clustering + garment-presence head,
  DINOv2 re-ID, post-game stitching, jersey reader (numbered), binding UI (minimal web).
- First labelled MVD subset (shots + identity clips).
**Exit:** component metrics with CIs on the validation split: detection mAP, HOTA/IDF1 per regime, number tracklet
accuracy; a frozen test set v1 created from ≥ 3 unseen venues (≥ 6 by first certification).

## M3: Shots, free throws and the first demo game (≈ 6–10 weeks)
- Event engine v0 (FIBA + NCAA rule-sets), shot attempt/outcome/location/shooter, free throws, ball model.
- Post-game box score (shots, FTs, points) + shot chart + clip-linked review UI.
- Evaluation report per event type with CIs, per regime.
**Exit = FIRST DEMO GAME (see below).**

## M4: Bench live + rebounds, substitutions, fouls (Phase 2)
Live bench PWA with review queue, rebounds, substitutions, foul occurrence, assists/turnovers as Provisional,
shadow-mode infrastructure, first pilot partner running regularly.
**Exit:** 5 shadow games pass gates for at least shots/FTs in one combination → first **Certified** combination
(expected: `ref_iphone_single × indoor_uniform_led × fiba × numbered × {shot_outcome, free_throw}`).

## M5+: Phase 3 (analytics, query DSL + NL layer, ranking, exports, Passport); Android capture; Phase 4 (televised, dual camera, wearables, league features).

## First demo game: proposal

**What it is:** one full real game (or 2 × 20 min scrimmage) recorded at a venue **not used in training**, with
consented adult players, processed **post-game**. Delivered: shot chart, shots/FTs/points box score per
participant, clip-linked review, and an honest per-event accuracy table (with CIs) against an independent
human-labelled ground truth for that game. Stats outside the certified scope are shown as human-confirmed or
provisional, exactly as the product will show them.

**What it is not:** live, all event types, or certified. A single game cannot certify anything (doc 08 §3).

**Realistic timeline:** M0.5 + M1 + M2 + M3 with overlap gives **about 5–7 months from Phase 0 approval**,
assuming self-recorded sessions start in month 1. The main schedule driver is labelled data, not code. A
**faster "technical demo" at about 3 months** is possible (post-game shot chart + makes/misses + team-level
points, identity via manual binding only, numbered games only) if you prefer to show partners something early.
That is my recommendation, because it supports the partnership pitch while the full M3 matures.
