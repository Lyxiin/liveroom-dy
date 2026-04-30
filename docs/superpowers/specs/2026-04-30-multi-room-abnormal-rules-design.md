# Multi-Room Abnormal Rules Design

## Goal

Let the operator decide, per abnormal stop reason, whether the multi-room scheduler records the abnormal result, pauses all rooms, and sends a phone notification.

## Rule File

The scheduler accepts an optional CSV file through `--abnormal-rules-csv` or `MULTI_ROOM_ABNORMAL_RULES_CSV`. The file is hot-reloaded on the same cycle as `rooms_csv`.

```csv
stop_reason,record,pause,notify,enabled,notes
login_required,true,true,true,true,manual login required
blocked_or_verification,true,true,true,true,captcha or verification
abnormal_page,true,true,true,true,abnormal popup or page
server_error,true,false,false,true,server page, keep running
live_ended,true,false,false,true,ended room, keep running
manual_review_required,true,true,true,true,manual review needed
```

Supported `stop_reason` values are `login_required`, `blocked_or_verification`, `abnormal_page`, `server_error`, `live_ended`, and `manual_review_required`.

## Actions

- `record=true`: include the failure in the scheduler result/report and allow OSS upload plus PostgreSQL record writing.
- `record=false`: do not include the failure in scheduler result/report and do not upload/write the abnormal capture to OSS/PostgreSQL. The local abnormal screenshot and metadata JSON remain preserved for manual debugging.
- `pause=true`: stop the whole scheduler after the abnormal capture.
- `notify=true`: send an ntfy alert when the abnormal capture appears, even if `pause=false`.
- `enabled=false`: ignore that row; the fallback action is record locally in the run result but do not pause or notify.

## Compatibility

If no abnormal rules CSV is configured, existing behavior remains: all failures are recorded, `MULTI_ROOM_PAUSE_STOP_REASONS` controls pause reasons, and ntfy notification is sent only when a pause occurs.
