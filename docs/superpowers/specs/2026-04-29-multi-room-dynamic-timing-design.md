# Multi-Room Dynamic Timing Design

## Goal

Extend the hot-reload multi-room scheduler so operators can change each room's capture interval and screenshot wait range while the process is running.

## CSV Contract

The scheduler continues to accept the existing CSV shape:

```csv
room_id,url,enabled,interval_seconds,notes
```

It also accepts the expanded shape:

```csv
room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes
```

If `wait_min_seconds` or `wait_max_seconds` is empty or missing, the process-level defaults are used. Defaults remain `interval_seconds=50` and `wait_min_seconds/wait_max_seconds=8/10`.

## Hot Reload Rules

- Adding a new enabled room makes it due immediately after the next CSV reload.
- Disabling or removing a room removes it from future scheduling after the next CSV reload.
- Changing a room's `interval_seconds` recalculates that room's next due time from its last capture finish time.
- Shortening an interval can make the room due immediately if the new due time has already passed.
- Lengthening an interval pushes that room's next due time later.
- Changing a room's wait range takes effect on that room's next capture attempt.
- Other rooms keep independent timers; changing one room does not reset another room.

## Browser Wait Integration

The CLI keeps using `PatchrightBrowserWorker`'s existing `wait_after_load_seconds` hook. A small mutable controller stores the currently selected room's wait range. The scheduler updates that controller before each capture, so the browser waits after page load and before screenshot using that room's latest random range.

## Compatibility

- Existing `single-room` behavior remains unchanged.
- Existing multi-room CSV files without wait columns remain valid.
- Existing output files are not overwritten because screenshot and JSON filenames already include timestamp plus UUID, and multi-room reports remain timestamped by default.
