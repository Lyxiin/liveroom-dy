from __future__ import annotations

import random
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from douyin_capture.capture import BatchCaptureFailure, BrowserWorker, SingleCaptureResult
from douyin_capture.risk_probe import run_risk_probe
from douyin_capture.time_utils import now_shanghai

SINGLE_ROOM_ROUNDS_PER_INTERVAL = 3
SINGLE_ROOM_INTERVALS_SECONDS = [600, 500, 400, 300]
SINGLE_ROOM_WAIT_MIN_SECONDS = 8
SINGLE_ROOM_WAIT_MAX_SECONDS = 10
SINGLE_ROOM_BROWSER_CHANNEL = "msedge"

DEFAULT_SINGLE_ROOM_PROFILE_ROOT = Path("data/profiles")
DEFAULT_SINGLE_ROOM_OUTPUT_DIR = Path("data/single-room/output")
DEFAULT_SINGLE_ROOM_REPORT_PATH = Path("data/single-room/reports/single-room-report.md")
DEFAULT_SINGLE_ROOM_DEBUG_DIR = Path("data/single-room/debug")


@dataclass(frozen=True, slots=True)
class SingleRoomIntervalResult:
    interval_seconds: int
    success_count: int
    failure_count: int
    passed: bool
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "interval_seconds": self.interval_seconds,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "passed": self.passed,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


@dataclass(frozen=True, slots=True)
class SingleRoomRampResult:
    phase: str
    room_id: str
    url: str
    account_id: str
    intervals: list[SingleRoomIntervalResult]
    rounds_per_interval: int
    wait_seconds_range: tuple[int, int]
    success_count: int
    failure_count: int
    ready_for_next_stage: bool
    stop_reason: str | None
    report_path: str | None
    started_at: str
    finished_at: str
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "room_id": self.room_id,
            "url": self.url,
            "account_id": self.account_id,
            "intervals": [interval.to_dict() for interval in self.intervals],
            "rounds_per_interval": self.rounds_per_interval,
            "wait_seconds_range": list(self.wait_seconds_range),
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "ready_for_next_stage": self.ready_for_next_stage,
            "stop_reason": self.stop_reason,
            "report_path": self.report_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


def random_page_wait_seconds(
    *,
    minimum: int = SINGLE_ROOM_WAIT_MIN_SECONDS,
    maximum: int = SINGLE_ROOM_WAIT_MAX_SECONDS,
) -> float:
    if minimum > maximum:
        raise ValueError("minimum wait seconds cannot be greater than maximum wait seconds")
    return random.uniform(minimum, maximum)


def run_single_room_interval_ramp(
    *,
    room_id: str,
    url: str,
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    intervals_seconds: list[int] | None = None,
    rounds_per_interval: int = SINGLE_ROOM_ROUNDS_PER_INTERVAL,
    wait_seconds_range: tuple[int, int] = (SINGLE_ROOM_WAIT_MIN_SECONDS, SINGLE_ROOM_WAIT_MAX_SECONDS),
    report_path: Path | None = None,
    now_fn: Callable[[], datetime] = now_shanghai,
    sleep_fn: Callable[[float], None] = time.sleep,
    viewport: tuple[int, int] = (1280, 720),
    progress_fn: Callable[[str], None] | None = None,
) -> SingleRoomRampResult:
    intervals = intervals_seconds or SINGLE_ROOM_INTERVALS_SECONDS
    if not intervals or any(interval <= 0 for interval in intervals):
        raise ValueError("intervals_seconds must contain positive integers")
    if rounds_per_interval < 1:
        raise ValueError("rounds_per_interval must be at least 1")
    if wait_seconds_range[0] > wait_seconds_range[1]:
        raise ValueError("wait_seconds_range minimum cannot be greater than maximum")

    started_at = now_fn()
    if started_at.tzinfo is None:
        raise ValueError("started_at must be timezone-aware")

    interval_results: list[SingleRoomIntervalResult] = []
    all_records: list[SingleCaptureResult] = []
    all_failures: list[BatchCaptureFailure] = []
    stop_reason: str | None = None

    for interval_seconds in intervals:
        _emit_progress(progress_fn, f"single-room interval {interval_seconds}s started")
        probe_result = run_risk_probe(
            room_id=room_id,
            url=url,
            account_id=account_id,
            output_dir=output_dir,
            browser_worker=browser_worker,
            rounds=rounds_per_interval,
            interval_seconds=interval_seconds,
            report_path=None,
            now_fn=now_fn,
            sleep_fn=sleep_fn,
            viewport=viewport,
            progress_fn=progress_fn,
            min_interval_seconds=min(intervals),
        )
        passed = probe_result.failure_count == 0 and probe_result.success_count == rounds_per_interval
        interval_result = SingleRoomIntervalResult(
            interval_seconds=interval_seconds,
            success_count=probe_result.success_count,
            failure_count=probe_result.failure_count,
            passed=passed,
            records=probe_result.records,
            failures=probe_result.failures,
        )
        interval_results.append(interval_result)
        all_records.extend(probe_result.records)
        all_failures.extend(probe_result.failures)
        if not passed:
            stop_reason = "interval_failed"
            break

    finished_at = now_fn()
    if finished_at.tzinfo is None:
        raise ValueError("finished_at must be timezone-aware")

    ready_for_next_stage = len(interval_results) == len(intervals) and len(all_failures) == 0
    result = SingleRoomRampResult(
        phase="single_room_interval_ramp",
        room_id=room_id,
        url=url,
        account_id=account_id,
        intervals=interval_results,
        rounds_per_interval=rounds_per_interval,
        wait_seconds_range=wait_seconds_range,
        success_count=len(all_records),
        failure_count=len(all_failures),
        ready_for_next_stage=ready_for_next_stage,
        stop_reason=stop_reason,
        report_path=str(report_path) if report_path is not None else None,
        started_at=started_at.isoformat(),
        finished_at=finished_at.isoformat(),
        records=all_records,
        failures=all_failures,
    )
    if report_path is not None:
        write_single_room_ramp_report(result, Path(report_path))
    return result


def write_single_room_ramp_report(result: SingleRoomRampResult, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_single_room_ramp_report(result), encoding="utf-8")


def render_single_room_ramp_report(result: SingleRoomRampResult) -> str:
    interval_text = "\n".join(
        f"- `{interval.interval_seconds}s`: success={interval.success_count}, "
        f"failure={interval.failure_count}, passed={_yes_no(interval.passed)}"
        for interval in result.intervals
    )
    records_text = "\n".join(
        f"- {record.captured_at} `{record.room_id}` `{record.local_path}` `{record.metadata_path}`"
        for record in result.records
    ) or "- 无"
    failures_text = "\n".join(
        f"- `{failure.room_id}` {failure.error_code}: {failure.error_message}"
        for failure in result.failures
    ) or "- 无"
    return f"""# 单直播间递进采集报告

## 采集对象

- 直播间 ID：`{result.room_id}`
- URL：`{result.url}`
- 账号代号：`{result.account_id}`
- 开始时间：{result.started_at}
- 结束时间：{result.finished_at}

## 采集参数

- 轮次间隔递进：{", ".join(str(interval.interval_seconds) for interval in result.intervals)} 秒
- 每个间隔轮数：{result.rounds_per_interval}
- 截图前页面等待：随机 {result.wait_seconds_range[0]}~{result.wait_seconds_range[1]} 秒

## 间隔结果

{interval_text}

## 结果汇总

- 成功次数：{result.success_count}
- 失败次数：{result.failure_count}
- 是否可进入下一阶段：{_yes_no(result.ready_for_next_stage)}
- 停止原因：{result.stop_reason or "无"}

## 成功记录

{records_text}

## 失败记录

{failures_text}
"""


def _emit_progress(progress_fn: Callable[[str], None] | None, message: str) -> None:
    if progress_fn is not None:
        progress_fn(message)


def _yes_no(value: bool) -> str:
    return "是" if value else "否"
