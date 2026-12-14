# ADR-0004: SRT ingest + segment store-and-forward; 1080p60 main + 4K detail crops

- Status: Proposed · Date: 2026-11-18 · Depends on owner decision Q2 (bounded encrypted phone buffer)

## Context
Requirements: low latency for the bench, **no data loss** across outages, and enough resolution for jersey
numbers (≈ 20 px digits need 4K at far court; doc 05 §1). Gym uplinks are often < 15 Mbps.

## Options
1. **WebRTC** ingest: lowest latency, but congestion control drops and degrades frames to stay live. Completeness is
   not a goal of the protocol. Good for preview, wrong for an evidence stream.
2. **SRT**: built for contribution links, ARQ retransmission within a latency window, AES encryption, MPL-2.0
   library (libsrt), MIT server (MediaMTX).
3. **LL-HLS / RTMP**: LL-HLS is a distribution format; RTMP is TCP and dated, and HEVC support is non-standard.
4. Upload-only (no live).

Resolution options: (a) stream 4K (25–40 Mbps: infeasible in most gyms); (b) stream 1080p only (no reliable
numbers); (c) **1080p60 main + on-device-selected 4K upper-body crops** (est. 2–4 Mbps).

## Decision
SRT for the live path, plus **fMP4 segments with sequence numbers and hashes in an encrypted, bounded ring buffer**
on the phone. The server ACKs the highest contiguous sequence, and gaps are backfilled over HTTPS resumable upload.
Resolution: option (c), validated by the M1 spike (crop bitrate, OCR legibility, thermal load).

## Consequences
Owner requirement (2026-12-14, limited phone storage): the buffer is **visible and controllable** in
the capture app or page. It shows the space used, has a user-set cap (default 5 GB), a "delete now"
button, and deletes each segment as soon as the server confirms it. It is "hidden" only from Photos
and iCloud, never from the user.

The phone holds up to about 3 h of encrypted segments when offline. **This conflicts with "the phone never stores the
game" unless the owner accepts a bounded, encrypted, auto-deleted transient buffer (Q2).** If refused, outages
lose data and the requirement "resume without data loss" cannot be met. Revisit if the M1 spike shows crop
selection misses players (fallback: 4K at 15 fps detail stream).
