from __future__ import annotations

import argparse
import json
from pathlib import Path

from douyin_capture.alerting import build_feishu_text_payload
from douyin_capture.config import AppConfig
from douyin_capture.room_list import load_rooms_csv


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="douyin-capture")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_csv = subparsers.add_parser("validate-csv", help="Validate a live-room CSV file")
    validate_csv.add_argument("path", type=Path)

    feishu_payload = subparsers.add_parser("feishu-test-payload", help="Preview a Feishu text payload")
    feishu_payload.add_argument("--title", required=True)
    feishu_payload.add_argument("--line", action="append", default=[])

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

    parser.error(f"unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
