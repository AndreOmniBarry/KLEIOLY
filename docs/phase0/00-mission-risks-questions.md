# 00 · Mission, hardest risks, clarifying questions, working assumptions

Date: 2026-11-18 · Status: for review

## 1. The mission in my own words

Turn one phone on a tripod into a trustworthy, rule-aware scorer and tracker for basketball at any level,
including untidy grassroots and practice settings. For every possession it should say who did what, when
and where on the court, and how sure it is. Low confidence goes to a fast human check rather than being
guessed. Confirmed events go into an immutable log that every stat, chart, ranking, report and Player
Passport is rebuilt from, so any number can be traced back to the clip and model version that produced it.

The product is not "AI stats". It is **stats a coach can trust**, with an honest, measured statement of where
automation is reliable (Certified), where it is close (Provisional), and where a human still has to drive
(Uncertified). The data flywheel of corrections, retraining and gated release is how coverage grows. Because
of that, the training and release discipline matters as much as any model.

A product requirement added on 2026-11-18: many games have **no usable jersey numbers**: scrimmages,
practice sets, pickup, "white vs black", reversible pinnies over the same colours, shirts vs skins. Identity
and team assignment must work without numbers, and the system must say how much that costs in accuracy
(see [04-identity-regimes.md](04-identity-regimes.md)).

## 2. The three hardest technical risks

### Risk 1: Player identity and attribution from one wide, fixed, elevated camera
Every stat below the team level depends on knowing which player did something. From a single wide view, players
are 60–150 px tall at 1080p. They occlude one another constantly in the paint, look alike within a team, and
leave the frame or the court during substitutions. Jersey numbers on the far side are about 8–12 px tall at
1080p (a number about 0.18 m tall, roughly 55 px/m across a frame that covers about 35 m). That is below
what scene-text recognisers read reliably. In unnumbered games the number signal disappears altogether.
Identity switches after a crowded rebound silently move stats to the wrong player, which does the most damage
to trust.
**Mitigations:** a detail channel at 4K (doc 05 / ADR-0004), legibility-gated number reading with temporal voting
(ADR-0008), team-constrained offline tracklet stitching, a one-tap "name this track" binding on the bench,
and certifying attribution separately per identity regime.

### Risk 2: Ball state and event semantics (who shot, who rebounded, was it a block, steal or deflection)
The ball is about 13 px at 1080p across the court, blurs in motion, is often held or hidden, and from an
elevated view its height is ambiguous (2D image position does not give 3D position). Shot release, rim
outcome, tip-ins, blocks and steals happen within a few frames, often inside a crowd. Assists and turnovers
are judgment calls where human scorers also disagree. Fouls cannot be read from video alone; they need the
whistle, the referee signal and context.
**Mitigations:** high frame rate (60 fps) for ball and rim, a rim-region model for make/miss, audio cues (rim and
whistle), possession-state constraints from the rule engine, and explicit "ambiguous, send to review" outputs.
Feasibility is stated per event type in doc 09, and rare events (blocks, steals) will stay Provisional for a
long time **because certification needs hundreds of examples per slice** (doc 08 §3).

### Risk 3: Labelled data volume and diversity, with one human
Certification needs held-out test sets from unseen venues with enough events per slice for the lower
confidence bound to clear the threshold. For example, certifying block recall at ≥ 0.75 when the true recall
is 0.78 needs about 800 blocks in the frozen test set. That is on the order of 100+ games. No openly
licensed basketball dataset with event and attribution labels is usable commercially: SportsMOT,
DeepSportradar and SoccerNet are all non-commercial (doc 01 §4). The data has to be ours, with consent, and
annotated mostly by one person.
**Mitigations:** partner pipeline (doc 06), model-assisted pre-labelling (SAM 2 propagation, detector
pre-labels), official box scores and play-by-play as time-aligned weak labels for numbered games, corrections
from the bench as a label stream, self-supervised pretraining on unlabelled consented footage, and
certifying narrow combinations first.

Close behind these: upload bandwidth in gyms (4K is not streamable on most gym connections; ADR-0004), and
minors' data compliance across NDPA, GDPR and amended COPPA (doc 06 §6).

## 3. Clarifying questions (one batch)

I have proceeded with the working assumption shown for each. Changing any of them changes the docs noted.

| # | Question | Working assumption | Affects |
|---|---|---|---|
| Q1 | Which market goes first: Nigeria/West Africa, US, EU? Where are the first pilot partners likely to be? | Nigeria first for pilots, with US/EU customers expected. Data residency: EU and Africa zones from day one, US later. | ADR-0015, doc 05 costs, doc 06 legal |
| Q2 | **Phone storage conflict.** "The phone never stores the game" conflicts with "store-and-forward, resume without data loss" when the connection is down for most of a game (common in gyms). Can the phone hold an **encrypted, app-private, bounded buffer** (for example up to 3 h), not in Photos, deleted automatically on server acknowledgement? | Yes. Without it, a dead gym connection means losing the game, so the guarantee of no data loss cannot hold. The buffer key is per session and is destroyed after acknowledgement. | ADR-0004, doc 02 |
| Q3 | What does "live" mean to a coach? Is 10–20 s behind real time acceptable for the bench box score? Some events, such as an assist, can only be finalised after the next action. | p50 ≤ 10 s and p95 ≤ 20 s from event to bench, with "pending" shown sooner. | doc 05 |
| Q4 | Monthly budget ceiling for cloud GPU, storage and annotation help during Phases 1–2? | $300–600/month cloud, no paid annotators initially. | doc 05, doc 07 §2 |
| Q5 | Devices on hand: which iPhone models, an iPad, a Mac for Xcode? Apple Developer account? | At least one iPhone 15 Pro or later (4K60 HEVC, A17+ Neural Engine), a Mac, and a developer account. | doc 11 M1 |
| Q6 | Face recognition is the strongest re-ID signal and also biometric data (GDPR Art. 9, amended COPPA, NDPA sensitive data). Should it stay excluded entirely? | **Excluded**, not even opt-in for adults, in v1. Appearance re-ID uses clothing, shoes, body shape and position only. | ADR-0007, doc 04 |
| Q7 | Who operates the bench tablet in practice: a coach, a team manager or a volunteer? Is a second person available at grassroots games? | Usually a team manager or volunteer; one or two taps per correction; often nobody at practices. | doc 02 UI, doc 08 |
| Q8 | What share of early usage is unnumbered (practice, scrimmage, pickup) versus official games? | About 50/50 at grassroots and academies, so the colour-only and shirts-vs-skins regimes are first-class from M2. | doc 04, doc 11 |
| Q9 | Is there a legal entity and access to counsel in Nigeria and the EU? The consent templates in docs/legal are drafts that need lawyer review. | Templates are drafts; counsel review before the first recording. | doc 06 |
| Q10 | Business model: per-team SaaS for everyone, or post-game-only and per-game tiers for grassroots, where per-team pricing may not cover GPU cost? | Tiered: post-game-only on cheaper batch compute for grassroots, live for college and above (doc 05 §4). | ADR-0018 |
| Q11 | Do you have relationships with referees or league scorers whose official score sheets and play-by-play we could use as weak labels (with permission)? | Possibly; this is treated as a high-value but unconfirmed source. | doc 06 §3 |

## 4. Challenges to the brief (with evidence)

1. **"Equal priority for grassroots to pro from day one"** is feasible for the data model and rule-sets but not
   for certification. Each {setup × venue × rule-set × event} combination needs its own test evidence. I
   propose certifying narrowly (one reference setup, indoor, two rule-sets) and widening as data accumulates.
   The UI is honest about everything else.
2. **Blocks, steals, deflections and fouls cannot be certified early.** The sample sizes in doc 08 §3 make that a
   matter of arithmetic, not pessimism. They will ship as Provisional or human-assisted.
3. **Jersey OCR from a 1080p wide stream is not reliable** at far-court distances. It needs the 4K detail
   channel or a closer/second camera.
4. **Televised mode is listed as Phase 2 in Scope and as Phase 4 in Phased Delivery.** I follow Phased Delivery
   (Phase 4) because it is a separate pipeline with separate rights review.
5. **Pro-level customers** already have optical tracking and official stat crews. Our value there is the
   scouting, query and clip layer, not replacing the official scorer. We should not claim "official" stats at
   any level.

## 5. Owner answers (2026-12-14)

| Q | Answer | Consequence |
|---|---|---|
| Q1 | Africa first; prototype first | Production data in AWS Lagos Local Zone + Cape Town (af-south-1) once pilots with minors start (ADR-0015). Prototype: adult volunteers only, consent states where data is processed |
| Q4 | Free first; budget only after proof of viability | ADR-0021 free-tier prototype path |
| Q5 | iPhone 15 Pro; MacBook Air 2014 (Big Sur 11.7, 4 GB); no Apple Developer account | The Mac cannot run an Xcode that supports iOS 17+. Custom iOS app deferred; prototype uses the stock Camera app (4K60 recording) and post-game upload (ADR-0021) |
| Q2 | Owner delegated (2026-12-14): bounded, encrypted, app-private buffer, auto-deleted after server confirms upload, crypto-shredded at game end | Applies to the custom capture app and the browser capture page; ADR-0004 assumption confirmed |
