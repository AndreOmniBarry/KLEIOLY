# 09 · Risk register and honest feasibility per event type

## 1. Feasibility per event type (reference setup, indoor, numbered unless noted)

Feasibility = my engineering judgment of reaching the doc 08 thresholds **with automation alone**, based on the
literature, the geometry in doc 05 and comparable systems. These are hypotheses, measured from M2.

| Event | Automated feasibility | Time to Provisional (est.) | Main failure modes | Fallback |
|---|---|---|---|---|
| Free throw (attempt, outcome, shooter) | **High** | M3 | Lane occlusion at the rim | Bench confirm |
| Shot attempt (field goal) | **High** | M3 | Pump fakes, passes near the rim, tip-ins, alley-oops | Review of low-confidence |
| Shot outcome (made/missed) | **High** (rim-region model + ball trajectory + optional rim-hit audio) | M3 | Ball hidden behind backboard/players; net-only views from far side | Review |
| Shot location / 2 vs 3 | **Medium-high**. Location σ about 0.2–0.4 m from foot keypoints + homography | M3 | Foot-on-line, feet occluded, far-court perspective | `foot_on_line` → review; official call if known |
| Shooter attribution (numbered) | **Medium-high** | M3 | Crowded paint, ID switches before shot | Swap-risk review, number re-anchor |
| Shooter attribution (colour_only / pinnies) | **Medium** | M4 | Within-team swaps | Binding UI, swap-risk review |
| Shooter attribution (shirts_skins) | **Medium-low** | M4+ | Similar-looking skins players; fairness risk | Binding UI; certify last |
| Rebound (+ O/D) | **Medium** | M4 | Tips and battles, long rebounds out of frame, team rebounds | Review of contested |
| Substitution | **Medium** (new participant at a dead ball) | M4 | Players standing at the scorer's table, warm-ups | Bench "who came in?" card |
| Foul occurrence | **Medium** (whistle + stoppage + referee pose) | M4 | Whistles from other courts, violation vs foul confusion | Review |
| Foul attribution | **Low** from video alone (needs referee signal reading; contact is ambiguous) | Human-led until Phase 3+ | Contact ambiguity | Human entry, one tap |
| Assist | **Medium-low** (rule interpretation; humans disagree) | M4+ | Pass-to-shot timing, dribble count | Review; reported vs human κ ceiling |
| Turnover | **Medium-low** (many types: travel, out of bounds, bad pass, offensive foul) | M4+ | Type classification, violations need the whistle | Review |
| Steal | **Low-medium** (rare, fast, deflections) | Provisional for a long time (sample size) | Deflection vs steal | Review always |
| Block | **Low-medium** (rare, contact at the ball at height; 2D ambiguity) | Provisional for a long time (sample size) | Goaltending, near-miss swats | Review always |
| Load metrics (distance, speed, accelerations) | **Medium-high** for distance/speed (homography + smoothing); **low** for jump height from a single elevated view | M3 (distance) | Homography error at far court; ID switches corrupt per-player totals | Report with uncertainty; jumps only as "estimated" |

## 2. Risk register

Scores: likelihood (L) and impact (I) on a scale of 1–5.

| ID | Risk | L | I | Mitigation | Owner trigger / early signal |
|---|---|---|---|---|---|
| R1 | Identity switches corrupt player stats (all regimes, worst in unnumbered) | 5 | 5 | 4K detail crops; offline global stitching; swap-risk review; binding UI; certify per regime | IDF1 < 0.8 on M2 clips |
| R2 | Ball/event semantics too hard for blocks/steals/assists | 4 | 4 | Candidate + verifier; human review; honest Provisional states | Recall < 0.6 at M3 |
| R3 | Not enough consented, labelled data; annotation bottleneck (≈ 600 h) | 5 | 5 | Narrow first target; pilot corrections as labels; paid annotators under DPA; weak labels from official PBP | Fewer than 8 sessions/month by M1 end |
| R4 | No pilot partner signs within 3 months | 3 | 4 | Path B self-recorded sessions; adult leagues first (easier consent) | No signed partner by M1 exit |
| R5 | Gym uplink too slow for the detail channel | 4 | 3 | Adaptive streaming; detail crops sent post-game from the buffer; "no-detail" certification setup | Uplink test fails in > 30% of venues |
| R6 | Phone thermal throttling over 2 h (4K60 capture + encode + on-device detector) | 3 | 4 | Thermal-state-driven degradation; external fan/shade guidance; measured soak test in M1 | Soak test: "serious" state < 60 min |
| R7 | Minors' data non-compliance (NDPA, GDPR, COPPA) | 2 | 5 | Consent model, DPIA, counsel review, no biometrics, residency zones | Any recording before counsel sign-off is blocked |
| R8 | License contamination (AGPL/NC sneaking in through a dependency or weights) | 3 | 4 | License table as a gate; CI license scanner (pip-licenses / ScanCode) blocks AGPL/GPL/NC | CI fails |
| R9 | Test-set leakage or overfitting to the frozen set | 2 | 5 | Venue-held-out, write-once, harness-only access, one evaluation per candidate | Any human access logged |
| R10 | Human-confirmed ground truth biased by showing production output (anchoring) | 4 | 3 | Blind re-labelling of a sample of games every cycle | Disagreement between blind and confirmed > 2% |
| R11 | Calibration drift (tripod bumped, wind outdoors) | 3 | 3 | Continuous residual monitoring; auto re-solve; re-calibration prompt | Residual alarms > 2 per game |
| R12 | COGS above budget, especially for grassroots pricing | 3 | 4 | Post-game batch tier; TensorRT/INT8; pose gating | > $5/game for 3 games |
| R13 | One-person operations overload | 4 | 4 | Managed services; minimal components; runbooks; alerting only on actionable signals | > 2 h/week on unplanned ops |
| R14 | Fairness failure (team/identity errors differ by skin tone, especially shirts vs skins) | 3 | 5 | Garment-presence formulation; mandatory skin-tone slice gate | Gap > 2 pp |
| R15 | Over-claiming accuracy in marketing or Passports | 2 | 5 | Certification-driven UI; methodology page; no "official" claims | Any external claim without a gate report |
| R16 | Apple platform/API changes or App Store review issues (background camera, local storage) | 2 | 3 | Foreground-only capture; follow AVFoundation guidance; TestFlight early | Review rejection |
| R17 | Cloud GPU availability in African regions (data residency vs GPU supply) | 3 | 3 | Residency-compatible region with GPUs; EU fallback with consent and transfer safeguards | No GPU quota in the chosen zone |
