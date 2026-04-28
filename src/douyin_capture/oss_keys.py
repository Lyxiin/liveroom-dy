from __future__ import annotations

import re
from datetime import datetime


def build_oss_key(room_id: str, captured_at: datetime, record_id: str) -> str:
    if captured_at.tzinfo is None:
        raise ValueError("captured_at must be timezone-aware")
    safe_room_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", room_id).strip("_") or "unknown-room"
    timestamp = captured_at.strftime("%Y%m%dT%H%M%S%z")
    return (
        f"douyin/live/{captured_at:%Y/%m/%d}/"
        f"{safe_room_id}/{timestamp}_{record_id}.png"
    )
