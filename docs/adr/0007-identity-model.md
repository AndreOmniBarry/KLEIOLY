# ADR-0007: Layered identity (track → participant → person), identity regimes, no face recognition

- Status: Proposed · Date: 2026-11-18

## Context
Many games have no numbers (scrimmages, colour-vs-colour, pinnies, shirts vs skins). Faces are the strongest
re-ID cue, but they are biometric data under GDPR Art. 9, amended COPPA and NDPA, and most early users are minors.

## Options
1. Require numbered jerseys. This excludes about half of grassroots usage.
2. Face recognition for identity, which carries high legal and ethical exposure.
3. Layered identity with game-local participants, clothing/body re-ID, human binding, and certification per regime.

## Decision
Option 3 (doc 04). `identity_regime` is a Game attribute and a certification axis. Stats attach to participants;
persons attach only through explicit bindings. No face recognition, no skin-tone features, no persistent
appearance templates across games.

## Consequences
Unnumbered player-level stats need human binding and will certify later. Team-level stats are unaffected.
Shirts-vs-skins requires the fairness gate (skin-tone-sliced evaluation). Revisit face recognition only by a
new ADR with counsel sign-off, and never for minors.
