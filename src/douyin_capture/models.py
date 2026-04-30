from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class CaptureStatus(str, Enum):
    SUCCESS = "success"
    LIVE_ENDED = "live_ended"
    SERVER_ERROR = "server_error"
    ABNORMAL_PAGE = "abnormal_page"
    OFFLINE = "offline"
    LOGIN_REQUIRED = "login_required"
    NAVIGATION_TIMEOUT = "navigation_timeout"
    SCREENSHOT_FAILED = "screenshot_failed"
    STORAGE_FAILED = "storage_failed"
    BLOCKED_OR_VERIFICATION = "blocked_or_verification"
    INVALID_URL = "invalid_url"


@dataclass(slots=True)
class LiveRoom:
    room_id: str
    url: str
    priority: int = 100
    interval_seconds: int = 1800
    enabled: bool = True
    account_group: str | None = None
    notes: str = ""


@dataclass(slots=True)
class AccountProfile:
    account_id: str
    user_data_dir: str
    account_group: str | None = None
    status: str = "available"
    display_name: str | None = None
    notes: str = ""


@dataclass(slots=True)
class CaptureMetadata:
    record_id: str
    job_id: str | None
    room_id: str
    account_id: str
    captured_at: datetime
    status: CaptureStatus
    source_url: str
    final_url: str | None = None
    page_title: str | None = None
    platform: str = "douyin"
    platform_room_id: str | None = None
    room_name: str | None = None
    viewport_width: int = 1280
    viewport_height: int = 720
    oss_bucket: str | None = None
    oss_key: str | None = None
    screenshot_oss_url: str | None = None
    local_path: str | None = None
    screenshot_sha256: str | None = None
    screenshot_bytes: int | None = None
    content_type: str = "image/png"
    error_code: str | None = None
    error_message: str | None = None
    metadata_json: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["captured_at"] = self.captured_at.isoformat()
        data["status"] = self.status.value
        return data
