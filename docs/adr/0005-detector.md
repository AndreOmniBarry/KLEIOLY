# ADR-0005: RF-DETR (Apache sizes only) as the detector family; no Ultralytics

- Status: Proposed · Date: 2026-11-18

## Context
We need person, referee, ball and rim detection fine-tuned on small data, deployable in the cloud and (small size)
on iOS. Licensing must allow closed-source SaaS and a distributed app.

## Options
1. Ultralytics YOLO11/YOLO26: mature tooling, but AGPL-3.0 (network clause; trained weights inherit) unless an
   Enterprise license is bought.
2. RF-DETR: Apache-2.0 for N/S/M/L detection, all Seg sizes and Keypoint; DINOv2 backbone with strong
   fine-tuning transfer. Atto/Femto/Pico/XL/2XL are under PML 1.0 (blocked).
3. D-FINE / DEIM: Apache-2.0, strong real-time DETRs.

## Decision
RF-DETR S/M in the cloud, N on device; D-FINE and DEIM run as challengers in the evaluation harness. Never install
`rfdetr[plus]`. The CI license scanner enforces this.

## Consequences
Less "batteries included" tooling than Ultralytics; we own more training glue. No license exposure. Revisit if a
challenger beats RF-DETR on our frozen test set at equal latency.
