import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.oss_keys import build_oss_key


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


if __name__ == "__main__":
    unittest.main()
