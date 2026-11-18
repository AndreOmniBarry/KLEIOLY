# 08 · Certification model and thresholds

## 1. The combination key

`{camera_setup × venue_class × rule_set × identity_regime × event_type × mode}`

| Axis | Values (v1) |
|---|---|
| camera_setup | `ref_iphone_single` (reference: iPhone 15 Pro+ on a 3–5 m tripod, 4K detail channel on) · `iphone_single_nodetail` · `other_phone_single` · `dual_camera` (Phase 4) |
| venue_class | `indoor_uniform_led` · `indoor_other_artificial` · `indoor_daylight_mixed` · `outdoor_day` · `outdoor_floodlit` |
| rule_set | `fiba` · `ncaa_m` · `ncaa_w` · `nba` · `fiba_3x3` |
| identity_regime | `numbered` · `colour_only` · `pinnies` · `shirts_skins` · `mixed` (added 2026-11-18, doc 04) |
| event_type | shot_attempt, shot_outcome, shot_location (2/3), shooter_attribution, rebound, assist, turnover, steal, block, foul_occurrence, foul_attribution, free_throw, substitution |
| mode | `live` · `post_game` |

Team-level stats (for example team points from made shots) need only event + team and can certify without
individual attribution. Player-level stats require the attribution metric for that regime.

## 2. States and transitions

```mermaid
stateDiagram-v2
  [*] --> Uncertified
  Uncertified --> Provisional: point estimates ≥ threshold on frozen test (n ≥ n_prov)
  Provisional --> Certified: Wilson/bootstrap 95% lower bound ≥ threshold (n ≥ n_cert) AND shadow gate passed
  Certified --> Provisional: shadow / production monitoring lower bound < threshold for 2 consecutive cycles, or drift alarm confirmed
  Provisional --> Uncertified: point estimate < threshold on re-evaluation
  Certified --> Uncertified: regression found in incident review
```

- **Certified:** the lower bound of the 95% CI (game-cluster bootstrap) meets **every** threshold for that event
  type, with at least `n_cert` test examples in that combination, and the shadow gate passed.
- **Provisional:** point estimates meet thresholds but the lower bound does not, or n is below `n_cert`. The UI
  shows the stat with a "provisional" marker and the measured range.
- **Uncertified:** everything else, including all combinations without test evidence. The UI shows the stat
  only as "unverified, human-confirmed only" or hides automated values. Human-entered and human-confirmed events
  are always shown and labelled as such.
- Certification is recomputed automatically by the harness for each release and stored in the
  CertificationState table with its evidence report. Nobody can set a state by hand.

**Pooling rule:** to keep the matrix tractable, axes can be pooled when a test shows no meaningful
difference (for example FIBA vs NCAA for shot outcome, since the rim does not care about rules). Pooling is
decided per event type with a documented equivalence test (TOST, margin δ). Rule-set-sensitive events
(3PT location, fouls, shot clock) are never pooled across rule-sets.

## 3. Sample sizes (why rare events certify late)

The minimum n for the Wilson 95% lower bound to clear a threshold, given a true rate slightly above it:

| Threshold | True rate | n needed |
|---|---|---|
| 0.98 | 0.99 | 753 |
| 0.95 | 0.98 | 203 |
| 0.95 | 0.97 | 457 |
| 0.90 | 0.93 | 385 |
| 0.90 | 0.92 | 865 |
| 0.85 | 0.88 | 545 |
| 0.80 | 0.83 | 683 |
| 0.75 | 0.78 | 801 |

The cluster bootstrap makes this larger by the design effect of within-game correlation. Blocks average about
4–8 per game, so certifying block recall needs **on the order of 100+ test games** in one combination.

## 4. Initial thresholds (pre-registered; changeable only by reviewed PR before evaluation)

Rationale: thresholds are set where an error rate would not change a coach's decision more than a careful
human scorer would. Where we have no human ceiling yet, we measure it (doc 07 §2.3) and revisit before the
first certification decision.

| Event type | Detection P / R | Outcome accuracy | Attribution (numbered) | Attribution (unnumbered, bound) | Timing \|Δt\| median | Location |
|---|---|---|---|---|---|---|
| Shot attempt | P ≥ 0.97, R ≥ 0.95 | — | ≥ 0.95 | ≥ 0.90 | ≤ 0.3 s | median ≤ 0.5 m; 2/3 acc ≥ 0.98 (excl. flagged) |
| Shot outcome (made/missed) | — | ≥ 0.98 | — | — | — | — |
| Free throw | P ≥ 0.98, R ≥ 0.97 | ≥ 0.98 | ≥ 0.97 | ≥ 0.95 | ≤ 0.5 s | — |
| Rebound | P ≥ 0.93, R ≥ 0.90 | O/D ≥ 0.95 | ≥ 0.90 | ≥ 0.85 | ≤ 0.5 s | — |
| Assist | P ≥ 0.85, R ≥ 0.80 | — | ≥ 0.90 | ≥ 0.85 | ≤ 1.0 s | — |
| Turnover | P ≥ 0.85, R ≥ 0.80 | type ≥ 0.80 | ≥ 0.90 | ≥ 0.85 | ≤ 0.5 s | — |
| Steal | P ≥ 0.90, R ≥ 0.75 | — | ≥ 0.90 | ≥ 0.85 | ≤ 0.5 s | — |
| Block | P ≥ 0.90, R ≥ 0.75 | — | ≥ 0.90 | ≥ 0.85 | ≤ 0.3 s | — |
| Foul occurrence | P ≥ 0.95, R ≥ 0.90 (whistle + stoppage) | — | — | — | ≤ 0.5 s | — |
| Foul attribution (committer) | — | — | ≥ 0.90 | ≥ 0.85 | — | — |
| Substitution | P ≥ 0.95, R ≥ 0.95 | — | ≥ 0.95 | ≥ 0.90 | ≤ 5 s (dead ball) | — |

Additional requirements for every Certified combination:
- **Auto-confirmed precision** (events not sent to review) ≥ the detection precision threshold + 1 pp.
- **Review load** ≤ 15% of events per game for live mode (otherwise the bench operator is overwhelmed and
  the product fails in practice, even if accuracy is fine).
- ECE ≤ 0.05 for the confidence heads used to route reviews.

## 5. What the UI shows

| State | Bench / analyst UI | Player Passport (public) |
|---|---|---|
| Certified | Normal | Shown as "Automated, certified (setup, conditions)" |
| Provisional | Normal with a ◐ marker and "measured range" tooltip | Only if human-confirmed in that game |
| Uncertified | Shown only when human-entered/confirmed; automated candidates appear in the review queue only | Only human-confirmed |

A Passport's "verified" badge means every displayed number comes from Certified combinations or human-confirmed
events, with a link to the methodology page.
