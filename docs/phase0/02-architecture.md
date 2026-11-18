# 02 · Architecture

Design principle: **the fewest moving parts that meet the latency, no-data-loss and audit requirements**, so
one person can run it. Postgres, object storage, a queue and GPU workers. No Kubernetes, no Kafka, no
microservice zoo until a measured need appears.

## 1. System context

```mermaid
flowchart LR
  subgraph Venue
    P[iPhone capture app<br/>tripod, 4K sensor] -->|SRT 1080p60 + detail crops| ING
    P -.->|resumable segment upload<br/>after outage| OBJ
    T[Bench tablet<br/>web PWA] <-->|WebSocket| API
  end
  subgraph Cloud["Cloud region (per residency zone)"]
    ING[Ingest<br/>MediaMTX SRT] --> SEG[Segmenter<br/>fMP4 segments + index]
    SEG --> OBJ[(Object storage<br/>segments, clips)]
    SEG --> Q[[Job queue]]
    Q --> PERC[Perception worker<br/>GPU: detect, track, ball, pose, OCR, audio]
    PERC --> TRK[(Tracking store<br/>Parquet per game)]
    PERC --> EVE[Event engine<br/>rule-aware state machine]
    EVE --> ES[(Event store<br/>Postgres, append-only)]
    ES --> PROJ[Projectors<br/>box score, lineups, possessions]
    PROJ --> RM[(Read models<br/>Postgres)]
    ES --> LAKE[(Analytics lake<br/>Parquet + DuckDB)]
    API[API + auth<br/>FastAPI] --> RM
    API --> ES
    API --> LAKE
    OFF[Post-game refinement<br/>global tracklet stitching, 4K re-read] --> EVE
    Q --> OFF
    REV[Review queue] --> API
  end
  A[Analyst / scout web] --> API
  ATH[Player Passport<br/>public link] --> API
```

## 2. Capture and ingest path (no data loss)

```mermaid
sequenceDiagram
  participant Cam as Camera (AVFoundation)
  participant Enc as HEVC/H.264 encoders
  participant Ring as Encrypted ring buffer (app-private)
  participant SRT as SRT sender
  participant Up as Segment uploader
  participant Srv as Ingest + Segmenter
  Cam->>Enc: 4K60 frames
  Enc->>Ring: 2 s fMP4 segments (1080p60 main + 4K detail crops), seq#, hash
  Enc->>SRT: live 1080p60 (~8 Mbps)
  SRT->>Srv: low-latency stream
  Srv-->>Up: ACK highest contiguous seq#
  Up->>Ring: delete ACKed segments (crypto-shred key on game end)
  Note over SRT,Srv: connection lost
  Srv-->>Up: gap detected (missing seq# range)
  Up->>Srv: HTTPS resumable upload of missing segments on reconnect
  Srv->>Srv: splice by seq#, re-queue perception for gap
```

- Segments carry a monotonic sequence number, a capture timestamp (device monotonic clock + NTP offset) and a
  SHA-256 hash. The server ACKs the highest contiguous sequence number. The phone deletes only ACKed segments.
- The buffer is bounded (default 3 h at the main+detail bitrate, about 12 GB). It is encrypted with a per-game
  key held in the Keychain and is not visible to Photos. If it fills, the app warns and degrades to main-only and
  then to a lower bitrate. It never silently drops frames. **This needs Q2 approval** (doc 00).
- Detail channel: on-device RF-DETR-N (Core ML) finds players; the phone sends 4K upper-body crops at about
  5 fps per player for number reading and re-ID. This saves about 70% of bandwidth compared with streaming full
  4K. It must be validated in the M1 spike (ADR-0004).

## 3. Perception pipeline (per game, one GPU worker)

```mermaid
flowchart TB
  F[1080p60 frames] --> CAL[Court calibration<br/>keypoints → homography<br/>drift monitor]
  F --> DET[RF-DETR: players, refs, ball, rim]
  DET --> MOT[Online tracker<br/>BoT-SORT-style + team + re-ID]
  CROPS[4K detail crops] --> NUM[Legibility gate → PARSeq<br/>number votes per tracklet]
  CROPS --> REID[DINOv2 re-ID embeddings]
  DET --> TEAM[Team clustering<br/>+ garment-presence head]
  F --> BALL[Ball heatmap tracker<br/>+ 3D parabola fit]
  MOT --> POSE[RTMPose on key players]
  A[Audio] --> AUD[Whistle / buzzer / rim-hit]
  SB[Scoreboard ROI] --> OCR[PaddleOCR clock + score]
  CAL & MOT & NUM & REID & TEAM & BALL & POSE & AUD & OCR --> FUSE[Per-frame world state<br/>court xy, team, identity posterior, ball 3D, confidences]
  FUSE --> TRK[(Tracking Parquet)]
  FUSE --> EV[Event engine]
```

Every output carries a calibrated confidence (temperature scaling per model; reliability diagrams in the
harness). Identity is a **posterior over roster slots**, not a hard label (doc 04).

## 4. Event engine

- A deterministic, rule-aware state machine (possession, period, shot clock, fouls, bonus) parameterised by a
  versioned rule-set (FIBA, NCAA-M, NCAA-W, NBA, FIBA 3x3).
- Event detectors produce **candidates** with evidence (frame ranges, track ids, ball trajectory, audio). The
  state machine accepts, rejects or holds them (for example, an assist candidate is held until the make is
  confirmed).
- Ambiguity rules route candidates to review: foot near the 3PT line (|distance| < location σ × 2), contact
  fouls, deflections, tips, simultaneous possession, and any attribution with posterior < threshold.
- Output events follow the schema in doc 03 and are appended to the event store. The engine never mutates;
  corrections are new events that supersede.

## 5. Post-game refinement

After the final buzzer (or on late upload), an offline job re-runs association globally: tracklet stitching as
a min-cost assignment with team constraints, number votes from all 4K crops, re-ID and court continuity. It
re-derives events and emits `supersedes` events for anything that changed, each flagged so the coach can see
what moved. Post-game stats are expected to be more accurate than live, and we measure both (doc 07 §5).

## 6. Human-in-the-loop surfaces

- **Bench tablet (web PWA, offline-capable):** live box score, lineups, fouls, shot chart, minutes. The review
  queue shows a card per low-confidence event with a 4 s looping clip: ✓ confirm / ✎ change player
  (roster grid) / ✕ reject / ＋ add missed event. Target is ≤ 2 taps for 90% of corrections.
- **Identity binding:** at tip-off and after each substitution the tablet shows "who is #? / who is this?"
  thumbnails. One tap binds a track to a roster slot. In unnumbered games this is the primary identity source
  (doc 04).
- **Post-game review:** event list linked to clips, filters by confidence and type, bulk confirm.
- Every action becomes an event with actor, timestamp and reason. That gives a full audit trail and feeds the
  correction queue (doc 07 §9).

## 7. Degradation ladder

| Condition | Behaviour |
|---|---|
| Upload drops | Phone keeps buffering; bench shows "delayed"; backfills on reconnect. |
| Upload too slow for detail channel | Main stream only; jersey OCR disabled; attribution relies on binding + re-ID; certification state for that game drops to the "no-detail" setup. |
| No connectivity all game | Lightweight on-device fallback: shot attempts and made baskets via on-device detector + rim model, team-level only; full processing after upload. |
| Phone thermal "serious" | Drop detail crops, then 60 → 30 fps (ball/shot certification drops accordingly), notify. |
| Calibration drift detected | Re-solve automatically; if residual stays high, flag court-xy as low-confidence and ask for a 10 s re-calibration. |
| GPU worker failure | The queue redelivers; processing resumes from the last committed segment (idempotent by segment seq#). |

## 8. Deployment and operations

- One cloud provider, one region per residency zone (ADR-0015). Managed Postgres, S3-compatible object storage,
  a container runtime for API/ingest, and on-demand GPU workers (one L4-class GPU per live game; spot/batch for
  post-game).
- Infrastructure as code (OpenTofu). Secrets in the cloud secret manager. Everything encrypted in transit (TLS
  1.3, SRT AES-256 passphrase per session) and at rest (KMS).
- Observability: OpenTelemetry traces and metrics, with dashboards for glass-to-bench latency, dropped/late
  segments, GPU utilisation, cost per game, confidence distributions and drift statistics.
- Android: CameraX + MediaCodec + the same segment/SRT protocol, after the iOS reference passes M3 (ADR-0019).
  Two-camera fusion: the schema and calibration already support N cameras with a shared court frame; fusion
  ships in Phase 4.
