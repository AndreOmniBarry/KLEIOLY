# Filming guide: first consented game (one page)

For the first footage we can train and measure on. Full protocol: docs/phase0/06-data-access-strategy.md §4.

## Before the game
1. **Consent first.** Every player signs on the consent page (apps/consent-web), which saves a
   consent record file, or on paper with docs/legal/consent-adult.md. Under-18s also need
   docs/legal/consent-guardian-and-assent.md. Put up docs/legal/venue-recording-notice.md at the door.
   Get the gym or coach's OK in writing (a message is fine).
   No signature means that player must not be filmed. If you can't avoid them, do not record.
2. **iPhone settings.** Settings → Camera → Formats: **Most Compatible** (H.264 plays in every browser,
   including Chrome and older Macs). Record Video: **1080p at 30 fps** (the pipeline samples 15 fps,
   so 60 fps only doubles the upload). **HDR Video off**. Charge to 100%, enable Airplane mode, and
   make sure there are at least 15 GB free.
3. **Tripod.** A ~$15 phone tripod. If there is no tripod, prop the phone on a balcony or bleacher, but **never handheld**.

## Placement
- At **half court**, 2–4 m behind the sideline, as **high** as you can (bleachers, balcony, tripod on a chair).
- **Landscape** (sideways). The **whole court and both rims** fit in frame, with some space above the rims.
- Tap and hold on the court to lock focus and exposure (AE/AF LOCK). **Do not zoom or move the phone** once recording starts.

## Recording
- Hold still for 10 s before tip-off. Record **10–15 minutes** of real play, in one continuous take. Do not cut.
- If teams have no numbers, write down how to tell them apart (e.g. "white vs black", "shirts vs skins", "pinnies").
- Valuable: a friend logs every shot on the scorer page (apps/scorer-web). They tap "video starts recording" at the same moment you press record.

## After
- Court setup (apps/calibrate-web): open the **video file itself**, not a screenshot. A phone
  screenshot has a different shape, and the pipeline now ignores a calibration that does not
  match the video.
- AirDrop the video to the Mac, or upload it to Google Drive and share the link.
- Send the signed consent forms (photos are fine) along with it. Footage without consent records is not used.
