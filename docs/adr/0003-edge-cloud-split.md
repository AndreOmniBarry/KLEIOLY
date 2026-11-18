# ADR-0003: Edge/cloud split: phone captures and pre-filters, cloud GPU perceives

- Status: Proposed · Date: 2026-11-18

## Context
Scope requires an edge/cloud hybrid with offline buffering and a light on-device fallback. Full perception
(detector + tracker + re-ID + ball + pose + OCR at 60 fps) exceeds a phone's sustained thermal budget for 2 h
games. Cloud GPUs cost about $0.40–0.80/h (L4-class, Nov 2026).

## Options
1. Everything on device.
2. Everything in the cloud (phone streams raw).
3. Phone: capture, encode, light detector for detail-crop selection, fallback shot counter; cloud: full perception.
4. A venue edge box (Jetson or mini-PC with GPU) as the main compute.

## Decision
Option 3. A venue edge box (4) is supported later as a deployment of the same worker container for venues with
bad uplinks and a permanent install. It is not the default, because it is hardware to ship and support.

## Consequences
Live quality depends on uplink (doc 05). The on-device model is a small RF-DETR-N in Core ML (Apache). The
fallback produces only team-level shot counts and is labelled Uncertified.
