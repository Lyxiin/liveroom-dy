from __future__ import annotations

import json
import urllib.request
from typing import Any, Iterable


def build_feishu_text_payload(title: str, lines: Iterable[str]) -> dict[str, Any]:
    body = "\n".join(f"- {line}" for line in lines)
    text = title if not body else f"{title}\n{body}"
    return {"msg_type": "text", "content": {"text": text}}


class FeishuAlertClient:
    def __init__(self, webhook_url: str, *, opener: Any | None = None, timeout_seconds: int = 10) -> None:
        self.webhook_url = webhook_url
        self.opener = opener or urllib.request.build_opener()
        self.timeout_seconds = timeout_seconds

    def send_text(self, title: str, lines: Iterable[str]) -> dict[str, Any]:
        payload = build_feishu_text_payload(title, lines)
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.webhook_url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.opener.open(request, timeout=self.timeout_seconds) as response:
            raw = response.read()
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))


class NtfyAlertClient:
    def __init__(self, topic_url: str, *, opener: Any | None = None, timeout_seconds: int = 10) -> None:
        self.topic_url = topic_url
        self.opener = opener or urllib.request.build_opener()
        self.timeout_seconds = timeout_seconds

    def send_text(self, title: str, message: str, *, priority: str = "high") -> bytes:
        request = urllib.request.Request(
            self.topic_url,
            data=message.encode("utf-8"),
            headers={
                "Content-Type": "text/plain; charset=utf-8",
                "Title": title,
                "Priority": priority,
            },
            method="POST",
        )
        with self.opener.open(request, timeout=self.timeout_seconds) as response:
            return response.read()
