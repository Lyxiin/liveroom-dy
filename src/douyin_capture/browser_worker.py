from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


class PatchrightUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class BrowserCaptureResult:
    final_url: str
    page_title: str
    screenshot_path: str


class PatchrightBrowserWorker:
    def __init__(
        self,
        profile_root: Path,
        *,
        viewport: tuple[int, int] = (1280, 720),
        timeout_ms: int = 30_000,
        headless: bool = False,
    ) -> None:
        self.profile_root = Path(profile_root)
        self.viewport = viewport
        self.timeout_ms = timeout_ms
        self.headless = headless

    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        try:
            from patchright.sync_api import sync_playwright
        except ImportError as exc:
            raise PatchrightUnavailableError("patchright is not installed in this environment") from exc

        profile_path = self.profile_root / account_id
        profile_path.mkdir(parents=True, exist_ok=True)
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)

        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(profile_path),
                headless=self.headless,
                viewport={"width": self.viewport[0], "height": self.viewport[1]},
            )
            page = context.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                page.screenshot(path=str(screenshot_path), full_page=False)
                return BrowserCaptureResult(
                    final_url=page.url,
                    page_title=page.title(),
                    screenshot_path=str(screenshot_path),
                )
            finally:
                context.close()
