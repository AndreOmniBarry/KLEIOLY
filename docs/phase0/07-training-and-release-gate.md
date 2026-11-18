# 07 · Training and Release Gate

> No model, rule change or pipeline version reaches any user until it has been trained, validated against
> thresholds fixed in advance, and shadow-tested on live games against human-confirmed ground truth.

Scope: every **release unit**: a model (detector, tracker, re-ID, number reader, ball, pose, calibration,
audio), a rule-set version, an event-engine version, or a pipeline configuration. Composite releases are gated
end to end on event metrics, not only on component metrics.

## 1. Data acquisition targets

### 1.1 Diversity factors (each recorded as session metadata)

| Factor | Levels |
|---|---|
| Lighting | LED uniform · fluorescent/flicker · sodium/warm · daylight/windows · outdoor day · outdoor floodlit |
| Court colour | Light wood · dark/painted · multi-colour/logo-heavy · outdoor concrete/acrylic |
| Kit contrast / identity regime | numbered high-contrast · numbered low-contrast (for example white vs light grey) · colour_only · pinnies · shirts_skins |
| Camera | Height bands 2–3 m / 3–5 m / > 5 m · distance from sideline · phone model (≥ 3 iPhone generations; Android from M4) |
| Crowd | Empty/practice · moderate · dense/standing near sideline |
| Level | Youth/grassroots · high school/academy · college/semi-pro · pro (as available) |
| Rule-set | FIBA · NCAA · NBA · FIBA 3x3 |

### 1.2 Hour targets (first certification cycle, reference setup)

A full-factorial design is impossible. The design uses **coverage targets**: every level of every factor
appears in training with the minimum hours below, and the frozen test set covers each level that we intend to
certify with at least 2 unseen venues.

| Condition level | Min training hours | Min frozen-test venues |
|---|---|---|
| Each lighting class to be certified | 6 h | 2 |
| Each court colour class | 6 h | 2 |
| Each identity regime | 8 h (colour_only, pinnies, shirts_skins each) | 2 |
| Each camera height band | 6 h | 2 |
| Each phone model | 3 h | 1 |
| Outdoor | 6 h | 2 |
| **Total first cycle** | **≈ 60–80 h of consented video** (≈ 40–55 sessions) from ≥ 12 venues | ≥ 6 venues never seen in training |

### 1.3 Minimum viable dataset per task / event type

"Train" counts are labelled examples from training venues. "Test" is the frozen held-out set (unseen venues).
Test counts derive from the certification sample-size table (doc 08 §3).

| Task / event | Train | Frozen test (per certified slice) | Notes |
|---|---|---|---|
| Player/referee detection | 6,000 frames, ≥ 12 venues | 1,500 frames, ≥ 4 venues | Pre-labelled; corrected |
| Ball + rim detection | 10,000 frames (≥ 30% hard: blur/occlusion/held) | 2,000 frames | |
| Court keypoints | 1,500 real frames from ≥ 15 venues + 20k synthetic | 300 frames, ≥ 5 venues | |
| Tracking / identity | 60 clips × 2 min dense tracks (2 h) | 20 clips × 2 min | Includes all regimes |
| Jersey numbers | 3,000 tracklets (≈ 20k legible crops) | 800 tracklets | Numbered regime only |
| Shot attempt + outcome + shooter | 3,000 attempts | ≥ 500 attempts | ≈ 4–6 games per slice |
| Rebound (+ O/D) | 1,500 | ≥ 400 | |
| Assist | 700 | ≥ 300 | Judgment label; adjudicated |
| Turnover (by type) | 600 | ≥ 300 | |
| Steal | 300 | ≥ 400 (≈ 50+ games) | Rare: test set builds over a season |
| Block | 200 | ≥ 400 (≈ 60+ games) | Rare |
| Foul (occurrence, from whistle + stoppage) | 600 | ≥ 300 | Attribution is human-led initially |
| Free throw (attempt, outcome, shooter) | 800 | ≥ 300 | Structured; early certification candidate |
| Substitution | 400 | ≥ 200 | |

## 2. Annotation

### 2.1 Tooling (ADR-0012)
**CVAT** (MIT, self-hosted) for all spatial labels: boxes, tracks with IDs, keypoints, ball and rim,
jersey-number attributes on tracks, and frame-range tags for events with attributes (type, outcome,
participant track id, related tracks). Reasons: first-class video tracks with interpolation, SAM 2 integration
for propagation, auto-annotation via model serving (Nuclio/agents) for pre-labels, and solid export formats.
Label Studio (Apache) was evaluated: it is good at time-series and event timelines, weaker at dense video
tracking. One tool means fewer moving parts. From Phase 2, the bench and post-game review UI **becomes** the
event-labelling tool (corrections are labels), and CVAT remains for spatial labels.

### 2.2 Guidelines
Written per label type in `docs/annotation/` (Phase 1) with visual examples and edge cases. Key rules:
- Event time = the frame of release (shots), first control (rebounds, steals), contact (blocks), whistle onset
  (fouls). Location = the shooter's feet at release (court frame, via homography from foot keypoints).
- 3PT ambiguity: if any part of either foot is within 10 cm of the line at release, label `foot_on_line` and
  record the official call if known.
- Assist: per the rule-set's statistician manual (FIBA/NCAA/NBA guidance differ); label the rule-set used.
- Identity: track ids persist through occlusion when the annotator is certain; otherwise split and mark the
  `uncertain_link` attribute (these become stitcher test cases).

### 2.3 Agreement (IAA) targets

| Label | Metric | Target |
|---|---|---|
| Boxes | Mean IoU between annotators | ≥ 0.85 |
| Tracks | IDF1 between annotators | ≥ 0.95 |
| Jersey numbers (legible) | Exact match | ≥ 0.98 |
| Court keypoints | Mean reprojection difference | ≤ 0.15 m |
| Event type | Cohen's κ | ≥ 0.85 |
| Event time | \|Δt\| ≤ 0.3 s | ≥ 90% |
| Attribution (actor) | Agreement | ≥ 0.97 |
| Assist (judgment) | Cohen's κ | ≥ 0.70, reported as the human ceiling |

With one annotator: (a) intra-annotator agreement: 5% of items re-labelled blind after ≥ 2 weeks; (b) the
**frozen test set is double-annotated** (second annotator: paid, under a DPA, or the partner's statistician)
and adjudicated. Measured human agreement is the ceiling against which model thresholds are judged.

### 2.4 QA sampling
Every batch: random 5% audit plus 100% of items where the model and annotator disagree strongly. A batch is
rejected and re-done if its audit error rate exceeds 3%.

### 2.5 Model-assisted pre-labelling
Pre-labels from the current best models: detector boxes, tracker IDs, SAM 2 propagated masks/boxes between
keyframes, number reads, event candidates. The annotator **corrects**; the UI orders work by model uncertainty
(active learning). Measured correction-vs-draw time is tracked per batch.

### 2.6 Effort and cost estimate (to be re-measured in M0.5 on 2 real sessions)

| Work | Unit time (with pre-labels) | Quantity (first MVD) | Hours |
|---|---|---|---|
| Detection frames | 45 s/frame | 7,500 | ≈ 95 |
| Ball/rim frames | 20 s/frame | 12,000 | ≈ 65 |
| Court keypoints (real) | 60 s/frame | 1,800 | ≈ 30 |
| Dense tracks | 1.5 h per 2-min clip | 80 clips | ≈ 120 |
| Jersey tracklets | 6 s/tracklet | 3,800 | ≈ 6 |
| Event logging with attribution | ≈ 3 h per game | 40 train + 25 test games | ≈ 195 |
| Test-set second annotation + adjudication | +60% of test effort | | ≈ 90 |
| **Total** | | | **≈ 600 h** |

At 15 h/week from one person, that is about **40 weeks**. That is the critical-path problem. Options: (1)
paid annotators under a DPA covered by the consent scope (about $5–10/h through vetted vendors, so roughly
$2–5k for the bulk work), with the owner doing guidelines, QA and adjudication; (2) narrow the first
certification target (shots + free throws + rebounds in numbered and colour_only, so about 250 h); (3) use bench
corrections from pilots as event labels. **Recommendation:** (2) + (3) by default, (1) when budget allows (Q4).

## 3. Training strategy

- **Foundation models, fine-tuned:** RF-DETR (DINOv2 backbone) for detection; DINOv2-S for re-ID and team
  features; RTMPose for pose; PARSeq for numbers; TrackNet-style ball model. Low learning rates, partially
  frozen backbones when data is small; full fine-tune once ≥ 10k frames.
- **Self-supervised pretraining** on unlabelled consented footage: continued DINOv2-style pretraining on player
  crops; temporal contrastive learning for re-ID (same track positives, same-frame different-player negatives).
- **Synthetic data** only where it closes a measured gap: court keypoints under rare camera poses, ball
  trajectories, lighting augmentation. Each synthetic source must show a measured gain on real validation data
  or it is removed.
- **Augmentation:** photometric (flicker, white balance, noise, compression), motion blur, scale jitter;
  kit-colour swaps (hue shifts on torso regions only, never skin regions) for team-classifier robustness.
- **Rare events (blocks, steals):** event detectors are framed as candidate generation (high recall) plus a
  verifier; focal loss / class-balanced sampling; hard-negative mining from near-miss clips; candidate thresholds
  tuned on validation for recall, with precision recovered by human review.
- **Calibration:** temperature scaling per model on the validation split; expected calibration error (ECE)
  reported. Review routing depends on confidences being calibrated.

## 4. Dataset discipline

- **DVC** (Apache) for dataset versions on object storage; **MLflow** (Apache, self-hosted) for experiments,
  metrics and artifacts. Every run logs: git SHA, dataset version hash, config, seed, environment lock (uv.lock +
  container digest), hardware.
- **Splits by game and venue, never by frame.** Train / validation are split by game within training venues.
  The **frozen test set** comes only from venues never seen in training or validation.
- **Frozen means frozen:** the test set is stored with write-once permissions; only the evaluation harness can
  read it, through a service account. Its metrics are logged, but no human looks at individual test items
  during development. Test-set results are computed at most once per release candidate. A new test set
  version (adding venues) is a versioned event with an ADR-style note, and prior results are re-computed for
  comparability.
- **Leakage checks** in CI: no game id, venue id, or near-duplicate frame (perceptual hash) appears in both
  training and test.
- **Consent-aware builds:** dataset builds join on ConsentRecord with scope `model_training`. Revocation means
  the next version excludes the data; a scheduled retrain picks it up.

## 5. Evaluation

**Event matching:** predicted and ground-truth events are matched per game by Hungarian assignment on
(same event type, |Δt| ≤ τ_type), with τ = 1.0 s for shots, rebounds and fouls, 1.5 s for assists and
turnovers, 0.5 s for free throws.

**Metrics per event type**, with **95% CIs from a game-level cluster bootstrap** (events within a game are
correlated, so naive binomial CIs are too narrow):
- Precision, recall, F1 (detection of the event).
- Outcome accuracy (made/missed, O/D rebound, turnover type) on matched events.
- Attribution accuracy: actor participant correct (and person correct when bound), reported per identity
  regime.
- Timing error: median and p90 of |Δt|.
- Location error: median and p90 of court-frame distance (m); 2PT/3PT classification accuracy excluding events
  flagged `foot_on_line`.
- Review load: share of events routed to review, and **precision of auto-confirmed events** (which matters most
  for trust).
- Calibration: ECE per confidence head.

**Slices:** lighting, court colour, venue, camera height band, phone model, identity regime, rule-set, level,
crowd, live vs post-game, and skin-tone group for the team/re-ID fairness audit (doc 04).

**Component metrics** (diagnostic, also gated): detection mAP@50:95 per class, HOTA/IDF1/ID switches per
minute, number tracklet accuracy, ball detection recall within 5 px, calibration reprojection error.

The harness lives in `eval/` and runs in CI on a small public-safe fixture set (smoke). Full runs happen on
release candidates against the frozen set.

## 6. Release gates

1. **Thresholds are fixed before training** in `eval/thresholds/<release-unit>.yaml`, committed and
   reviewed. They are only changed by a reviewed PR before the candidate's evaluation. Doc 08 has the
   certification thresholds.
2. **Candidate beats production on the frozen test set** on its primary metric per event type (paired
   cluster bootstrap, one-sided 95%).
3. **No regression in any slice.** A literal "no lower point estimate in any slice" would block every release,
   because small slices are noisy. Operational rule: a slice regresses if the paired bootstrap probability that
   the candidate is worse than production by more than δ (δ = 1 pp for rates, 0.1 m for location, 0.1 s for
   timing) exceeds 20%. Any regressing slice blocks release unless the owner signs a written waiver in the
   gate report, and no waiver is possible for slices that are currently Certified.
4. **Fairness gate:** team-assignment and re-ID error gaps between skin-tone groups ≤ 2 pp.
5. **Latency and cost gates:** p95 perception latency and GPU-seconds per game within doc 05 budgets.
6. **Shadow gate** (§7).
7. A gate report (HTML + JSON) is generated, attached to the ModelRelease, and linked from the model card.

## 7. Shadow mode

- The production pipeline and up to two candidates run on the same live segments. Candidate outputs are written
  to a separate `shadow_events` store and are **never** visible to users.
- Ground truth: human-confirmed events (bench confirmations plus post-game review). Because humans see
  production's events, there is an anchoring bias. Mitigation: for shadow evaluation, a sample of 3 games per
  cycle is fully re-labelled blind from video.
- Promotion requires ≥ 5 shadow games across ≥ 2 venues with no gate failures, and candidate auto-confirmed
  precision ≥ production's.
- Shadow runs on post-game batch compute where possible, which keeps costs down.

## 8. Model cards and rollback

- `docs/model-cards/<component>/<version>.md`: intended use, training data versions and provenance, license of
  weights and code, metrics per event type and slice with CIs, known failure modes (with clips from validation,
  not test), calibration, compute cost, and the gate report link.
- **One-command rollback:** `kleioly release rollback <component>` repoints the production alias to the previous
  ModelRelease (images and weights are immutable and kept). Events created by the rolled-back version remain
  in the log with their model_version, and post-game reprocessing can be triggered to supersede them.

## 9. Continuous improvement loop

```mermaid
flowchart LR
  LIVE[Live / post-game events] --> REV[Human confirm / correct]
  REV --> CQ[(Correction queue<br/>labelled, with clip + model version)]
  LIVE --> HM[Hard-example mining<br/>low confidence, disagreement, drift]
  HM --> ANN[Annotation in CVAT<br/>pre-labelled]
  CQ --> ANN
  ANN --> DS[Dataset version N+1<br/>consent-filtered]
  DS --> TR[Scheduled retrain<br/>monthly or on trigger]
  TR --> GATE[Release gates + shadow]
  GATE -->|pass| PROD[Production]
  GATE -->|fail| HM
```

- Every correction is logged as a labelled example (event, the clip, the wrong and right answer, and the model
  versions involved).
- Monthly scheduled retrain, or earlier when drift monitors fire (shift in confidence distribution or per-venue
  correction rate).
- Retrains go through the **same** gates. Nothing skips shadow mode.
