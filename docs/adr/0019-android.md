# ADR-0019: Android capture after the iOS reference passes M3

- Status: Proposed · Date: 2026-11-18

## Context
Android hardware is fragmented: encoder quality, thermal behaviour and camera APIs vary widely. Certification is
per camera setup.

## Decision
Kotlin + CameraX + MediaCodec, same segment and SRT protocol, on-device model via LiteRT/ONNX Runtime Mobile.
Start after M3, with a device allow-list of 3–5 tested models; each model enters as `other_phone_single`
(Uncertified) until it has test evidence.

## Consequences
Android users are able to record from M4+, with honest certification markers.
