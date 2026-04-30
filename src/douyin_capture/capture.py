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


ABNORMAL_CAPTURE_MARKER_REASONS = (
    ("服务器开小差了", "server_error"),
    ("请稍后重试", "server_error"),
    ("直播已结束", "live_ended"),
    ("暂未开播", "live_ended"),
    ("访问过于频繁", "blocked_or_verification"),
    ("操作过于频繁", "blocked_or_verification"),
    ("安全验证", "blocked_or_verification"),
    ("验证码登录", "login_required"),
    ("扫码登录", "login_required"),
    ("登录后免费畅享高清视频", "login_required"),
    ("页面不存在", "abnormal_page"),
    ("内容不存在", "abnormal_page"),
    ("网络异常", "abnormal_page"),
)
ABNORMAL_CAPTURE_MARKERS = tuple(marker for marker, _reason in ABNORMAL_CAPTURE_MARKER_REASONS)


class BrowserWorker(Protocol):
    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        pass


class OssStorage(Protocol):
    def upload(self, metadata: CaptureMetadata, screenshot_bytes: bytes) -> object:
        pass


class InvalidCaptureContentError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        screenshot_path: str,
        marker: str,
        stop_reason: str = "abnormal_page",
        metadata_path: str | None = None,
    ) -> None:
        super().__init__(message)
        self.screenshot_path = screenshot_path
        self.marker = marker
        self.stop_reason = stop_reason
        self.metadata_path = metadata_path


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
    oss_key: str | None = None
    oss_url: str | None = None

    def to_dict(self) -> dict[str, str | int | None]:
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
            "oss_key": self.oss_key,
            "oss_url": self.oss_url,
        }


@dataclass(frozen=True, slots=True)
class BatchCaptureFailure:
    room_id: str
    url: str
    error_code: str
    error_message: str
    stop_reason: str | None = None
    screenshot_path: str | None = None
    metadata_path: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "room_id": self.room_id,
            "url": self.url,
            "error_code": self.error_code,
            "error_message": self.error_message,
            "stop_reason": self.stop_reason,
            "screenshot_path": self.screenshot_path,
            "metadata_path": self.metadata_path,
        }


@dataclass(frozen=True, slots=True)
class BatchCaptureResult:
    total_count: int
    success_count: int
    failure_count: int
    records: list[SingleCaptureResult]
    failures: list[BatchCaptureFailure]

    def to_dict(self) -> dict[str, int | list[dict[str, str | int]] | list[dict[str, str | None]]]:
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
    platform: str = "douyin",
    platform_room_id: str | None = None,
    room_name: str | None = None,
    oss_storage: OssStorage | None = None,
    capture_record_writer: Callable[[CaptureMetadata], None] | None = None,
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
        stop_reason = classify_abnormal_capture_marker(abnormal_marker)
        error_message = f"captured abnormal page content: {abnormal_marker}"
        screenshot_bytes = Path(browser_result.screenshot_path).read_bytes()
        metadata = CaptureMetadata(
            record_id=record_id,
            job_id=None,
            room_id=room_id,
            account_id=account_id,
            captured_at=captured_at,
            status=_capture_status_for_stop_reason(stop_reason),
            source_url=url,
            final_url=browser_result.final_url,
            page_title=browser_result.page_title,
            platform=platform,
            platform_room_id=platform_room_id,
            room_name=room_name,
            viewport_width=viewport[0],
            viewport_height=viewport[1],
            error_code="InvalidCaptureContentError",
            error_message=error_message,
            metadata_json={
                "abnormal_marker": abnormal_marker,
                "stop_reason": stop_reason,
            },
        )
        saved = _persist_capture(
            metadata=metadata,
            screenshot_bytes=screenshot_bytes,
            output_dir=output_dir,
            temp_screenshot_path=temp_screenshot_path,
            oss_storage=oss_storage,
            capture_record_writer=capture_record_writer,
        )

        raise InvalidCaptureContentError(
            error_message,
            screenshot_path=saved.local_path,
            marker=abnormal_marker,
            stop_reason=stop_reason,
            metadata_path=saved.metadata_path,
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
        platform=platform,
        platform_room_id=platform_room_id,
        room_name=room_name,
        viewport_width=viewport[0],
        viewport_height=viewport[1],
    )
    saved = _persist_capture(
        metadata=metadata,
        screenshot_bytes=screenshot_bytes,
        output_dir=output_dir,
        temp_screenshot_path=temp_screenshot_path,
        oss_storage=oss_storage,
        capture_record_writer=capture_record_writer,
    )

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
        oss_key=metadata.oss_key,
        oss_url=metadata.screenshot_oss_url,
    )


def _persist_capture(
    *,
    metadata: CaptureMetadata,
    screenshot_bytes: bytes,
    output_dir: Path,
    temp_screenshot_path: Path,
    oss_storage: OssStorage | None,
    capture_record_writer: Callable[[CaptureMetadata], None] | None,
):
    if oss_storage is not None:
        oss_storage.upload(metadata, screenshot_bytes)
    saved = LocalCaptureStorage(output_dir).save(metadata, screenshot_bytes)
    if capture_record_writer is not None:
        capture_record_writer(metadata)
    if temp_screenshot_path.exists() and str(temp_screenshot_path) != saved.local_path:
        temp_screenshot_path.unlink()
    return saved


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


def classify_abnormal_capture_marker(marker: str) -> str:
    for candidate, stop_reason in ABNORMAL_CAPTURE_MARKER_REASONS:
        if marker == candidate:
            return stop_reason
    return "abnormal_page"


def _capture_status_for_stop_reason(stop_reason: str) -> CaptureStatus:
    statuses = {
        "live_ended": CaptureStatus.LIVE_ENDED,
        "server_error": CaptureStatus.SERVER_ERROR,
        "login_required": CaptureStatus.LOGIN_REQUIRED,
        "blocked_or_verification": CaptureStatus.BLOCKED_OR_VERIFICATION,
        "abnormal_page": CaptureStatus.ABNORMAL_PAGE,
    }
    return statuses.get(stop_reason, CaptureStatus.ABNORMAL_PAGE)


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
                    stop_reason=getattr(exc, "stop_reason", exc.__class__.__name__),
                    screenshot_path=getattr(exc, "screenshot_path", None),
                    metadata_path=getattr(exc, "metadata_path", None),
                )
            )

    return BatchCaptureResult(
        total_count=len(selected_rooms),
        success_count=len(records),
        failure_count=len(failures),
        records=records,
        failures=failures,
    )
