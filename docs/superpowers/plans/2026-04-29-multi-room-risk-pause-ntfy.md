# Multi-Room Risk Pause ntfy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pause the multi-room scheduler on risk-control pages and send a phone notification through ntfy.

**Architecture:** Add a pause event DTO to `multi_room.py` and stop the scheduler when capture exceptions expose risk-control stop reasons. Keep notification as an injected callback so scheduler logic is testable without network access. Add an `NtfyAlertClient` to `alerting.py` and wire it through the multi-room CLI using `MULTI_ROOM_PAUSE_NTFY_URL`.

**Tech Stack:** Python standard library, existing capture abnormal-page exceptions, ntfy HTTP POST, `unittest`, Windows `.cmd` wrapper.

---

## File Structure

- Modify `src/douyin_capture/multi_room.py`: pause event DTO, risk-control stop reasons, pause result fields, report rendering, alert callback.
- Modify `src/douyin_capture/alerting.py`: ntfy client for text notifications.
- Modify `src/douyin_capture/config.py`: read `MULTI_ROOM_PAUSE_NTFY_URL`.
- Modify `src/douyin_capture/cli.py`: add CLI option/env wiring and ntfy callback.
- Modify `tests/test_multi_room.py`: scheduler pause test.
- Modify `tests/test_alerting.py`: ntfy HTTP request test.
- Modify `tests/test_cli_invocation.py`: CLI ntfy wiring test.
- Modify `README.md` and `docs/single-room-600x3-runbook.md`: document ntfy setup.

### Task 1: Scheduler Pause

- [ ] **Step 1: Write failing scheduler test**

Add a test where a fake worker raises `InvalidCaptureContentError` with `stop_reason="blocked_or_verification"` and a screenshot path. Assert the scheduler captures no further rooms, returns `paused=true`, records pause fields, and calls `pause_alert_fn` once.

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_multi_room.MultiRoomSchedulerTests.test_scheduler_pauses_all_rooms_on_risk_control_failure -v`

Expected: FAIL because pause fields and callback do not exist.

- [ ] **Step 3: Implement pause event**

Add `MultiRoomPauseEvent`, `RISK_CONTROL_STOP_REASONS`, and `pause_alert_fn` to `run_multi_room_scheduler`. On matching exception stop the loop after recording failure and pause details.

- [ ] **Step 4: Run scheduler tests and verify GREEN**

Run: `python -m unittest tests.test_multi_room -v`

Expected: PASS.

### Task 2: ntfy Client

- [ ] **Step 1: Write failing ntfy test**

Add a test that verifies `NtfyAlertClient.send_text` POSTs UTF-8 text to the configured URL with `Title` and `Priority` headers.

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_alerting.AlertingTests.test_ntfy_client_sends_text_payload -v`

Expected: FAIL because `NtfyAlertClient` does not exist.

- [ ] **Step 3: Implement ntfy client**

Use `urllib.request.Request` with method `POST`, body as UTF-8 text, headers `Content-Type: text/plain; charset=utf-8`, `Title`, and `Priority`.

- [ ] **Step 4: Run alerting tests and verify GREEN**

Run: `python -m unittest tests.test_alerting -v`

Expected: PASS.

### Task 3: CLI Wiring

- [ ] **Step 1: Write failing CLI test**

Patch `PatchrightBrowserWorker` to raise `InvalidCaptureContentError`, patch `NtfyAlertClient`, set `MULTI_ROOM_PAUSE_NTFY_URL`, run `multi-room`, and assert exit code `1`, JSON has `paused=true`, and the fake ntfy client received one message.

- [ ] **Step 2: Run test and verify RED**

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_multi_room_sends_ntfy_and_exits_on_risk_pause -v`

Expected: FAIL because CLI does not wire ntfy pause alerts.

- [ ] **Step 3: Implement CLI/env wiring**

Add `multi_room_pause_ntfy_url` to `AppConfig`. Add `--pause-ntfy-url` to `multi-room`. Build a callback with `NtfyAlertClient` when URL is present and pass it to `run_multi_room_scheduler`.

- [ ] **Step 4: Run CLI test and verify GREEN**

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_multi_room_sends_ntfy_and_exits_on_risk_pause -v`

Expected: PASS.

### Task 4: Docs And Verification

- [ ] **Step 1: Document ntfy setup**

Add `MULTI_ROOM_PAUSE_NTFY_URL` usage to README and the single-room runbook.

- [ ] **Step 2: Verify all tests and dry-run**

Run:

```powershell
python -m unittest discover -s tests -v
git diff --check
```

Run `.cmd` dry-run with `MULTI_ROOM_MAX_CAPTURES=2` and confirm success.

- [ ] **Step 3: Commit relevant files**

Commit with:

```powershell
git commit -m "feat: pause multi-room capture on risk control"
```
