from __future__ import annotations

from datetime import datetime
from typing import Mapping

from douyin_capture.models import LiveRoom


def select_due_rooms(
    rooms: list[LiveRoom],
    *,
    last_captured_at: Mapping[str, datetime],
    now: datetime,
) -> list[LiveRoom]:
    due_rooms: list[LiveRoom] = []
    for room in rooms:
        if not room.enabled:
            continue
        last_capture = last_captured_at.get(room.room_id)
        if last_capture is None or (now - last_capture).total_seconds() >= room.interval_seconds:
            due_rooms.append(room)
    return sorted(
        due_rooms,
        key=lambda room: (
            room.priority,
            last_captured_at.get(room.room_id) or datetime.min.replace(tzinfo=now.tzinfo),
            room.room_id,
        ),
    )


def calculate_success_rate(*, success_count: int, total_count: int) -> float:
    if total_count <= 0:
        return 0.0
    return success_count / total_count
