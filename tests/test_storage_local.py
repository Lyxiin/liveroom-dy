import json
import shutil
import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.models import CaptureMetadata, CaptureStatus
from douyin_capture.storage.local import LocalCaptureStorage


class LocalStorageTests(unittest.TestCase):
    def test_save_writes_screenshot_and_metadata_json(self) -> None:
        metadata = CaptureMetadata(
            record_id="00000000-0000-0000-0000-000000000001",
            job_id="job-1",
            room_id="room-1",
            account_id="account-1",
            captured_at=datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
            status=CaptureStatus.SUCCESS,
            source_url="https://live.douyin.com/room-1",
            final_url="https://live.douyin.com/room-1",
            page_title="Live Room",
            viewport_width=1280,
            viewport_height=720,
        )

        tmpdir = self._workspace_tmp("local-storage")
        result = LocalCaptureStorage(tmpdir).save(metadata, b"png-bytes")

        screenshot = Path(result.local_path)
        metadata_path = Path(result.metadata_path)
        screenshot_bytes = screenshot.read_bytes()
        saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        self.assertEqual(screenshot_bytes, b"png-bytes")
        self.assertEqual(saved_metadata["room_id"], "room-1")
        self.assertEqual(saved_metadata["screenshot_sha256"], result.screenshot_sha256)
        self.assertEqual(result.screenshot_bytes, len(b"png-bytes"))

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
