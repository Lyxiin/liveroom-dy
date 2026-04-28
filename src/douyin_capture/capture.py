from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol
from uuid import uuid4

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.models import CaptureMetadata, CaptureStatus, LiveRoom
from douyin_capture.storage.local import LocalCaptureStorage
from douyin_capture.time_utils import now_shanghai


ABNORMAL_CAPTURE_MARKERS = (
    "服务器开小差了",
    "请稍后重试",
    "页面不存在",
    "内容不存在",
    "网络异常",
    "访问过于频繁",
    "操作过于频繁",
    "安全验证",
    "验证码登录",
    "扫码登录",
    "登录后免费畅享高清视频",
    "直播已结束",
    "暂未开播",
)


class BrowserWorker(Protocol):
    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        pass


class InvalidCaptureContentError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        screenshot_path: str,
        marker: str,
        stop_reason: str = "abnormal_page",
    ) -> None:
        super().__init__(message)
        self.screenshot_path = screenshot_path
        self.marker = marker
        self.stop_reason = stop_reason


@dataclass(frozen=True, slots=True)
class SingleCaptureResult:
    record_id: str
    room_id: str
    account_id: str
    status: str
    local_path: str
    metadata_path: str
    screenshot_sha256: str
    screenshot_bytes: int
    captured_at: str

    def to_dict(self) -> dict[str, str | int]:
        return {
            "record_id": self.record_id,
            "room_id": self.room_id,
            "account_id": self.account_id,
            "status": self.status,
            "local_path": self.local_path,
            "metadata_path": self.metadata_path,
            "screenshot_sha256": self.screenshot_sha256,
            "screenshot_bytes": self.screenshot_bytes,
            "captured_at": self.captured_at,
        }


@dataclass(frozen=True, slots=True)
class BatchCaptureFailure:
    room_id: str
    url: str
    error_code: str
    error_message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "room_id": self.room_id,
            "url": self.url,
            "error_code": self.error_code,
            "error_message": self.error_message,
        }


@dataclass(frozen=True, slots=True)
class BatchCaptureResult:
    total_count: int
    success_count: int
    failure_count: int
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict[str, int | list[dict[str, str | int]] | list[dict[str, str]]]:
        return {
            "total_count": self.total_count,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "records": [record.to_dict() for record in self.records],
            "failures": [failure.to_dict() for failure in self.failures],
        }


def capture_single_url(
    *,
    room_id: str,
    url: str,
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    now_fn: Callable[[], datetime] = now_shanghai,
    record_id_factory: Callable[[], str] | None = None,
    viewport: tuple[int, int] = (1280, 720),
) -> SingleCaptureResult:
    captured_at = now_fn()
    if captured_at.tzinfo is None:
        raise ValueError("captured_at must be timezone-aware")

    record_id = record_id_factory() if record_id_factory is not None else str(uuid4())
    output_dir = Path(output_dir)
    temp_screenshot_path = output_dir / "_tmp" / f"{record_id}.png"

    browser_result = browser_worker.capture_url(
        account_id=account_id,
        url=url,
        screenshot_path=temp_screenshot_path,
    )
    abnormal_marker = detect_abnormal_capture_page(browser_result)
    if abnormal_marker is not None:
        raise InvalidCaptureContentError(
            f"captured abnormal page content: {abnormal_marker}",
            screenshot_path=browser_result.screenshot_path,
            marker=abnormal_marker,
        )

    screenshot_bytes = Path(browser_result.screenshot_path).read_bytes()
    metadata = CaptureMetadata(
        record_id=record_id,
        job_id=None,
        room_id=room_id,
        account_id=account_id,
        captured_at=captured_at,
        status=CaptureStatus.SUCCESS,
        source_url=url,
        final_url=browser_result.final_url,
        page_title=browser_result.page_title,
        viewport_width=viewport[0],
        viewport_height=viewport[1],
    )
    saved = LocalCaptureStorage(output_dir).save(metadata, screenshot_bytes)

    if temp_screenshot_path.exists() and str(temp_screenshot_path) != saved.local_path:
        temp_screenshot_path.unlink()

    return SingleCaptureResult(
        record_id=record_id,
        room_id=room_id,
        account_id=account_id,
        status=CaptureStatus.SUCCESS.value,
        local_path=saved.local_path,
        metadata_path=saved.metadata_path,
        screenshot_sha256=saved.screenshot_sha256,
        screenshot_bytes=saved.screenshot_bytes,
        captured_at=captured_at.isoformat(),
    )


def detect_abnormal_capture_page(browser_result: BrowserCaptureResult) -> str | None:
    page_text = "\n".join(
        [
            browser_result.final_url,
            browser_result.page_title,
            browser_result.page_text_excerpt,
        ]
    )
    for marker in ABNORMAL_CAPTURE_MARKERS:
        if marker in page_text:
            return marker
    return None


def capture_rooms(
    *,
    rooms: list[LiveRoom],
    account_id: str,
    output_dir: Path,
    browser_worker: BrowserWorker,
    now_fn: Callable[[], datetime] = now_shanghai,
    record_id_factory: Callable[[], str] | None = None,
    viewport: tuple[int, int] = (1280, 720),
    limit: int | None = None,
) -> BatchCaptureResult:
    selected_rooms = [room for room in rooms if room.enabled]
    if limit is not None:
        selected_rooms = selected_rooms[:limit]

    records: list[SingleCaptureResult] = []
    failures: list[BatchCaptureFailure] = []
    for room in selected_rooms:
        try:
            records.append(
                capture_single_url(
                    room_id=room.room_id,
                    url=room.url,
                    account_id=account_id,
                    output_dir=output_dir,
                    browser_worker=browser_worker,
                    now_fn=now_fn,
                    record_id_factory=record_id_factory,
                    viewport=viewport,
                )
            )
        except Exception as exc:
            failures.append(
                BatchCaptureFailure(
                    room_id=room.room_id,
                    url=room.url,
                    error_code=exc.__class__.__name__,
                    error_message=str(exc),
                )
            )

    return BatchCaptureResult(
        total_count=len(selected_rooms),
        success_count=len(records),
        failure_count=len(failures),
        records=records,
        failures=failures,
    )
