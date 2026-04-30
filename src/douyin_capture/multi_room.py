from __future__ import annotations

import csv
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from douyin_capture.capture import BatchCaptureFailure, BrowserWorker, SingleCaptureResult, capture_single_url
from douyin_capture.room_list import parse_bool
from douyin_capture.time_utils import now_shanghai

DEFAULT_MULTI_ROOM_INTERVAL_SECONDS = 50
DEFAULT_MULTI_ROOM_RELOAD_SECONDS = 5
DEFAULT_MULTI_ROOM_WAIT_MIN_SECONDS = 8
DEFAULT_MULTI_ROOM_WAIT_MAX_SECONDS = 10
DEFAULT_MULTI_ROOM_OUTPUT_DIR = Path("data/single-room/output")
DEFAULT_MULTI_ROOM_REPORT_DIR = Path("data/single-room/reports")
SUPPORTED_MULTI_ROOM_PAUSE_STOP_REASONS = frozenset(
    {
        "abnormal_page",
        "login_required",
        "blocked_or_verification",
        "manual_review_required",
        "server_error",
        "live_ended",
    }
)
DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS = frozenset(
    {
        "abnormal_page",
        "login_required",
        "blocked_or_verification",
        "manual_review_required",
    }
)


@dataclass(frozen=True, slots=True)
class MultiRoomCaptureRoom:
    room_id: str
    url: str
    enabled: bool = True
    interval_seconds: int = DEFAULT_MULTI_ROOM_INTERVAL_SECONDS
    wait_min_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MIN_SECONDS
    wait_max_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MAX_SECONDS
    room_name: str | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, str | int | bool]:
        return {
            "room_id": self.room_id,
            "url": self.url,
            "enabled": self.enabled,
            "interval_seconds": self.interval_seconds,
            "wait_min_seconds": self.wait_min_seconds,
            "wait_max_seconds": self.wait_max_seconds,
            "room_name": self.room_name or "",
            "notes": self.notes,
        }


@dataclass(frozen=True, slots=True)
class MultiRoomPauseEvent:
    account_id: str
    room_id: str
    url: str
    stop_reason: str
    error_code: str
    error_message: str
    paused_at: str
    screenshot_path: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "account_id": self.account_id,
            "room_id": self.room_id,
            "url": self.url,
            "stop_reason": self.stop_reason,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "paused_at": self.paused_at,
            "screenshot_path": self.screenshot_path,
        }

    def alert_message(self) -> str:
        screenshot_line = f"\nScreenshot: {self.screenshot_path}" if self.screenshot_path else ""
        return (
            "Douyin capture paused for manual review.\n"
            f"Account: {self.account_id}\n"
            f"Room: {self.room_id}\n"
            f"Reason: {self.stop_reason}\n"
            f"Error: {self.error_code}: {self.error_message}\n"
            f"Paused at: {self.paused_at}\n"
            f"URL: {self.url}"
            f"{screenshot_line}"
        )


@dataclass(frozen=True, slots=True)
class MultiRoomSchedulerResult:
    phase: str
    account_id: str
    rooms_csv: str
    active_room_ids: list[str]
    default_interval_seconds: int
    reload_seconds: int
    success_count: int
    failure_count: int
    config_reload_count: int
    stop_reason: str | None
    pause_stop_reasons: list[str]
    paused: bool
    paused_at: str | None
    paused_room_id: str | None
    pause_reason: str | None
    pause_message: str | None
    pause_screenshot_path: str | None
    pause_alert_sent: bool
    pause_alert_error: str | None
    report_path: str | None
    started_at: str
    finished_at: str
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "account_id": self.account_id,
            "rooms_csv": self.rooms_csv,
            "active_room_ids": self.active_room_ids,
            "default_interval_seconds": self.default_interval_seconds,
            "reload_seconds": self.reload_seconds,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "config_reload_count": self.config_reload_count,
            "stop_reason": self.stop_reason,
            "pause_stop_reasons": self.pause_stop_reasons,
            "paused": self.paused,
            "paused_at": self.paused_at,
            "paused_room_id": self.paused_room_id,
            "pause_reason": self.pause_reason,
            "pause_message": self.pause_message,
            "pause_screenshot_path": self.pause_screenshot_path,
            "pause_alert_sent": self.pause_alert_sent,
            "pause_alert_error": self.pause_alert_error,
            "report_path": self.report_path,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


@dataclass(slots=True)
class _RoomScheduleState:
    room: MultiRoomCaptureRoom
    next_due_at: datetime
    last_finished_at: datetime | None = None


def load_multi_room_csv(
    path: str | Path,
    *,
    default_interval_seconds: int = DEFAULT_MULTI_ROOM_INTERVAL_SECONDS,
    default_wait_min_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MIN_SECONDS,
    default_wait_max_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MAX_SECONDS,
) -> list[MultiRoomCaptureRoom]:
    if default_interval_seconds < 1:
        raise ValueError("default_interval_seconds must be at least 1")
    _validate_wait_range(default_wait_min_seconds, default_wait_max_seconds)

    rooms: list[MultiRoomCaptureRoom] = []
    seen_room_ids: set[str] = set()
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_number, row in enumerate(reader, start=2):
            room_id = (row.get("room_id") or "").strip()
            url = (row.get("url") or "").strip()
            if not room_id or not url:
                raise ValueError(f"multi-room csv line {line_number} requires room_id and url")
            if room_id in seen_room_ids:
                raise ValueError(f"multi-room csv line {line_number} duplicates room_id: {room_id}")
            seen_room_ids.add(room_id)

            enabled = parse_bool(row.get("enabled"), default=True)
            if not enabled:
                continue

            interval_seconds = _parse_interval_seconds(row.get("interval_seconds"), default_interval_seconds)
            wait_min_seconds = _parse_wait_seconds(
                row.get("wait_min_seconds"),
                default_wait_min_seconds,
                field_name="wait_min_seconds",
            )
            wait_max_seconds = _parse_wait_seconds(
                row.get("wait_max_seconds"),
                default_wait_max_seconds,
                field_name="wait_max_seconds",
            )
            _validate_wait_range(wait_min_seconds, wait_max_seconds)
            rooms.append(
                MultiRoomCaptureRoom(
                    room_id=room_id,
                    url=url,
                    enabled=enabled,
                    interval_seconds=interval_seconds,
                    wait_min_seconds=wait_min_seconds,
                    wait_max_seconds=wait_max_seconds,
                    room_name=(row.get("room_name") or row.get("name") or "").strip() or None,
                    notes=(row.get("notes") or "").strip(),
                )
            )
    return rooms


def run_multi_room_scheduler(
    *,
    rooms_csv: Path,
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    default_interval_seconds: int = DEFAULT_MULTI_ROOM_INTERVAL_SECONDS,
    default_wait_min_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MIN_SECONDS,
    default_wait_max_seconds: int = DEFAULT_MULTI_ROOM_WAIT_MAX_SECONDS,
    reload_seconds: int = DEFAULT_MULTI_ROOM_RELOAD_SECONDS,
    max_captures: int | None = None,
    report_path: Path | None = None,
    now_fn: Callable[[], datetime] = now_shanghai,
    sleep_fn: Callable[[float], None] = time.sleep,
    load_rooms_fn: Callable[[Path], list[MultiRoomCaptureRoom]] | None = None,
    record_id_factory: Callable[[], str] | None = None,
    viewport: tuple[int, int] = (1280, 720),
    progress_fn: Callable[[str], None] | None = None,
    before_capture_fn: Callable[[MultiRoomCaptureRoom], None] | None = None,
    pause_stop_reasons: set[str] | frozenset[str] | None = None,
    pause_alert_fn: Callable[[MultiRoomPauseEvent], None] | None = None,
    oss_storage=None,
    capture_record_writer: Callable | None = None,
) -> MultiRoomSchedulerResult:
    if default_interval_seconds < 1:
        raise ValueError("default_interval_seconds must be at least 1")
    _validate_wait_range(default_wait_min_seconds, default_wait_max_seconds)
    if reload_seconds < 1:
        raise ValueError("reload_seconds must be at least 1")
    if max_captures is not None and max_captures < 1:
        raise ValueError("max_captures must be at least 1")
    pause_stop_reasons = (
        DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS
        if pause_stop_reasons is None
        else frozenset(pause_stop_reasons)
    )
    unsupported_pause_stop_reasons = pause_stop_reasons - SUPPORTED_MULTI_ROOM_PAUSE_STOP_REASONS
    if unsupported_pause_stop_reasons:
        unsupported = ", ".join(sorted(unsupported_pause_stop_reasons))
        raise ValueError(f"unsupported pause stop reason: {unsupported}")

    rooms_csv = Path(rooms_csv)
    loader = load_rooms_fn
    started_at = now_fn()
    _require_timezone(started_at, "started_at")

    states: dict[str, _RoomScheduleState] = {}
    records: list[SingleCaptureResult] = []
    failures: list[BatchCaptureFailure] = []
    config_reload_count = 0
    next_reload_at: datetime | None = None
    stop_reason: str | None = None
    pause_event: MultiRoomPauseEvent | None = None
    pause_alert_sent = False
    pause_alert_error: str | None = None

    while pause_event is None and (max_captures is None or len(records) + len(failures) < max_captures):
        now = now_fn()
        _require_timezone(now, "now")

        if next_reload_at is None or now >= next_reload_at:
            rooms = (
                loader(rooms_csv, default_interval_seconds=default_interval_seconds)
                if loader is not None
                else load_multi_room_csv(
                    rooms_csv,
                    default_interval_seconds=default_interval_seconds,
                    default_wait_min_seconds=default_wait_min_seconds,
                    default_wait_max_seconds=default_wait_max_seconds,
                )
            )
            _apply_room_config(states, rooms, now, progress_fn)
            config_reload_count += 1
            next_reload_at = now + timedelta(seconds=reload_seconds)

        due_states = [
            state
            for state in states.values()
            if state.next_due_at <= now
        ]
        due_states.sort(key=lambda state: (state.next_due_at, state.room.room_id))

        if due_states:
            for state in due_states:
                if max_captures is not None and len(records) + len(failures) >= max_captures:
                    break
                room = state.room
                capture_started_at = now_fn()
                _require_timezone(capture_started_at, "capture_started_at")
                _emit_progress(progress_fn, f"multi-room room {room.room_id} capture started at {capture_started_at.isoformat()}")
                try:
                    if before_capture_fn is not None:
                        before_capture_fn(room)
                    record = capture_single_url(
                        room_id=room.room_id,
                        url=room.url,
                        account_id=account_id,
                        output_dir=output_dir,
                        browser_worker=browser_worker,
                        now_fn=now_fn,
                        record_id_factory=record_id_factory,
                        viewport=viewport,
                        platform="douyin",
                        platform_room_id=room.room_id,
                        room_name=room.room_name,
                        oss_storage=oss_storage,
                        capture_record_writer=capture_record_writer,
                    )
                    records.append(record)
                    _emit_progress(progress_fn, f"multi-room room {room.room_id} capture success")
                except Exception as exc:
                    failure_stop_reason = getattr(exc, "stop_reason", exc.__class__.__name__)
                    failure_screenshot_path = getattr(exc, "screenshot_path", None)
                    failure_metadata_path = getattr(exc, "metadata_path", None)
                    failures.append(
                        BatchCaptureFailure(
                            room_id=room.room_id,
                            url=room.url,
                            error_code=exc.__class__.__name__,
                            error_message=str(exc),
                            stop_reason=failure_stop_reason,
                            screenshot_path=failure_screenshot_path,
                            metadata_path=failure_metadata_path,
                        )
                    )
                    _emit_progress(
                        progress_fn,
                        f"multi-room room {room.room_id} capture failure {exc.__class__.__name__}: {exc}",
                    )
                    if _should_pause_for_exception(exc, pause_stop_reasons):
                        paused_at = now_fn()
                        _require_timezone(paused_at, "paused_at")
                        pause_event = MultiRoomPauseEvent(
                            account_id=account_id,
                            room_id=room.room_id,
                            url=room.url,
                            stop_reason=failure_stop_reason,
                            error_code=exc.__class__.__name__,
                            error_message=str(exc),
                            paused_at=paused_at.isoformat(),
                            screenshot_path=failure_screenshot_path,
                        )
                        stop_reason = failure_stop_reason
                        _emit_progress(
                            progress_fn,
                            f"multi-room paused room_id={room.room_id} reason={failure_stop_reason}",
                        )
                        if pause_alert_fn is not None:
                            try:
                                pause_alert_fn(pause_event)
                                pause_alert_sent = True
                            except Exception as alert_exc:
                                pause_alert_error = f"{alert_exc.__class__.__name__}: {alert_exc}"
                                _emit_progress(progress_fn, f"multi-room pause alert failed {pause_alert_error}")
                        break
                finished_at = now_fn()
                _require_timezone(finished_at, "capture_finished_at")
                if room.room_id in states:
                    states[room.room_id].last_finished_at = finished_at
                    states[room.room_id].next_due_at = finished_at + timedelta(seconds=room.interval_seconds)
            if pause_event is not None:
                break
            continue

        sleep_for = _seconds_until_next_event(states, next_reload_at, now)
        sleep_fn(sleep_for)

    if max_captures is not None and len(records) + len(failures) >= max_captures:
        stop_reason = "max_captures_reached"

    finished_at = now_fn()
    _require_timezone(finished_at, "finished_at")
    result = MultiRoomSchedulerResult(
        phase="multi_room_scheduler",
        account_id=account_id,
        rooms_csv=str(rooms_csv),
        active_room_ids=sorted(states.keys()),
        default_interval_seconds=default_interval_seconds,
        reload_seconds=reload_seconds,
        success_count=len(records),
        failure_count=len(failures),
        config_reload_count=config_reload_count,
        stop_reason=stop_reason,
        pause_stop_reasons=sorted(pause_stop_reasons),
        paused=pause_event is not None,
        paused_at=pause_event.paused_at if pause_event is not None else None,
        paused_room_id=pause_event.room_id if pause_event is not None else None,
        pause_reason=pause_event.stop_reason if pause_event is not None else None,
        pause_message=pause_event.alert_message() if pause_event is not None else None,
        pause_screenshot_path=pause_event.screenshot_path if pause_event is not None else None,
        pause_alert_sent=pause_alert_sent,
        pause_alert_error=pause_alert_error,
        report_path=str(report_path) if report_path is not None else None,
        started_at=started_at.isoformat(),
        finished_at=finished_at.isoformat(),
        records=records,
        failures=failures,
    )
    if report_path is not None:
        write_multi_room_report(result, Path(report_path))
    return result


def write_multi_room_report(result: MultiRoomSchedulerResult, report_path: Path) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_multi_room_report(result), encoding="utf-8")


def render_multi_room_report(result: MultiRoomSchedulerResult) -> str:
    active_rooms = ", ".join(result.active_room_ids) or "none"
    records_text = "\n".join(
        f"- `{record.room_id}` {record.captured_at} `{record.local_path}` `{record.metadata_path}`"
        for record in result.records
    ) or "- none"
    failures_text = "\n".join(
        f"- `{failure.room_id}` {failure.stop_reason or 'unknown'} "
        f"{failure.error_code}: {failure.error_message}"
        f"{_format_optional_path('screenshot', failure.screenshot_path)}"
        f"{_format_optional_path('metadata', failure.metadata_path)}"
        for failure in result.failures
    ) or "- none"
    pause_text = (
        "\n".join(
            [
                f"- Paused at: {result.paused_at}",
                f"- Room: `{result.paused_room_id}`",
                f"- Reason: {result.pause_reason}",
                f"- Message: {result.pause_message}",
                f"- Screenshot: `{result.pause_screenshot_path}`",
                f"- Alert sent: {_yes_no(result.pause_alert_sent)}",
                f"- Alert error: {result.pause_alert_error or 'none'}",
            ]
        )
        if result.paused
        else "- none"
    )
    return f"""# Multi-Room Capture Report

## Run

- Account: `{result.account_id}`
- Rooms CSV: `{result.rooms_csv}`
- Active rooms at finish: {active_rooms}
- Default interval seconds: {result.default_interval_seconds}
- Reload seconds: {result.reload_seconds}
- Started at: {result.started_at}
- Finished at: {result.finished_at}
- Stop reason: {result.stop_reason or "none"}
- Pause stop reasons: {", ".join(result.pause_stop_reasons) or "none"}
- Paused: {_yes_no(result.paused)}

## Summary

- Success count: {result.success_count}
- Failure count: {result.failure_count}
- Config reload count: {result.config_reload_count}

## Records

{records_text}

## Failures

{failures_text}

## Pause

{pause_text}
"""


def _apply_room_config(
    states: dict[str, _RoomScheduleState],
    rooms: list[MultiRoomCaptureRoom],
    now: datetime,
    progress_fn: Callable[[str], None] | None,
) -> None:
    next_rooms = {room.room_id: room for room in rooms}
    for removed_room_id in sorted(set(states) - set(next_rooms)):
        states.pop(removed_room_id)
        _emit_progress(progress_fn, f"multi-room config removed room {removed_room_id}")

    for room in rooms:
        existing = states.get(room.room_id)
        if existing is None:
            states[room.room_id] = _RoomScheduleState(room=room, next_due_at=now)
            _emit_progress(progress_fn, f"multi-room config added room {room.room_id}")
        else:
            if existing.last_finished_at is not None:
                existing.next_due_at = existing.last_finished_at + timedelta(seconds=room.interval_seconds)
            existing.room = room


def _seconds_until_next_event(
    states: dict[str, _RoomScheduleState],
    next_reload_at: datetime | None,
    now: datetime,
) -> float:
    candidates = [state.next_due_at for state in states.values()]
    if next_reload_at is not None:
        candidates.append(next_reload_at)
    if not candidates:
        return float(DEFAULT_MULTI_ROOM_RELOAD_SECONDS)
    next_event_at = min(candidates)
    return max(0.0, (next_event_at - now).total_seconds())


def _parse_interval_seconds(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        interval_seconds = default
    else:
        interval_seconds = int(value.strip())
    if interval_seconds < 1:
        raise ValueError("interval_seconds must be at least 1")
    return interval_seconds


def _parse_wait_seconds(value: str | None, default: int, *, field_name: str) -> int:
    if value is None or value.strip() == "":
        wait_seconds = default
    else:
        wait_seconds = int(value.strip())
    if wait_seconds < 0:
        raise ValueError(f"{field_name} must be at least 0")
    return wait_seconds


def _validate_wait_range(minimum: int, maximum: int) -> None:
    if minimum < 0 or maximum < 0:
        raise ValueError("wait seconds must be at least 0")
    if minimum > maximum:
        raise ValueError("wait_min_seconds cannot be greater than wait_max_seconds")


def parse_multi_room_pause_stop_reasons(value: str | None) -> frozenset[str]:
    if value is None or value.strip() == "":
        return DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS
    tokens = [token.strip() for token in value.split(",") if token.strip()]
    lowered_tokens = [token.lower() for token in tokens]
    if not lowered_tokens:
        return DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS
    if "none" in lowered_tokens:
        if len(lowered_tokens) > 1:
            raise ValueError("pause stop reason 'none' cannot be combined with other values")
        return frozenset()
    if "all" in lowered_tokens:
        if len(lowered_tokens) > 1:
            raise ValueError("pause stop reason 'all' cannot be combined with other values")
        return SUPPORTED_MULTI_ROOM_PAUSE_STOP_REASONS
    parsed = frozenset(lowered_tokens)
    unsupported = parsed - SUPPORTED_MULTI_ROOM_PAUSE_STOP_REASONS
    if unsupported:
        unsupported_text = ", ".join(sorted(unsupported))
        supported_text = ", ".join(sorted(SUPPORTED_MULTI_ROOM_PAUSE_STOP_REASONS | {"all", "none"}))
        raise ValueError(f"unsupported pause stop reason: {unsupported_text}; supported values: {supported_text}")
    return parsed


def _should_pause_for_exception(exc: Exception, pause_stop_reasons: frozenset[str]) -> bool:
    return str(getattr(exc, "stop_reason", "")) in pause_stop_reasons


def _yes_no(value: bool) -> str:
    return "yes" if value else "no"


def _format_optional_path(label: str, path: str | None) -> str:
    return f" {label}: `{path}`" if path else ""


def _require_timezone(value: datetime, name: str) -> None:
    if value.tzinfo is None:
        raise ValueError(f"{name} must be timezone-aware")


def _emit_progress(progress_fn: Callable[[str], None] | None, message: str) -> None:
    if progress_fn is not None:
        progress_fn(message)
