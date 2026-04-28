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
