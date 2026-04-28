import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.models import LiveRoom
from douyin_capture.scheduler import calculate_success_rate, select_due_rooms


class SchedulerTests(unittest.TestCase):
    def test_select_due_rooms_sorts_by_priority_and_due_time(self) -> None:
        now = datetime(2026, 4, 28, 12, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        high_priority = LiveRoom("room-high", "https://live.douyin.com/high", priority=1, interval_seconds=600)
        low_priority = LiveRoom("room-low", "https://live.douyin.com/low", priority=50, interval_seconds=600)
        not_due = LiveRoom("room-new", "https://live.douyin.com/new", priority=0, interval_seconds=600)

        due = select_due_rooms(
            [low_priority, not_due, high_priority],
            last_captured_at={
                "room-low": now - timedelta(seconds=900),
                "room-new": now - timedelta(seconds=100),
                "room-high": now - timedelta(seconds=601),
            },
            now=now,
        )

        self.assertEqual([room.room_id for room in due], ["room-high", "room-low"])

    def test_calculate_success_rate_handles_zero_total(self) -> None:
        self.assertEqual(calculate_success_rate(success_count=0, total_count=0), 0.0)
        self.assertEqual(calculate_success_rate(success_count=9, total_count=10), 0.9)


if __name__ == "__main__":
    unittest.main()
