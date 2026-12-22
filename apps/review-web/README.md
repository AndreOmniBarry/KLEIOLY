# Shot review page

Check the pipeline's shots against the video before anyone sees the numbers, and fix them.

1. Open `index.html` (any browser, no server needed). Choose the game video and the `events.json`
   from the pipeline. Type the team names if you like.
2. Each shot plays from 3 s before to 3.5 s after. Set the result, team and type (2, 3 or free
   throw), and optionally the shooter (a number or a description, never a name you don't have
   consent for). **Confirm and next**, or **Not a shot** for false alarms.
3. Shots the system missed: pause on the shot and press **Add missed shot here**.
4. **Save reviewed events** gives `events-reviewed.json`. Progress also autosaves on this device.

Keys: M made, X missed, A/B team, U not sure, 2/3/F type, Enter confirm and next, Del not a shot,
R replay, S add shot here, J/K previous or next, Space play or pause, arrows ±1 s.

The saved file keeps the log append-only (doc: `kleioly_schema.effective_events`): a confirmed
shot gets `status: confirmed`, a false alarm `status: rejected`, a fix becomes a new
`source: corrected` event that `supersedes` the original, and an added shot is a `source: human`
event. Unchecked shots stay as the system had them.

Use it for:

```bash
python -m kleioly_report events-reviewed.json report.html        # report from reviewed shots
python -m kleioly_eval.compare --pred events.json --truth events-reviewed.json   # accuracy, one game
```

Reviewed events count as labels only for footage with a consent record (doc 06). One reviewer is
one opinion; how labels are double-checked for the frozen test set is not decided yet.
