# 05 · Latency and cost budgets

All figures are **budgets and estimates to be measured in M1/M2**, not measurements. The harness reports
measured values against these budgets per game.

## 1. Capture geometry (why resolution matters)

A full court plus margins spans about 35 m across the frame from a side-line elevated tripod.

| Resolution | px per m (far side) | Ball (0.24 m) | Jersey digit (≈0.18 m tall, far side) | Player height (far side) |
|---|---|---|---|---|
| 1080p (1920 px) | ≈55 | ≈13 px | ≈10 px, **unreliable for OCR** | ≈100 px |
| 4K (3840 px) | ≈110 | ≈26 px | ≈20 px, readable when legible | ≈200 px |

The far-side figures get worse with perspective. Hence 1080p60 for the main stream (ball, tracking, events)
and 4K crops for numbers and re-ID (ADR-0004).

## 2. Bandwidth budget

| Stream | Bitrate (HEVC) | Notes |
|---|---|---|
| Main 1080p60 | 6–8 Mbps | Adaptive down to 4 Mbps (720p60) under congestion. |
| Detail crops (4K source, ≈10 players × 5 fps, 256×512 crops) | 2–4 Mbps | Estimate; validate in the M1 spike. |
| Audio (Opus) | 0.064 Mbps | |
| **Required sustained uplink** | **≥ 12 Mbps** for full quality; ≥ 6 Mbps degraded | The setup wizard runs a 20 s uplink test and states the expected mode. |

Full 4K60 streaming (25–40 Mbps) is not a design target. Most gyms cannot sustain it.

## 3. Latency budget: event on court to bench tablet

| Stage | p50 budget | p95 budget |
|---|---|---|
| Capture + encode (glass to packet) | 150 ms | 300 ms |
| Network (SRT, 120 ms latency window) | 300 ms | 800 ms |
| Ingest + segment + queue | 200 ms | 500 ms |
| Perception (rolling, per frame ≤ 16 ms at 60 fps throughput) | 1.0 s | 2.0 s |
| Event engine **semantic wait** (for example the shot outcome resolves 1–2 s after release; an assist needs the make; a rebound needs possession) | 3–5 s | 10 s |
| Persist + project + push (WebSocket) | 200 ms | 500 ms |
| **Total** | **≤ 10 s** | **≤ 20 s** |

"Pending" cards (for example "Shot by White 3, outcome pending") appear about 3 s after the action. Live
budget assumes Q3 holds. Post-game refined stats target ≤ 30 min after the final buzzer for a 2 h session.

## 4. Cost per game (COGS estimate)

Assumptions: a 2 h session (40-min FIBA game with stoppages); L4-class GPU on demand at **$0.40–0.80/h**
(Nov 2026 market range: Modal ≈$0.80, RunPod ≈$0.39–0.59); S3-class storage about $0.023/GB-month.

| Item | Live tier | Post-game-only tier |
|---|---|---|
| Live perception GPU (1 L4 × 2.5 h incl. warm-up) | $1.00–2.00 | — |
| Post-game refinement GPU (≈1.5 GPU-h, spot/batch) | $0.45–1.20 | $0.60–1.60 (full pass, ≈2 GPU-h, batch) |
| Ingest/API/DB share | ≈$0.20 | ≈$0.10 |
| Event clips (≈250 × 8 s × 8 Mbps ≈ 2 GB) storage per year | ≈$0.55 | ≈$0.55 |
| Full-game recording (opt-in, 7–9 GB) per year | +$2.00–2.50 | +$2.00–2.50 |
| Egress (viewing clips) | $0.20–1.00 | $0.20–1.00 |
| **Estimated total (no full-game)** | **≈$2.40–4.95** | **≈$1.45–3.25** |

**Budget gate:** live COGS ≤ $5/game and post-game ≤ $3/game, measured from cloud billing tags per game from M2
onward. Exceeding the budget for 3 consecutive games opens an optimisation task (TensorRT FP16/INT8, pose
gating, lower detail-crop rate).

## 5. Pricing sanity check (input to ADR-0018)

A team playing 30 games/season costs about $75–150 COGS for live and $45–100 for post-game-only. At a ≥ 75% gross
margin target, live needs about $300–600/team/season. That is fine for college and semi-pro but too much for
most Nigerian grassroots teams. Proposal: grassroots get **post-game-only on batch GPUs**, or a per-game credit,
or league-sponsored bundles. Live is for college and above. To be revisited with pilot data.
