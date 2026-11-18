# 03 · Data model and event schema

## 1. Principles

1. **Event-sourced core.** The event log is append-only and immutable. Box scores, lineups, possessions and
   analytics are projections that can be rebuilt from the log. A stat is reproducible from
   `(events, rule_set_version, projector_version)`.
2. **Corrections never edit.** A correction is a new event that `supersedes` an earlier one. The current view is
   the head of each supersession chain. History is the audit trail.
3. **Identity is layered.** Track, then game participant, then person. A stat can be attributed to "White #3
   (unbound)" before anyone knows who that is, and re-attributed when bound (doc 04).
4. **Every automated fact carries confidence, source, model version and a video reference.**

## 2. Entities

```mermaid
erDiagram
  ORGANIZATION ||--o{ TEAM : has
  ORGANIZATION ||--o{ MEMBERSHIP : grants
  LEAGUE ||--o{ COMPETITION : runs
  COMPETITION ||--o{ GAME : schedules
  TEAM ||--o{ ROSTER_ENTRY : lists
  PERSON ||--o{ ROSTER_ENTRY : appears_in
  PERSON ||--o{ CONSENT_RECORD : covered_by
  GAME ||--o{ GAME_SIDE : has
  GAME_SIDE ||--o{ PARTICIPANT : fields
  PARTICIPANT }o--o| PERSON : bound_to
  GAME ||--o{ CAPTURE_SESSION : recorded_by
  CAPTURE_SESSION ||--o{ SEGMENT : contains
  GAME ||--o{ TRACK : observed
  TRACK }o--o| PARTICIPANT : assigned_to
  GAME ||--o{ EVENT : logs
  EVENT }o--o| PARTICIPANT : attributed_to
  EVENT ||--o| CLIP : evidenced_by
  EVENT }o--o| EVENT : supersedes
```

| Entity | Key fields | Notes |
|---|---|---|
| Organization | id, name, residency_zone, retention_policy_id, full_game_recording (bool) | Tenant boundary. Row-level security on org_id everywhere. |
| Person | id (UUIDv7), display_name, birth_year, is_minor (derived), home_org_id | Persistent across games, seasons and teams. Contact data in a separate, more restricted table. **No face or biometric templates stored.** |
| ConsentRecord | person_id, scope[], granted_by (self/guardian), guardian_person_id, method, evidence_ref, granted_at, expires_at, revoked_at, version | Checked at ingest, at training-set build and at publish. |
| Team / RosterEntry | team_id, person_id, season, jersey_number (nullable), role | |
| Game | id, rule_set_id + version, competition_id (nullable), kind (official/scrimmage/practice/pickup), **identity_regime**, venue_id, scheduled_at | `identity_regime` ∈ {numbered, colour_only, shirts_skins, pinnies, mixed}; see doc 04. |
| GameSide | game_id, side (A/B), team_id (nullable for pickup), kit_descriptor | Kit descriptor such as "white", "black", "skins", "orange pinnie". |
| Participant | id, game_id, side, slot_label ("A3"), jersey_number (nullable), person_id (nullable), binding_source (roster/number_ocr/human/none) | Game-local identity. Stats attach here; persons attach through binding. |
| Venue | id, lighting_class, court_colour_class, indoor/outdoor, hoop_type, scoreboard (bool) | Feeds certification slices. |
| CaptureSession | id, game_id, device_model, os, app_version, camera_height_m, distance_m, fps, resolution, calibration_id | |
| Segment | session_id, seq, t_start, t_end, sha256, uri, received_via (live/backfill) | |
| Track | id, game_id, frames, team_posterior, participant_posterior (top-k), number_votes | Stored in Parquet; summary row in Postgres. |
| Event | see §3 | Postgres append-only table plus mirror to Parquet. |
| Clip | id, event_id, uri, t_in, t_out, retention_class (event/fullgame) | Event clips are always kept (subject to consent); full game is opt-in. |
| ModelRelease | id, component, version, artifact_uri, card_uri, gate_report_uri, status (shadow/production/retired) | |
| CertificationState | setup, venue_class, rule_set, identity_regime, event_type, state, evidence_report_uri, decided_at | Doc 08. |

## 3. Event schema (v1)

The machine-readable definition is [docs/schemas/event.v1.schema.json](../schemas/event.v1.schema.json). It
covers the fields required by the brief, plus what audit, identity regimes and certification need.

| Field | Type | Required | Meaning |
|---|---|---|---|
| event_id | UUIDv7 | ✓ | Time-ordered unique id. |
| game_id | UUID | ✓ | |
| seq | int64 | ✓ | Per-game monotonic append order (optimistic concurrency). |
| event_type | enum | ✓ | shot_attempt, rebound, assist, turnover, steal, block, foul, free_throw, substitution, timeout, period_start, period_end, jump_ball, violation, identity_binding. |
| outcome | enum/obj | per type | For example a shot: made/missed + points + shot_type (2pt/3pt/ft) + flags (and_one, tip, dunk). |
| participant_id | UUID? | | Game-local actor (doc 04). Null for team events or when unknown. |
| player_id | UUID? | | Resolved Person, if bound. Kept for the query layer; derived from the binding at write time and re-derived on re-binding. |
| team_side | A/B | ✓ for player events | |
| related | array | | Other participants with roles (assister, blocker, fouled_by, rebounded_from…). |
| game_time | {period, clock_ms, shot_clock_ms?} | ✓ | Game clock (from the engine; OCR as validation). |
| wall_time | {capture_ts, frame_index, session_id} | ✓ | Ties the event to the video. |
| court_xy | {x_m, y_m, sigma_m} | for located events | FIBA-normalised court frame, origin at centre, metres. Includes the location uncertainty. |
| confidence | object | ✓ | `{detection, outcome, attribution, location, overall}` each 0–1, calibrated. |
| source | enum | ✓ | auto, human, corrected. |
| status | enum | ✓ | pending, confirmed, needs_review, rejected. |
| supersedes | UUID? | | Prior event this one replaces. |
| actor | {kind: model/user, id} | ✓ | Model release id or user id. |
| model_versions | map | ✓ if auto | Component → version (detector, tracker, number, ball, event engine). |
| rule_set | {id, version} | ✓ | |
| identity_regime | enum | ✓ | Copied from the game for slicing. |
| certification | enum | ✓ | Certified / Provisional / Uncertified for this combination at write time. |
| video_ref | {clip_id?, segment_seq_range, t_in, t_out} | ✓ for auto | |
| review_reasons | array | | foot_on_line, contact, deflection, low_attribution, id_switch_risk… |
| evidence | object | | Track ids, ball trajectory id, audio cue ids (for debugging and training). |

## 4. Storage choices (ADR-0010)

- **Postgres** (managed): event store (append-only table, `(game_id, seq)` unique, insert-only role), read models,
  tenancy, consent and audit. One database is boring and well understood.
- **Parquet on object storage** for tracking data (per game: frames × entities ≈ 10–20 M rows) and an analytics
  mirror of events. **DuckDB** for analytics queries and offline evaluation.
- **Object storage** for segments and clips, with lifecycle rules for retention and crypto-shredding per org key.
- Rebuild test in CI: drop the read models, replay the events, and assert byte-identical box scores.

## 5. Privacy by design in the model

- Minor status is derived from birth year and drives stricter defaults: Passport private by default, no public
  search, guardian-controlled sharing.
- Deletion: person erasure crypto-shreds clips that show only that person's events, replaces `player_id` with
  a tombstone in projections, and keeps anonymised events (team totals stay correct). Erasure is logged.
- Training-set builders join on ConsentRecord with `scope ∋ "model_training"` at build time. Revocation removes
  the person's data from future dataset versions (doc 07 §4).
