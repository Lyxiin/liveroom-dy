from __future__ import annotations

import csv
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from uuid import uuid4

from douyin_capture.capture import BrowserWorker, SingleCaptureResult, capture_single_url
from douyin_capture.room_list import parse_bool
from douyin_capture.time_utils import now_shanghai

DEFAULT_MATRIX_INTERVALS_SECONDS = [300, 180, 120, 60, 30, 20, 10]
DEFAULT_ROUNDS_PER_ROOM_PER_INTERVAL = 2
DEFAULT_MATRIX_WAIT_SECONDS = 8


@dataclass(frozen=True, slots=True)
class MatrixProbeRoom:
    room_id: str
    url: str
    role: str = "secondary"
    enabled: bool = True
    notes: str = ""

    def to_dict(self) -> dict[str, str | bool]:
        return {
            "room_id": self.room_id,
            "url": self.url,
            "role": self.role,
            "enabled": self.enabled,
            "notes": self.notes,
        }


@dataclass(frozen=True, slots=True)
class MatrixCaptureFailure:
    phase: str
    interval_seconds: int
    round_index: int
    room_id: str
    url: str
    error_code: str
    error_message: str
    stop_reason: str
    screenshot_path: str | None = None

    def to_dict(self) -> dict[str, str | int | None]:
        return {
            "phase": self.phase,
            "interval_seconds": self.interval_seconds,
            "round_index": self.round_index,
            "room_id": self.room_id,
            "url": self.url,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "stop_reason": self.stop_reason,
            "screenshot_path": self.screenshot_path,
        }


@dataclass(frozen=True, slots=True)
class MatrixIntervalResult:
    interval_seconds: int
    success_count: int
    failure_count: int
    passed: bool
    stop_reason: str | None
    records: list[SingleCaptureResult]
    failures: list[MatrixCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "interval_seconds": self.interval_seconds,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "passed": self.passed,
            "stop_reason": self.stop_reason,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


@dataclass(frozen=True, slots=True)
class RiskMatrixResult:
    phase: str
    probe_run_id: str
    account_id: str
    rooms: list[MatrixProbeRoom]
    intervals: list[MatrixIntervalResult]
    passed_intervals: list[int]
    success_count: int
    failure_count: int
    recommended_interval_seconds: int | None
    ready_for_batch: bool
    risk_level: str
    stop_reason: str | None
    report_path: str | None
    started_at: str
    finished_at: str
    records: list[SingleCaptureResult]
    failures: list[MatrixCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "probe_run_id": self.probe_run_id,
            "account_id": self.account_id,
            "rooms": [room.to_dict() for room in self.rooms],
            "intervals": [interval.to_dict() for interval in self.intervals],
            "passed_intervals": self.passed_intervals,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "recommended_interval_seconds": self.recommended_interval_seconds,
            "ready_for_batch": self.ready_for_batch,
            "risk_level": self.risk_level,
            "stop_reason": self.stop_reason,
            "report_path": self.report_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


def load_matrix_rooms_csv(path: str | Path) -> list[MatrixProbeRoom]:
    rooms: list[MatrixProbeRoom] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_number, row in enumerate(reader, start=2):
            room_id = (row.get("room_id") or "").strip()
            url = (row.get("url") or "").strip()
            if not room_id or not url:
                raise ValueError(f"risk probe rooms csv line {line_number} requires room_id and url")

            enabled = parse_bool(row.get("enabled"), default=True)
            if not enabled:
                continue

            role = (row.get("role") or "secondary").strip().lower() or "secondary"
            if role not in {"primary", "secondary"}:
                raise ValueError(f"risk probe rooms csv line {line_number} has invalid role: {role}")

            rooms.append(
                MatrixProbeRoom(
                    room_id=room_id,
                    url=url,
                    role=role,
                    enabled=enabled,
                    notes=(row.get("notes") or "").strip(),
                )
            )

    if len(rooms) < 2:
        raise ValueError("risk probe matrix requires at least two enabled rooms")
    return rooms


def recommend_production_interval(passed_intervals: list[int]) -> int | None:
    passed = set(passed_intervals)
    if 10 in passed:
        return 30
    if 20 in passed or 30 in passed:
        return 60
    if 60 in passed:
        return 120
    if 120 in passed:
        return 180
    if 180 in passed:
        return 300
    if 300 in passed:
        return 600
    return None


def run_risk_probe_matrix(
    *,
    rooms: list[MatrixProbeRoom],
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    intervals_seconds: list[int] | None = None,
    rounds_per_room_per_interval: int = DEFAULT_ROUNDS_PER_ROOM_PER_INTERVAL,
    report_path: Path | None = None,
    now_fn: Callable[[], datetime] = now_shanghai,
    sleep_fn: Callable[[float], None] = time.sleep,
    record_id_factory: Callable[[], str] | None = None,
    viewport: tuple[int, int] = (1280, 720),
    progress_fn: Callable[[str], None] | None = None,
    probe_run_id_factory: Callable[[], str] | None = None,
) -> RiskMatrixResult:
    if len(rooms) < 2:
        raise ValueError("risk probe matrix requires at least two enabled rooms")
    if rounds_per_room_per_interval < 1 or rounds_per_room_per_interval > 20:
        raise ValueError("rounds_per_room_per_interval must be between 1 and 20")

    intervals = intervals_seconds or DEFAULT_MATRIX_INTERVALS_SECONDS
    if not intervals or any(interval <= 0 for interval in intervals):
        raise ValueError("intervals_seconds must contain positive integers")

    started_at = now_fn()
    if started_at.tzinfo is None:
        raise ValueError("started_at must be timezone-aware")

    probe_run_id = probe_run_id_factory() if probe_run_id_factory is not None else str(uuid4())
    interval_results: list[MatrixIntervalResult] = []
    all_records: list[SingleCaptureResult] = []
    all_failures: list[MatrixCaptureFailure] = []
    passed_intervals: list[int] = []
    stop_reason: str | None = None

    for interval_seconds in intervals:
        _emit_progress(progress_fn, f"risk-probe-matrix interval {interval_seconds}s started")
        interval_records: list[SingleCaptureResult] = []
        interval_failures: list[MatrixCaptureFailure] = []
        planned_captures = [
            (room, round_index)
            for room in rooms
            for round_index in range(1, rounds_per_room_per_interval + 1)
        ]

        for capture_index, (room, round_index) in enumerate(planned_captures):
            _emit_progress(
                progress_fn,
                f"risk-probe-matrix interval {interval_seconds}s room {room.room_id} "
                f"round {round_index}/{rounds_per_room_per_interval} started",
            )
            try:
                record = capture_single_url(
                    room_id=room.room_id,
                    url=room.url,
                    account_id=account_id,
                    output_dir=output_dir,
                    browser_worker=browser_worker,
                    now_fn=now_fn,
                    record_id_factory=record_id_factory,
                    viewport=viewport,
                )
            except Exception as exc:
                failure_stop_reason = getattr(exc, "stop_reason", "interval_failed")
                failure_screenshot_path = getattr(exc, "screenshot_path", None)
                failure = MatrixCaptureFailure(
                    phase="multi_room_ramp",
                    interval_seconds=interval_seconds,
                    round_index=round_index,
                    room_id=room.room_id,
                    url=room.url,
                    error_code=exc.__class__.__name__,
                    error_message=str(exc),
                    stop_reason=failure_stop_reason,
                    screenshot_path=failure_screenshot_path,
                )
                interval_failures.append(failure)
                all_failures.append(failure)
                stop_reason = failure_stop_reason
                _emit_progress(
                    progress_fn,
                    f"risk-probe-matrix interval {interval_seconds}s room {room.room_id} "
                    f"round {round_index}/{rounds_per_room_per_interval} failure "
                    f"{failure.stop_reason} {failure.error_code}: {failure.error_message}",
                )
                break

            interval_records.append(record)
            all_records.append(record)
            _emit_progress(
                progress_fn,
                f"risk-probe-matrix interval {interval_seconds}s room {room.room_id} "
                f"round {round_index}/{rounds_per_room_per_interval} success",
            )
            if capture_index < len(planned_captures) - 1:
                _emit_progress(
                    progress_fn,
                    f"risk-probe-matrix waiting {interval_seconds} seconds before next capture",
                )
                sleep_fn(interval_seconds)

        passed = len(interval_failures) == 0 and len(interval_records) == len(planned_captures)
        interval_results.append(
            MatrixIntervalResult(
                interval_seconds=interval_seconds,
                success_count=len(interval_records),
                failure_count=len(interval_failures),
                passed=passed,
                stop_reason=None if passed else stop_reason,
                records=interval_records,
                failures=interval_failures,
            )
        )
        if not passed:
            break
        passed_intervals.append(interval_seconds)

    finished_at = now_fn()
    if finished_at.tzinfo is None:
        raise ValueError("finished_at must be timezone-aware")

    recommended_interval_seconds = recommend_production_interval(passed_intervals)
    ready_for_batch = 180 in passed_intervals and len(all_failures) == 0
    risk_level = _risk_level(all_failures)
    result = RiskMatrixResult(
        phase="risk_probe_matrix",
        probe_run_id=probe_run_id,
        account_id=account_id,
        rooms=rooms,
        intervals=interval_results,
        passed_intervals=passed_intervals,
        success_count=len(all_records),
        failure_count=len(all_failures),
        recommended_interval_seconds=recommended_interval_seconds,
        ready_for_batch=ready_for_batch,
        risk_level=risk_level,
        stop_reason=stop_reason,
        report_path=str(report_path) if report_path is not None else None,
        started_at=started_at.isoformat(),
        finished_at=finished_at.isoformat(),
        records=all_records,
        failures=all_failures,
    )
    if report_path is not None:
        write_risk_matrix_report(result, Path(report_path))
    return result


def render_risk_matrix_report(result: RiskMatrixResult) -> str:
    rooms_text = "\n".join(
        f"- `{room.room_id}` `{room.role}` {room.url}"
        for room in result.rooms
    )
    interval_text = "\n".join(
        f"- `{interval.interval_seconds}s`: success={interval.success_count}, "
        f"failure={interval.failure_count}, passed={_yes_no(interval.passed)}, "
        f"stop_reason={interval.stop_reason or 'none'}"
        for interval in result.intervals
    )
    records_text = "\n".join(
        f"- `{record.room_id}` {record.captured_at} `{record.local_path}` `{record.metadata_path}`"
        for record in result.records
    ) or "- 无"
    failures_text = "\n".join(_format_failure_report_line(failure) for failure in result.failures) or "- 无"

    return f"""# 抖音直播间多维风控摸底报告

## 摸底对象

- 账号代号：`{result.account_id}`
- 摸底运行 ID：`{result.probe_run_id}`
- 开始时间：{result.started_at}
- 结束时间：{result.finished_at}

## 输入直播间

{rooms_text}

## 间隔结果

{interval_text}

## 结果汇总

- 成功次数：{result.success_count}
- 失败次数：{result.failure_count}
- 通过间隔：{", ".join(str(interval) for interval in result.passed_intervals) or "无"}
- 建议生产间隔：{result.recommended_interval_seconds if result.recommended_interval_seconds is not None else "无"}
- 允许进入小规模批量：{_yes_no(result.ready_for_batch)}
- 风险分类：`{result.risk_level}`
- 停止原因：{result.stop_reason or "无"}

## 成功记录

{records_text}

## 失败记录

{failures_text}

## 账号处理建议

- 若出现登录失效、验证页、访问限制或异常跳转，停止继续压测并人工复核。
- 若通过 10 秒间隔，小规模批量仍建议先从 30 秒或 60 秒起步。
- 干跑结果只证明命令、CSV、报告和本地落盘链路可用，不代表真实风控结论。
"""


def write_risk_matrix_report(result: RiskMatrixResult, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_risk_matrix_report(result), encoding="utf-8")


def _format_failure_report_line(failure: MatrixCaptureFailure) -> str:
    screenshot_text = f" screenshot=`{failure.screenshot_path}`" if failure.screenshot_path else ""
    return (
        f"- `{failure.room_id}` interval={failure.interval_seconds}s "
        f"stop_reason={failure.stop_reason} {failure.error_code}: "
        f"{failure.error_message}{screenshot_text}"
    )


def _risk_level(failures: list[MatrixCaptureFailure]) -> str:
    if not failures:
        return "none"
    failed_rooms = {failure.room_id for failure in failures}
    if len(failed_rooms) == 1:
        return "room_level"
    return "account_level"


def _emit_progress(progress_fn: Callable[[str], None] | None, message: str) -> None:
    if progress_fn is not None:
        progress_fn(message)


def _yes_no(value: bool) -> str:
    return "是" if value else "否"
