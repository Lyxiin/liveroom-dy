from __future__ import annotations

from typing import Any

from douyin_capture.models import CaptureMetadata

CREATE_SCHEMA_SQL = """
create table if not exists live_rooms (
    id bigserial primary key,
    room_id text unique not null,
    url text not null,
    priority integer not null default 100,
    interval_seconds integer not null default 1800,
    enabled boolean not null default true,
    account_group text,
    notes text,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists account_profiles (
    id text primary key,
    display_name text,
    user_data_dir text not null,
    account_group text,
    status text not null,
    last_login_at timestamptz,
    cool_down_until timestamptz,
    notes text,
    created_at timestamptz not null,
    updated_at timestamptz not null
);

create table if not exists capture_jobs (
    id uuid primary key,
    scheduled_for timestamptz not null,
    started_at timestamptz,
    finished_at timestamptz,
    status text not null,
    total_count integer not null default 0,
    success_count integer not null default 0,
    failure_count integer not null default 0,
    created_at timestamptz not null
);

create table if not exists capture_records (
    id uuid primary key,
    job_id uuid references capture_jobs(id),
    room_id text references live_rooms(room_id),
    account_id text references account_profiles(id),
    captured_at timestamptz not null,
    status text not null,
    source_url text not null,
    final_url text,
    page_title text,
    viewport_width integer not null,
    viewport_height integer not null,
    oss_bucket text,
    oss_key text,
    local_path text,
    screenshot_sha256 text,
    screenshot_bytes bigint,
    error_code text,
    error_message text,
    metadata_json jsonb not null default '{}'::jsonb,
    created_at timestamptz not null
);

create table if not exists live_room_capture_records (
    id uuid primary key,
    platform text not null,
    platform_room_id text,
    room_id text not null,
    room_url text not null,
    room_name text,
    account_id text,
    captured_at timestamptz not null,
    status text not null,
    stop_reason text,
    error_code text,
    error_message text,
    screenshot_oss_bucket text,
    screenshot_oss_key text,
    screenshot_oss_url text,
    local_path text,
    screenshot_sha256 text,
    screenshot_bytes bigint,
    content_type text not null default 'image/png',
    source_url text not null,
    final_url text,
    page_title text,
    viewport_width integer not null,
    viewport_height integer not null,
    metadata_json jsonb not null default '{}'::jsonb,
    created_at timestamptz not null
);

create index if not exists idx_live_room_capture_records_room_time
    on live_room_capture_records (room_id, captured_at desc);

create index if not exists idx_live_room_capture_records_platform_time
    on live_room_capture_records (platform, captured_at desc);

create index if not exists idx_live_room_capture_records_status_time
    on live_room_capture_records (status, captured_at desc);

create index if not exists idx_live_room_capture_records_stop_reason_time
    on live_room_capture_records (stop_reason, captured_at desc);
"""

INSERT_CAPTURE_RECORD_SQL = """
insert into capture_records (
    id, job_id, room_id, account_id, captured_at, status, source_url, final_url,
    page_title, viewport_width, viewport_height, oss_bucket, oss_key, local_path,
    screenshot_sha256, screenshot_bytes, error_code, error_message, metadata_json,
    created_at
) values (
    %(id)s, %(job_id)s, %(room_id)s, %(account_id)s, %(captured_at)s, %(status)s,
    %(source_url)s, %(final_url)s, %(page_title)s, %(viewport_width)s,
    %(viewport_height)s, %(oss_bucket)s, %(oss_key)s, %(local_path)s,
    %(screenshot_sha256)s, %(screenshot_bytes)s, %(error_code)s, %(error_message)s,
    %(metadata_json)s, %(created_at)s
)
"""

INSERT_LIVE_ROOM_CAPTURE_RECORD_SQL = """
insert into live_room_capture_records (
    id, platform, platform_room_id, room_id, room_url, room_name, account_id,
    captured_at, status, stop_reason, error_code, error_message,
    screenshot_oss_bucket, screenshot_oss_key, screenshot_oss_url, local_path,
    screenshot_sha256, screenshot_bytes, content_type, source_url, final_url,
    page_title, viewport_width, viewport_height, metadata_json, created_at
) values (
    %(id)s, %(platform)s, %(platform_room_id)s, %(room_id)s, %(room_url)s,
    %(room_name)s, %(account_id)s, %(captured_at)s, %(status)s,
    %(stop_reason)s, %(error_code)s, %(error_message)s,
    %(screenshot_oss_bucket)s, %(screenshot_oss_key)s, %(screenshot_oss_url)s,
    %(local_path)s, %(screenshot_sha256)s, %(screenshot_bytes)s,
    %(content_type)s, %(source_url)s, %(final_url)s, %(page_title)s,
    %(viewport_width)s, %(viewport_height)s, %(metadata_json)s, %(created_at)s
)
on conflict (id) do update set
    screenshot_oss_bucket = excluded.screenshot_oss_bucket,
    screenshot_oss_key = excluded.screenshot_oss_key,
    screenshot_oss_url = excluded.screenshot_oss_url,
    local_path = excluded.local_path,
    screenshot_sha256 = excluded.screenshot_sha256,
    screenshot_bytes = excluded.screenshot_bytes,
    metadata_json = excluded.metadata_json
"""


def build_capture_record_params(metadata: CaptureMetadata) -> dict[str, Any]:
    return {
        "id": metadata.record_id,
        "job_id": metadata.job_id,
        "room_id": metadata.room_id,
        "account_id": metadata.account_id,
        "captured_at": metadata.captured_at,
        "status": metadata.status.value,
        "source_url": metadata.source_url,
        "final_url": metadata.final_url,
        "page_title": metadata.page_title,
        "viewport_width": metadata.viewport_width,
        "viewport_height": metadata.viewport_height,
        "oss_bucket": metadata.oss_bucket,
        "oss_key": metadata.oss_key,
        "local_path": metadata.local_path,
        "screenshot_sha256": metadata.screenshot_sha256,
        "screenshot_bytes": metadata.screenshot_bytes,
        "error_code": metadata.error_code,
        "error_message": metadata.error_message,
        "metadata_json": metadata.metadata_json,
        "created_at": metadata.captured_at,
    }


def build_live_room_capture_record_params(metadata: CaptureMetadata) -> dict[str, Any]:
    return {
        "id": metadata.record_id,
        "platform": metadata.platform,
        "platform_room_id": metadata.platform_room_id,
        "room_id": metadata.room_id,
        "room_url": metadata.source_url,
        "room_name": metadata.room_name,
        "account_id": metadata.account_id,
        "captured_at": metadata.captured_at,
        "status": metadata.status.value,
        "stop_reason": metadata.metadata_json.get("stop_reason"),
        "error_code": metadata.error_code,
        "error_message": metadata.error_message,
        "screenshot_oss_bucket": metadata.oss_bucket,
        "screenshot_oss_key": metadata.oss_key,
        "screenshot_oss_url": metadata.screenshot_oss_url,
        "local_path": metadata.local_path,
        "screenshot_sha256": metadata.screenshot_sha256,
        "screenshot_bytes": metadata.screenshot_bytes,
        "content_type": metadata.content_type,
        "source_url": metadata.source_url,
        "final_url": metadata.final_url,
        "page_title": metadata.page_title,
        "viewport_width": metadata.viewport_width,
        "viewport_height": metadata.viewport_height,
        "metadata_json": metadata.metadata_json,
        "created_at": metadata.captured_at,
    }


class PostgresLiveRoomCaptureRecordWriter:
    def __init__(self, database_url: str, *, ensure_schema: bool = False) -> None:
        self.database_url = database_url
        self.ensure_schema = ensure_schema

    def __call__(self, metadata: CaptureMetadata) -> None:
        self.insert(metadata)

    def insert(self, metadata: CaptureMetadata) -> None:
        import psycopg
        from psycopg.types.json import Jsonb

        params = build_live_room_capture_record_params(metadata)
        params["metadata_json"] = Jsonb(params["metadata_json"])
        with psycopg.connect(self.database_url) as connection:
            if self.ensure_schema:
                connection.execute(CREATE_SCHEMA_SQL)
            connection.execute(INSERT_LIVE_ROOM_CAPTURE_RECORD_SQL, params)
