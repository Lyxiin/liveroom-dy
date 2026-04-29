import shutil
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.risk_matrix import (
    DEFAULT_MATRIX_INTERVALS_SECONDS,
    load_matrix_rooms_csv,
    recommend_production_interval,
    run_risk_probe_matrix,
)


class FakeBrowserWorker:
    def __init__(self, *, fail_on_call: int | None = None, page_text_excerpt: str = "") -> None:
        self.calls: list[tuple[str, str]] = []
        self.fail_on_call = fail_on_call
        self.page_text_excerpt = page_text_excerpt

    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        self.calls.append((account_id, url))
        if self.fail_on_call is not None and len(self.calls) == self.fail_on_call:
            raise RuntimeError("simulated capture failure")
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        screenshot_path.write_bytes(b"png")
        return BrowserCaptureResult(
            final_url=url,
            page_title="Fake Live Room",
            screenshot_path=str(screenshot_path),
            page_text_excerpt=self.page_text_excerpt,
        )


class RiskMatrixRoomTests(unittest.TestCase):
    def test_load_matrix_rooms_csv_filters_disabled_and_allows_optional_primary(self) -> None:
        csv_path = self._write_rooms_csv(
            "room_id,url,role,enabled,notes\n"
            "room-a,https://live.douyin.com/a,secondary,true,first\n"
            "room-b,https://live.douyin.com/b,secondary,yes,second\n"
            "room-c,https://live.douyin.com/c,secondary,false,skip\n"
        )

        rooms = load_matrix_rooms_csv(csv_path)

        self.assertEqual([room.room_id for room in rooms], ["room-a", "room-b"])
        self.assertEqual(rooms[0].role, "secondary")
        self.assertEqual(rooms[1].notes, "second")

    def test_load_matrix_rooms_csv_requires_two_enabled_rooms(self) -> None:
        csv_path = self._write_rooms_csv(
            "room_id,url,role,enabled,notes\n"
            "room-a,https://live.douyin.com/a,primary,true,only\n"
            "room-b,https://live.douyin.com/b,secondary,false,skip\n"
        )

        with self.assertRaisesRegex(ValueError, "at least two enabled rooms"):
            load_matrix_rooms_csv(csv_path)

    def test_load_matrix_rooms_csv_rejects_missing_room_id_or_url(self) -> None:
        csv_path = self._write_rooms_csv("room_id,url,role,enabled,notes\nroom-a,,primary,true,bad\n")

        with self.assertRaisesRegex(ValueError, "requires room_id and url"):
            load_matrix_rooms_csv(csv_path)

    def _write_rooms_csv(self, text: str) -> Path:
        path = self._workspace_tmp("risk-matrix-rooms") / "rooms.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


class RiskMatrixRunnerTests(unittest.TestCase):
    def test_run_risk_probe_matrix_uses_multi_room_interval_order(self) -> None:
        output_dir = self._workspace_tmp("risk-matrix-runner")
        rooms = load_matrix_rooms_csv(self._write_default_rooms_csv())
        sleeps: list[float] = []
        progress: list[str] = []
        current = datetime(2026, 4, 28, 15, 0, tzinfo=ZoneInfo("Asia/Shanghai"))

        def now_fn() -> datetime:
            nonlocal current
            value = current
            current = current + timedelta(seconds=1)
            return value

        result = run_risk_probe_matrix(
            rooms=rooms,
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            intervals_seconds=[300, 180],
            rounds_per_room_per_interval=1,
            now_fn=now_fn,
            sleep_fn=sleeps.append,
            record_id_factory=iter(
                [
                    "00000000-0000-0000-0000-000000000001",
                    "00000000-0000-0000-0000-000000000002",
                    "00000000-0000-0000-0000-000000000003",
                    "00000000-0000-0000-0000-000000000004",
                ]
            ).__next__,
            progress_fn=progress.append,
        )

        self.assertEqual(DEFAULT_MATRIX_INTERVALS_SECONDS, [300, 180, 120, 60, 30, 20, 10])
        self.assertEqual([interval.interval_seconds for interval in result.intervals], [300, 180])
        self.assertEqual(result.success_count, 4)
        self.assertEqual(result.failure_count, 0)
        self.assertEqual(result.passed_intervals, [300, 180])
        self.assertEqual(sleeps, [300, 180])
        self.assertIn("risk-probe-matrix interval 300s started", progress)
        self.assertIn("risk-probe-matrix interval 180s room room-b round 1/1 success", progress)

    def test_run_risk_probe_matrix_stops_after_failed_interval(self) -> None:
        output_dir = self._workspace_tmp("risk-matrix-stop")
        rooms = load_matrix_rooms_csv(self._write_default_rooms_csv())
        worker = FakeBrowserWorker(fail_on_call=3)

        result = run_risk_probe_matrix(
            rooms=rooms,
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=worker,
            intervals_seconds=[300, 180, 120],
            rounds_per_room_per_interval=1,
            sleep_fn=lambda seconds: None,
        )

        self.assertEqual([interval.interval_seconds for interval in result.intervals], [300, 180])
        self.assertEqual(result.passed_intervals, [300])
        self.assertEqual(result.failure_count, 1)
        self.assertEqual(result.stop_reason, "interval_failed")
        self.assertFalse(result.ready_for_batch)
        self.assertEqual(result.recommended_interval_seconds, 600)
        self.assertEqual(len(worker.calls), 3)

    def test_run_risk_probe_matrix_records_server_error_page_content(self) -> None:
        output_dir = self._workspace_tmp("risk-matrix-abnormal-page")

        result = run_risk_probe_matrix(
            rooms=load_matrix_rooms_csv(self._write_default_rooms_csv()),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(page_text_excerpt="服务器开小差了，请稍后重试"),
            intervals_seconds=[300, 180],
            rounds_per_room_per_interval=1,
            sleep_fn=lambda seconds: None,
        )

        self.assertEqual([interval.interval_seconds for interval in result.intervals], [300])
        self.assertEqual(result.success_count, 0)
        self.assertEqual(result.failure_count, 1)
        self.assertEqual(result.stop_reason, "server_error")
        self.assertEqual(result.failures[0].error_code, "InvalidCaptureContentError")
        self.assertIn("服务器开小差了", result.failures[0].error_message)
        self.assertTrue(Path(result.failures[0].screenshot_path).is_file())
        self.assertFalse(result.ready_for_batch)

    def test_run_risk_probe_matrix_rejects_excessive_rounds(self) -> None:
        with self.assertRaisesRegex(ValueError, "between 1 and 20"):
            run_risk_probe_matrix(
                rooms=load_matrix_rooms_csv(self._write_default_rooms_csv()),
                account_id="account-1",
                output_dir=self._workspace_tmp("risk-matrix-rounds"),
                browser_worker=FakeBrowserWorker(),
                rounds_per_room_per_interval=180,
            )

    def _write_default_rooms_csv(self) -> Path:
        path = self._workspace_tmp("risk-matrix-runner-rooms") / "rooms.csv"
        path.write_text(
            "room_id,url,role,enabled,notes\n"
            "room-a,https://live.douyin.com/a,primary,true,first\n"
            "room-b,https://live.douyin.com/b,secondary,true,second\n",
            encoding="utf-8",
        )
        return path

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


class RiskMatrixReportTests(unittest.TestCase):
    def test_recommend_production_interval_uses_conservative_mapping(self) -> None:
        self.assertEqual(recommend_production_interval([300]), 600)
        self.assertEqual(recommend_production_interval([300, 180]), 300)
        self.assertEqual(recommend_production_interval([300, 180, 120, 60, 30, 20, 10]), 30)
        self.assertIsNone(recommend_production_interval([]))

    def test_run_risk_probe_matrix_writes_markdown_report(self) -> None:
        output_dir = self._workspace_tmp("risk-matrix-report")
        report_path = output_dir / "matrix-report.md"
        result = run_risk_probe_matrix(
            rooms=load_matrix_rooms_csv(self._write_default_rooms_csv()),
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            intervals_seconds=[300, 180],
            rounds_per_room_per_interval=1,
            report_path=report_path,
            sleep_fn=lambda seconds: None,
            record_id_factory=iter(
                [
                    "00000000-0000-0000-0000-000000000101",
                    "00000000-0000-0000-0000-000000000102",
                    "00000000-0000-0000-0000-000000000103",
                    "00000000-0000-0000-0000-000000000104",
                ]
            ).__next__,
        )

        self.assertTrue(report_path.is_file())
        report = report_path.read_text(encoding="utf-8")
        self.assertIn("# 抖音直播间多维风控摸底报告", report)
        self.assertIn("`account-1`", report)
        self.assertIn("300", report)
        self.assertIn("180", report)
        self.assertIn("建议生产间隔", report)
        self.assertIn("允许进入小规模批量", report)
        self.assertIn(result.records[0].local_path, report)

    def _write_default_rooms_csv(self) -> Path:
        path = self._workspace_tmp("risk-matrix-report-rooms") / "rooms.csv"
        path.write_text(
            "room_id,url,role,enabled,notes\n"
            "room-a,https://live.douyin.com/a,primary,true,first\n"
            "room-b,https://live.douyin.com/b,secondary,true,second\n",
            encoding="utf-8",
        )
        return path

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
