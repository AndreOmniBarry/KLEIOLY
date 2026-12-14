# ADR-0021: Free-tier prototype path until proof of viability

- Status: Proposed · Date: 2026-12-14

## Context
Budget is zero until viability is proven. Hardware: iPhone 15 Pro; MacBook Air 2014 on Big Sur 11.7
(4 GB RAM). The newest Xcode for Big Sur (13.x) predates iOS 17, so it cannot build to the
iPhone 15 Pro. No paid Apple Developer account.

## Decision
1. **Capture, no Xcode needed:**
   a. Stock iPhone Camera app, 4K60, tripod; upload the file after the game.
   b. A capture web page opened in Safari on the iPhone (camera access via the browser, upload
      in chunks with the Q2 buffer rules). Needs no Mac, no App Store and no developer account,
      and is tested straight from the phone. Resolution and frame-rate limits of Safari capture
      must be measured before relying on it.
   A native iOS app waits for funding (a newer Mac, or a rented cloud Mac, plus the paid developer
   account for TestFlight).
2. **Processing:** post-game only, on free GPU notebooks (Kaggle or Google Colab free tiers), using
   the same Python packages from this repo.
3. **Storage:** free object-storage tiers for adult, consented prototype footage only. The consent
   form names the processing location. No minors' data until the residency setup in ADR-0015 exists.
4. **Development:** in cloud environments; the 2014 Mac is used only as a browser/terminal.

## Consequences
No live mode in the prototype, and therefore no SRT or phone ring buffer yet (Q2 is deferred). The
first demo is post-game, which matches doc 11. Revisit once there is budget or a newer Mac.
