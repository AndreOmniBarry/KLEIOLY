# Consent and notice templates (DRAFT: requires counsel review)

These are engineering drafts to make the consent model concrete. **They are not legal advice and must not be
used until reviewed by counsel in each jurisdiction** (Nigeria NDPA 2023 + GAID 2025, GDPR member state,
COPPA where US under-13s are involved).

| File | Who signs | Purpose |
|---|---|---|
| [consent-adult.md](consent-adult.md) | Players 18+ | Recording, analytics, optional training use, optional public Passport |
| [consent-guardian-and-assent.md](consent-guardian-and-assent.md) | Parent/guardian of players under 18, plus the child's assent | Same scopes with stricter defaults |
| [venue-recording-notice.md](venue-recording-notice.md) | Posted at the venue | Informs spectators, officials and staff |

Each signed form becomes a `ConsentRecord` (doc 03) with a version id. Scopes are separate, opt-in tick boxes,
never bundled. Revocation is possible at any time from the Passport settings or through the org admin.
