from __future__ import annotations

import re

SECRET_KEYS = (
    "DATABASE_URL",
    "OSS_ACCESS_KEY_ID",
    "OSS_ACCESS_KEY_SECRET",
    "FEISHU_WEBHOOK_URL",
    "COOKIE",
    "COOKIE_VALUE",
    "PASSWORD",
)


def redact_secrets(text: str) -> str:
    redacted = text
    for key in SECRET_KEYS:
        pattern = re.compile(rf"({re.escape(key)})\s*[:=]\s*(\"[^\"]*\"|'[^']*'|\S+)", re.IGNORECASE)
        redacted = pattern.sub(lambda match: f"{match.group(1)}=<redacted>", redacted)
    redacted = re.sub(r"(Cookie)\s*[:=]\s*(\"[^\"]*\"|'[^']*'|\S+)", r"\1=<redacted>", redacted, flags=re.IGNORECASE)
    return redacted
