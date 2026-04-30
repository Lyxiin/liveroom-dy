# Multi-Room Abnormal Rules Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a manually editable abnormal-rule CSV that independently controls record, pause, and ntfy notification behavior for each abnormal stop reason.

**Architecture:** `multi_room.py` owns rule parsing, hot reload, and runtime action selection. `cli.py` wires `--abnormal-rules-csv` and env config into the scheduler. Documentation and example CSV show the operator-editable surface.

**Tech Stack:** Python stdlib `csv`, existing unittest suite, existing ntfy alert client, current local/OSS/PostgreSQL persistence hooks.

---

### Task 1: Rule Model And Parser

**Files:**
- Modify: `src/douyin_capture/multi_room.py`
- Test: `tests/test_multi_room.py`

- [ ] **Step 1: Write failing tests**

Add tests for parsing a CSV with `record`, `pause`, and `notify` booleans, disabled-row fallback, duplicates, and unsupported stop reasons.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_multi_room.MultiRoomCsvTests -v`

- [ ] **Step 3: Implement parser**

Create `MultiRoomAbnormalRule`, `load_multi_room_abnormal_rules_csv`, `build_default_multi_room_abnormal_rules`, and `select_multi_room_abnormal_rule`.

- [ ] **Step 4: Run parser tests**

Run: `python -m unittest tests.test_multi_room.MultiRoomCsvTests -v`

### Task 2: Scheduler Actions

**Files:**
- Modify: `src/douyin_capture/multi_room.py`
- Test: `tests/test_multi_room.py`

- [ ] **Step 1: Write failing scheduler tests**

Add tests proving `record=false` suppresses result/report/DB/OSS while local abnormal files remain, and `notify=true` can notify without pausing.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_multi_room.MultiRoomSchedulerTests -v`

- [ ] **Step 3: Implement scheduler rule application**

Hot-reload rules with rooms, wrap OSS/DB persistence using metadata-aware record checks, and apply record/pause/notify independently per failure.

- [ ] **Step 4: Run scheduler tests**

Run: `python -m unittest tests.test_multi_room.MultiRoomSchedulerTests -v`

### Task 3: CLI And Docs

**Files:**
- Modify: `src/douyin_capture/config.py`
- Modify: `src/douyin_capture/cli.py`
- Modify: `scripts/run-multi-room.cmd`
- Create: `multi-room-abnormal-rules.example.csv`
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `docs/single-room-600x3-runbook.md`
- Test: `tests/test_config.py`
- Test: `tests/test_cli_invocation.py`

- [ ] **Step 1: Write failing CLI/config tests**

Add tests that env/CLI pass the abnormal rules CSV into `multi-room` and that `.cmd` forwards `MULTI_ROOM_ABNORMAL_RULES_CSV`.

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_config tests.test_cli_invocation.CliInvocationTests.test_multi_room_sends_ntfy_for_notify_only_rule -v`

- [ ] **Step 3: Implement CLI/docs**

Add config field, parser argument, wrapper forwarding, example CSV, and docs.

- [ ] **Step 4: Run full verification**

Run: `python -m unittest discover -s tests -v` and `git diff --check`.
