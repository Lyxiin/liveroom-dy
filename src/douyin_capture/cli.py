from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from douyin_capture.alerting import NtfyAlertClient, build_feishu_text_payload
from douyin_capture.browser_worker import (
    BrowserLaunchError,
    DryRunBrowserWorker,
    PatchrightBrowserWorker,
    PatchrightUnavailableError,
)
from douyin_capture.capture import capture_rooms, capture_single_url
from douyin_capture.config import AppConfig
from douyin_capture.multi_room import (
    DEFAULT_MULTI_ROOM_INTERVAL_SECONDS,
    DEFAULT_MULTI_ROOM_ABNORMAL_RULES_CSV,
    DEFAULT_MULTI_ROOM_OUTPUT_DIR,
    DEFAULT_MULTI_ROOM_RELOAD_SECONDS,
    DEFAULT_MULTI_ROOM_REPORT_DIR,
    MultiRoomCaptureRoom,
    parse_multi_room_pause_stop_reasons,
    run_multi_room_scheduler,
)
from douyin_capture.risk_matrix import (
    DEFAULT_MATRIX_INTERVALS_SECONDS,
    DEFAULT_MATRIX_WAIT_SECONDS,
    load_matrix_rooms_csv,
    run_risk_probe_matrix,
)
from douyin_capture.risk_probe import run_risk_probe
from douyin_capture.room_list import load_rooms_csv
from douyin_capture.single_room import (
    DEFAULT_SINGLE_ROOM_OUTPUT_DIR,
    DEFAULT_SINGLE_ROOM_PROFILE_ROOT,
    DEFAULT_SINGLE_ROOM_REPORT_PATH,
    SINGLE_ROOM_BROWSER_CHANNEL,
    SINGLE_ROOM_INTERVALS_SECONDS,
    SINGLE_ROOM_ROUNDS_PER_INTERVAL,
    SINGLE_ROOM_WAIT_MAX_SECONDS,
    SINGLE_ROOM_WAIT_MIN_SECONDS,
    random_page_wait_seconds,
    run_single_room_interval_ramp,
)
from douyin_capture.storage.oss import OssScreenshotStorage
from douyin_capture.storage.postgres import PostgresLiveRoomCaptureRecordWriter
from douyin_capture.time_utils import now_shanghai


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="douyin-capture")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_csv = subparsers.add_parser("validate-csv", help="Validate a live-room CSV file")
    validate_csv.add_argument("path", type=Path)

    feishu_payload = subparsers.add_parser("feishu-test-payload", help="Preview a Feishu text payload")
    feishu_payload.add_argument("--title", required=True)
    feishu_payload.add_argument("--line", action="append", default=[])

    capture_url = subparsers.add_parser("capture-url", help="Capture one live-room URL locally")
    capture_url.add_argument("--url", required=True)
    capture_url.add_argument("--room-id", required=True)
    capture_url.add_argument("--account-id", required=True)
    capture_url.add_argument("--output-dir", type=Path)
    capture_url.add_argument("--profile-root", type=Path)
    capture_url.add_argument("--dry-run", action="store_true", help="Write a sample PNG without opening a browser")
    capture_url.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    capture_url.add_argument("--wait-seconds", type=float, default=0, help="Wait after page load before screenshot")
    capture_url.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        help="Use an installed browser channel instead of bundled Chromium",
    )

    capture_csv = subparsers.add_parser("capture-csv", help="Capture enabled rooms from a CSV file locally")
    capture_csv.add_argument("--rooms-csv", required=True, type=Path)
    capture_csv.add_argument("--account-id", required=True)
    capture_csv.add_argument("--output-dir", type=Path)
    capture_csv.add_argument("--profile-root", type=Path)
    capture_csv.add_argument("--dry-run", action="store_true", help="Write sample PNGs without opening a browser")
    capture_csv.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    capture_csv.add_argument("--wait-seconds", type=float, default=0, help="Wait after page load before each screenshot")
    capture_csv.add_argument("--limit", type=int, help="Capture only the first N enabled rooms")
    capture_csv.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        help="Use an installed browser channel instead of bundled Chromium",
    )

    risk_probe = subparsers.add_parser("risk-probe", help="Run low-frequency single-room risk probing")
    risk_probe.add_argument("--url", required=True)
    risk_probe.add_argument("--room-id", required=True)
    risk_probe.add_argument("--account-id", required=True)
    risk_probe.add_argument("--output-dir", type=Path)
    risk_probe.add_argument("--profile-root", type=Path)
    risk_probe.add_argument("--rounds", type=int, default=3)
    risk_probe.add_argument("--interval-seconds", type=int, default=600)
    risk_probe.add_argument("--wait-seconds", type=float, default=0)
    risk_probe.add_argument("--report-path", type=Path, default=Path("docs/risk-control/douyin-risk-control-probe-report.md"))
    risk_probe.add_argument("--dry-run", action="store_true", help="Write sample PNGs without opening a browser")
    risk_probe.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    risk_probe.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        help="Use an installed browser channel instead of bundled Chromium",
    )

    single_room = subparsers.add_parser(
        "single-room",
        help="Run the single-room 50-second interval capture",
    )
    single_room.add_argument("--url", required=True)
    single_room.add_argument("--account-id", required=True)
    single_room.add_argument("--room-id", default="room-001")
    single_room.add_argument("--output-dir", type=Path, default=DEFAULT_SINGLE_ROOM_OUTPUT_DIR)
    single_room.add_argument("--profile-root", type=Path, default=DEFAULT_SINGLE_ROOM_PROFILE_ROOT)
    single_room.add_argument("--report-path", type=Path, default=DEFAULT_SINGLE_ROOM_REPORT_PATH)
    single_room.add_argument("--wait-min-seconds", type=int, default=SINGLE_ROOM_WAIT_MIN_SECONDS)
    single_room.add_argument("--wait-max-seconds", type=int, default=SINGLE_ROOM_WAIT_MAX_SECONDS)
    single_room.add_argument("--dry-run", action="store_true", help="Write sample PNGs without opening a browser")
    single_room.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    single_room.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        default=SINGLE_ROOM_BROWSER_CHANNEL,
        help="Use an installed browser channel instead of bundled Chromium",
    )

    multi_room = subparsers.add_parser(
        "multi-room",
        help="Run hot-reload multi-room capture with independent room timers",
    )
    multi_room.add_argument("--rooms-csv", required=True, type=Path)
    multi_room.add_argument("--account-id", required=True)
    multi_room.add_argument("--output-dir", type=Path, default=DEFAULT_MULTI_ROOM_OUTPUT_DIR)
    multi_room.add_argument("--profile-root", type=Path, default=DEFAULT_SINGLE_ROOM_PROFILE_ROOT)
    multi_room.add_argument("--report-path", type=Path)
    multi_room.add_argument("--reload-seconds", type=int, default=DEFAULT_MULTI_ROOM_RELOAD_SECONDS)
    multi_room.add_argument("--default-interval-seconds", type=int, default=DEFAULT_MULTI_ROOM_INTERVAL_SECONDS)
    multi_room.add_argument("--wait-min-seconds", type=int, default=SINGLE_ROOM_WAIT_MIN_SECONDS)
    multi_room.add_argument("--wait-max-seconds", type=int, default=SINGLE_ROOM_WAIT_MAX_SECONDS)
    multi_room.add_argument("--max-captures", type=int)
    multi_room.add_argument(
        "--pause-ntfy-url",
        help="ntfy topic URL used when risk-control pause is triggered",
    )
    multi_room.add_argument(
        "--pause-stop-reasons",
        help=(
            "Comma-separated stop reasons that pause all rooms and send ntfy; "
            "supported values include login_required, blocked_or_verification, "
            "abnormal_page, server_error, live_ended, all, none"
        ),
    )
    multi_room.add_argument(
        "--abnormal-rules-csv",
        type=Path,
        help="CSV rules that independently control record, pause, and ntfy notification per stop reason",
    )
    multi_room.add_argument("--dry-run", action="store_true", help="Write sample PNGs without opening a browser")
    multi_room.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    multi_room.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        default=SINGLE_ROOM_BROWSER_CHANNEL,
        help="Use an installed browser channel instead of bundled Chromium",
    )

    risk_probe_matrix = subparsers.add_parser("risk-probe-matrix", help="Run multi-room risk probing")
    risk_probe_matrix.add_argument("--rooms-csv", required=True, type=Path)
    risk_probe_matrix.add_argument("--account-id", required=True)
    risk_probe_matrix.add_argument("--output-dir", type=Path)
    risk_probe_matrix.add_argument("--profile-root", type=Path)
    risk_probe_matrix.add_argument(
        "--report-path",
        type=Path,
        default=Path("docs/risk-control/douyin-risk-control-matrix-report.md"),
    )
    risk_probe_matrix.add_argument(
        "--intervals",
        default=",".join(str(interval) for interval in DEFAULT_MATRIX_INTERVALS_SECONDS),
    )
    risk_probe_matrix.add_argument("--rounds-per-room-per-interval", type=int, default=2)
    risk_probe_matrix.add_argument("--wait-seconds", type=float, default=DEFAULT_MATRIX_WAIT_SECONDS)
    risk_probe_matrix.add_argument("--dry-run", action="store_true", help="Write sample PNGs without opening a browser")
    risk_probe_matrix.add_argument("--headless", action="store_true", help="Run the browser in headless mode")
    risk_probe_matrix.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        help="Use an installed browser channel instead of bundled Chromium",
    )

    login_profile = subparsers.add_parser("login-profile", help="Open a persistent browser profile for manual login")
    login_profile.add_argument("--account-id", required=True)
    login_profile.add_argument("--profile-root", type=Path)
    login_profile.add_argument("--url", default="https://www.douyin.com/")
    login_profile.add_argument(
        "--hold-seconds",
        type=float,
        help="Keep the browser open for this many seconds instead of waiting for Enter",
    )
    login_profile.add_argument(
        "--no-auto-login",
        action="store_true",
        help="Do not try to click Douyin login / scan-login controls automatically",
    )
    login_profile.add_argument(
        "--browser-channel",
        choices=["chrome", "msedge"],
        help="Use an installed browser channel instead of bundled Chromium",
    )
    login_profile.add_argument(
        "--login-timeout-seconds",
        type=float,
        default=300,
        help="Maximum seconds to wait for Douyin login cookies after QR confirmation",
    )
    login_profile.add_argument(
        "--debug-dir",
        type=Path,
        help="Save a login-page debug screenshot here before closing the browser",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "validate-csv":
        config = AppConfig.from_env()
        rooms = load_rooms_csv(
            args.path,
            min_interval_seconds=config.min_interval_seconds,
            default_interval_seconds=config.default_interval_seconds,
        )
        print(f"enabled_rooms={len(rooms)}")
        return 0

    if args.command == "feishu-test-payload":
        payload = build_feishu_text_payload(args.title, args.line)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    if args.command == "capture-url":
        config = AppConfig.from_env()
        output_dir = args.output_dir or config.capture_output_dir
        profile_root = args.profile_root or config.browser_profile_root
        oss_storage = _build_oss_storage(config)
        capture_record_writer = _build_capture_record_writer(config)
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=args.wait_seconds,
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        try:
            result = capture_single_url(
                room_id=args.room_id,
                url=args.url,
                account_id=args.account_id,
                output_dir=output_dir,
                browser_worker=browser_worker,
                viewport=config.viewport,
                oss_storage=oss_storage,
                capture_record_writer=capture_record_writer,
            )
        except (BrowserLaunchError, PatchrightUnavailableError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "capture-csv":
        config = AppConfig.from_env()
        rooms = load_rooms_csv(
            args.rooms_csv,
            min_interval_seconds=config.min_interval_seconds,
            default_interval_seconds=config.default_interval_seconds,
        )
        output_dir = args.output_dir or config.capture_output_dir
        profile_root = args.profile_root or config.browser_profile_root
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=args.wait_seconds,
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        result = capture_rooms(
            rooms=rooms,
            account_id=args.account_id,
            output_dir=output_dir,
            browser_worker=browser_worker,
            viewport=config.viewport,
            limit=args.limit,
        )
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.failure_count == 0 else 1

    if args.command == "risk-probe":
        config = AppConfig.from_env()
        output_dir = args.output_dir or config.capture_output_dir
        profile_root = args.profile_root or config.browser_profile_root
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=args.wait_seconds,
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        try:
            result = run_risk_probe(
                room_id=args.room_id,
                url=args.url,
                account_id=args.account_id,
                output_dir=output_dir,
                browser_worker=browser_worker,
                rounds=args.rounds,
                interval_seconds=args.interval_seconds,
                report_path=args.report_path,
                viewport=config.viewport,
                sleep_fn=(lambda seconds: None) if args.dry_run else time.sleep,
                progress_fn=_print_progress,
            )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.failure_count == 0 else 1

    if args.command == "single-room":
        config = AppConfig.from_env()
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                args.profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=lambda: random_page_wait_seconds(
                    minimum=args.wait_min_seconds,
                    maximum=args.wait_max_seconds,
                ),
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        try:
            result = run_single_room_interval_ramp(
                room_id=args.room_id,
                url=args.url,
                account_id=args.account_id,
                output_dir=args.output_dir,
                browser_worker=browser_worker,
                intervals_seconds=SINGLE_ROOM_INTERVALS_SECONDS,
                rounds_per_interval=SINGLE_ROOM_ROUNDS_PER_INTERVAL,
                wait_seconds_range=(args.wait_min_seconds, args.wait_max_seconds),
                report_path=args.report_path,
                viewport=config.viewport,
                sleep_fn=(lambda seconds: None) if args.dry_run else time.sleep,
                progress_fn=_print_progress,
            )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.failure_count == 0 else 1

    if args.command == "multi-room":
        config = AppConfig.from_env()
        wait_controller = _MultiRoomWaitController(
            minimum=args.wait_min_seconds,
            maximum=args.wait_max_seconds,
        )
        pause_alert_url = args.pause_ntfy_url or config.multi_room_pause_ntfy_url
        pause_alert_fn = _build_pause_alert_fn(pause_alert_url)
        oss_storage = _build_oss_storage(config)
        capture_record_writer = _build_capture_record_writer(config)
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                args.profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=wait_controller.random_wait_seconds,
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        report_path = args.report_path or _default_multi_room_report_path()
        abnormal_rules_csv = (
            args.abnormal_rules_csv
            or config.multi_room_abnormal_rules_csv
            or _default_multi_room_abnormal_rules_csv()
        )
        try:
            pause_stop_reasons = parse_multi_room_pause_stop_reasons(
                args.pause_stop_reasons or config.multi_room_pause_stop_reasons
            )
            result = run_multi_room_scheduler(
                rooms_csv=args.rooms_csv,
                account_id=args.account_id,
                output_dir=args.output_dir,
                browser_worker=browser_worker,
                default_interval_seconds=args.default_interval_seconds,
                default_wait_min_seconds=args.wait_min_seconds,
                default_wait_max_seconds=args.wait_max_seconds,
                reload_seconds=args.reload_seconds,
                max_captures=args.max_captures,
                report_path=report_path,
                viewport=config.viewport,
                sleep_fn=time.sleep,
                progress_fn=_print_progress,
                before_capture_fn=wait_controller.use_room,
                pause_stop_reasons=pause_stop_reasons,
                pause_alert_fn=pause_alert_fn,
                abnormal_rules_csv=abnormal_rules_csv,
                oss_storage=oss_storage,
                capture_record_writer=capture_record_writer,
            )
        except (BrowserLaunchError, PatchrightUnavailableError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.failure_count == 0 and not result.paused else 1

    if args.command == "risk-probe-matrix":
        config = AppConfig.from_env()
        output_dir = args.output_dir or config.capture_output_dir
        profile_root = args.profile_root or config.browser_profile_root
        browser_worker = (
            DryRunBrowserWorker()
            if args.dry_run
            else PatchrightBrowserWorker(
                profile_root,
                viewport=config.viewport,
                wait_after_load_seconds=args.wait_seconds,
                headless=args.headless,
                browser_channel=args.browser_channel,
            )
        )
        try:
            rooms = load_matrix_rooms_csv(args.rooms_csv)
            result = run_risk_probe_matrix(
                rooms=rooms,
                account_id=args.account_id,
                output_dir=output_dir,
                browser_worker=browser_worker,
                intervals_seconds=_parse_intervals(args.intervals),
                rounds_per_room_per_interval=args.rounds_per_room_per_interval,
                report_path=args.report_path,
                viewport=config.viewport,
                sleep_fn=(lambda seconds: None) if args.dry_run else time.sleep,
                progress_fn=_print_progress,
            )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0 if result.failure_count == 0 else 1

    if args.command == "login-profile":
        config = AppConfig.from_env()
        profile_root = args.profile_root or config.browser_profile_root
        browser_worker = PatchrightBrowserWorker(
            profile_root,
            viewport=config.viewport,
            browser_channel=args.browser_channel,
        )
        try:
            result = browser_worker.open_profile(
                account_id=args.account_id,
                url=args.url,
                hold_seconds=args.hold_seconds,
                auto_login=not args.no_auto_login,
                login_timeout_seconds=args.login_timeout_seconds,
                debug_dir=args.debug_dir,
            )
        except (BrowserLaunchError, PatchrightUnavailableError) as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        return 0

    parser.error(f"unknown command: {args.command}")
    return 2


def _print_progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _parse_intervals(value: str) -> list[int]:
    try:
        intervals = [int(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise ValueError("intervals must be comma-separated positive integers") from exc
    if not intervals or any(interval <= 0 for interval in intervals):
        raise ValueError("intervals must be comma-separated positive integers")
    return intervals


class _MultiRoomWaitController:
    def __init__(self, *, minimum: int, maximum: int) -> None:
        self.minimum = minimum
        self.maximum = maximum

    def use_room(self, room: MultiRoomCaptureRoom) -> None:
        self.minimum = room.wait_min_seconds
        self.maximum = room.wait_max_seconds

    def random_wait_seconds(self) -> float:
        return random_page_wait_seconds(minimum=self.minimum, maximum=self.maximum)


def _build_pause_alert_fn(ntfy_url: str | None):
    if not ntfy_url:
        return None
    client = NtfyAlertClient(ntfy_url)

    def send_pause_alert(event) -> None:
        title = event.alert_title() if hasattr(event, "alert_title") else "Douyin capture paused"
        client.send_text(title, event.alert_message())

    return send_pause_alert


def _build_oss_storage(config: AppConfig):
    if not any([config.oss_endpoint, config.oss_bucket, config.oss_access_key_id, config.oss_access_key_secret]):
        return None
    missing = [
        name
        for name, value in [
            ("OSS_ENDPOINT", config.oss_endpoint),
            ("OSS_BUCKET", config.oss_bucket),
            ("OSS_ACCESS_KEY_ID", config.oss_access_key_id),
            ("OSS_ACCESS_KEY_SECRET", config.oss_access_key_secret),
        ]
        if not value
    ]
    if missing:
        raise ValueError(f"incomplete OSS configuration: {', '.join(missing)}")
    import oss2

    auth = oss2.Auth(config.oss_access_key_id, config.oss_access_key_secret)
    bucket_client = oss2.Bucket(auth, config.oss_endpoint, config.oss_bucket)
    return OssScreenshotStorage(
        bucket_name=config.oss_bucket,
        bucket_client=bucket_client,
        public_base_url=config.oss_public_base_url
        or _default_oss_public_base_url(config.oss_endpoint, config.oss_bucket),
    )


def _build_capture_record_writer(config: AppConfig):
    if not config.database_url:
        return None
    return PostgresLiveRoomCaptureRecordWriter(config.database_url)


def _default_oss_public_base_url(endpoint: str, bucket_name: str) -> str:
    if "://" not in endpoint:
        endpoint = f"https://{endpoint}"
    scheme, host = endpoint.split("://", 1)
    return f"{scheme}://{bucket_name}.{host.rstrip('/')}"


def _default_multi_room_report_path() -> Path:
    stamp = now_shanghai().strftime("%Y%m%dT%H%M%S%z")
    return DEFAULT_MULTI_ROOM_REPORT_DIR / f"multi-room-report-{stamp}.md"


def _default_multi_room_abnormal_rules_csv() -> Path | None:
    return DEFAULT_MULTI_ROOM_ABNORMAL_RULES_CSV if DEFAULT_MULTI_ROOM_ABNORMAL_RULES_CSV.is_file() else None


if __name__ == "__main__":
    raise SystemExit(main())
