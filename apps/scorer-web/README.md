# Scorer page (ground-truth logger)

During a filmed game, a helper on a phone:
1. taps **"video starts recording"** at the moment recording starts (this is the sync point);
2. taps a team's **MADE** or **MISSED** the moment each shot result happens, optionally typing the shooter's number or description first. A **Free throw** toggle applies to the next tap;
3. taps the **FOUL** button of the team that fouled when the whistle goes, with the player's number or description first if known. The free-throw toggle stays set, ready for the shots that follow;
4. taps **Save log** at the end, which gives a `kleioly-scorer-log/1` JSON file.

The log autosaves on the phone. **Undo** marks an entry deleted, and it can be restored.

The log counts as noisy labels, not ground truth, until reviewed against the video (doc 06 §4). Compare it with the pipeline's output:

```bash
uv run python -m kleioly_eval.compare --pred events.json --truth scorer-log.json
```

If the median timing error shows a constant lag, pass it with `--offset <seconds>`.
The compare tool reports results per event type. A single game gets Wilson intervals and is marked as not for certification.
