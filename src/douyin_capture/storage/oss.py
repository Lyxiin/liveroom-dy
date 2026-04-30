from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from douyin_capture.models import CaptureMetadata
from douyin_capture.oss_keys import build_oss_key


@dataclass(frozen=True, slots=True)
class OssUploadResult:
    bucket: str
    key: str
    url: str | None
    etag: str | None
    sha256: str
    size: int


class OssScreenshotStorage:
    def __init__(self, bucket_name: str, bucket_client: Any, *, public_base_url: str | None = None) -> None:
        self.bucket_name = bucket_name
        self.bucket_client = bucket_client
        self.public_base_url = public_base_url.rstrip("/") if public_base_url else None

    def upload(self, metadata: CaptureMetadata, screenshot_bytes: bytes) -> OssUploadResult:
        key = metadata.oss_key or build_oss_key(metadata.room_id, metadata.captured_at, metadata.record_id)
        response = self.bucket_client.put_object(key, screenshot_bytes)
        etag = getattr(response, "etag", None) or getattr(response, "etag_value", None)
        sha256 = hashlib.sha256(screenshot_bytes).hexdigest()
        url = _build_public_url(self.public_base_url, key)

        metadata.oss_bucket = self.bucket_name
        metadata.oss_key = key
        metadata.screenshot_oss_url = url
        metadata.screenshot_sha256 = sha256
        metadata.screenshot_bytes = len(screenshot_bytes)

        return OssUploadResult(
            bucket=self.bucket_name,
            key=key,
            url=url,
            etag=etag,
            sha256=sha256,
            size=len(screenshot_bytes),
        )


def _build_public_url(public_base_url: str | None, key: str) -> str | None:
    if not public_base_url:
        return None
    encoded_key = "/".join(quote(part) for part in key.split("/"))
    return f"{public_base_url}/{encoded_key}"
