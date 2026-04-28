from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from douyin_capture.models import LiveRoom

TRUE_VALUES = {"1", "true", "yes", "y", "on"}
FALSE_VALUES = {"0", "false", "no", "n", "off"}


def parse_bool(value: str | None, default: bool = True) -> bool:
    if value is None or value.strip() == "":
        return default
    normalized = value.strip().lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False
    raise ValueError(f"Invalid boolean value: {value}")


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    return int(value.strip())


def load_rooms_csv(
    path: str | Path,
    *,
    min_interval_seconds: int = 600,
    default_interval_seconds: int = 1800,
) -> list[LiveRoom]:
    rooms: list[LiveRoom] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_number, row in enumerate(reader, start=2):
            room_id = (row.get("room_id") or "").strip()
            url = (row.get("url") or "").strip()
            if not room_id or not url:
                raise ValueError(f"rooms csv line {line_number} requires room_id and url")

            enabled = parse_bool(row.get("enabled"), default=True)
            if not enabled:
                continue

            interval_seconds = max(
                _parse_int(row.get("interval_seconds"), default_interval_seconds),
                min_interval_seconds,
            )
            account_group = (row.get("account_group") or "").strip() or None
            rooms.append(
                LiveRoom(
                    room_id=room_id,
                    url=url,
                    priority=_parse_int(row.get("priority"), 100),
                    interval_seconds=interval_seconds,
                    enabled=enabled,
                    account_group=account_group,
                    notes=(row.get("notes") or "").strip(),
                )
            )
    return rooms


def enabled_rooms(rooms: Iterable[LiveRoom]) -> list[LiveRoom]:
    return [room for room in rooms if room.enabled]
