import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.redaction import redact_secrets


class RedactionTests(unittest.TestCase):
    def test_redact_secrets_masks_known_secret_values(self) -> None:
        raw = (
            "DATABASE_URL=postgresql://user:pass@localhost/db "
            "OSS_ACCESS_KEY_SECRET=secret-value "
            "Cookie=session=abc123"
        )

        redacted = redact_secrets(raw)

        self.assertNotIn("postgresql://user:pass@localhost/db", redacted)
        self.assertNotIn("secret-value", redacted)
        self.assertNotIn("session=abc123", redacted)
        self.assertIn("DATABASE_URL=<redacted>", redacted)
        self.assertIn("OSS_ACCESS_KEY_SECRET=<redacted>", redacted)
        self.assertIn("Cookie=<redacted>", redacted)


if __name__ == "__main__":
    unittest.main()
