# Douyin Live Screenshot Capture V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Build the V1 Python scaffold for a Douyin live-room screenshot capture system with testable config, CSV parsing, metadata, storage, scheduling helpers, and Feishu alerting.

**Architecture:** Keep the first version as a single Python package with small modules and clear interfaces. Browser capture and external storage dependencies are behind adapters so core behavior is testable without network, PostgreSQL, OSS, or a real Douyin session.

**Tech Stack:** Python 3.11+, standard-library unit tests, optional Patchright, optional PostgreSQL/OSS runtime adapters, Feishu robot webhook.

---

## File Structure

- Create: `pyproject.toml` for packaging metadata and runtime dependencies.
- Create: `.env.example` with Feishu, OSS, PostgreSQL, capture, browser profile, and timezone settings.
- Create: `README.md` with local commands and V1 constraints.
- Create: `src/douyin_capture/__init__.py` for package exports.
- Create: `src/douyin_capture/time_utils.py` for Asia/Shanghai time.
- Create: `src/douyin_capture/config.py` for environment-driven settings.
- Create: `src/douyin_capture/room_list.py` for CSV parsing and validation.
- Create: `src/douyin_capture/models.py` for rooms, account profiles, capture statuses, and metadata.
- Create: `src/douyin_capture/oss_keys.py` for deterministic OSS key generation.
- Create: `src/douyin_capture/redaction.py` for log-safe secret masking.
- Create: `src/douyin_capture/alerting.py` for Feishu webhook payloads and sending.
- Create: `src/douyin_capture/storage/local.py` for local screenshot and metadata persistence.
- Create: `src/douyin_capture/storage/oss.py` for injectable OSS uploads.
- Create: `src/douyin_capture/storage/postgres.py` for SQL schema and record parameter mapping.
- Create: `src/douyin_capture/scheduler.py` for due-room selection and success-rate calculations.
- Create: `src/douyin_capture/browser_worker.py` for the Patchright wrapper boundary.
- Create: `src/douyin_capture/cli.py` for `validate-csv` and `feishu-test-payload` commands.
- Create: `db/schema.sql` for the PostgreSQL V1 schema.
- Create: `tests/test_*.py` unit tests for each testable behavior.

## Task 1: Project Skeleton And Tests

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `README.md`
- Create: `tests/test_time_utils.py`
- Create: `tests/test_config.py`
- Create: `tests/test_room_list.py`
- Create: `tests/test_oss_keys.py`
- Create: `tests/test_redaction.py`
- Create: `tests/test_alerting.py`
- Create: `tests/test_storage_local.py`
- Create: `tests/test_scheduler.py`
- Create: `tests/test_postgres.py`

- [x] **Step 1: Write failing tests for the planned public APIs**

Add unit tests that import `douyin_capture` modules and assert the desired API. The first run should fail with `ModuleNotFoundError` because production modules do not exist yet.

- [x] **Step 2: Run tests to verify RED**

Run: `python -m unittest discover -s tests -v`

Expected: failure caused by missing `douyin_capture` modules.

## Task 2: Core Domain Modules

**Files:**
- Create: `src/douyin_capture/__init__.py`
- Create: `src/douyin_capture/time_utils.py`
- Create: `src/douyin_capture/models.py`
- Create: `src/douyin_capture/oss_keys.py`
- Create: `src/douyin_capture/redaction.py`

- [x] **Step 1: Implement the minimal core modules**

Implement timezone-aware `now_shanghai()`, dataclasses for `LiveRoom`, `AccountProfile`, and `CaptureMetadata`, capture status constants, OSS key generation, and secret redaction.

- [x] **Step 2: Run targeted tests**

Run: `python -m unittest tests.test_time_utils tests.test_oss_keys tests.test_redaction -v`

Expected: PASS.

## Task 3: Config And CSV Parsing

**Files:**
- Create: `src/douyin_capture/config.py`
- Create: `src/douyin_capture/room_list.py`
- Modify: `.env.example`

- [x] **Step 1: Implement settings loading and room-list parsing**

Implement `AppConfig.from_env()`, `.env` example keys, `load_rooms_csv()`, default priority and interval handling, boolean parsing, disabled-room filtering, and minimum interval enforcement.

- [x] **Step 2: Run targeted tests**

Run: `python -m unittest tests.test_config tests.test_room_list -v`

Expected: PASS.

## Task 4: Feishu Alerting

**Files:**
- Create: `src/douyin_capture/alerting.py`
- Modify: `.env.example`

- [x] **Step 1: Implement Feishu robot payloads**

Implement `build_feishu_text_payload(title, lines)` and `FeishuAlertClient.send_text(title, lines)` using standard-library `urllib.request`, with injectable opener for tests.

- [x] **Step 2: Run targeted tests**

Run: `python -m unittest tests.test_alerting -v`

Expected: PASS.

## Task 5: Storage Adapters And SQL

**Files:**
- Create: `src/douyin_capture/storage/__init__.py`
- Create: `src/douyin_capture/storage/local.py`
- Create: `src/douyin_capture/storage/oss.py`
- Create: `src/douyin_capture/storage/postgres.py`
- Create: `db/schema.sql`

- [x] **Step 1: Implement local, OSS, and PostgreSQL boundaries**

Implement local file writes, injectable OSS upload parameter mapping, capture-record SQL schema, and SQL insert parameter mapping for capture metadata.

- [x] **Step 2: Run targeted tests**

Run: `python -m unittest tests.test_storage_local tests.test_postgres -v`

Expected: PASS.

## Task 6: Scheduler Helpers And CLI

**Files:**
- Create: `src/douyin_capture/scheduler.py`
- Create: `src/douyin_capture/browser_worker.py`
- Create: `src/douyin_capture/cli.py`

- [x] **Step 1: Implement scheduler helpers and safe browser boundary**

Implement due-room selection, success-rate calculation, a Patchright wrapper that uses `launch_persistent_context(user_data_dir=profile_path)` and does not call `response.body()`, and CLI commands for CSV validation and Feishu payload preview.

- [x] **Step 2: Run targeted tests**

Run: `python -m unittest tests.test_scheduler -v`

Expected: PASS.

## Task 7: Verification And Commit

**Files:**
- Modify: all created files

- [x] **Step 1: Run full test suite**

Run: `python -m unittest discover -s tests -v`

Expected: PASS.

- [x] **Step 2: Check git status**

Run: `git status --short`

Expected: shows only intended project files.

- [x] **Step 3: Commit if git user identity is available**

Run: `git add .`

Run: `git commit -m "feat: scaffold douyin live capture v1"`

Expected: commit succeeds, or fails only if local git user identity is missing.

## Self-Review

- Spec coverage: The plan covers the confirmed Feishu alert target, Python/Patchright package boundary, CSV, timezone, PostgreSQL schema, OSS key generation, local fallback storage, scheduler helpers, and V1 test strategy.
- Completeness scan: The plan contains no incomplete requirement markers.
- Type consistency: Public names used by tests and implementation will be `AppConfig`, `LiveRoom`, `AccountProfile`, `CaptureMetadata`, `CaptureStatus`, `load_rooms_csv`, `build_oss_key`, `build_feishu_text_payload`, `LocalCaptureStorage`, and `calculate_success_rate`.
