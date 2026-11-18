# ADR-0015: One cloud provider, one region per residency zone

- Status: Proposed (pending Q1) · Date: 2026-11-18

## Context
NDPA cross-border rules, GDPR Chapter V, minors' data. GPU availability differs by region; African regions have
limited GPU supply (verify quotas).

## Options
1. A hyperscaler with an Africa region + an EU region (for example AWS af-south-1 Cape Town + eu-central-1), GPUs
   where available.
2. A GPU specialist cloud for workers + a hyperscaler for data, which needs a transfer analysis.
3. A single global region, which is non-compliant for some customers.

## Decision
Tentatively option 1: org data is pinned to its residency zone at creation; workers run in-zone. If in-zone GPU
quota is unavailable, processing in the EU zone requires a documented transfer basis in the DPA. Final choice
after Q1 and a quota check.

## Consequences
Infrastructure is duplicated per zone (OpenTofu modules make this cheap); no cross-zone joins. The analyst
"global" view only spans zones a user is entitled to.
