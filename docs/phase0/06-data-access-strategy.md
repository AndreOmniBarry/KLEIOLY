# 06 · Data Access Strategy

Assumption: no partner access is guaranteed. The plan has a primary path and three fallbacks that run in
parallel from day one, because the fallbacks are cheap and each one de-risks something different.

## 1. The data use rule (non-negotiable)

> No footage, audio, label or derived artifact enters any dataset, training run or evaluation unless it has a
> **provenance record**: source, license or consent basis, scope (`analytics`, `model_training`,
> `public_sharing`, `marketing`), the people covered (with guardian consent for minors), venue permission,
> and expiry. Dataset builds fail closed on a missing or expired record.

Implementation (Phase 1): a `provenance` table, a check in the DVC pipeline stage that builds datasets, and a
CI test that every file in a dataset manifest resolves to a valid record.

## 2. Paths

| Path | What | Yields | Speed | Priority |
|---|---|---|---|---|
| **A. Pilot partners** (primary) | 2–3 teams/academies/leagues record every game and practice in exchange for free stats and Passports | The most diverse, real data; events; numbered and unnumbered | Slow to start (consent), then high volume | Primary |
| **B. Self-recorded sessions** | Organised scrimmages and pickup runs with adult volunteers (18+) who sign consent | Unnumbered regimes, controlled diversity (camera height and distance, phone models), labelled stress cases | Fast; low volume | Start immediately |
| **C. Licensed / open data** | Permissively licensed datasets, commercial licenses where affordable (for example asking Sportradar about DeepSportradar terms), CC-licensed footage with provenance | Pretraining, sanity checks; never the frozen test set | Medium; low yield (doc 01 §4) | Opportunistic |
| **D. Synthetic** | Rendered courts (Blender, GPL tool but outputs unencumbered) for court keypoints/homography; ball physics trajectories; copy-paste augmentation of players onto empty-court frames | Calibration robustness, ball trajectories, rare camera poses | Medium build effort | Targeted |

Synthetic data is **not** used for event or attribution training at first. The sim-to-real gap for player
interactions is large and would hide failures. Synthetic data is never in any test set.

## 3. Partnership playbook (path A)

**Who to approach, in order:** (1) academies and youth programmes with regular sessions (high volume, but minors,
so consent work is heavy); (2) adult amateur or semi-pro leagues (easier consent, official games, numbered); (3)
a college or university team (numbered, structured, has staff to run the tablet).

**What we offer:**
- Free stats and a bench tablet for the pilot season, plus a written accuracy report per event type.
- Player Passports for every consenting athlete (the strongest pull for academies whose pitch is "get seen").
- Clip playlists and a post-game report for the coach.
- Co-authorship on any public write-up; honest framing as "pilot, not official stats".

**What we ask for:**
- Recording rights for games and practices under signed consent (templates in [docs/legal/](../legal/)).
- A consistent camera position (we supply the tripod; mounting guidance from the setup wizard).
- Their official score sheet or play-by-play, where it exists, as weak labels (Q11).
- A named contact who ensures the consent forms are collected before a session is recorded.

**Process:**
1. One-page pitch plus a demo (from self-recorded path-B footage).
2. Data processing agreement (we are processor or controller depending on use; training use makes us a
   controller for that purpose, which must be said plainly).
3. Consent drive: adult form, guardian form plus child assent for minors, and a venue notice. Track the consent
   rate per roster; a player without consent is **masked** (blurred out of stored clips, excluded from training,
   stats still recorded for the team only if the org's legal basis allows; otherwise not recorded).
4. Recording protocol (§4) and a weekly upload check.
5. Monthly accuracy report back to the partner. This builds trust and meets their transparency expectations.

**Pilot exit criteria for a partner:** ≥ 80% of the roster consented; ≥ 8 sessions recorded per month; the
partner says they would pay at the proposed price (recorded as a yes/no in the partner log).

## 4. Recording protocol

- **Camera:** reference iPhone on a 3–5 m tripod (or balcony), at half court, 2–4 m behind the sideline, the whole court in
  frame with ≥ 5% margin above the rims. Locked exposure and white balance after calibration; 4K60 capture
  (1080p60 main + detail).
- **Per session metadata** (entered in the app): venue, lighting class (LED/fluorescent/sodium/daylight/mixed),
  court colour class, indoor/outdoor, kit descriptors, identity regime, rule-set, level of play, crowd density
  class, camera height and distance (measured once per venue), phone model.
- **Start ritual:** 10 s calibration pan-free hold; a test shot to sync audio; tip-off roster binding (if an
  operator is present).
- **Ground truth capture:** when available, the official score sheet; otherwise the pilot operator logs key
  events on the tablet (made/missed, shooter) in "scorer mode". That counts as noisy labels, not ground truth,
  until reviewed.

## 5. Target diversity and minimum hours

See [07-training-and-release-gate.md §1](07-training-and-release-gate.md) for the per-condition hour targets
and the minimum viable dataset per event type.

## 6. Consent and compliance (summary; templates in docs/legal)

| Requirement | NDPA 2023 + GAID 2025 | GDPR | COPPA (amended, in force) | Our default |
|---|---|---|---|---|
| Minor threshold | < 18 | 13–16 by country (Art. 8) | < 13 (US) | Treat < 18 as a minor everywhere |
| Parental consent | Required (s.31) + age verification where feasible | Required below the national age for online services | Verifiable parental consent | Guardian consent + child assent for every minor |
| Biometrics | Sensitive personal data | Art. 9 special category | Biometric identifiers are now personal information | No face recognition; no biometric templates |
| DPIA | Mandatory for profiling/systematic monitoring/software development (GAID Art. 28, Sch. 4) | Art. 35 | — | DPIA before the first pilot recording |
| Retention | Purpose-limited | Storage limitation | Written retention policy required | Per-org retention; defaults in §7 |
| Cross-border | Adequacy/safeguards | Chapter V | — | Residency zones (ADR-0015); EU and Africa data stay in zone |

## 7. Default retention

| Data | Default | Configurable |
|---|---|---|
| Phone ring buffer | Deleted on server ACK; crypto-shredded at game end | No |
| Raw segments (when full-game is off) | 14 days (for post-game refinement and review), then deleted | 7–30 days |
| Event clips | Lifetime of the org account, subject to consent | Yes |
| Full-game video (opt-in) | 1 season | Yes |
| Tracking data (Parquet) | 2 seasons | Yes |
| Per-game appearance descriptors (re-ID) | Deleted with raw segments | No |
| Training snapshots | Until consent revoked; revocation removes from the next dataset version and triggers retrain within the next scheduled cycle | No |

## 8. How we bootstrap before large labelled sets exist

1. **Pretrained, permissively licensed models** (RF-DETR, DINOv2, RTMPose, PARSeq) give usable zero/few-shot
   player and ball detection from day one.
2. **Self-supervised adaptation** on unlabelled consented footage: continued DINOv2-style pretraining of the
   backbone on basketball crops; temporal-consistency objectives for re-ID (same track = positive pairs,
   co-occurring players on the same frame = negatives). Free labels from video structure.
3. **Weak labels:** official play-by-play aligned through game-clock OCR gives event type, team and jersey number
   with ±1–2 s timing. Good enough to mine candidate clips, never good enough as test truth.
4. **Model-assisted pre-labelling** (doc 07 §2) so the human corrects rather than draws.
5. **Corrections from pilots** become labels once reviewed.
