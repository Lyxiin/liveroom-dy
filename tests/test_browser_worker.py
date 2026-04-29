import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import (
    _resolve_wait_after_load_seconds,
    has_douyin_login_cookie,
    prepare_douyin_login,
)


class FakeLocator:
    def __init__(self, selector: str, page: "FakePage") -> None:
        self.selector = selector
        self.page = page

    def count(self) -> int:
        return 1 if self.selector in self.page.visible_selectors else 0

    def nth(self, index: int) -> "FakeLocator":
        return self

    def is_visible(self, *, timeout: int) -> bool:
        return self.selector in self.page.visible_selectors

    def click(self, *, timeout: int) -> None:
        self.page.clicked.append(self.selector)


class FakePage:
    def __init__(self, visible_selectors: set[str]) -> None:
        self.visible_selectors = visible_selectors
        self.clicked: list[str] = []
        self.waits: list[float] = []

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(selector, self)

    def wait_for_timeout(self, timeout_ms: float) -> None:
        self.waits.append(timeout_ms)


class BrowserWorkerTests(unittest.TestCase):
    def test_prepare_douyin_login_clicks_login_agreement_and_scan_login(self) -> None:
        page = FakePage({"text=登录", "label:has-text('同意')", "text=扫码登录"})

        result = prepare_douyin_login(page)

        self.assertTrue(result)
        self.assertEqual(page.clicked, ["text=登录", "label:has-text('同意')", "text=扫码登录"])
        self.assertGreaterEqual(len(page.waits), 2)

    def test_has_douyin_login_cookie_detects_passport_cookie(self) -> None:
        cookies = [
            {"name": "passport_csrf_token", "domain": ".douyin.com"},
            {"name": "other", "domain": "example.com"},
        ]

        self.assertTrue(has_douyin_login_cookie(cookies))

    def test_has_douyin_login_cookie_rejects_unrelated_cookies(self) -> None:
        cookies = [
            {"name": "other", "domain": ".douyin.com"},
            {"name": "sessionid", "domain": ".example.com"},
        ]

        self.assertFalse(has_douyin_login_cookie(cookies))

    def test_resolve_wait_after_load_seconds_accepts_callable(self) -> None:
        self.assertEqual(_resolve_wait_after_load_seconds(lambda: 8.5), 8.5)

    def test_resolve_wait_after_load_seconds_clamps_negative_values(self) -> None:
        self.assertEqual(_resolve_wait_after_load_seconds(lambda: -1), 0)


if __name__ == "__main__":
    unittest.main()
