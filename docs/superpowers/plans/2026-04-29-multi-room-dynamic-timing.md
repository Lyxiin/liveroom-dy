# Multi-Room Dynamic Timing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the running multi-room scheduler hot-reload each room's capture interval and screenshot wait random range from CSV.

**Architecture:** Extend `MultiRoomCaptureRoom` with wait range fields, keep backward-compatible CSV parsing, and recalculate existing room due times from last capture finish when interval changes. Add a CLI-local wait range controller that the scheduler updates before each capture, allowing the existing browser worker to wait after load and before screenshot with the current room's range.

**Tech Stack:** Python standard library, existing `capture_single_url`, existing `PatchrightBrowserWorker` wait hook, `unittest`, Windows `.cmd` wrapper.

---

## File Structure

- Modify `src/douyin_capture/multi_room.py`: parse wait fields, store last finish time, recalculate next due on interval changes, expose `before_capture_fn`.
- Modify `src/douyin_capture/cli.py`: pass default wait values into scheduler and add current-room wait controller for real browser mode.
- Modify `tests/test_multi_room.py`: add RED tests for interval hot reload and wait range hot reload.
- Modify `tests/test_cli_invocation.py`: add RED CLI test proving per-room wait ranges reach `PatchrightBrowserWorker`.
- Modify `README.md` and `docs/single-room-600x3-runbook.md`: document optional wait columns.

### Task 1: Scheduler Timing Tests

**Files:**
- Modify: `tests/test_multi_room.py`
- Modify later: `src/douyin_capture/multi_room.py`

- [ ] **Step 1: Write failing interval reload test**

Add a test where `room-a` is captured at time `0`, its CSV interval changes from `50` to `10`, and its second capture happens at time `10`.

- [ ] **Step 2: Write failing wait range reload test**

Add a test where `room-a` starts with wait range `8/10`, reloads to `2/3`, and `before_capture_fn` receives `(8, 10)` then `(2, 3)`.

- [ ] **Step 3: Run scheduler tests and verify RED**

Run: `python -m unittest tests.test_multi_room.MultiRoomSchedulerTests -v`

Expected: FAIL because wait fields and interval recalculation are not implemented.

### Task 2: Scheduler Implementation

**Files:**
- Modify: `src/douyin_capture/multi_room.py`
- Test: `tests/test_multi_room.py`

- [ ] **Step 1: Add wait fields to room config**

Add defaults `DEFAULT_MULTI_ROOM_WAIT_MIN_SECONDS = 8` and `DEFAULT_MULTI_ROOM_WAIT_MAX_SECONDS = 10`. Add `wait_min_seconds` and `wait_max_seconds` to `MultiRoomCaptureRoom`.

- [ ] **Step 2: Parse optional wait columns**

Update `load_multi_room_csv` to accept `default_wait_min_seconds` and `default_wait_max_seconds`, parse optional CSV values, validate nonnegative values, and reject `wait_min_seconds > wait_max_seconds`.

- [ ] **Step 3: Recalculate next due on interval change**

Store `last_finished_at` in `_RoomScheduleState`. When an existing room is reloaded and has a last finish time, set `next_due_at = last_finished_at + new_interval`.

- [ ] **Step 4: Add before-capture callback**

Add `before_capture_fn: Callable[[MultiRoomCaptureRoom], None] | None` to `run_multi_room_scheduler` and call it immediately before `capture_single_url`.

- [ ] **Step 5: Run scheduler tests and verify GREEN**

Run: `python -m unittest tests.test_multi_room -v`

Expected: PASS.

### Task 3: CLI Wait Controller And Tests

**Files:**
- Modify: `src/douyin_capture/cli.py`
- Modify: `tests/test_cli_invocation.py`

- [ ] **Step 1: Add failing CLI wait range test**

Patch `PatchrightBrowserWorker` with a fake worker, run `multi-room` with two rooms using different wait ranges, and assert the worker receives `2` then `4` seconds from its `wait_after_load_seconds` callable.

- [ ] **Step 2: Implement wait controller**

Create a private `_MultiRoomWaitController` in `cli.py` with `use_room(room)` and `random_wait_seconds()`. Pass `random_wait_seconds` to `PatchrightBrowserWorker` and `use_room` to `run_multi_room_scheduler`.

- [ ] **Step 3: Run CLI tests and verify GREEN**

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_multi_room_real_worker_uses_per_room_wait_ranges -v`

Expected: PASS.

### Task 4: Docs, Verification, Commit

**Files:**
- Modify: `README.md`
- Modify: `docs/single-room-600x3-runbook.md`

- [ ] **Step 1: Document expanded CSV**

Show `room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes`.

- [ ] **Step 2: Verify all tests and script dry-run**

Run:

```powershell
python -m unittest discover -s tests -v
git diff --check
```

Run a `.cmd` dry-run with `MULTI_ROOM_MAX_CAPTURES=2` and confirm JSON reports `success_count=2`.

- [ ] **Step 3: Commit only relevant files**

Commit with:

```powershell
git commit -m "feat: hot-reload multi-room timing"
```
