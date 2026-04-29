import shutil
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.capture import InvalidCaptureContentError
from douyin_capture.multi_room import (
    DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS,
    MultiRoomCaptureRoom,
    load_multi_room_csv,
    parse_multi_room_pause_stop_reasons,
    run_multi_room_scheduler,
)


class FakeBrowserWorker:
    def __init__(
        self,
        *,
        fail_on_call: int | None = None,
        page_text_by_call: dict[int, str] | None = None,
    ) -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail_on_call = fail_on_call
        self.page_text_by_call = page_text_by_call or {}

    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        self.calls.append((account_id, url))
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        if self.fail_on_call is not None and len(self.calls) == self.fail_on_call:
            screenshot_path.write_bytes(b"blocked")
            raise InvalidCaptureContentError(
                "captured abnormal page content: security verification",
                screenshot_path=str(screenshot_path),
                marker="security verification",
                stop_reason="blocked_or_verification",
            )
        screenshot_path.write_bytes(b"png")
        return BrowserCaptureResult(
            final_url=url,
            page_title="Fake Live Room",
            screenshot_path=str(screenshot_path),
            page_text_excerpt=self.page_text_by_call.get(len(self.calls), ""),
        )


class ManualClock:
    def __init__(self) -> None:
        self.current = datetime(2026, 4, 29, 11, 20, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
        self.sleeps: list[float] = []

    def now(self) -> datetime:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.current = self.current + timedelta(seconds=seconds)


class MultiRoomCsvTests(unittest.TestCase):
    def test_load_multi_room_csv_filters_disabled_and_defaults_interval(self) -> None:
        csv_path = self._workspace_tmp("multi-room-csv") / "rooms.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,,,,first",
                    "room-b,https://live.douyin.com/b,false,50,8,10,disabled",
                    "room-c,https://live.douyin.com/c,true,60,2,4,third",
                ]
            ),
            encoding="utf-8",
        )

        rooms = load_multi_room_csv(csv_path, default_interval_seconds=50)

        self.assertEqual([room.room_id for room in rooms], ["room-a", "room-c"])
        self.assertEqual([room.interval_seconds for room in rooms], [50, 60])
        self.assertEqual([(room.wait_min_seconds, room.wait_max_seconds) for room in rooms], [(8, 10), (2, 4)])
        self.assertEqual(rooms[0].notes, "first")

    def test_load_multi_room_csv_rejects_missing_room_id_or_url(self) -> None:
        csv_path = self._workspace_tmp("multi-room-bad-csv") / "rooms.csv"
        csv_path.write_text("room_id,url,enabled\nroom-a,,true\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "requires room_id and url"):
            load_multi_room_csv(csv_path)

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


class MultiRoomSchedulerTests(unittest.TestCase):
    def test_scheduler_hot_reloads_rooms_without_resetting_existing_timers(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-scheduler")
        progress: list[str] = []
        load_calls = 0

        def load_rooms(_path: Path, *, default_interval_seconds: int) -> list[MultiRoomCaptureRoom]:
            nonlocal load_calls
            load_calls += 1
            if load_calls == 1:
                return [
                    MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                    MultiRoomCaptureRoom("room-b", "https://live.douyin.com/b", interval_seconds=50),
                ]
            return [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                MultiRoomCaptureRoom("room-c", "https://live.douyin.com/c", interval_seconds=50),
            ]

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=4,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=load_rooms,
            progress_fn=progress.append,
        )

        self.assertEqual([record.room_id for record in result.records], ["room-a", "room-b", "room-c", "room-a"])
        self.assertEqual(result.active_room_ids, ["room-a", "room-c"])
        self.assertEqual(result.success_count, 4)
        self.assertEqual(result.failure_count, 0)
        self.assertEqual(clock.current, datetime(2026, 4, 29, 11, 20, 50, tzinfo=ZoneInfo("Asia/Shanghai")))
        self.assertIn("multi-room config added room room-c", progress)
        self.assertIn("multi-room config removed room room-b", progress)
        self.assertNotIn("multi-room room room-b capture started at 2026-04-29T11:20:50+08:00", progress)

    def test_scheduler_recalculates_due_time_when_interval_changes(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-interval-change")
        load_calls = 0

        def load_rooms(_path: Path, *, default_interval_seconds: int) -> list[MultiRoomCaptureRoom]:
            nonlocal load_calls
            load_calls += 1
            interval_seconds = 50 if load_calls == 1 else 10
            return [
                MultiRoomCaptureRoom(
                    "room-a",
                    "https://live.douyin.com/a",
                    interval_seconds=interval_seconds,
                )
            ]

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=2,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=load_rooms,
        )

        self.assertEqual([record.room_id for record in result.records], ["room-a", "room-a"])
        self.assertEqual(clock.current, datetime(2026, 4, 29, 11, 20, 10, tzinfo=ZoneInfo("Asia/Shanghai")))
        self.assertEqual(clock.sleeps, [5.0, 5.0])

    def test_scheduler_uses_reloaded_wait_range_before_each_capture(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-wait-change")
        load_calls = 0
        wait_ranges: list[tuple[int, int]] = []

        def load_rooms(_path: Path, *, default_interval_seconds: int) -> list[MultiRoomCaptureRoom]:
            nonlocal load_calls
            load_calls += 1
            wait_min_seconds, wait_max_seconds = (8, 10) if load_calls == 1 else (2, 3)
            return [
                MultiRoomCaptureRoom(
                    "room-a",
                    "https://live.douyin.com/a",
                    interval_seconds=10,
                    wait_min_seconds=wait_min_seconds,
                    wait_max_seconds=wait_max_seconds,
                )
            ]

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            default_interval_seconds=10,
            reload_seconds=5,
            max_captures=2,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=load_rooms,
            before_capture_fn=lambda room: wait_ranges.append((room.wait_min_seconds, room.wait_max_seconds)),
        )

        self.assertEqual([record.room_id for record in result.records], ["room-a", "room-a"])
        self.assertEqual(wait_ranges, [(8, 10), (2, 3)])

    def test_scheduler_pauses_all_rooms_on_risk_control_failure(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-risk-pause")
        worker = FakeBrowserWorker(fail_on_call=1)
        pause_events = []

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=worker,
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=3,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=lambda _path, *, default_interval_seconds: [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                MultiRoomCaptureRoom("room-b", "https://live.douyin.com/b", interval_seconds=50),
            ],
            pause_alert_fn=pause_events.append,
        )

        self.assertTrue(result.paused)
        self.assertEqual(result.stop_reason, "blocked_or_verification")
        self.assertEqual(result.paused_room_id, "room-a")
        self.assertEqual(result.failure_count, 1)
        self.assertEqual(result.success_count, 0)
        self.assertEqual(len(worker.calls), 1)
        self.assertEqual(len(pause_events), 1)
        self.assertEqual(pause_events[0].room_id, "room-a")
        self.assertEqual(pause_events[0].stop_reason, "blocked_or_verification")
        self.assertTrue(Path(result.pause_screenshot_path).is_file())
        self.assertTrue(result.pause_alert_sent)
        self.assertIsNone(result.pause_alert_error)

    def test_scheduler_skips_live_ended_and_server_error_without_pausing(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-skip-terminal-page")
        worker = FakeBrowserWorker(
            page_text_by_call={
                1: "服务器开小差了，请稍后重试",
                3: "直播已结束",
            }
        )
        pause_events = []

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=worker,
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=4,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=lambda _path, *, default_interval_seconds: [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                MultiRoomCaptureRoom("room-b", "https://live.douyin.com/b", interval_seconds=50),
            ],
            pause_alert_fn=pause_events.append,
        )

        self.assertFalse(result.paused)
        self.assertEqual(result.stop_reason, "max_captures_reached")
        self.assertEqual(result.failure_count, 2)
        self.assertEqual(result.success_count, 2)
        self.assertEqual([failure.stop_reason for failure in result.failures], ["server_error", "live_ended"])
        self.assertTrue(all(failure.screenshot_path for failure in result.failures))
        self.assertTrue(all(failure.metadata_path for failure in result.failures))
        self.assertTrue(all(Path(str(failure.screenshot_path)).is_file() for failure in result.failures))
        self.assertTrue(all(Path(str(failure.metadata_path)).is_file() for failure in result.failures))
        self.assertEqual([record.room_id for record in result.records], ["room-b", "room-b"])
        self.assertEqual(len(worker.calls), 4)
        self.assertEqual(pause_events, [])

    def test_scheduler_pauses_and_alerts_for_configured_live_ended_reason(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-configured-live-ended-pause")
        worker = FakeBrowserWorker(page_text_by_call={1: "直播已结束"})
        pause_events = []

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=worker,
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=3,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=lambda _path, *, default_interval_seconds: [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=50),
                MultiRoomCaptureRoom("room-b", "https://live.douyin.com/b", interval_seconds=50),
            ],
            pause_stop_reasons={"live_ended"},
            pause_alert_fn=pause_events.append,
        )

        self.assertTrue(result.paused)
        self.assertEqual(result.stop_reason, "live_ended")
        self.assertEqual(result.paused_room_id, "room-a")
        self.assertEqual(result.pause_stop_reasons, ["live_ended"])
        self.assertEqual(result.failure_count, 1)
        self.assertEqual(result.success_count, 0)
        self.assertEqual(len(worker.calls), 1)
        self.assertEqual(len(pause_events), 1)
        self.assertEqual(pause_events[0].stop_reason, "live_ended")
        self.assertTrue(result.pause_alert_sent)
        self.assertTrue(Path(result.failures[0].metadata_path).is_file())

    def test_parse_multi_room_pause_stop_reasons_supports_none_and_all(self) -> None:
        self.assertEqual(parse_multi_room_pause_stop_reasons(None), DEFAULT_MULTI_ROOM_PAUSE_STOP_REASONS)
        self.assertEqual(parse_multi_room_pause_stop_reasons("none"), frozenset())
        self.assertIn("live_ended", parse_multi_room_pause_stop_reasons("all"))
        self.assertEqual(
            parse_multi_room_pause_stop_reasons("login_required, live_ended"),
            frozenset({"login_required", "live_ended"}),
        )
        with self.assertRaisesRegex(ValueError, "unsupported pause stop reason"):
            parse_multi_room_pause_stop_reasons("not-a-reason")

    def test_scheduler_writes_timestamped_report_without_overwriting_previous_result(self) -> None:
        clock = ManualClock()
        output_dir = self._workspace_tmp("multi-room-report")
        report_path = output_dir / "reports" / "multi-room-report.md"

        result = run_multi_room_scheduler(
            rooms_csv=Path("rooms.csv"),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            default_interval_seconds=50,
            reload_seconds=5,
            max_captures=1,
            now_fn=clock.now,
            sleep_fn=clock.sleep,
            load_rooms_fn=lambda _path, *, default_interval_seconds: [
                MultiRoomCaptureRoom("room-a", "https://live.douyin.com/a", interval_seconds=default_interval_seconds)
            ],
            report_path=report_path,
        )

        self.assertEqual(result.report_path, str(report_path))
        self.assertTrue(report_path.is_file())
        self.assertIn("room-a", report_path.read_text(encoding="utf-8"))

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
