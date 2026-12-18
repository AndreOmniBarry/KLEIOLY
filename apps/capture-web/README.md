# Safari capture page (prototype, ADR-0021 §1b)

A single static page. Open it on the iPhone in Safari over HTTPS to:
- enter the game details (identity regime, team looks, rule set) and confirm consent;
- frame the shot with rim guides, and see the real resolution and frame rate Safari gives;
- record in 4 s chunks into on-device storage, which survives a crash, within a user-set cap (ADR-0004: visible, capped, "Delete now");
- save the video to Photos/Files through the share sheet, plus a JSON file of the game details.

There is no upload yet (no server). The stock Camera app still gives better video (4K, locked exposure).
Use this page when the game details and the setup checks matter more.

Tested in headless Chromium with a fake camera: a 9 s recording came out as 1080p H.264 + Opus MP4.
It has not been tested on a real iPhone yet, and Safari's limits must be measured there.
