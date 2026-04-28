import os
import subprocess
import sys
import unittest
from pathlib import Path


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


if __name__ == "__main__":
    unittest.main()
