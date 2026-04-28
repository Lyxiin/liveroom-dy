import os
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from douyin_capture.browser_worker import BrowserLaunchError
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

    def _workspace_tmp(self, name: str) -> Path:
        path = Path.cwd() / ".test-runtime" / name
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, path, ignore_errors=True)
        return path


if __name__ == "__main__":
    unittest.main()
