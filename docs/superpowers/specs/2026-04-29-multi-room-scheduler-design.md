# Multi-Room Scheduler Design

## Goal

Extend the current validated single-room 50-second capture flow into a multi-room scheduler. The first target is two Douyin live rooms under one account, while keeping the implementation open to more rooms later.

## Compatibility And Rollback

- Keep `python -m douyin_capture.cli single-room` unchanged.
- Keep `scripts/run-single-room.cmd` unchanged.
- Add new files and a new `multi-room` CLI command instead of replacing the previous single-room command.
- Use timestamped report paths by default for multi-room runs so prior reports are not overwritten.
- Screenshot and metadata output already use timestamp plus UUID filenames, so previous capture results remain on disk.
- Commit the new behavior separately so the previous code version can be restored with git if needed.

## Room Configuration

Multi-room capture reads a CSV file with these columns:

```csv
room_id,url,enabled,interval_seconds,notes
room-001,https://live.douyin.com/first,true,50,first room
room-002,https://live.douyin.com/second,true,50,second room
```

`enabled=false` removes a room from future scheduling. Adding a new `enabled=true` row while the process is running adds that room to the scheduler. Empty `interval_seconds` uses the default 50 seconds.

## Scheduling

Each live room owns its own next capture time.

- New rooms are due immediately after the next config reload.
- Existing rooms keep their next due time when the CSV is reloaded.
- Removed or disabled rooms are removed from scheduler state and are not captured again.
- After each capture attempt, that room's next due time becomes capture finish time plus its configured interval.
- If two rooms are due together, captures are performed sequentially, but only those rooms' own next due times are advanced.

## CLI And Script

Add:

```powershell
python -m douyin_capture.cli multi-room --rooms-csv .\single-room-rooms.csv --account-id douyin-002-edge
.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
```

Useful defaults:

- `interval_seconds`: 50
- `reload_seconds`: 5
- screenshot page wait: random 8 to 10 seconds
- browser channel: `msedge`
- output directory: `.\data\single-room\output`
- report directory: `.\data\single-room\reports`

The process is intended to keep running until the user presses `Ctrl+C`. A `--max-captures` option exists for dry-run/debug verification.

## Testing

Add tests for:

- loading multi-room CSV and filtering disabled rows;
- dynamic removal and addition while preserving each room's independent timer;
- CLI dry-run from repo root;
- Windows `.cmd` wrapper defaults.
