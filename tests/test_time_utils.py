import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.time_utils import SHANGHAI_TZ, now_shanghai


class TimeUtilsTests(unittest.TestCase):
    def test_now_shanghai_returns_timezone_aware_datetime(self) -> None:
        current = now_shanghai()

        self.assertIsNotNone(current.tzinfo)
        self.assertEqual(current.tzinfo, SHANGHAI_TZ)
        self.assertEqual(getattr(current.tzinfo, "key", ""), "Asia/Shanghai")


if __name__ == "__main__":
    unittest.main()
