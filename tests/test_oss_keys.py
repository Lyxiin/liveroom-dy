import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.oss_keys import build_oss_key
from douyin_capture.models import CaptureMetadata, CaptureStatus
from douyin_capture.storage.oss import OssScreenshotStorage


class FakePutObjectResult:
    etag = "etag-1"


class FakeBucketClient:
    def __init__(self) -> None:
        self.objects: list[tuple[str, bytes]] = []

    def put_object(self, key: str, payload: bytes) -> FakePutObjectResult:
        self.objects.append((key, payload))
        return FakePutObjectResult()


class OssKeyTests(unittest.TestCase):
    def test_build_oss_key_uses_date_room_and_record_id(self) -> None:
        captured_at = datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai"))

        key = build_oss_key(
            room_id="room-1",
            captured_at=captured_at,
            record_id="00000000-0000-0000-0000-000000000001",
        )

        self.assertEqual(
            key,
            "douyin/live/2026/04/28/room-1/20260428T090506+0800_00000000-0000-0000-0000-000000000001.png",
        )

    def test_oss_storage_sets_public_url_on_metadata(self) -> None:
        captured_at = datetime(2026, 4, 28, 9, 5, 6, tzinfo=ZoneInfo("Asia/Shanghai"))
        metadata = CaptureMetadata(
            record_id="00000000-0000-0000-0000-000000000001",
            job_id=None,
            room_id="room-1",
            account_id="account-1",
            captured_at=captured_at,
            status=CaptureStatus.SUCCESS,
            source_url="https://live.douyin.com/room-1",
        )
        bucket_client = FakeBucketClient()

        result = OssScreenshotStorage(
            bucket_name="douyin-capture",
            bucket_client=bucket_client,
            public_base_url="https://cdn.example.com/screenshots",
        ).upload(metadata, b"png-bytes")

        self.assertEqual(len(bucket_client.objects), 1)
        self.assertEqual(
            result.url,
            "https://cdn.example.com/screenshots/douyin/live/2026/04/28/room-1/"
            "20260428T090506%2B0800_00000000-0000-0000-0000-000000000001.png",
        )
        self.assertEqual(metadata.oss_bucket, "douyin-capture")
        self.assertEqual(metadata.oss_key, result.key)
        self.assertEqual(metadata.screenshot_oss_url, result.url)


if __name__ == "__main__":
    unittest.main()
