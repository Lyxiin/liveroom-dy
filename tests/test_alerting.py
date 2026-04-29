import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.alerting import FeishuAlertClient, NtfyAlertClient, build_feishu_text_payload


class FakeOpener:
    def __init__(self) -> None:
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request, timeout))
        return FakeResponse()


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return b'{"StatusCode": 0}'


class AlertingTests(unittest.TestCase):
    def test_build_feishu_text_payload_formats_title_and_lines(self) -> None:
        payload = build_feishu_text_payload("低成功率告警", ["success_rate=0.82", "window=30m"])

        self.assertEqual(payload["msg_type"], "text")
        self.assertEqual(payload["content"]["text"], "低成功率告警\n- success_rate=0.82\n- window=30m")

    def test_feishu_client_sends_json_payload(self) -> None:
        opener = FakeOpener()
        client = FeishuAlertClient("https://open.feishu.cn/open-apis/bot/v2/hook/token", opener=opener)

        client.send_text("账号登录失效", ["account=account-a"])

        self.assertEqual(len(opener.requests), 1)
        request, timeout = opener.requests[0]
        self.assertEqual(request.full_url, "https://open.feishu.cn/open-apis/bot/v2/hook/token")
        self.assertEqual(request.headers["Content-type"], "application/json")
        self.assertEqual(timeout, 10)
        sent = json.loads(request.data.decode("utf-8"))
        self.assertEqual(sent["content"]["text"], "账号登录失效\n- account=account-a")

    def test_ntfy_client_sends_text_payload(self) -> None:
        opener = FakeOpener()
        client = NtfyAlertClient("https://ntfy.sh/private-topic", opener=opener)

        client.send_text("Douyin capture paused", "Room room-a needs manual review")

        self.assertEqual(len(opener.requests), 1)
        request, timeout = opener.requests[0]
        self.assertEqual(request.full_url, "https://ntfy.sh/private-topic")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.headers["Content-type"], "text/plain; charset=utf-8")
        self.assertEqual(request.headers["Title"], "Douyin capture paused")
        self.assertEqual(request.headers["Priority"], "high")
        self.assertEqual(request.data.decode("utf-8"), "Room room-a needs manual review")
        self.assertEqual(timeout, 10)


if __name__ == "__main__":
    unittest.main()
