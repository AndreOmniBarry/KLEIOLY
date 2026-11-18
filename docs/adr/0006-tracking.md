# ADR-0006: Online tracking-by-detection + offline global stitching

- Status: Proposed · Date: 2026-11-18

## Context
Identity continuity is risk #1. Live mode needs low latency; post-game can afford global optimisation.

## Options
1. Online tracker only (ByteTrack/BoT-SORT/OC-SORT, MIT).
2. End-to-end learned tracker (MOTIP, Apache), which is heavier and data-hungry.
3. Segmentation tracking (SAM 2 / SAMURAI, Apache), which is accurate but too slow for 10+ objects at 60 fps live.
4. Online (1) + offline global tracklet stitching (team-constrained min-cost assignment using re-ID, number votes,
   court continuity).

## Decision
Option 4, with our own implementation written from the MIT references (no boxmot: AGPL). MOTIP is a harness
challenger for the offline pass. SAM 2 is used for annotation propagation only.

## Consequences
Live attribution may change post-game; changes are emitted as `supersedes` events and highlighted to the coach.
We measure live and post-game separately (certification `mode` axis).
