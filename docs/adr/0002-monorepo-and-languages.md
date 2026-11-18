# ADR-0002: Monorepo; Python for backend/ML, Swift for iOS capture, TypeScript for web

- Status: Proposed · Date: 2026-11-18

## Context
One person operates everything. The ML ecosystem is Python. Capture needs native camera, encoder and thermal APIs.
Bench, review, analyst and Passport UIs must run on any tablet and browser.

## Options
1. Monorepo, Python + Swift + TypeScript.
2. Polyrepo per service.
3. Cross-platform mobile (Flutter/React Native) for capture.

## Decision
Option 1. Capture is native Swift (AVFoundation, VideoToolbox, Core ML; cross-platform frameworks add a layer
exactly where we need low-level control). The backend and ML are Python 3.12 with uv. All UIs are one TypeScript
web app (PWA), so the bench works on iPad, Android tablets and laptops (see ADR-0020).

## Consequences
Three toolchains, but each is the boring default for its domain. Android capture needs a separate Kotlin app
(ADR-0019). The shared contract is the segment/stream protocol and JSON Schemas.
