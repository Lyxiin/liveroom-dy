import json
import shutil
import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.capture import InvalidCaptureContentError, capture_rooms, capture_single_url
from douyin_capture.models import LiveRoom


PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\xf8\x0f\x00\x01\x01\x01\x00"
    b"\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class FakeBrowserWorker:
    def __init__(self, *, page_text_excerpt: str = "") -> None:
        self.page_text_excerpt = page_text_excerpt

    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        screenshot_path.write_bytes(PNG_BYTES)
        return BrowserCaptureResult(
            final_url=f"{url}?from=fake",
            page_title="Fake Live Room",
            screenshot_path=str(screenshot_path),
            page_text_excerpt=self.page_text_excerpt,
        )


class FakeOssStorage:
    def __init__(self) -> None:
        self.uploads: list[tuple[str, bytes]] = []

    def upload(self, metadata, screenshot_bytes: bytes):
        self.uploads.append((metadata.record_id, screenshot_bytes))
        metadata.oss_bucket = "douyin-capture"
        metadata.oss_key = f"douyin/live/test/{metadata.record_id}.png"
        metadata.screenshot_oss_url = f"https://cdn.example.com/{metadata.oss_key}"
        metadata.screenshot_sha256 = "oss-sha"
        metadata.screenshot_bytes = len(screenshot_bytes)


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

    def test_capture_single_url_uploads_oss_and_writes_database_record(self) -> None:
        output_dir = self._workspace_tmp("single-url-remote-persist")
        oss_storage = FakeOssStorage()
        db_records = []

        result = capture_single_url(
            room_id="room-1",
            url="https://live.douyin.com/room-1",
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            now_fn=lambda: datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
            record_id_factory=lambda: "00000000-0000-0000-0000-000000000001",
            viewport=(1280, 720),
            platform="douyin",
            room_name="直播间 A",
            oss_storage=oss_storage,
            capture_record_writer=lambda metadata: db_records.append(metadata.to_dict()),
        )

        saved_metadata = json.loads(Path(result.metadata_path).read_text(encoding="utf-8"))

        self.assertEqual(len(oss_storage.uploads), 1)
        self.assertEqual(len(db_records), 1)
        self.assertEqual(
            result.oss_url,
            "https://cdn.example.com/douyin/live/test/00000000-0000-0000-0000-000000000001.png",
        )
        self.assertEqual(saved_metadata["platform"], "douyin")
        self.assertEqual(saved_metadata["room_name"], "直播间 A")
        self.assertEqual(saved_metadata["screenshot_oss_url"], result.oss_url)
        self.assertEqual(db_records[0]["screenshot_oss_url"], result.oss_url)

    def test_capture_single_url_classifies_server_error_page_content(self) -> None:
        output_dir = self._workspace_tmp("single-url-abnormal-page")

        with self.assertRaisesRegex(InvalidCaptureContentError, "服务器开小差了") as raised:
            capture_single_url(
                room_id="room-1",
                url="https://live.douyin.com/room-1",
                account_id="account-1",
                output_dir=output_dir,
                browser_worker=FakeBrowserWorker(page_text_excerpt="服务器开小差了，请稍后重试"),
                now_fn=lambda: datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
                record_id_factory=lambda: "00000000-0000-0000-0000-000000000099",
                viewport=(1280, 720),
            )

        self.assertEqual(raised.exception.stop_reason, "server_error")
        self.assertTrue(Path(raised.exception.screenshot_path).is_file())
        metadata_path = Path(raised.exception.metadata_path)
        self.assertTrue(metadata_path.is_file())
        saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.assertEqual(saved_metadata["status"], "server_error")
        self.assertEqual(saved_metadata["error_code"], "InvalidCaptureContentError")
        self.assertEqual(saved_metadata["metadata_json"]["stop_reason"], "server_error")

    def test_capture_single_url_classifies_live_ended_page_content(self) -> None:
        output_dir = self._workspace_tmp("single-url-live-ended")

        with self.assertRaisesRegex(InvalidCaptureContentError, "直播已结束") as raised:
            capture_single_url(
                room_id="room-1",
                url="https://live.douyin.com/room-1",
                account_id="account-1",
                output_dir=output_dir,
                browser_worker=FakeBrowserWorker(page_text_excerpt="直播已结束"),
                now_fn=lambda: datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
                record_id_factory=lambda: "00000000-0000-0000-0000-000000000098",
                viewport=(1280, 720),
            )

        self.assertEqual(raised.exception.stop_reason, "live_ended")
        self.assertTrue(Path(raised.exception.screenshot_path).is_file())
        metadata_path = Path(raised.exception.metadata_path)
        self.assertTrue(metadata_path.is_file())
        saved_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.assertEqual(saved_metadata["status"], "live_ended")
        self.assertEqual(saved_metadata["error_code"], "InvalidCaptureContentError")
        self.assertEqual(saved_metadata["metadata_json"]["stop_reason"], "live_ended")

    def test_capture_rooms_returns_batch_summary_for_enabled_rooms(self) -> None:
        output_dir = self._workspace_tmp("batch-capture")
        rooms = [
            LiveRoom("room-1", "https://live.douyin.com/room-1", priority=10),
            LiveRoom("room-2", "https://live.douyin.com/room-2", priority=20),
        ]
        record_ids = iter(
            [
                "00000000-0000-0000-0000-000000000001",
                "00000000-0000-0000-0000-000000000002",
            ]
        )

        result = capture_rooms(
            rooms=rooms,
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            now_fn=lambda: datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai")),
            record_id_factory=lambda: next(record_ids),
            viewport=(1280, 720),
        )

        self.assertEqual(result.total_count, 2)
        self.assertEqual(result.success_count, 2)
        self.assertEqual(result.failure_count, 0)
        self.assertEqual([record.room_id for record in result.records], ["room-1", "room-2"])
        self.assertTrue(Path(result.records[0].local_path).is_file())
        self.assertTrue(Path(result.records[1].metadata_path).is_file())

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
