# ADR-0012: CVAT for spatial annotation; the review UI becomes the event-labelling tool

- Status: Proposed · Date: 2026-11-18

## Context
One annotator. Labels: boxes, track IDs, keypoints, ball/rim, number attributes, events with time and attribution.

## Options
1. CVAT (MIT): strong video tracks, interpolation, SAM 2 assist, model-assisted pre-labels.
2. Label Studio (Apache): flexible UI, good for time-series/events, weaker dense video tracking.
3. Both.

## Decision
CVAT only, self-hosted, with frame-range tags for events in Phases 0–1. From Phase 2, our own post-game review UI
records event labels (corrections are labels), so we never maintain two labelling tools.

## Consequences
Event labelling in CVAT is clunkier for Phase 1. Acceptable for the volumes in doc 07.
