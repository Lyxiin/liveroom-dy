# Douyin Risk Probe Matrix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the approved `risk-probe-matrix` flow that starts with same-account multi-room probing and ramps intervals through `300,180,120,60,30,20,10` with default `wait_seconds=8`.

**Architecture:** Add a focused CSV parser for matrix rooms, a matrix runner that reuses `capture_single_url`, and a Markdown report renderer. Wire the runner into the existing CLI and provide a `.cmd` wrapper, while preserving the existing single-room `risk-probe` flow.

**Tech Stack:** Python 3.11+, unittest, Patchright browser worker abstraction, PowerShell/cmd wrapper scripts, Markdown docs.

---

### Task 1: Matrix Room CSV Parser

**Files:**
- Create: `src/douyin_capture/risk_matrix.py`
- Test: `tests/test_risk_matrix.py`

- [ ] **Step 1: Write the failing parser tests**

Add tests that create a UTF-8 CSV with `room_id,url,role,enabled,notes`, assert disabled rows are filtered, assert at least two enabled rooms are required, and assert `primary` is optional.

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixRoomTests -v`
Expected: FAIL because `douyin_capture.risk_matrix` does not exist.

- [ ] **Step 2: Implement parser models**

Create `MatrixProbeRoom` with fields `room_id`, `url`, `role`, `enabled`, `notes`, plus `load_matrix_rooms_csv(path)` that uses `csv.DictReader`, `parse_bool`, UTF-8-SIG, line-numbered validation errors, and returns enabled rooms only.

- [ ] **Step 3: Verify parser tests**

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixRoomTests -v`
Expected: PASS.

### Task 2: Multi-Room Interval Matrix Runner

**Files:**
- Modify: `src/douyin_capture/risk_matrix.py`
- Test: `tests/test_risk_matrix.py`

- [ ] **Step 1: Write failing runner tests**

Add tests for:
- default intervals are `[300, 180, 120, 60, 30, 20, 10]`;
- default rounds per room per interval is `2`;
- calls happen by interval, then room order, then round order;
- sleep events happen between captures but not after the last capture;
- a failure at `180` prevents entering `120`.

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixRunnerTests -v`
Expected: FAIL because runner types/functions do not exist.

- [ ] **Step 2: Implement runner result types**

Add dataclasses `MatrixCaptureFailure`, `MatrixIntervalResult`, and `RiskMatrixResult`, each with `to_dict()` methods. Keep failure context fields: `phase`, `interval_seconds`, `round_index`, `room_id`, `url`, `error_code`, `error_message`, and `stop_reason`.

- [ ] **Step 3: Implement `run_risk_probe_matrix`**

Implement a sequential runner that:
- validates at least two rooms;
- loops intervals `300,180,120,60,30,20,10`;
- for each interval loops rooms and rounds;
- calls `capture_single_url`;
- sleeps `interval_seconds` between captures in the same interval;
- stops the matrix when an interval fails;
- emits progress messages through `progress_fn`;
- writes report when `report_path` is provided.

- [ ] **Step 4: Verify runner tests**

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixRunnerTests -v`
Expected: PASS.

### Task 3: Matrix Report Renderer

**Files:**
- Modify: `src/douyin_capture/risk_matrix.py`
- Test: `tests/test_risk_matrix.py`

- [ ] **Step 1: Write failing report tests**

Assert rendered Markdown contains:
- `# 抖音直播间多维风控摸底报告`;
- account ID;
- tested intervals;
- recommended interval;
- batch readiness;
- per-room record paths.

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixReportTests -v`
Expected: FAIL until report renderer is implemented.

- [ ] **Step 2: Implement recommendation logic and report**

Implement `recommend_production_interval(passed_intervals)` using the approved mapping:
- pass `10` -> `30`;
- pass `20` or `30` -> `60`;
- pass `60` -> `120`;
- pass `120` -> `180`;
- pass `180` -> `300`;
- pass `300` -> `600`;
- pass none -> `None`.

Implement `render_risk_matrix_report` and `write_risk_matrix_report`.

- [ ] **Step 3: Verify report tests**

Run: `python -m unittest tests.test_risk_matrix.RiskMatrixReportTests -v`
Expected: PASS.

### Task 4: CLI and Wrapper Script

**Files:**
- Modify: `src/douyin_capture/cli.py`
- Create: `scripts/risk-probe-matrix.cmd`
- Create: `risk-probe-rooms.example.csv`
- Modify: `tests/test_cli_invocation.py`

- [ ] **Step 1: Write failing CLI dry-run test**

Add a subprocess test invoking:

```powershell
python -m douyin_capture.cli risk-probe-matrix --dry-run --rooms-csv <csv> --account-id account-1 --output-dir <tmp> --report-path <tmp-report> --intervals 300,180 --rounds-per-room-per-interval 1
```

Assert JSON has `phase = risk_probe_matrix`, default progress appears in stderr, and report exists.

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_risk_probe_matrix_dry_run_generates_report_from_repo_root -v`
Expected: FAIL because CLI command does not exist.

- [ ] **Step 2: Implement CLI command**

Add parser arguments:
- `--rooms-csv` required `Path`;
- `--account-id` required;
- `--output-dir`;
- `--profile-root`;
- `--report-path` default `docs/risk-control/douyin-risk-control-matrix-report.md`;
- `--intervals` default `300,180,120,60,30,20,10`;
- `--rounds-per-room-per-interval` default `2`;
- `--wait-seconds` default `8`;
- `--dry-run`, `--headless`, `--browser-channel`.

Parse intervals with a helper that rejects empty, non-integer, or non-positive values.

- [ ] **Step 3: Add `.cmd` wrapper and example CSV**

Create `scripts/risk-probe-matrix.cmd` with usage:

```cmd
scripts\risk-probe-matrix.cmd risk-probe-rooms.csv douyin-002-edge
```

The wrapper should pass `--dry-run` when `DOUYIN_CAPTURE_DRY_RUN=1`.

Create `risk-probe-rooms.example.csv` with three example rows.

- [ ] **Step 4: Verify CLI dry-run test**

Run: `python -m unittest tests.test_cli_invocation.CliInvocationTests.test_risk_probe_matrix_dry_run_generates_report_from_repo_root -v`
Expected: PASS.

### Task 5: Docs and Final Verification

**Files:**
- Modify: `README.md`
- Create: `docs/risk-control/douyin-risk-control-matrix-report.md`
- Modify: `docs/risk-control/low-frequency-single-room-probe.md`

- [ ] **Step 1: Update docs**

Document the new command:

```powershell
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge
```

Explain that this phase starts with same-account multi-room testing and uses intervals `300,180,120,60,30,20,10`.

- [ ] **Step 2: Run full tests**

Run: `python -m unittest discover -s tests -v`
Expected: all tests pass.

- [ ] **Step 3: Run matrix dry-run smoke**

Run:

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN='1'
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.example.csv douyin-002-edge 300,180 1
Remove-Item Env:\DOUYIN_CAPTURE_DRY_RUN
```

Expected: exit code 0, JSON result, progress messages, and `docs/risk-control/douyin-risk-control-matrix-report.md` generated.

- [ ] **Step 4: Commit implementation**

Stage only implementation, tests, scripts, docs, and examples. Do not stage `docs/risk-control/douyin-risk-control-probe-report.md` if it contains real run data.

Commit message: `feat: add multi-room risk probe matrix`.
