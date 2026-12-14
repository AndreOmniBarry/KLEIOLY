# 01 · Research brief and license/risk table

Date: 2026-11-18 · Method: licenses were read from upstream LICENSE/README files or the vendor's licensing
page on this date. Entries marked **VERIFY** could not be confirmed and are blocked until they are. This is
engineering due diligence, not legal advice. Counsel signs off before commercial launch.

Legend: ✅ permissive and usable · ⚠️ usable with conditions or review · ❌ blocked by default (AGPL, GPL on
distributed apps, non-commercial, NDA).

## 1. State of the art by component (and what we pick)

| Component | Current state of the art (2025–26) | Pick for KLEIOLY | Why |
|---|---|---|---|
| Person / referee / ball / rim detection | Real-time DETRs now lead the speed/accuracy frontier: RF-DETR (DINOv2 backbone, NAS-searched sizes), D-FINE, DEIM. The YOLO family (Ultralytics v8/11/26) is competitive but AGPL. | **RF-DETR S/M** (cloud), **RF-DETR N** (on-device fallback); D-FINE/DEIM as challengers in the harness. | Apache 2.0 for N/S/M/L and Seg. Strong fine-tuning transfer (RF100-VL). DINOv2 backbone helps with small data. |
| Multi-object tracking | Tracking-by-detection (ByteTrack, BoT-SORT, OC-SORT, Deep-OC-SORT) is still the most robust and cheapest online. End-to-end learned trackers (MOTIP) are strong on SportsMOT-style data. SAM 2 / SAMURAI-style segmentation trackers excel at propagation but are heavy. | **Online:** BoT-SORT-style association (own implementation, MIT references) with team and re-ID cues. **Offline post-game:** global tracklet stitching (team-constrained assignment with re-ID, number votes and court position). MOTIP is evaluated as a challenger. | Online needs low latency. Offline can afford a global optimisation, which fixes most ID switches. |
| Re-identification | Part-based and transformer re-ID models; general self-supervised features (DINOv2) are surprisingly strong for within-game re-ID. | DINOv2-small features + a light projection head fine-tuned with contrastive loss on our tracklets. OSNet (torchreid) as a baseline only (its public weights come from research-only datasets). | Within-game re-ID needs to separate about 10–15 people in one session, not thousands in a gallery. |
| Team classification | Unsupervised: embed torso crops (SigLIP/DINO), reduce (UMAP), cluster (k-means k=2 or 3 with referees). This is the pattern Roboflow's sports repo uses. | Same idea with DINOv2 features. Separate **garment-presence head** for shirts-vs-skins. Never a skin-tone feature (doc 04). | Works without labels and adapts per game; human confirms at tip-off. |
| Jersey number recognition | Legibility classifier, then scene-text recogniser (PARSeq), then tracklet-level voting (Koshkina & Elder 2024: 91.4% hockey, 87.4% SoccerNet tracklets). | **Re-implement from the paper**: ResNet legibility gate + PARSeq (Apache) fine-tuned on our crops + Bayesian voting per tracklet. | The reference implementation is CC BY-NC 3.0, so we write our own. |
| Pose | RTMPose / RTMO (MMPose, real time; RTMPose-s 72.2 AP COCO, 70+ FPS on Snapdragon 865), ViTPose (higher accuracy, heavier). | **RTMPose-m** on player crops in the cloud via rtmlib/ONNX; pose only on players near the ball or in key events, to save compute. | Apache code. Weights trained on COCO/AIC: ⚠️ review (§3). |
| Ball tracking | Heatmap trackers on frame stacks (TrackNet family) beat per-frame detectors for small, blurred balls. | Detector for candidates + **TrackNetV3-style** temporal heatmap model fine-tuned on basketball + physics-constrained trajectory fitting (parabola in 3D through homography + known rim height). | MIT reference code. Temporal context handles blur and occlusion. |
| Court calibration | Court keypoint/line detection, then homography, then temporal smoothing. SoccerNet calibration baselines (GPL). | RF-DETR Keypoint / own keypoint head on basketball court landmarks + RANSAC homography + drift monitoring (tracked keypoints, re-solve on residual > threshold). Synthetic court renders for pretraining. | Fixed tripod means calibration is mostly a setup-time problem; drift comes from bumps and wind. |
| OCR (scoreboard / game clock) | PaddleOCR (PP-OCR), PARSeq. | PaddleOCR on a user-marked scoreboard ROI; used as a **validation signal**, never as ground truth. | Apache. Many gyms have no scoreboard; optional. |
| Audio (whistle, buzzer, rim) | Small CNNs on log-mel spectrograms; pretrained audio taggers (YAMNet / PANNs, VERIFY licenses). | Train a small whistle/buzzer/rim-hit classifier on our audio; whistles are narrowband 2–4 kHz and easy to separate. | Strong, cheap timing cue for fouls and stoppages. |
| Annotation assist | SAM 2 (Apache) mask propagation; SAM 3 adds concept prompts (custom SAM License). | SAM 2 inside CVAT for track propagation; SAM 3 only after license review. | |
| Streaming | SRT (reliable-ish UDP with ARQ, built for contribution); WebRTC (latency first, drops to stay live); LL-HLS (distribution, not ingest). | **SRT ingest** + segment-level store-and-forward (ADR-0004). | |

## 2. License table: models and code

| Item | License (as read 2026-11-18) | Status | Note |
|---|---|---|---|
| RF-DETR N/S/M/L detection, all RF-DETR-Seg, RF-DETR Keypoint (`pip install rfdetr`) | Apache-2.0 | ✅ | Pin version. |
| RF-DETR Atto/Femto/Pico/XL/2XL (`rfdetr[plus]`) | Roboflow Platform Model License 1.0 | ❌ | Commercial self-hosting needs an Enterprise add-on. Never install `[plus]`. |
| Ultralytics YOLOv8/YOLO11/YOLO26 (and models trained with them) | AGPL-3.0 or paid Enterprise | ❌ | The network clause covers SaaS. Trained weights inherit AGPL. |
| YOLOv7/YOLOv9 (original repos) | GPL-3.0 | ❌ | Copyleft on distribution (the iOS app is distributed). |
| D-FINE, DEIM | Apache-2.0 | ✅ | Challenger detectors. |
| RT-DETR (lyuwenyu) | VERIFY (believed Apache-2.0) | ⚠️ | |
| ByteTrack, BoT-SORT, OC-SORT | MIT | ✅ | Reference for our own tracker. |
| boxmot | AGPL-3.0 | ❌ | Do not import. |
| MOTIP | Apache-2.0 | ✅ | Offline tracker challenger. |
| SAM 2, SAMURAI | Apache-2.0 | ✅ | Annotation propagation. |
| SAM 3 | "SAM License" (Meta custom, royalty-free, trade-control and prohibited-use clauses) | ⚠️ | Counsel review before use. |
| DINOv2 | Apache-2.0 | ✅ | Backbone for re-ID and team features. |
| DINOv3 | "DINO License" (Meta custom) | ⚠️ | Counsel review before use. |
| open_clip code | MIT; weights vary by training set | ⚠️ | Prefer DINOv2. |
| torchreid / OSNet code | MIT; public weights trained on Market-1501/DukeMTMC (research-only data) | ⚠️ | Baseline only; retrain on our data. |
| MMPose / RTMPose / RTMO, ViTPose code, rtmlib | Apache-2.0 | ✅ code / ⚠️ weights | Weights trained on COCO + others; see §3. |
| PARSeq | Apache-2.0 | ✅ | Jersey numbers. |
| jersey-number-pipeline (Koshkina) | CC BY-NC 3.0 | ❌ | Re-implement from the paper. |
| PaddleOCR | Apache-2.0 | ✅ | Scoreboard OCR. |
| TrackNetV3 | MIT | ✅ | Ball tracking reference. |
| SoccerNet sn-calibration | GPL-3.0 | ❌ (reference reading only) | |
| roboflow/supervision, roboflow/sports | MIT | ✅ | Utilities / reference. |
| libsrt | MPL-2.0 | ✅ | File-level copyleft: publish modifications to libsrt files only. |
| MediaMTX | MIT | ✅ | SRT ingest server. |
| LiveKit server | Apache-2.0 | ✅ | Not chosen for ingest; candidate for live preview. |
| CVAT | MIT | ✅ | Annotation. |
| Label Studio | Apache-2.0 | ✅ | Not chosen (ADR-0012). |
| DVC, MLflow | Apache-2.0 | ✅ | |
| TimescaleDB | Apache-2.0 + Timescale License (TSL) for some features | ⚠️ | Not chosen (ADR-0010). |
| Apple AVFoundation / Vision / Core ML | Apple SDK terms | ✅ | |
| pydantic, PyYAML, jsonschema | MIT | ✅ | Runtime: schemas, rule data (added 2026-12-14) |
| numpy, scipy, statsmodels | BSD-3-Clause (scipy wheels bundle libgfortran under GPL-3.0 WITH GCC runtime exception, which is permitted) | ✅ | Runtime: stats; statsmodels is test-only, as an independent reference |
| hypothesis | MPL-2.0 | ✅ | Dev only: property tests |
| pytest, pytest-cov, ruff, mypy, pip-licenses | MIT (coverage: Apache-2.0) | ✅ | Dev only. Full register: tools/licenses.yaml |
| OWLv2 `google/owlv2-base-patch16-ensemble` weights (via transformers) | Apache-2.0 (HF model card, read 2026-12-14) | ✅ | Prototype only (prototypes/shot_demo): zero-shot hoop/rim. Weights trained on web image-text data; §3 applies. |
| transformers 5.27.1 | Apache-2.0 | ✅ | Prototype only. |
| torch | BSD-3-Clause-style (package metadata lists Apache-2.0, BSD, MIT, Zlib components) | ✅ | Prototype only. |
| opencv-python-headless 5.1.0.95 | Apache-2.0 (wheel bundles FFmpeg under LGPL-2.1, dynamically linked) | ✅ | Prototype only. Re-check before shipping in an app. |
| ffmpeg CLI | LGPL-2.1+/GPL depending on build | ⚠️ | Used as an external tool for re-encoding only; never linked or shipped. |

## 3. Pretrained-weights provenance (a quieter risk)

Most permissive-code models ship weights trained on COCO (annotations CC BY 4.0; images under Flickr terms),
Objects365, ImageNet and similar datasets. Industry practice treats fine-tuned derivatives as commercially
usable, but the law is unsettled. Policy:
- Prefer weights whose model license explicitly permits commercial use (RF-DETR Apache, DINOv2 Apache).
- Record the provenance of every weight file in its model card (`docs/model-cards/`, from Phase 1).
- Re-train heads on our own consented data. Never ship weights trained on non-commercial datasets
  (SportsMOT, DeepSportradar, SoccerNet, Market-1501).

## 4. Datasets

| Dataset | Content | License | Status | Use |
|---|---|---|---|---|
| SportsMOT | 240 clips, basketball/volleyball/football MOT | CC BY-NC 4.0 | ❌ | Not for training or product benchmarking. Reading the paper only. |
| DeepSportradar basketball-instants (+ challenges) | Calibration, segmentation, ball 3D, re-ID | CC BY-NC-SA / BY-NC-ND (sources disagree; both NC) | ❌ | Could request a commercial license from Sportradar. |
| ISPG "deepsport" code | Basketball tools | CC BY-NC-ND 4.0 | ❌ | |
| SoccerNet (jersey, calibration, game state) | Soccer | NDA, non-commercial | ❌ | |
| TeamTrack | Soccer/basketball/handball full-pitch MOT | Code MIT; **dataset license VERIFY** | ⚠️ | Contact the authors. |
| TrackID3x3 | 3x3 basketball tracking + ID + pose | VERIFY | ⚠️ | Highly relevant for 3x3; contact the authors. |
| COCO | General detection/pose | Annotations CC BY 4.0; images Flickr terms | ⚠️ | Pretraining only (via pretrained weights). |
| Roboflow Universe basketball sets | Players, ball, rim, court keypoints | Per-dataset (often CC BY 4.0) | ⚠️ | Check each one: license, image provenance and quality. Never put them in the frozen test set. |
| Leaked/scraped NBA SportVU tracking dumps | Tracking | No clear license | ❌ | |
| Public broadcast footage (YouTube etc.) | Video | Copyright + platform ToS forbid downloading | ❌ | Only explicitly CC-licensed uploads with recorded provenance; low yield. |

**Conclusion:** no commercially usable, labelled basketball event/attribution dataset exists. Data acquisition
(doc 06) is on the critical path.

## 5. Market reference (for positioning, not technical claims)

Single-camera basketball stat products exist (for example SportsVisio, which takes tripod iPhone/tablet
footage to box scores; PlayVision for film tagging; Swish/RSPCT for rim-mounted shot sensors). Published
accuracy figures are self-reported with no methodology. A 2025 academic proof of concept on amateur
single-camera footage found that court-line visibility, camera motion, occlusion and domain shift degraded
calibration and event detection ("useful only under controlled conditions"). Our differentiators are measured
per-event certification, honest uncertainty, unnumbered-game identity, and a rigorous query/passport layer.

## 6. Regulation (inputs to doc 06)

- **Nigeria Data Protection Act 2023 + GAID 2025** (issued 20 Mar 2025, effective 19 Sep 2025 per most sources):
  a child is anyone under 18. s.31 requires parent/guardian consent and age verification where feasible.
  Processing children's data needs explicit consent. A DPIA is mandatory for profiling, systematic monitoring and
  software development. Cross-border transfer rules apply. DPIA template: GAID Schedule 4.
- **GDPR**: Art. 8 (child consent age 13–16 by member state), Art. 9 (biometric data used to identify someone is
  special category, which is why face recognition is excluded), Art. 35 DPIA.
- **COPPA (amended)**: effective 23 Jun 2025, compliance by 22 Apr 2026 (now in force). Biometric identifiers
  added to "personal information"; written data-retention policy and information-security program required.
  Applies to under-13s in the US.

## Sources
- RF-DETR README and license: https://github.com/roboflow/rf-detr · https://roboflow.com/model-licenses/rf-detr · https://roboflow.com/licensing
- Ultralytics licensing: https://www.ultralytics.com/license · https://blog.roboflow.com/why-agpl-3-0-is-a-risk-for-computer-vision-teams/
- SportsMOT license: https://github.com/MCG-NJU/SportsMOT
- DeepSportradar-v1: https://arxiv.org/abs/2208.08190 · https://ispgroup.gitlab.io/code/deepsport
- Jersey number pipeline: https://arxiv.org/html/2405.13896v1 · https://github.com/mkoshkina/jersey-number-pipeline
- RTMPose: https://arxiv.org/abs/2303.07399 · RTMO: https://arxiv.org/html/2312.07526v2
- TrackID3x3: https://arxiv.org/abs/2503.18282 · TeamTrack: https://arxiv.org/abs/2404.13868
- SRT license: https://srtalliance.org · MediaMTX: https://github.com/bluenviron/mediamtx
- COPPA amendments: https://www.hunton.com/privacy-and-cybersecurity-law-blog/coppa-rule-amendment-compliance-deadline-approaches · https://www.sheppard.com/insights/blogs/ftc-coppa-updates-provide-new-protections-for-children
- NDPA / GAID: https://ndpc.gov.ng/wp-content/uploads/2025/07/NDP-ACT-GAID-2025-MARCH-20TH.pdf · https://www.dlapiperdataprotection.com/?c=NG&t=law
- Single-camera PoC: https://www.theseus.fi/handle/10024/909540
- GPU pricing: https://computeprices.com/providers/modal/gpus/l4 · https://www.amcompute.com/gpu-cloud-prices/l4
- Upstream LICENSE files read directly: mmpose, parseq, sam2, sam3, samurai, dinov2, dinov3, ByteTrack, BoT-SORT, OC_SORT, MOTIP, boxmot, PaddleOCR, supervision, sports, deep-person-reid, D-FINE, DEIM, TrackNetV3, sn-calibration, cvat, label-studio, dvc, mlflow, timescaledb, livekit, mediamtx, TeamTrack, deepsport.
