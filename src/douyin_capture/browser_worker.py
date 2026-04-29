from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping


class PatchrightUnavailableError(RuntimeError):
    pass


class BrowserLaunchError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class BrowserCaptureResult:
    final_url: str
    page_title: str
    screenshot_path: str
    page_text_excerpt: str = ""


@dataclass(frozen=True, slots=True)
class LoginProfileResult:
    profile_path: str
    current_url: str
    logged_in: bool
    debug_screenshot_path: str | None = None

    def to_dict(self) -> dict[str, bool | str | None]:
        return {
            "profile_path": self.profile_path,
            "current_url": self.current_url,
            "logged_in": self.logged_in,
            "debug_screenshot_path": self.debug_screenshot_path,
        }


DRY_RUN_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\xf8\x0f\x00\x01\x01\x01\x00"
    b"\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class DryRunBrowserWorker:
    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)
        screenshot_path.write_bytes(DRY_RUN_PNG_BYTES)
        return BrowserCaptureResult(
            final_url=url,
            page_title=f"Dry Run Live Room ({account_id})",
            screenshot_path=str(screenshot_path),
        )


def prepare_douyin_login(page) -> bool:
    """Best-effort click path to reveal Douyin's QR login panel."""
    page.wait_for_timeout(1500)
    clicked_login = _click_first_visible(
        page,
        [
            "text=登录",
            "button:has-text('登录')",
            "[class*=login]:has-text('登录')",
            "[class*=Login]:has-text('登录')",
        ],
    )
    page.wait_for_timeout(1200)
    clicked_agreement = _click_first_visible(
        page,
        [
            "label:has-text('同意')",
            "label:has-text('我已阅读')",
            "label:has-text('用户协议')",
            "[role=checkbox]",
            "input[type=checkbox]",
            "[class*=checkbox]",
            "[class*=Checkbox]",
        ],
    )
    page.wait_for_timeout(500)
    clicked_scan = _click_first_visible(
        page,
        [
            "text=扫码登录",
            "text=扫码",
            "button:has-text('扫码登录')",
            "[class*=scan]:has-text('扫码')",
            "[class*=Scan]:has-text('扫码')",
        ],
    )
    page.wait_for_timeout(1200)
    return clicked_login or clicked_agreement or clicked_scan


def has_douyin_login_cookie(cookies: list[Mapping[str, object]]) -> bool:
    login_cookie_tokens = (
        "passport",
        "sessionid",
        "sid_guard",
        "uid_tt",
        "sso",
        "login",
    )
    for cookie in cookies:
        domain = str(cookie.get("domain", "")).lower()
        name = str(cookie.get("name", "")).lower()
        if "douyin.com" not in domain:
            continue
        if any(token in name for token in login_cookie_tokens):
            return True
    return False


def _click_first_visible(page, selectors: list[str], *, timeout_ms: int = 2500) -> bool:
    for selector in selectors:
        try:
            locator = page.locator(selector)
            count = min(locator.count(), 5)
        except Exception:
            continue
        for index in range(count):
            candidate = locator.nth(index)
            try:
                if candidate.is_visible(timeout=timeout_ms):
                    candidate.click(timeout=timeout_ms)
                    return True
            except Exception:
                continue
    return False


class PatchrightBrowserWorker:
    def __init__(
        self,
        profile_root: Path,
        *,
        viewport: tuple[int, int] = (1280, 720),
        timeout_ms: int = 30_000,
        wait_after_load_seconds: float | Callable[[], float] = 0,
        headless: bool = False,
        browser_channel: str | None = None,
    ) -> None:
        self.profile_root = Path(profile_root)
        self.viewport = viewport
        self.timeout_ms = timeout_ms
        self.wait_after_load_seconds = wait_after_load_seconds
        self.headless = headless
        self.browser_channel = browser_channel

    def capture_url(self, *, account_id: str, url: str, screenshot_path: Path) -> BrowserCaptureResult:
        try:
            from patchright.sync_api import sync_playwright
        except ImportError as exc:
            raise PatchrightUnavailableError("patchright is not installed in this environment") from exc

        profile_path = self.profile_root / account_id
        profile_path.mkdir(parents=True, exist_ok=True)
        screenshot_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with sync_playwright() as playwright:
                context = playwright.chromium.launch_persistent_context(
                    user_data_dir=str(profile_path),
                    channel=self.browser_channel,
                    headless=self.headless,
                    viewport={"width": self.viewport[0], "height": self.viewport[1]},
                )
                page = context.new_page()
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                    wait_after_load_seconds = _resolve_wait_after_load_seconds(self.wait_after_load_seconds)
                    if wait_after_load_seconds > 0:
                        page.wait_for_timeout(wait_after_load_seconds * 1000)
                    page_text_excerpt = _read_page_text_excerpt(page)
                    page.screenshot(path=str(screenshot_path), full_page=False)
                    return BrowserCaptureResult(
                        final_url=page.url,
                        page_title=page.title(),
                        screenshot_path=str(screenshot_path),
                        page_text_excerpt=page_text_excerpt,
                    )
                finally:
                    context.close()
        except PermissionError as exc:
            raise BrowserLaunchError(
                "unable to launch browser: the current environment denied subprocess creation"
            ) from exc
        except Exception as exc:
            raise BrowserLaunchError(f"unable to launch browser: {exc}") from exc

    def open_profile(
        self,
        *,
        account_id: str,
        url: str,
        hold_seconds: float | None = None,
        auto_login: bool = True,
        login_timeout_seconds: float = 300,
        debug_dir: Path | None = None,
        prompt_fn: Callable[[str], str] = input,
    ) -> LoginProfileResult:
        try:
            from patchright.sync_api import sync_playwright
        except ImportError as exc:
            raise PatchrightUnavailableError("patchright is not installed in this environment") from exc

        profile_path = self.profile_root / account_id
        profile_path.mkdir(parents=True, exist_ok=True)

        try:
            with sync_playwright() as playwright:
                context = playwright.chromium.launch_persistent_context(
                    user_data_dir=str(profile_path),
                    channel=self.browser_channel,
                    headless=False,
                    viewport={"width": self.viewport[0], "height": self.viewport[1]},
                )
                page = context.new_page()
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                    if auto_login:
                        prepare_douyin_login(page)
                    logged_in = False
                    if hold_seconds is None:
                        print(
                            "Scan and confirm login on your phone. "
                            "This window will close automatically after login is detected; "
                            "press Ctrl+C to stop."
                        )
                        logged_in = self._wait_for_login_cookie(
                            context,
                            page,
                            timeout_seconds=login_timeout_seconds,
                        )
                    elif hold_seconds > 0:
                        time.sleep(hold_seconds)
                        logged_in = has_douyin_login_cookie(context.cookies())
                    else:
                        logged_in = has_douyin_login_cookie(context.cookies())
                    debug_screenshot_path = self._save_debug_screenshot(
                        page,
                        account_id=account_id,
                        debug_dir=debug_dir,
                    )
                    return LoginProfileResult(
                        profile_path=str(profile_path),
                        current_url=page.url,
                        logged_in=logged_in,
                        debug_screenshot_path=debug_screenshot_path,
                    )
                finally:
                    context.close()
        except PermissionError as exc:
            raise BrowserLaunchError(
                "unable to launch browser: the current environment denied subprocess creation"
            ) from exc
        except Exception as exc:
            raise BrowserLaunchError(f"unable to launch browser: {exc}") from exc

    def _wait_for_login_cookie(self, context, page, *, timeout_seconds: float) -> bool:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if has_douyin_login_cookie(context.cookies()):
                return True
            page.wait_for_timeout(1000)
        return has_douyin_login_cookie(context.cookies())

    def _save_debug_screenshot(self, page, *, account_id: str, debug_dir: Path | None) -> str | None:
        if debug_dir is None:
            return None
        debug_dir = Path(debug_dir)
        debug_dir.mkdir(parents=True, exist_ok=True)
        screenshot_path = debug_dir / f"{account_id}-login.png"
        page.screenshot(path=str(screenshot_path), full_page=False)
        return str(screenshot_path)


def _read_page_text_excerpt(page, *, max_chars: int = 2000) -> str:
    try:
        text = page.locator("body").inner_text(timeout=2000)
    except Exception:
        return ""
    return text[:max_chars]


def _resolve_wait_after_load_seconds(value: float | Callable[[], float]) -> float:
    resolved = value() if callable(value) else value
    return max(0.0, float(resolved))
