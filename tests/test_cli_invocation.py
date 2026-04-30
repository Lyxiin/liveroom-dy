import os
import json
import shutil
import subprocess
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from douyin_capture.browser_worker import BrowserCaptureResult, BrowserLaunchError
from douyin_capture.capture import ABNORMAL_CAPTURE_MARKER_REASONS
from douyin_capture.cli import main


class CliInvocationTests(unittest.TestCase):
    def test_module_cli_runs_from_repo_root_without_pythonpath(self) -> None:
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "feishu-test-payload",
                "--title",
                "低成功率告警",
                "--line",
                "success_rate=0.82",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"msg_type": "text"', result.stdout)
        self.assertIn("低成功率告警", result.stdout)
        self.assertIn("success_rate=0.82", result.stdout)

    def test_capture_url_dry_run_writes_outputs_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-dry-run")
        profile_root = self._workspace_tmp("cli-profiles")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "capture-url",
                "--dry-run",
                "--url",
                "https://live.douyin.com/room-1",
                "--room-id",
                "room-1",
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--profile-root",
                str(profile_root),
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["room_id"], "room-1")
        self.assertTrue(Path(payload["local_path"]).is_file())
        self.assertTrue(Path(payload["metadata_path"]).is_file())

    def test_capture_csv_dry_run_reads_enabled_rooms_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-batch-dry-run-output")
        profile_root = self._workspace_tmp("cli-batch-dry-run-profiles")
        csv_path = self._workspace_tmp("cli-batch-dry-run-input") / "rooms.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,priority,interval_seconds,enabled,account_group,notes",
                    "room-a,https://live.douyin.com/room-a,10,600,true,,",
                    "room-b,https://live.douyin.com/room-b,20,600,false,,",
                    "room-c,https://live.douyin.com/room-c,30,600,true,,",
                ]
            ),
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "capture-csv",
                "--dry-run",
                "--rooms-csv",
                str(csv_path),
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--profile-root",
                str(profile_root),
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["total_count"], 2)
        self.assertEqual(payload["success_count"], 2)
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual([record["room_id"] for record in payload["records"]], ["room-a", "room-c"])
        self.assertTrue(Path(payload["records"][0]["local_path"]).is_file())

    def test_risk_probe_dry_run_generates_report_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-risk-probe-output")
        report_path = self._workspace_tmp("cli-risk-probe-report") / "risk-report.md"
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "risk-probe",
                "--dry-run",
                "--url",
                "https://live.douyin.com/room-1",
                "--room-id",
                "room-1",
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--rounds",
                "1",
                "--interval-seconds",
                "600",
                "--report-path",
                str(report_path),
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "risk_probe")
        self.assertEqual(payload["success_count"], 1)
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertIn("risk-probe round 1/1 started room_id=room-1", result.stderr)
        self.assertIn("risk-probe round 1/1 success room_id=room-1", result.stderr)
        self.assertTrue(report_path.is_file())

    def test_single_room_dry_run_uses_interval_ramp_skeleton_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-single-room-output")
        report_path = self._workspace_tmp("cli-single-room-report") / "single-room-report.md"
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "single-room",
                "--dry-run",
                "--url",
                "https://live.douyin.com/room-1",
                "--room-id",
                "room-1",
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--report-path",
                str(report_path),
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "single_room_interval_ramp")
        self.assertEqual(payload["rounds_per_interval"], 3)
        self.assertEqual([interval["interval_seconds"] for interval in payload["intervals"]], [50])
        self.assertEqual(payload["success_count"], 3)
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual(payload["wait_seconds_range"], [8, 10])
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertNotIn("single-room interval 500s started", result.stderr)
        self.assertNotIn("single-room interval 400s started", result.stderr)
        self.assertIn("single-room interval 50s started", result.stderr)
        self.assertIn("risk-probe waiting 50 seconds before round 2/3", result.stderr)
        self.assertTrue(report_path.is_file())

    def test_single_room_real_worker_receives_random_wait_factory(self) -> None:
        output_dir = self._workspace_tmp("single-room-random-wait-output")
        wait_values: list[float] = []

        class FakeWorker:
            def __init__(
                self,
                profile_root: Path,
                *,
                viewport: tuple[int, int],
                wait_after_load_seconds,
                headless: bool = False,
                browser_channel: str | None = None,
            ) -> None:
                self.wait_after_load_seconds = wait_after_load_seconds

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                wait_values.append(self.wait_after_load_seconds())
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"png")
                from douyin_capture.browser_worker import BrowserCaptureResult

                return BrowserCaptureResult(final_url=url, page_title="Fake Live", screenshot_path=str(screenshot_path))

        with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
            with patch("douyin_capture.single_room.random.uniform", return_value=8.75):
                with patch("douyin_capture.cli.time.sleep", lambda seconds: None):
                    with patch("sys.stdout"):
                        exit_code = main(
                            [
                                "single-room",
                                "--url",
                                "https://live.douyin.com/room-1",
                                "--room-id",
                                "room-1",
                                "--account-id",
                                "account-1",
                                "--output-dir",
                                str(output_dir),
                                "--report-path",
                                str(output_dir / "report.md"),
                            ]
                        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(wait_values, [8.75] * 3)

    @unittest.skipUnless(os.name == "nt", "cmd wrapper is Windows-only")
    def test_run_single_room_cmd_uses_defaults_and_env_paths(self) -> None:
        output_dir = self._workspace_tmp("script-single-room-output")
        profile_root = self._workspace_tmp("script-single-room-profiles")
        report_path = self._workspace_tmp("script-single-room-report") / "single-room-report.md"
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["DOUYIN_CAPTURE_DRY_RUN"] = "1"
        env["SINGLE_ROOM_OUTPUT_DIR"] = str(output_dir)
        env["SINGLE_ROOM_PROFILE_ROOT"] = str(profile_root)
        env["SINGLE_ROOM_REPORT_PATH"] = str(report_path)

        result = subprocess.run(
            [
                "cmd.exe",
                "/c",
                "scripts\\run-single-room.cmd",
                "https://live.douyin.com/room-1",
                "account-1",
                "room-1",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["rounds_per_interval"], 3)
        self.assertEqual([interval["interval_seconds"] for interval in payload["intervals"]], [50])
        self.assertEqual(payload["success_count"], 3)
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertTrue(report_path.is_file())

    def test_multi_room_dry_run_hot_reload_entry_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-multi-room-output")
        profile_root = self._workspace_tmp("cli-multi-room-profiles")
        report_path = self._workspace_tmp("cli-multi-room-report") / "multi-room-report.md"
        csv_path = self._workspace_tmp("cli-multi-room-input") / "rooms.csv"
        rules_path = self._workspace_tmp("cli-multi-room-rules") / "abnormal-rules.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,,first",
                    "room-b,https://live.douyin.com/b,true,50,second",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "server_error,true,false,false,true,keep running",
                ]
            ),
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["MULTI_ROOM_ABNORMAL_RULES_CSV"] = str(rules_path)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "multi-room",
                "--dry-run",
                "--rooms-csv",
                str(csv_path),
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--profile-root",
                str(profile_root),
                "--report-path",
                str(report_path),
                "--max-captures",
                "2",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "multi_room_scheduler")
        self.assertEqual(payload["active_room_ids"], ["room-a", "room-b"])
        self.assertEqual(payload["default_interval_seconds"], 50)
        self.assertEqual(payload["reload_seconds"], 5)
        self.assertEqual(payload["success_count"], 2)
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertIn("multi-room config added room room-a", result.stderr)
        self.assertTrue(report_path.is_file())

    @unittest.skipUnless(os.name == "nt", "cmd wrapper is Windows-only")
    def test_run_multi_room_cmd_uses_defaults_and_env_paths(self) -> None:
        output_dir = self._workspace_tmp("script-multi-room-output")
        profile_root = self._workspace_tmp("script-multi-room-profiles")
        report_path = self._workspace_tmp("script-multi-room-report") / "multi-room-report.md"
        csv_path = self._workspace_tmp("script-multi-room-input") / "rooms.csv"
        rules_path = self._workspace_tmp("script-multi-room-rules") / "abnormal-rules.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,,first",
                    "room-b,https://live.douyin.com/b,true,,second",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "live_ended,true,false,true,true,notify only",
                ]
            ),
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["DOUYIN_CAPTURE_DRY_RUN"] = "1"
        env["MULTI_ROOM_MAX_CAPTURES"] = "2"
        env["MULTI_ROOM_OUTPUT_DIR"] = str(output_dir)
        env["MULTI_ROOM_PROFILE_ROOT"] = str(profile_root)
        env["MULTI_ROOM_REPORT_PATH"] = str(report_path)
        env["MULTI_ROOM_ABNORMAL_RULES_CSV"] = str(rules_path)

        result = subprocess.run(
            [
                "cmd.exe",
                "/c",
                "scripts\\run-multi-room.cmd",
                str(csv_path),
                "account-1",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "multi_room_scheduler")
        self.assertEqual(payload["active_room_ids"], ["room-a", "room-b"])
        self.assertEqual(payload["success_count"], 2)
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertEqual(payload["abnormal_rules"][0]["stop_reason"], "live_ended")
        self.assertTrue(payload["abnormal_rules"][0]["notify"])
        self.assertTrue(report_path.is_file())

    def test_multi_room_real_worker_uses_per_room_wait_ranges(self) -> None:
        output_dir = self._workspace_tmp("multi-room-per-room-wait-output")
        csv_path = self._workspace_tmp("multi-room-per-room-wait-input") / "rooms.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,2,2,first",
                    "room-b,https://live.douyin.com/b,true,50,4,4,second",
                ]
            ),
            encoding="utf-8",
        )
        wait_values: list[float] = []

        class FakeWorker:
            def __init__(
                self,
                profile_root: Path,
                *,
                viewport: tuple[int, int],
                wait_after_load_seconds,
                headless: bool = False,
                browser_channel: str | None = None,
            ) -> None:
                self.wait_after_load_seconds = wait_after_load_seconds

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                wait_values.append(self.wait_after_load_seconds())
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"png")
                from douyin_capture.browser_worker import BrowserCaptureResult

                return BrowserCaptureResult(final_url=url, page_title="Fake Live", screenshot_path=str(screenshot_path))

        with self._without_default_abnormal_rules_csv():
            with patch.dict(os.environ, {}, clear=True):
                with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                    with patch("sys.stdout"):
                        exit_code = main(
                            [
                                "multi-room",
                                "--rooms-csv",
                                str(csv_path),
                                "--account-id",
                                "account-1",
                                "--output-dir",
                                str(output_dir),
                                "--report-path",
                                str(output_dir / "multi-room-report.md"),
                                "--max-captures",
                                "2",
                                "--wait-min-seconds",
                                "8",
                                "--wait-max-seconds",
                                "8",
                            ]
                        )

        self.assertEqual(exit_code, 0)
        self.assertEqual(wait_values, [2, 4])

    def test_multi_room_sends_ntfy_and_exits_on_risk_pause(self) -> None:
        output_dir = self._workspace_tmp("multi-room-risk-pause-output")
        csv_path = self._workspace_tmp("multi-room-risk-pause-input") / "rooms.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,first",
                    "room-b,https://live.douyin.com/b,true,50,second",
                ]
            ),
            encoding="utf-8",
        )
        sent_messages: list[tuple[str, str]] = []

        class FakeWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"blocked")
                from douyin_capture.capture import InvalidCaptureContentError

                raise InvalidCaptureContentError(
                    "captured abnormal page content: security verification",
                    screenshot_path=str(screenshot_path),
                    marker="security verification",
                    stop_reason="blocked_or_verification",
                )

        class FakeNtfyClient:
            def __init__(self, topic_url: str) -> None:
                self.topic_url = topic_url

            def send_text(self, title: str, message: str) -> None:
                sent_messages.append((title, message))

        with self._without_default_abnormal_rules_csv():
            with patch.dict(
                os.environ,
                {"MULTI_ROOM_PAUSE_NTFY_URL": "https://ntfy.sh/private-topic"},
                clear=True,
            ):
                with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                    with patch("douyin_capture.cli.NtfyAlertClient", FakeNtfyClient):
                        with patch("sys.stdout") as stdout:
                            exit_code = main(
                                [
                                    "multi-room",
                                    "--rooms-csv",
                                    str(csv_path),
                                    "--account-id",
                                    "account-1",
                                    "--output-dir",
                                    str(output_dir),
                                    "--report-path",
                                    str(output_dir / "multi-room-report.md"),
                                    "--max-captures",
                                    "2",
                                ]
                            )

        self.assertEqual(exit_code, 1)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertTrue(payload["paused"])
        self.assertEqual(payload["stop_reason"], "blocked_or_verification")
        self.assertEqual(payload["paused_room_id"], "room-a")
        self.assertTrue(payload["pause_alert_sent"])
        self.assertEqual(len(sent_messages), 1)
        self.assertEqual(sent_messages[0][0], "Douyin capture paused")
        self.assertIn("Room: room-a", sent_messages[0][1])

    def test_multi_room_sends_ntfy_for_configured_live_ended_pause(self) -> None:
        output_dir = self._workspace_tmp("multi-room-live-ended-pause-output")
        csv_path = self._workspace_tmp("multi-room-live-ended-pause-input") / "rooms.csv"
        rules_path = self._workspace_tmp("multi-room-live-ended-pause-rules") / "rules.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,first",
                    "room-b,https://live.douyin.com/b,true,50,second",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "live_ended,true,true,true,true,pause and notify",
                ]
            ),
            encoding="utf-8",
        )
        sent_messages: list[tuple[str, str]] = []

        class FakeWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                from douyin_capture.browser_worker import BrowserCaptureResult

                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"ended")
                return BrowserCaptureResult(
                    final_url=url,
                    page_title="Fake Live Room",
                    screenshot_path=str(screenshot_path),
                    page_text_excerpt="直播已结束",
                )

        class FakeNtfyClient:
            def __init__(self, topic_url: str) -> None:
                self.topic_url = topic_url

            def send_text(self, title: str, message: str) -> None:
                sent_messages.append((title, message))

        with patch.dict(
            os.environ,
            {
                "MULTI_ROOM_PAUSE_NTFY_URL": "https://ntfy.sh/private-topic",
                "MULTI_ROOM_PAUSE_STOP_REASONS": "live_ended",
                "MULTI_ROOM_ABNORMAL_RULES_CSV": str(rules_path),
            },
        ):
            with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                with patch("douyin_capture.cli.NtfyAlertClient", FakeNtfyClient):
                    with patch("sys.stdout") as stdout:
                        exit_code = main(
                            [
                                "multi-room",
                                "--rooms-csv",
                                str(csv_path),
                                "--account-id",
                                "account-1",
                                "--output-dir",
                                str(output_dir),
                                "--report-path",
                                str(output_dir / "multi-room-report.md"),
                                "--max-captures",
                                "2",
                            ]
                        )

        self.assertEqual(exit_code, 1)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertTrue(payload["paused"])
        self.assertEqual(payload["stop_reason"], "live_ended")
        self.assertEqual(payload["pause_stop_reasons"], ["live_ended"])
        self.assertTrue(payload["pause_alert_sent"])
        self.assertEqual(len(sent_messages), 1)
        self.assertIn("Reason: live_ended", sent_messages[0][1])

    def test_multi_room_sends_ntfy_for_notify_only_abnormal_rule(self) -> None:
        output_dir = self._workspace_tmp("multi-room-notify-only-output")
        csv_path = self._workspace_tmp("multi-room-notify-only-input") / "rooms.csv"
        rules_path = self._workspace_tmp("multi-room-notify-only-rules") / "rules.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,first",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "live_ended,true,false,true,true,notify without pause",
                ]
            ),
            encoding="utf-8",
        )
        live_ended_marker = next(
            marker for marker, reason in ABNORMAL_CAPTURE_MARKER_REASONS if reason == "live_ended"
        )
        sent_messages: list[tuple[str, str]] = []

        class FakeWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"ended")
                return BrowserCaptureResult(
                    final_url=url,
                    page_title="Fake Live Room",
                    screenshot_path=str(screenshot_path),
                    page_text_excerpt=live_ended_marker,
                )

        class FakeNtfyClient:
            def __init__(self, topic_url: str) -> None:
                self.topic_url = topic_url

            def send_text(self, title: str, message: str) -> None:
                sent_messages.append((title, message))

        with patch.dict(
            os.environ,
            {
                "MULTI_ROOM_PAUSE_NTFY_URL": "https://ntfy.sh/private-topic",
                "MULTI_ROOM_ABNORMAL_RULES_CSV": str(rules_path),
            },
        ):
            with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                with patch("douyin_capture.cli.NtfyAlertClient", FakeNtfyClient):
                    with patch("sys.stdout") as stdout:
                        exit_code = main(
                            [
                                "multi-room",
                                "--rooms-csv",
                                str(csv_path),
                                "--account-id",
                                "account-1",
                                "--output-dir",
                                str(output_dir),
                                "--report-path",
                                str(output_dir / "multi-room-report.md"),
                                "--max-captures",
                                "1",
                            ]
                        )

        self.assertEqual(exit_code, 1)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertFalse(payload["paused"])
        self.assertEqual(payload["failure_count"], 1)
        self.assertEqual(payload["abnormal_alert_sent_count"], 1)
        self.assertEqual(len(sent_messages), 1)
        self.assertEqual(sent_messages[0][0], "Douyin capture abnormal")
        self.assertIn("detected", sent_messages[0][1])

    def test_multi_room_record_false_pause_still_returns_nonzero(self) -> None:
        output_dir = self._workspace_tmp("multi-room-record-false-pause-output")
        csv_path = self._workspace_tmp("multi-room-record-false-pause-input") / "rooms.csv"
        rules_path = self._workspace_tmp("multi-room-record-false-pause-rules") / "rules.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,first",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "blocked_or_verification,false,true,false,true,pause but do not record",
                ]
            ),
            encoding="utf-8",
        )
        blocked_marker = next(
            marker for marker, reason in ABNORMAL_CAPTURE_MARKER_REASONS if reason == "blocked_or_verification"
        )

        class FakeWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"blocked")
                return BrowserCaptureResult(
                    final_url=url,
                    page_title="Fake Live Room",
                    screenshot_path=str(screenshot_path),
                    page_text_excerpt=blocked_marker,
                )

        with patch.dict(os.environ, {"MULTI_ROOM_ABNORMAL_RULES_CSV": str(rules_path)}):
            with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                with patch("sys.stdout") as stdout:
                    exit_code = main(
                        [
                            "multi-room",
                            "--rooms-csv",
                            str(csv_path),
                            "--account-id",
                            "account-1",
                            "--output-dir",
                            str(output_dir),
                            "--report-path",
                            str(output_dir / "multi-room-report.md"),
                            "--max-captures",
                            "1",
                        ]
                    )

        self.assertEqual(exit_code, 1)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertTrue(payload["paused"])
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual(payload["ignored_failure_count"], 1)

    def test_multi_room_auto_loads_default_abnormal_rules_csv_from_working_directory(self) -> None:
        workspace = self._workspace_tmp("multi-room-default-rules-cwd")
        csv_path = workspace / "rooms.csv"
        rules_path = workspace / "multi-room-abnormal-rules.csv"
        output_dir = workspace / "output"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,enabled,interval_seconds,notes",
                    "room-a,https://live.douyin.com/a,true,50,first",
                ]
            ),
            encoding="utf-8",
        )
        rules_path.write_text(
            "\n".join(
                [
                    "stop_reason,record,pause,notify,enabled,notes",
                    "live_ended,true,true,false,true,pause from default cwd file",
                ]
            ),
            encoding="utf-8",
        )
        live_ended_marker = next(
            marker for marker, reason in ABNORMAL_CAPTURE_MARKER_REASONS if reason == "live_ended"
        )

        class FakeWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"ended")
                return BrowserCaptureResult(
                    final_url=url,
                    page_title="Fake Live Room",
                    screenshot_path=str(screenshot_path),
                    page_text_excerpt=live_ended_marker,
                )

        with self._pushd(workspace):
            with patch.dict(os.environ, {}, clear=True):
                with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
                    with patch("sys.stdout") as stdout:
                        exit_code = main(
                            [
                                "multi-room",
                                "--rooms-csv",
                                str(csv_path),
                                "--account-id",
                                "account-1",
                                "--output-dir",
                                str(output_dir),
                                "--report-path",
                                str(workspace / "report.md"),
                                "--max-captures",
                                "1",
                            ]
                        )

        self.assertEqual(exit_code, 1)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertTrue(payload["paused"])
        self.assertEqual(payload["pause_reason"], "live_ended")
        self.assertEqual(payload["abnormal_rules"][0]["stop_reason"], "live_ended")

    def test_risk_probe_matrix_dry_run_generates_report_from_repo_root(self) -> None:
        output_dir = self._workspace_tmp("cli-risk-matrix-output")
        report_path = self._workspace_tmp("cli-risk-matrix-report") / "matrix-report.md"
        csv_path = self._workspace_tmp("cli-risk-matrix-input") / "rooms.csv"
        csv_path.write_text(
            "\n".join(
                [
                    "room_id,url,role,enabled,notes",
                    "room-a,https://live.douyin.com/room-a,primary,true,first",
                    "room-b,https://live.douyin.com/room-b,secondary,true,second",
                ]
            ),
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "douyin_capture.cli",
                "risk-probe-matrix",
                "--dry-run",
                "--rooms-csv",
                str(csv_path),
                "--account-id",
                "account-1",
                "--output-dir",
                str(output_dir),
                "--report-path",
                str(report_path),
                "--intervals",
                "300,180",
                "--rounds-per-room-per-interval",
                "1",
            ],
            cwd=Path(__file__).resolve().parents[1],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["phase"], "risk_probe_matrix")
        self.assertEqual(payload["passed_intervals"], [300, 180])
        self.assertEqual(payload["success_count"], 4)
        self.assertEqual(payload["failure_count"], 0)
        self.assertEqual(payload["report_path"], str(report_path))
        self.assertIn("risk-probe-matrix interval 300s started", result.stderr)
        self.assertIn("risk-probe-matrix interval 180s room room-b round 1/1 success", result.stderr)
        self.assertTrue(report_path.is_file())

    def test_capture_url_reports_browser_launch_error_without_traceback(self) -> None:
        class FailingWorker:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                raise BrowserLaunchError("unable to launch browser: sandbox denied subprocess creation")

        with patch("douyin_capture.cli.PatchrightBrowserWorker", FailingWorker):
            with patch("sys.stderr") as stderr:
                exit_code = main(
                    [
                        "capture-url",
                        "--url",
                        "data:text/html,ok",
                        "--room-id",
                        "local-test",
                        "--account-id",
                        "account-test",
                        "--output-dir",
                        str(Path.cwd() / ".test-runtime" / "launch-error"),
                    ]
                )

        self.assertEqual(exit_code, 1)
        stderr.write.assert_called()
        self.assertIn("unable to launch browser", stderr.write.call_args_list[0].args[0])

    def test_login_profile_opens_persistent_profile(self) -> None:
        calls = []

        class FakeWorker:
            def __init__(
                self,
                profile_root: Path,
                *,
                headless: bool = False,
                browser_channel: str | None = None,
                **kwargs,
            ) -> None:
                calls.append(("init", profile_root, headless, browser_channel))

            def open_profile(
                self,
                *,
                account_id: str,
                url: str,
                hold_seconds: float | None,
                auto_login: bool,
                login_timeout_seconds: float,
                debug_dir: Path | None,
            ) -> None:
                calls.append(
                    (
                        "open_profile",
                        account_id,
                        url,
                        hold_seconds,
                        auto_login,
                        login_timeout_seconds,
                        debug_dir,
                    )
                )
                from douyin_capture.browser_worker import LoginProfileResult

                return LoginProfileResult(
                    profile_path=str(Path.cwd() / ".test-runtime" / "profiles" / account_id),
                    current_url=url,
                    logged_in=False,
                    debug_screenshot_path=None,
                )

        with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
            with patch("sys.stdout"):
                exit_code = main(
                    [
                        "login-profile",
                        "--account-id",
                        "account-1",
                        "--profile-root",
                        str(Path.cwd() / ".test-runtime" / "profiles"),
                    "--url",
                    "https://www.douyin.com/",
                    "--hold-seconds",
                    "0",
                    "--browser-channel",
                    "msedge",
                    "--login-timeout-seconds",
                    "12",
                    "--debug-dir",
                    str(Path.cwd() / ".test-runtime" / "debug-login"),
                ]
            )

        self.assertEqual(exit_code, 0)
        self.assertEqual(calls[0][0], "init")
        self.assertEqual(calls[0][3], "msedge")
        self.assertEqual(
            calls[1],
            (
                "open_profile",
                "account-1",
                "https://www.douyin.com/",
                0.0,
                True,
                12.0,
                Path.cwd() / ".test-runtime" / "debug-login",
            ),
        )

    def test_capture_url_passes_wait_seconds_to_real_worker(self) -> None:
        calls = []

        class FakeWorker:
            def __init__(
                self,
                profile_root: Path,
                *,
                viewport: tuple[int, int],
                wait_after_load_seconds: float,
                headless: bool = False,
                **kwargs,
            ) -> None:
                calls.append(("init", profile_root, viewport, wait_after_load_seconds, headless))

            def capture_url(self, *, account_id: str, url: str, screenshot_path: Path):
                screenshot_path.parent.mkdir(parents=True, exist_ok=True)
                screenshot_path.write_bytes(b"png")
                from douyin_capture.browser_worker import BrowserCaptureResult

                return BrowserCaptureResult(final_url=url, page_title="Fake", screenshot_path=str(screenshot_path))

        output_dir = self._workspace_tmp("cli-wait-seconds")
        with patch("douyin_capture.cli.PatchrightBrowserWorker", FakeWorker):
            with patch("sys.stdout"):
                exit_code = main(
                    [
                        "capture-url",
                        "--url",
                        "https://live.douyin.com/room-1",
                        "--room-id",
                        "room-1",
                        "--account-id",
                        "account-1",
                        "--output-dir",
                        str(output_dir),
                        "--wait-seconds",
                        "8",
                    ]
                )

        self.assertEqual(exit_code, 0)
        self.assertEqual(calls[0][2], (1280, 720))
        self.assertEqual(calls[0][3], 8.0)

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path

    @contextmanager
    def _pushd(self, path: Path):
        original = Path.cwd()
        os.chdir(path)
        try:
            yield
        finally:
            os.chdir(original)

    @contextmanager
    def _without_default_abnormal_rules_csv(self):
        workspace = self._workspace_tmp("without-default-abnormal-rules-cwd")
        with self._pushd(workspace):
            yield


if __name__ == "__main__":
    unittest.main()
