import csv
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.room_list import load_rooms_csv


class RoomListTests(unittest.TestCase):
    def test_load_rooms_csv_filters_disabled_and_applies_defaults(self) -> None:
        tmpdir = self._workspace_tmp("room-list-defaults")
        csv_path = tmpdir / "rooms.csv"
        with csv_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=[
                    "room_id",
                    "url",
                    "priority",
                    "interval_seconds",
                    "enabled",
                    "account_group",
                    "notes",
                ],
            )
            writer.writeheader()
            writer.writerow(
                {
                    "room_id": "room-a",
                    "url": "https://live.douyin.com/room-a",
                    "priority": "",
                    "interval_seconds": "",
                    "enabled": "true",
                    "account_group": "",
                    "notes": "first",
                }
            )
            writer.writerow(
                {
                    "room_id": "room-b",
                    "url": "https://live.douyin.com/room-b",
                    "priority": "10",
                    "interval_seconds": "10",
                    "enabled": "yes",
                    "account_group": "group-a",
                    "notes": "",
                }
            )
            writer.writerow(
                {
                    "room_id": "room-c",
                    "url": "https://live.douyin.com/room-c",
                    "priority": "1",
                    "interval_seconds": "600",
                    "enabled": "false",
                    "account_group": "",
                    "notes": "",
                }
            )

        rooms = load_rooms_csv(csv_path, min_interval_seconds=600, default_interval_seconds=1800)

        self.assertEqual([room.room_id for room in rooms], ["room-a", "room-b"])
        self.assertEqual(rooms[0].priority, 100)
        self.assertEqual(rooms[0].interval_seconds, 1800)
        self.assertEqual(rooms[1].priority, 10)
        self.assertEqual(rooms[1].interval_seconds, 600)
        self.assertEqual(rooms[1].account_group, "group-a")

    def test_load_rooms_csv_rejects_missing_required_fields(self) -> None:
        tmpdir = self._workspace_tmp("room-list-invalid")
        csv_path = tmpdir / "rooms.csv"
        csv_path.write_text("room_id,url\nroom-a,\n", encoding="utf-8")

        with self.assertRaises(ValueError):
            load_rooms_csv(csv_path)

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
