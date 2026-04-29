# Multi-Room Scheduler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a hot-reloadable multi-room capture scheduler that starts with two rooms, keeps independent 50-second room timers, and preserves the existing single-room command for rollback.

**Architecture:** Create a focused `douyin_capture.multi_room` module for CSV loading, scheduler state, JSON result DTOs, and report rendering. Wire it into the existing CLI with the same browser worker pattern as `single-room`, then add a Windows `.cmd` wrapper and example CSV. Existing `single-room` behavior remains unchanged.

**Tech Stack:** Python standard library, existing `capture_single_url`, existing `PatchrightBrowserWorker` / `DryRunBrowserWorker`, `unittest`, Windows batch wrapper.

---

## File Structure

- Create `src/douyin_capture/multi_room.py`: CSV parser, room dataclass, scheduler loop, result dataclasses, Markdown report writer.
- Modify `src/douyin_capture/cli.py`: add `multi-room` parser and command handler.
- Create `scripts/run-multi-room.cmd`: Windows wrapper with env overrides and optional dry-run/max-capture controls.
- Create `single-room-rooms.example.csv`: two-room template.
- Modify `tests/test_multi_room.py`: unit tests for parser and scheduler timing behavior.
- Modify `tests/test_cli_invocation.py`: CLI and script dry-run tests.
- Modify `README.md` and `docs/single-room-600x3-runbook.md`: document the new horizontal expansion command without removing old single-room steps.

### Task 1: Multi-Room CSV And Scheduler Unit Tests

**Files:**
- Create: `tests/test_multi_room.py`
- Create later: `src/douyin_capture/multi_room.py`

- [ ] **Step 1: Write the failing parser test**

```python
def test_load_multi_room_csv_filters_disabled_and_defaults_interval(self) -> None:
    csv_path = self._workspace_tmp("multi-room-csv") / "rooms.csv"
    csv_path.write_text(
        "\n".join(
            [
                "room_id,url,enabled,interval_seconds,notes",
                "room-a,https://live.douyin.com/a,true,,first",
                "room-b,https://live.douyin.com/b,false,50,disabled",
                "room-c,https://live.douyin.com/c,true,60,third",
            ]
        ),
        encoding="utf-8",
    )

    rooms = load_multi_room_csv(csv_path, default_interval_seconds=50)

    self.assertEqual([room.room_id for room in rooms], ["room-a", "room-c"])
    self.assertEqual([room.interval_seconds for room in rooms], [50, 60])
```

- [ ] **Step 2: Run the parser test and verify RED**

Run: `python -m unittest tests.test_multi_room.MultiRoomCsvTests -v`

Expected: FAIL because `douyin_capture.multi_room` does not exist.

- [ ] **Step 3: Write the failing dynamic scheduler test**

```python
def test_scheduler_hot_reloads_rooms_without_resetting_existing_timers(self) -> None:
    clock = ManualClock()
    output_dir = self._workspace_tmp("multi-room-scheduler")
    progress: list[str] = []
    load_calls = 0

    def load_rooms(_path: Path, *, default_interval_seconds: int) -> list[MultiRoomCaptureRoom]:
        nonlocal load_calls
        load_calls += 1
        if load_calls == 1:
            return [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                MultiRoomCaptureRoom("room-b", "https://live.douyin.com/b", interval_seconds=50),
            ]
        return [
            MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
            MultiRoomCaptureRoom("room-c", "https://live.douyin.com/c", interval_seconds=50),
        ]

    result = run_multi_room_scheduler(
        rooms_csv=Path("rooms.csv"),
        account_id="account-1",
        output_dir=output_dir,
        browser_worker=FakeWorker(),
        default_interval_seconds=50,
        reload_seconds=5,
        max_captures=4,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
        load_rooms_fn=load_rooms,
        progress_fn=progress.append,
    )

    self.assertEqual([record.room_id for record in result.records], ["room-a", "room-b", "room-c", "room-a"])
    self.assertNotIn("room-b capture started at 2026-04-29T11:20:50+08:00", progress)
    self.assertEqual(result.active_room_ids, ["room-a", "room-c"])
```

- [ ] **Step 4: Run the scheduler test and verify RED**

Run: `python -m unittest tests.test_multi_room.MultiRoomSchedulerTests -v`

Expected: FAIL because `run_multi_room_scheduler` is not defined.

### Task 2: Multi-Room Implementation

**Files:**
- Create: `src/douyin_capture/multi_room.py`
- Test: `tests/test_multi_room.py`

- [ ] **Step 1: Implement `MultiRoomCaptureRoom` and `load_multi_room_csv`**

Implement:

```python
@dataclass(frozen=True, slots=True)
class MultiRoomCaptureRoom:
    room_id: str
    url: str
    enabled: bool = True
    interval_seconds: int = DEFAULT_MULTI_ROOM_INTERVAL_SECONDS
    notes: str = ""

def load_multi_room_csv(path: str | Path, *, default_interval_seconds: int = 50) -> list[MultiRoomCaptureRoom]:
    ...
```

Use `csv.DictReader`, UTF-8-SIG, `parse_bool`, require `room_id` and `url`, skip disabled rows, and require positive intervals.

- [ ] **Step 2: Implement scheduler DTOs and loop**

Implement `MultiRoomSchedulerResult`, `MultiRoomCaptureFailure`, `run_multi_room_scheduler`, `write_multi_room_report`, and `render_multi_room_report`.

The loop:

- reloads CSV on start and every `reload_seconds`;
- adds new rooms with `next_due_at=now`;
- removes missing rooms from state;
- captures all due rooms sorted by due time and room id;
- sets that room's next due time to `now_fn() + interval_seconds`;
- exits only when `max_captures` is reached or the user interrupts the process.

- [ ] **Step 3: Run unit tests and verify GREEN**

Run: `python -m unittest tests.test_multi_room -v`

Expected: PASS.

### Task 3: CLI And Wrapper

**Files:**
- Modify: `src/douyin_capture/cli.py`
- Create: `scripts/run-multi-room.cmd`
- Create: `single-room-rooms.example.csv`
- Modify: `tests/test_cli_invocation.py`

- [ ] **Step 1: Add failing CLI dry-run test**

Add a test that runs:

```powershell
python -m douyin_capture.cli multi-room --dry-run --rooms-csv <csv> --account-id account-1 --output-dir <tmp> --report-path <tmp-report> --max-captures 2
```

Assert JSON phase is `multi_room_scheduler`, active rooms are `["room-a", "room-b"]`, success count is `2`, and report exists.

- [ ] **Step 2: Add failing `.cmd` wrapper test**

Add a Windows-only test that runs:

```powershell
cmd.exe /c scripts\run-multi-room.cmd <csv> account-1
```

with `DOUYIN_CAPTURE_DRY_RUN=1`, `MULTI_ROOM_MAX_CAPTURES=2`, and temp output/report env vars. Assert success count is `2`.

- [ ] **Step 3: Wire CLI and script**

Add a `multi-room` subcommand with:

- `--rooms-csv`
- `--account-id`
- `--output-dir`
- `--profile-root`
- `--report-path`
- `--reload-seconds`
- `--default-interval-seconds`
- `--wait-min-seconds`
- `--wait-max-seconds`
- `--max-captures`
- `--dry-run`
- `--headless`
- `--browser-channel`

In real mode, pass a random 8-10 second wait factory to `PatchrightBrowserWorker`.

- [ ] **Step 4: Run CLI tests and verify GREEN**

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_multi_room_dry_run_hot_reload_entry_from_repo_root tests.test_cli_invocation.CliInvocationTests.test_run_multi_room_cmd_uses_defaults_and_env_paths -v`

Expected: PASS.

### Task 4: Docs, Verification, And Commit

**Files:**
- Modify: `README.md`
- Modify: `docs/single-room-600x3-runbook.md`

- [ ] **Step 1: Document the new command**

Add:

```powershell
.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
```

Explain that old single-room command remains available and multi-room reports are timestamped by default.

- [ ] **Step 2: Run full verification**

Run:

```powershell
python -m unittest discover -s tests -v
git diff --check
```

Run script dry-run:

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN='1'
$env:MULTI_ROOM_MAX_CAPTURES='2'
.\scripts\run-multi-room.cmd .\single-room-rooms.example.csv debug-account
```

Expected: exit code 0, JSON contains `phase: multi_room_scheduler`, `success_count: 2`.

- [ ] **Step 3: Commit only relevant files**

Stage only the new multi-room files, tests, docs, and wrapper. Leave existing user-modified risk-control files unstaged.

Commit:

```powershell
git commit -m "feat: add hot-reload multi-room scheduler"
```
