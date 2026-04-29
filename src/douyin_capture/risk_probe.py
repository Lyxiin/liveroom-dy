from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from douyin_capture.capture import BatchCaptureFailure, SingleCaptureResult, capture_single_url
from douyin_capture.capture import BrowserWorker
from douyin_capture.time_utils import now_shanghai

MIN_RISK_PROBE_INTERVAL_SECONDS = 600


@dataclass(frozen=True, slots=True)
class RiskProbeResult:
    phase: str
    room_id: str
    url: str
    account_id: str
    rounds: int
    interval_seconds: int
    success_count: int
    failure_count: int
    recommended_interval_seconds: int
    ready_for_batch: bool
    report_path: str | None
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "room_id": self.room_id,
            "url": self.url,
            "account_id": self.account_id,
            "rounds": self.rounds,
            "interval_seconds": self.interval_seconds,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "recommended_interval_seconds": self.recommended_interval_seconds,
            "ready_for_batch": self.ready_for_batch,
            "report_path": self.report_path,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


def run_risk_probe(
    *,
    room_id: str,
    url: str,
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    rounds: int = 3,
    interval_seconds: int = MIN_RISK_PROBE_INTERVAL_SECONDS,
    report_path: Path | None = None,
    now_fn: Callable[[], datetime] = now_shanghai,
    sleep_fn: Callable[[float], None] = time.sleep,
    record_id_factory: Callable[[], str] | None = None,
    viewport: tuple[int, int] = (1280, 720),
    progress_fn: Callable[[str], None] | None = None,
    min_interval_seconds: int = MIN_RISK_PROBE_INTERVAL_SECONDS,
) -> RiskProbeResult:
    if rounds < 1:
        raise ValueError("rounds must be at least 1")
    if min_interval_seconds < 1:
        raise ValueError("min_interval_seconds must be at least 1")
    if interval_seconds < min_interval_seconds:
        raise ValueError(f"risk probe interval must be at least {min_interval_seconds} seconds")

    records: list[SingleCaptureResult] = []
    failures: list[BatchCaptureFailure] = []
    for index in range(rounds):
        round_number = index + 1
        _emit_progress(progress_fn, f"risk-probe round {round_number}/{rounds} started room_id={room_id}")
        try:
            records.append(
                capture_single_url(
                    room_id=room_id,
                    url=url,
                    account_id=account_id,
                    output_dir=output_dir,
                    browser_worker=browser_worker,
                    now_fn=now_fn,
                    record_id_factory=record_id_factory,
                    viewport=viewport,
                )
            )
            _emit_progress(progress_fn, f"risk-probe round {round_number}/{rounds} success room_id={room_id}")
        except Exception as exc:
            failures.append(
                BatchCaptureFailure(
                    room_id=room_id,
                    url=url,
                    error_code=exc.__class__.__name__,
                    error_message=str(exc),
                    stop_reason=getattr(exc, "stop_reason", exc.__class__.__name__),
                    screenshot_path=getattr(exc, "screenshot_path", None),
                    metadata_path=getattr(exc, "metadata_path", None),
                )
            )
            _emit_progress(
                progress_fn,
                f"risk-probe round {round_number}/{rounds} failure room_id={room_id} "
                f"{exc.__class__.__name__}: {exc}",
            )
        if index < rounds - 1:
            _emit_progress(
                progress_fn,
                f"risk-probe waiting {interval_seconds} seconds before round {round_number + 1}/{rounds}",
            )
            sleep_fn(interval_seconds)

    ready_for_batch = len(failures) == 0 and len(records) == rounds
    recommended_interval_seconds = interval_seconds if ready_for_batch else max(interval_seconds * 2, 1800)
    result = RiskProbeResult(
        phase="risk_probe",
        room_id=room_id,
        url=url,
        account_id=account_id,
        rounds=rounds,
        interval_seconds=interval_seconds,
        success_count=len(records),
        failure_count=len(failures),
        recommended_interval_seconds=recommended_interval_seconds,
        ready_for_batch=ready_for_batch,
        report_path=str(report_path) if report_path is not None else None,
        records=records,
        failures=failures,
    )
    if report_path is not None:
        write_risk_probe_report(result, Path(report_path))
    return result


def _emit_progress(progress_fn: Callable[[str], None] | None, message: str) -> None:
    if progress_fn is not None:
        progress_fn(message)


def write_risk_probe_report(result: RiskProbeResult, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_risk_probe_report(result), encoding="utf-8")


def _format_optional_path(label: str, path: str | None) -> str:
    return f" {label}=`{path}`" if path else ""


def render_risk_probe_report(result: RiskProbeResult) -> str:
    records_text = "\n".join(
        f"- {record.captured_at} `{record.room_id}` success `{record.local_path}`"
        for record in result.records
    ) or "- 无"
    failures_text = "\n".join(
        f"- `{failure.room_id}` {failure.stop_reason or 'unknown'} "
        f"{failure.error_code}: {failure.error_message}"
        f"{_format_optional_path('screenshot', failure.screenshot_path)}"
        f"{_format_optional_path('metadata', failure.metadata_path)}"
        for failure in result.failures
    ) or "- 无"
    ready_text = "是" if result.ready_for_batch else "否"
    return f"""# 抖音直播间风控摸底报告

## 摸底对象

- 直播间 ID：`{result.room_id}`
- URL：`{result.url}`
- 账号代号：`{result.account_id}`

## 摸底参数

- 采集轮数：{result.rounds}
- 轮次间隔：{result.interval_seconds} 秒
- 最小安全间隔下限：{MIN_RISK_PROBE_INTERVAL_SECONDS} 秒

## 结果汇总

- 成功次数：{result.success_count}
- 失败次数：{result.failure_count}
- 建议进入下一阶段：{ready_text}
- 建议 `interval_seconds`：{result.recommended_interval_seconds}

## 成功记录

{records_text}

## 失败记录

{failures_text}

## 账号处理策略

- 若出现登录失效或验证提示，立即停止采集并人工重新确认登录状态。
- 若出现访问限制或验证页面，不做自动绕过，账号进入冷却并记录现场截图。
- 仅在本报告成功轮次稳定通过后，才允许进入小规模 CSV 批量采集。
"""
