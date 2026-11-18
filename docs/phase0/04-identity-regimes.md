# 04 · Identity without jersey numbers

Requirement (2026-11-18): many games have no usable numbers. Examples include scrimmages, practice sets,
pickup, "white vs black", reversible pinnies, bibs over mixed shirts, and shirts vs skins. The system must
still separate teams, keep players distinct, attribute events, and be honest about how much accuracy is lost.

## 1. Identity regimes

Every game declares a regime at setup (with auto-suggestion from the first minute of video). The regime is a
**certification axis** (doc 08), because attribution accuracy differs substantially between regimes.

| Regime | Team signal | Individual signal | Typical setting |
|---|---|---|---|
| `numbered` | Kit colour | Jersey number (OCR + voting) + roster + re-ID | Official games, leagues |
| `colour_only` | Shirt colour (for example white vs black; may be mixed shades within a team) | Re-ID + human binding + court continuity | Scrimmages, practices |
| `shirts_skins` | Garment present vs absent on the torso | Re-ID (shorts, shoes, sleeves, build, hair/headwear) + human binding | Pickup, practice |
| `pinnies` | Pinnie/bib colour over arbitrary shirts | Re-ID of the underlying clothing + human binding; pinnie numbers if present | Academy drills, sets |
| `mixed` | Partial or inconsistent kits | Re-ID + human binding; team often inferred from play direction | Pickup |

## 2. How identity works without numbers

Identity is a three-level hierarchy, and stats attach at the middle level:

1. **Track**: a continuous detection chain from the online tracker. It breaks at occlusions.
2. **Participant**: a game-local player slot ("A3", "White 3", "Skins – tall, red shoes"). Tracklets are
   stitched into participants by the offline global association (and incrementally online).
3. **Person**: a persistent identity across games, linked to a participant only by a binding: roster plus
   number (numbered), a human tap, or a confirmed suggestion.

A participant can have a full stat line and clips before it is bound to anyone. Binding later re-attributes
everything in one event (`identity_binding`), and projections rebuild.

### Signals used (and those that are not)

| Used | Not used, by policy |
|---|---|
| Clothing appearance (shirt/shorts/shoes colour and texture, sleeves, socks, headbands), learned with DINOv2-based re-ID fine-tuned on our tracklets | **Face recognition**: biometric data (GDPR Art. 9, amended COPPA, NDPA sensitive data); excluded in v1 (Q6) |
| Body proportions from pose (relative limb ratios, height in metres from homography) | **Skin tone** as a team or identity feature, which is ethically unacceptable and unreliable |
| Court continuity (motion model in metres, maximum speed about 9 m/s) | Gait biometrics as a cross-game identifier |
| Team constraint (two teams of five on court; substitutions only at dead balls) | |
| Human bindings from the bench | |

### Shirts vs skins specifically
Team assignment uses a **garment-presence classifier** on the torso region: does a shirt cover the torso,
yes or no? It is trained on garment boundaries such as necklines and sleeves, not on skin colour. Fairness
requirement: the classifier and the re-ID model are evaluated sliced by skin tone (annotated with the Monk
Skin Tone scale on a consented evaluation subset) and by lighting. A gap of more than 2 percentage points
between slices blocks release (doc 07 §6). Within the skins team, re-ID relies on shorts, shoes, accessories,
build and position. It is the hardest regime, and we expect it to certify last.

### Pinnies
Pinnies are often loose, can flip and cover numbers. Team clustering is run on the pinnie region (the upper
torso) and re-ID on the full body, including the shirt underneath at the arm and hem. If pinnies have numbers,
the legibility gate and OCR still run, with lower prior trust.

## 3. Human binding: the critical path in unnumbered games

- **At tip-off**, the tablet shows a strip of the ten on-court participants, each as one clear crop and an
  auto-label ("White 1–5", "Black 1–5"). The operator taps a name from the roster for each. This takes about
  20–30 s and is optional; the game proceeds unbound.
- **After substitutions** (detected as a new participant entering at a dead ball), the tablet asks
  "Who came in?" with one card.
- **Uncertain re-ID**: when the stitcher's best match for a re-appearing track is below threshold, it does not
  guess. It creates a provisional participant and raises a "Same player as …?" card with the top-2 candidates
  side by side. Answering merges or keeps them separate.
- **No operator** (practice with nobody on the tablet): everything stays unbound. Post-game, the coach binds
  each participant once from a gallery (about 1 minute for 10–15 people), and all stats re-attribute.
- **Within-team swaps** are the main silent error mode: two teammates in the same plain white shirt crossing in
  traffic. The stitcher computes a swap risk at every close interaction. Events whose attribution depends on a
  high-risk crossing are marked `id_switch_risk` and lower their attribution confidence, which pushes them to
  review.

## 4. Across games (persistent person identity) without numbers

- **Only explicit bindings link a participant to a person.** No automatic cross-game recognition is done in v1,
  because the clothing changes and the strong signal (face) is excluded.
- Within one org, the binding UI suggests likely persons using stored, consented **per-game appearance
  descriptors** of the participant's clothing for that day only. The descriptors are deleted with the game's
  tracking data according to retention, so they never become a persistent biometric template.

## 5. Expected accuracy impact (hypotheses to measure, not claims)

| Regime | Team assignment | Within-game identity continuity | Event attribution vs numbered |
|---|---|---|---|
| numbered | Very high | High (numbers re-anchor) | Baseline |
| colour_only | Very high | Medium; swaps within the team in traffic | Lower; depends on binding and swap-risk review |
| pinnies | High (lower if pinnies are mixed) | Medium | Lower |
| shirts_skins | High for garment presence; fairness slices are mandatory | Medium-low within skins | Lowest; certified last |

These go into the M2/M3 evaluation as explicit hypotheses with pre-registered thresholds (doc 08). Until
measured, unnumbered player-level stats are **Uncertified**, team-level stats (team points, team shot chart)
can certify sooner because they do not need individual identity, and every unnumbered player stat is shown
with its participant label and binding source.

## 6. Data implications

Unnumbered regimes need their own training and test data: practices and scrimmages are also the easiest
footage to get (doc 06 §3, path B). The minimum viable dataset includes at least 10 colour-only and 5
shirts-vs-skins sessions in training and separate venues in the frozen test set (doc 07 §1).
