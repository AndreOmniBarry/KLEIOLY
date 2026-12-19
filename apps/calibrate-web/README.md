# Court calibration page

Maps the image of a **fixed** camera onto the court in metres, so each shot gets a position and a
2-or-3 estimate. A handheld or panned camera cannot be calibrated this way.

1. Take one still from the video, such as a screenshot of a frame with a clear view of the floor.
2. Open `index.html` (any browser, no server needed), choose the still and the rule set.
3. Pick a landmark in the list, then tap exactly where it is on the floor. Tap at least 4
   spread-out landmarks; 6 or more is better. "Left" and "right" are as the camera sees them, and
   "near" is the sideline closest to the camera.
4. The yellow lines show the court the taps imply. They should sit on the real lines. Each landmark
   shows its error in cm: red means over 30 cm, so re-tap it or clear it.
5. **Save calibration** gives `court-calibration.json` (`kleioly-court-calibration/1`).

Use it with the shot demo:

```bash
python analyze.py dets.json VIDEO out.mp4 events.json --calibration court-calibration.json
```

Each shot then gets `court_xy` (metres, with `sigma_m`), `outcome.points_value` and
`outcome.p_three`. A shot within 10 cm or 2 sigma of the 3-point line is flagged `foot_on_line` for
review. The position comes from the shooter's feet (bottom of the player box) when they last held the
ball, so a shot where the feet are hidden or the player is in the air is less reliable.

The page keeps a copy of the court sizes; `packages/kleioly_vision/tests/test_calibrate_web.py`
checks it against the rule files. The key and free-throw sizes there are still **unverified**.
