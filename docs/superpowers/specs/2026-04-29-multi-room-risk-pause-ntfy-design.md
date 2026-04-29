# Multi-Room Risk Pause With ntfy Design

## Goal

Stop the multi-room scheduler immediately when a risk-control page appears, record the pause details, and send a phone notification through ntfy so the operator can inspect the session manually.

## Trigger Conditions

The scheduler pauses the entire run when a capture exception exposes a risk-control stop reason:

- `abnormal_page`
- `login_required`
- `blocked_or_verification`
- `manual_review_required`

These reasons cover abnormal popups, verification pages, login-required pages, and similar anti-abuse or account-state interruptions. The system only pauses and alerts. It does not solve captchas, bypass checks, change IPs, or automatically evade risk control.

## Pause Behavior

When a risk-control trigger fires:

- no more rooms are captured in the current process;
- the scheduler result records `paused=true`;
- the result includes `paused_at`, `paused_room_id`, `pause_reason`, `pause_message`, and `pause_screenshot_path` when available;
- the Markdown report includes a pause section;
- the CLI exits non-zero because `failure_count > 0`;
- previously captured screenshots and JSON files are preserved.

## ntfy Notification

Configuration uses one environment variable:

```powershell
$env:MULTI_ROOM_PAUSE_NTFY_URL = "https://ntfy.sh/your-private-topic"
```

When set, the CLI sends a POST request to that URL. The request body is the pause message. The request uses ntfy headers for title and high priority. If notification sending fails, the run remains paused and records `pause_alert_error`; notification failure never resumes capture.

## Compatibility

The existing multi-room features remain unchanged:

- independent room timers;
- CSV hot add/remove/disable;
- CSV hot interval changes;
- CSV hot screenshot wait range changes.

Existing commands continue to run without ntfy configuration; they will pause and report locally but skip phone notification.
