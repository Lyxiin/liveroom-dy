import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from douyin_capture.browser_worker import prepare_douyin_login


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


if __name__ == "__main__":
    unittest.main()
