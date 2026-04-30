import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.models import CaptureMetadata, CaptureStatus
from douyin_capture.storage.postgres import (
    CREATE_SCHEMA_SQL,
    INSERT_LIVE_ROOM_CAPTURE_RECORD_SQL,
    build_capture_record_params,
    build_live_room_capture_record_params,
)


class PostgresTests(unittest.TestCase):
    def test_schema_contains_v1_tables(self) -> None:
        self.assertIn("create table if not exists live_rooms", CREATE_SCHEMA_SQL.lower())
        self.assertIn("create table if not exists account_profiles", CREATE_SCHEMA_SQL.lower())
        self.assertIn("create table if not exists capture_jobs", CREATE_SCHEMA_SQL.lower())
        self.assertIn("create table if not exists capture_records", CREATE_SCHEMA_SQL.lower())
        self.assertIn("create table if not exists live_room_capture_records", CREATE_SCHEMA_SQL.lower())
        self.assertIn("create index if not exists idx_live_room_capture_records_room_time", CREATE_SCHEMA_SQL.lower())

    def test_build_capture_record_params_maps_metadata(self) -> None:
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
            oss_bucket="douyin-capture",
            oss_key="douyin/live/2026/04/28/room-1/file.png",
            screenshot_sha256="abc123",
            screenshot_bytes=9,
            metadata_json={"extra": "value"},
        )

        params = build_capture_record_params(metadata)

        self.assertEqual(params["id"], metadata.record_id)
        self.assertEqual(params["room_id"], "room-1")
        self.assertEqual(params["status"], "success")
        self.assertEqual(params["oss_key"], "douyin/live/2026/04/28/room-1/file.png")
        self.assertEqual(params["metadata_json"], {"extra": "value"})

    def test_build_live_room_capture_record_params_maps_monitoring_fields(self) -> None:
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
            platform="douyin",
            room_name="直播间 A",
            screenshot_oss_url="https://cdn.example.com/douyin/live/file.png",
            oss_bucket="douyin-capture",
            oss_key="douyin/live/file.png",
            screenshot_sha256="abc123",
            screenshot_bytes=9,
            metadata_json={"extra": "value"},
        )

        params = build_live_room_capture_record_params(metadata)

        self.assertIn("live_room_capture_records", INSERT_LIVE_ROOM_CAPTURE_RECORD_SQL)
        self.assertEqual(params["id"], metadata.record_id)
        self.assertEqual(params["platform"], "douyin")
        self.assertEqual(params["room_url"], "https://live.douyin.com/room-1")
        self.assertEqual(params["room_name"], "直播间 A")
        self.assertEqual(params["screenshot_oss_url"], "https://cdn.example.com/douyin/live/file.png")
        self.assertEqual(params["metadata_json"], {"extra": "value"})


if __name__ == "__main__":
    unittest.main()
