# ADR-0011: One GPU worker per live game, queue-driven; no Kubernetes initially

- Status: Proposed · Date: 2026-11-18

## Context
The pilot runs about 1–20 concurrent games. One person operates it.

## Options
1. Kubernetes with GPU node pools.
2. Serverless GPU (per-second billing) for post-game and on-demand GPU containers for live.
3. Fixed GPU servers.

## Decision
Option 2 behind an internal queue abstraction: a live game claims a GPU worker for its duration; post-game and
shadow jobs run as batch on cheaper or spot capacity. Workers are idempotent per segment sequence number.

## Consequences
Cold-start latency must be hidden (warm a worker when the setup wizard starts). Vendor choice is tied to
ADR-0015 residency.
