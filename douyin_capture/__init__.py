"""Compatibility package for running the project directly from the repo root.

The implementation lives under ``src/douyin_capture``. This small package lets
``python -m douyin_capture.cli`` work before the project is installed.
"""

from __future__ import annotations

from pathlib import Path

_SRC_PACKAGE = Path(__file__).resolve().parents[1] / "src" / "douyin_capture"
if _SRC_PACKAGE.is_dir():
    __path__.append(str(_SRC_PACKAGE))

from douyin_capture.config import AppConfig
from douyin_capture.models import AccountProfile, CaptureMetadata, CaptureStatus, LiveRoom

__all__ = [
    "AccountProfile",
    "AppConfig",
    "CaptureMetadata",
    "CaptureStatus",
    "LiveRoom",
]
