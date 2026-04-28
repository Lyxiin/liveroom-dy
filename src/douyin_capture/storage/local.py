from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from douyin_capture.models import CaptureMetadata
from douyin_capture.oss_keys import build_oss_key


@dataclass(frozen=True, slots=True)
class LocalSaveResult:
    local_path: str
    metadata_path: str
    screenshot_sha256: str
    screenshot_bytes: int


class LocalCaptureStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = Path(base_dir)

    def save(self, metadata: CaptureMetadata, screenshot_bytes: bytes) -> LocalSaveResult:
        sha256 = hashlib.sha256(screenshot_bytes).hexdigest()
        relative_key = build_oss_key(metadata.room_id, metadata.captured_at, metadata.record_id)
        screenshot_path = self.base_dir / relative_key
        metadata_path = screenshot_path.with_suffix(".json")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)

        metadata.screenshot_sha256 = sha256
        metadata.screenshot_bytes = len(screenshot_bytes)
        metadata.local_path = str(screenshot_path)

        screenshot_path.write_bytes(screenshot_bytes)
        metadata_path.write_text(
            json.dumps(metadata.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return LocalSaveResult(
            local_path=str(screenshot_path),
            metadata_path=str(metadata_path),
            screenshot_sha256=sha256,
            screenshot_bytes=len(screenshot_bytes),
        )
