# ADR-0008: Jersey numbers: legibility gate + PARSeq + tracklet Bayesian voting (own implementation)

- Status: Proposed · Date: 2026-11-18

## Context
Koshkina & Elder (2024) reach 91.4% (hockey) and 87.4% (SoccerNet tracklets) with legibility classification →
pose-guided crop → PARSeq → aggregation. Their code is CC BY-NC 3.0.

## Options
1. Use their repo (non-commercial, blocked).
2. Re-implement the method from the paper with PARSeq (Apache) fine-tuned on our crops.
3. A general VLM per crop, which is slow and costly with weak calibration.

## Decision
Option 2. Number posterior per tracklet = Bayesian update over digits with per-read calibrated confidences,
constrained by the game's roster when it is known. Reads from the 4K detail channel only.

## Consequences
Needs about 3,000 labelled tracklets (doc 07). The number reader is disabled in unnumbered regimes and in the
no-detail setup.
