from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True, slots=True)
class AppConfig:
    database_url: str | None
    oss_endpoint: str | None
    oss_bucket: str | None
    oss_access_key_id: str | None
    oss_access_key_secret: str | None
    oss_public_base_url: str | None
    feishu_webhook_url: str | None
    multi_room_pause_ntfy_url: str | None
    multi_room_pause_stop_reasons: str | None
    multi_room_abnormal_rules_csv: Path | None
    capture_output_dir: Path
    browser_profile_root: Path
    timezone: str
    min_interval_seconds: int
    default_interval_seconds: int
    viewport_width: int
    viewport_height: int

    @property
    def viewport(self) -> tuple[int, int]:
        return (self.viewport_width, self.viewport_height)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AppConfig":
        source = os.environ if env is None else env

        def get_int(name: str, default: int) -> int:
            value = source.get(name)
            if value is None or value == "":
                return default
            return int(value)

        return cls(
            database_url=source.get("DATABASE_URL"),
            oss_endpoint=source.get("OSS_ENDPOINT"),
            oss_bucket=source.get("OSS_BUCKET"),
            oss_access_key_id=source.get("OSS_ACCESS_KEY_ID"),
            oss_access_key_secret=source.get("OSS_ACCESS_KEY_SECRET"),
            oss_public_base_url=source.get("OSS_PUBLIC_BASE_URL"),
            feishu_webhook_url=source.get("FEISHU_WEBHOOK_URL"),
            multi_room_pause_ntfy_url=source.get("MULTI_ROOM_PAUSE_NTFY_URL"),
            multi_room_pause_stop_reasons=source.get("MULTI_ROOM_PAUSE_STOP_REASONS"),
            multi_room_abnormal_rules_csv=(
                Path(source["MULTI_ROOM_ABNORMAL_RULES_CSV"])
                if source.get("MULTI_ROOM_ABNORMAL_RULES_CSV")
                else None
            ),
            capture_output_dir=Path(source.get("CAPTURE_OUTPUT_DIR", "data/output")),
            browser_profile_root=Path(source.get("BROWSER_PROFILE_ROOT", "data/profiles")),
            timezone=source.get("TZ", "Asia/Shanghai"),
            min_interval_seconds=get_int("MIN_INTERVAL_SECONDS", 600),
            default_interval_seconds=get_int("DEFAULT_INTERVAL_SECONDS", 1800),
            viewport_width=get_int("VIEWPORT_WIDTH", 1280),
            viewport_height=get_int("VIEWPORT_HEIGHT", 720),
        )
