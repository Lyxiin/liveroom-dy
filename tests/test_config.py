import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.config import AppConfig


class ConfigTests(unittest.TestCase):
    def test_from_env_loads_feishu_and_storage_settings(self) -> None:
        config = AppConfig.from_env(
            {
                "DATABASE_URL": "postgresql://capture:secret@localhost:5432/capture",
                "OSS_ENDPOINT": "https://oss-cn-hangzhou.aliyuncs.com",
                "OSS_BUCKET": "douyin-capture",
                "OSS_ACCESS_KEY_ID": "access-key",
                "OSS_ACCESS_KEY_SECRET": "access-secret",
                "OSS_PUBLIC_BASE_URL": "https://cdn.example.com/screenshots",
                "FEISHU_WEBHOOK_URL": "https://open.feishu.cn/open-apis/bot/v2/hook/token",
                "MULTI_ROOM_PAUSE_NTFY_URL": "https://ntfy.sh/private-topic",
                "MULTI_ROOM_PAUSE_STOP_REASONS": "login_required,live_ended",
                "MULTI_ROOM_ABNORMAL_RULES_CSV": "runtime/abnormal-rules.csv",
                "CAPTURE_OUTPUT_DIR": "runtime/output",
                "BROWSER_PROFILE_ROOT": "runtime/profiles",
                "MIN_INTERVAL_SECONDS": "900",
                "DEFAULT_INTERVAL_SECONDS": "1800",
                "VIEWPORT_WIDTH": "1280",
                "VIEWPORT_HEIGHT": "720",
            }
        )

        self.assertEqual(config.database_url, "postgresql://capture:secret@localhost:5432/capture")
        self.assertEqual(config.oss_endpoint, "https://oss-cn-hangzhou.aliyuncs.com")
        self.assertEqual(config.oss_bucket, "douyin-capture")
        self.assertEqual(config.oss_public_base_url, "https://cdn.example.com/screenshots")
        self.assertEqual(config.feishu_webhook_url, "https://open.feishu.cn/open-apis/bot/v2/hook/token")
        self.assertEqual(config.multi_room_pause_ntfy_url, "https://ntfy.sh/private-topic")
        self.assertEqual(config.multi_room_pause_stop_reasons, "login_required,live_ended")
        self.assertEqual(config.multi_room_abnormal_rules_csv, Path("runtime/abnormal-rules.csv"))
        self.assertEqual(config.capture_output_dir, Path("runtime/output"))
        self.assertEqual(config.browser_profile_root, Path("runtime/profiles"))
        self.assertEqual(config.min_interval_seconds, 900)
        self.assertEqual(config.default_interval_seconds, 1800)
        self.assertEqual(config.viewport, (1280, 720))
        self.assertEqual(config.timezone, "Asia/Shanghai")

    def test_from_env_uses_safe_defaults(self) -> None:
        config = AppConfig.from_env({})

        self.assertEqual(config.capture_output_dir, Path("data/output"))
        self.assertEqual(config.browser_profile_root, Path("data/profiles"))
        self.assertEqual(config.min_interval_seconds, 600)
        self.assertEqual(config.default_interval_seconds, 1800)
        self.assertEqual(config.viewport, (1280, 720))


if __name__ == "__main__":
    unittest.main()
