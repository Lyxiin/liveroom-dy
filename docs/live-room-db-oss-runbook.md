# Live Room Capture DB and OSS Runbook

This runbook connects the local Douyin capture runner to LexAgent production storage:

- PostgreSQL is reached through a local tunnel to ECS/RDS.
- Screenshots upload directly to Aliyun OSS.
- Each finished capture writes one row to `live_room_capture_records`.

## 1. Backend Migration

The Backend repository migration is:

```text
D:\initdemo\external\Backend\alembic\versions\055_add_live_room_capture_records.py
```

Deploy it on ECS after the branch is merged or copied to `/mnt/cpfs1/backend`:

```bash
cd /mnt/cpfs1/backend
python -m alembic upgrade head
```

The table stores platform, room URL, room name, screenshot OSS bucket/key/URL, local path, capture timestamp, status, checksum, size, page title, and diagnostic JSON.

## 2. Start Local Database Tunnel

Keep this PowerShell window open while captures are running:

```powershell
ssh -L 5432:pgm-2zeixqyn767o3x3y.pg.rds.aliyuncs.com:5432 dev_2c2g@<ECS_PUBLIC_OR_CONNECT_HOST>
```

If port `5432` is already used locally, use another local port such as `15432`:

```powershell
ssh -L 15432:pgm-2zeixqyn767o3x3y.pg.rds.aliyuncs.com:5432 dev_2c2g@<ECS_PUBLIC_OR_CONNECT_HOST>
```

Then use the same local port in `DATABASE_URL`.

## 3. Configure Capture Environment

In a new PowerShell window:

```powershell
cd D:\initdemo

$env:DATABASE_URL = "postgresql://<DB_USER>:<DB_PASSWORD>@127.0.0.1:5432/lexagent"
$env:OSS_ENDPOINT = "https://oss-cn-beijing.aliyuncs.com"
$env:OSS_BUCKET = "lexsystem-raw"
$env:OSS_ACCESS_KEY_ID = "<ALIYUN_ACCESS_KEY_ID>"
$env:OSS_ACCESS_KEY_SECRET = "<ALIYUN_ACCESS_KEY_SECRET>"
$env:OSS_PUBLIC_BASE_URL = "https://lexsystem-raw.oss-cn-beijing.aliyuncs.com"

$env:MULTI_ROOM_OUTPUT_DIR = ".\data\single-room\output"
$env:MULTI_ROOM_PROFILE_ROOT = ".\data\profiles"
$env:MULTI_ROOM_REPORT_PATH = ".\data\single-room\reports\multi-room-report.md"
$env:MULTI_ROOM_INTERVAL_SECONDS = "50"
$env:MULTI_ROOM_RELOAD_SECONDS = "5"
$env:MULTI_ROOM_WAIT_MIN_SECONDS = "8"
$env:MULTI_ROOM_WAIT_MAX_SECONDS = "10"
$env:MULTI_ROOM_BROWSER_CHANNEL = "msedge"
$env:MULTI_ROOM_ABNORMAL_RULES_CSV = ".\multi-room-abnormal-rules.csv"
```

Do not commit real database passwords or Aliyun keys.

## 4. Run Capture

Make sure `single-room-rooms.csv` has at least these columns:

```csv
room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes
room-001,https://live.douyin.com/<room-id>,true,50,8,10,first room
```

Start the scheduler:

```powershell
.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
```

The terminal should show local capture paths and, when OSS/DB is configured, each JSON record should include:

```json
{
  "oss_key": "douyin/live/yyyy/mm/dd/room-001/...",
  "oss_url": "https://lexsystem-raw.oss-cn-beijing.aliyuncs.com/..."
}
```

## 5. Verify Database Rows

Use any PostgreSQL client through the same tunnel:

```powershell
psql "postgresql://<DB_USER>:<DB_PASSWORD>@127.0.0.1:5432/lexagent" -c "select room_id, status, captured_at, screenshot_oss_url from live_room_capture_records order by captured_at desc limit 5;"
```

Expected result: recent rows have non-empty `screenshot_oss_url` for successful captures.

## 6. OSS Notes

OSS does not need SSH port forwarding in the normal setup. The capture runner uploads to:

```text
https://oss-cn-beijing.aliyuncs.com
```

and writes public URLs using:

```text
https://lexsystem-raw.oss-cn-beijing.aliyuncs.com
```

If production later switches to an internal OSS endpoint on ECS, keep `OSS_ENDPOINT` internal on ECS and keep a public `OSS_PUBLIC_BASE_URL` for browser-facing URLs.
