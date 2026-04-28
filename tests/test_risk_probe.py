import shutil
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import BrowserCaptureResult
from douyin_capture.risk_probe import run_risk_probe


class FakeBrowserWorker:
    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        screenshot_path.write_bytes(b"png")
        return BrowserCaptureResult(final_url=url, page_title="Fake Live Room", screenshot_path=str(screenshot_path))


class RiskProbeTests(unittest.TestCase):
    def test_run_risk_probe_uses_rounds_and_interval_without_batching(self) -> None:
        output_dir = self._workspace_tmp("risk-probe")
        report_path = output_dir / "report.md"
        sleeps: list[float] = []
        current = datetime(2026, 4, 28, 10, 0, tzinfo=ZoneInfo("Asia/Shanghai"))

        def now_fn() -> datetime:
            nonlocal current
            value = current
            current = current + timedelta(seconds=1)
            return value

        progress_events: list[str] = []
        result = run_risk_probe(
            room_id="room-1",
            url="https://live.douyin.com/room-1",
            account_id="account-1",
            output_dir=output_dir,
            browser_worker=FakeBrowserWorker(),
            rounds=3,
            interval_seconds=600,
            report_path=report_path,
            now_fn=now_fn,
            sleep_fn=sleeps.append,
            record_id_factory=iter(
                [
                    "00000000-0000-0000-0000-000000000001",
                    "00000000-0000-0000-0000-000000000002",
                    "00000000-0000-0000-0000-000000000003",
                ]
            ).__next__,
            progress_fn=progress_events.append,
        )

        self.assertEqual(result.rounds, 3)
        self.assertEqual(result.interval_seconds, 600)
        self.assertEqual(result.success_count, 3)
        self.assertEqual(result.failure_count, 0)
        self.assertEqual(sleeps, [600, 600])
        self.assertTrue(result.ready_for_batch)
        self.assertEqual(result.recommended_interval_seconds, 600)
        self.assertEqual(
            progress_events,
            [
                "risk-probe round 1/3 started room_id=room-1",
                "risk-probe round 1/3 success room_id=room-1",
                "risk-probe waiting 600 seconds before round 2/3",
                "risk-probe round 2/3 started room_id=room-1",
                "risk-probe round 2/3 success room_id=room-1",
                "risk-probe waiting 600 seconds before round 3/3",
                "risk-probe round 3/3 started room_id=room-1",
                "risk-probe round 3/3 success room_id=room-1",
            ],
        )
        self.assertTrue(report_path.is_file())
        report = report_path.read_text(encoding="utf-8")
        self.assertIn("# 抖音直播间风控摸底报告", report)
        self.assertIn("room-1", report)
        self.assertIn("建议进入下一阶段：是", report)

    def test_run_risk_probe_rejects_too_short_interval(self) -> None:
        with self.assertRaises(ValueError):
            run_risk_probe(
                room_id="room-1",
                url="https://live.douyin.com/room-1",
                account_id="account-1",
                output_dir=self._workspace_tmp("risk-probe-short"),
                browser_worker=FakeBrowserWorker(),
                rounds=2,
                interval_seconds=60,
            )

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
