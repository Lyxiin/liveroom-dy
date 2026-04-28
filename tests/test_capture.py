import json
import shutil
import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.capture import capture_single_url


PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\xf8\x0f\x00\x01\x01\x01\x00"
    b"\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class FakeBrowserWorker:
    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        screenshot_path.write_bytes(PNG_BYTES)
        return BrowserCaptureResult(
            final_url=f"{url}?from=fake",
            page_title="Fake Live Room",
            screenshot_path=str(screenshot_path),
        )


class CaptureTests(unittest.TestCase):
    def test_capture_single_url_writes_screenshot_and_metadata(self) -> None:
        output_dir = self._workspace_tmp("single-url-capture")

        result = capture_single_url(
            room_id="room-1",
            url="https://live.douyin.com/room-1",
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            now_fn=lambda: datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
            record_id_factory=lambda: "00000000-0000-0000-0000-000000000001",
            viewport=(1280, 720),
        )

        screenshot_path = Path(result.local_path)
        metadata_path = Path(result.metadata_path)
        saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

        self.assertEqual(screenshot_path.read_bytes(), PNG_BYTES)
        self.assertEqual(saved_metadata["record_id"], "00000000-0000-0000-0000-000000000001")
        self.assertEqual(saved_metadata["room_id"], "room-1")
        self.assertEqual(saved_metadata["account_id"], "account-1")
        self.assertEqual(saved_metadata["status"], "success")
        self.assertEqual(saved_metadata["source_url"], "https://live.douyin.com/room-1")
        self.assertEqual(saved_metadata["final_url"], "https://live.douyin.com/room-1?from=fake")
        self.assertEqual(saved_metadata["page_title"], "Fake Live Room")
        self.assertEqual(saved_metadata["viewport_width"], 1280)
        self.assertEqual(saved_metadata["viewport_height"], 720)
        self.assertEqual(saved_metadata["screenshot_bytes"], len(PNG_BYTES))

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
