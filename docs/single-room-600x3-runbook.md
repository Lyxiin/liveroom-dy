# 单直播间固定间隔采集骨架

## 目录结构

运行脚本会按需创建以下本地目录，`data/` 已被 `.gitignore` 忽略，不会提交账号状态或截图产物：

```text
D:\initdemo
├─ scripts
│  ├─ login-single-room.cmd
│  └─ run-single-room.cmd
├─ data
│  ├─ profiles
│  │  └─ <account_id>
│  └─ single-room
│     ├─ debug
│     ├─ output
│     │  └─ douyin\live\<yyyy>\<mm>\<dd>\<room_id>\*.png / *.json
│     └─ reports
│        └─ single-room-report.md
└─ src\douyin_capture
```

## 启动方式

先在仓库根目录执行：

```powershell
cd D:\initdemo
```

首次使用某个账号 profile 时，先登录：

```powershell
.\scripts\login-single-room.cmd douyin-002-edge
```

扫码并在手机上确认后，浏览器会在检测到登录 cookie 后自动关闭。

然后执行单直播间采集：

```powershell
.\scripts\run-single-room.cmd "https://live.douyin.com/替换成直播间ID" douyin-002-edge room-001
```

该命令固定执行：

- 轮次间隔：`50s`
- 采集轮数：`3`
- 截图前页面等待：随机 `8~10` 秒
- 浏览器通道：`msedge`
- 输出目录：`.\data\single-room\output`
- 报告路径：`.\data\single-room\reports\single-room-report.md`

## 调试方式

干跑不会打开浏览器，也不会等待阶段间隔，适合先确认项目骨架和路径：

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN = "1"
.\scripts\run-single-room.cmd "https://live.douyin.com/test-room" douyin-002-edge room-001
Remove-Item Env:\DOUYIN_CAPTURE_DRY_RUN
```

如果要把干跑输出写到临时目录，可以设置这些环境变量：

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN = "1"
$env:SINGLE_ROOM_OUTPUT_DIR = ".\.test-runtime\single-room-output"
$env:SINGLE_ROOM_PROFILE_ROOT = ".\.test-runtime\single-room-profiles"
$env:SINGLE_ROOM_REPORT_PATH = ".\.test-runtime\single-room-report.md"
.\scripts\run-single-room.cmd "https://live.douyin.com/test-room" douyin-002-edge room-001
Remove-Item Env:\DOUYIN_CAPTURE_DRY_RUN
Remove-Item Env:\SINGLE_ROOM_OUTPUT_DIR
Remove-Item Env:\SINGLE_ROOM_PROFILE_ROOT
Remove-Item Env:\SINGLE_ROOM_REPORT_PATH
```

如需调试页面等待范围，可以临时设置：

```powershell
$env:SINGLE_ROOM_WAIT_MIN_SECONDS = "8"
$env:SINGLE_ROOM_WAIT_MAX_SECONDS = "10"
```

## Multi-room hot reload

After the single-room 50s run passes, use a CSV-driven multi-room scheduler:

```powershell
cd D:\initdemo
.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
```

Start from `single-room-rooms.example.csv` and keep two enabled rows for the first horizontal expansion. While the process is running, edit the CSV: add an `enabled=true` row to add a room, or set `enabled=false` / remove a row to stop future captures for that room.

The old `.\scripts\run-single-room.cmd` path remains available. Multi-room reports are timestamped by default, and screenshot/metadata files keep timestamp+UUID names, so earlier run results are not overwritten.

To change timing while the process is running, use the expanded CSV shape:

```csv
room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes
room-001,https://live.douyin.com/first,true,50,8,10,first live room
room-002,https://live.douyin.com/second,true,80,5,7,second live room
```

`interval_seconds` changes recalculate only that room's next due time from its last capture finish. `wait_min_seconds` / `wait_max_seconds` changes are used by that room's next screenshot. Existing CSV files without wait columns remain valid and use command defaults.

To receive phone alerts when the scheduler pauses on risk-control pages, install ntfy, subscribe to a private topic, and set:

```powershell
$env:MULTI_ROOM_PAUSE_NTFY_URL = "https://ntfy.sh/your-private-topic"
```

Use `MULTI_ROOM_PAUSE_STOP_REASONS` to choose which stop reasons pause every room and send the ntfy notification. Supported values are `login_required`, `blocked_or_verification`, `abnormal_page`, `server_error`, `live_ended`, `manual_review_required`, `all`, and `none`.

```powershell
$env:MULTI_ROOM_PAUSE_STOP_REASONS = "login_required,blocked_or_verification,abnormal_page"
```

When a configured stop reason appears, the scheduler pauses every room, records pause details in JSON/report, and sends an ntfy notification for manual review. It does not solve or bypass verification. By default, "直播已结束" and "服务器开小差了" are not configured pause reasons, so the scheduler records them as failures and continues with the next room/round.

For manual control per abnormal condition, copy `multi-room-abnormal-rules.example.csv` to `multi-room-abnormal-rules.csv`. The `multi-room` command now auto-loads `.\multi-room-abnormal-rules.csv` from the current working directory when it exists. You can also set an explicit path:

```powershell
$env:MULTI_ROOM_ABNORMAL_RULES_CSV = ".\multi-room-abnormal-rules.csv"
```

Edit that CSV while the scheduler is running. `record=false` suppresses scheduler result/report entries plus OSS/PostgreSQL writes for that abnormal capture, but the local abnormal screenshot and metadata JSON are still kept for debugging. `pause=true` stops all rooms, and `notify=true` sends ntfy even when `pause=false`.

The run log prints `multi-room abnormal rules loaded ...` and `multi-room abnormal action ...` so you can verify the exact rule that was applied. If a rule has `notify=true` but no ntfy URL is configured, the log prints that the alert target is missing.

## PostgreSQL and OSS persistence

To upload screenshots to the LexAgent OSS bucket and write each capture to PostgreSQL in real time, set:

```powershell
$env:DATABASE_URL = "postgresql://CHANGE_ME_DB_USER:CHANGE_ME_DB_PASSWORD@127.0.0.1:5432/lexagent"
$env:OSS_ENDPOINT = "https://oss-cn-beijing.aliyuncs.com"
$env:OSS_BUCKET = "lexsystem-raw"
$env:OSS_ACCESS_KEY_ID = "your-access-key-id"
$env:OSS_ACCESS_KEY_SECRET = "your-access-key-secret"
$env:OSS_PUBLIC_BASE_URL = "https://lexsystem-raw.oss-cn-beijing.aliyuncs.com"
$env:MULTI_ROOM_PAUSE_NTFY_URL = "https://ntfy.sh/your-private-topic"
$env:MULTI_ROOM_PAUSE_STOP_REASONS = "login_required,blocked_or_verification,abnormal_page"
$env:MULTI_ROOM_ABNORMAL_RULES_CSV = ".\multi-room-abnormal-rules.csv"
```

The runtime writes to `live_room_capture_records`. The Backend Alembic migration is `external/Backend/alembic/versions/055_add_live_room_capture_records.py`; deploy it to `LexAgent/Backend` (`/mnt/cpfs1/backend` on ECS), then run `alembic upgrade head`. See `docs/live-room-db-oss-runbook.md` for the local RDS tunnel, OSS settings, capture command, and verification query.

A local ignored production env file has the same LexAgent resource defaults at `.env.production`. Fill only the `CHANGE_ME_*` secrets locally before a real OSS/DB run; do not commit that file.

Production repository mapping:

- Backend: `https://github.com/LexAgent/Backend`, ECS path `/mnt/cpfs1/backend`
- Frontend: `https://github.com/LexAgent/Frontend`, ECS path `/mnt/cpfs1/frontend`
- Host-Agent: `https://github.com/LexAgent/Host-Agent`
- OSS bucket: `lexsystem-raw` in `oss-cn-beijing`
- RDS: PostgreSQL instance `pgm-2zeixqyn767o3x3y`

## 异常处理

- 可以通过 `MULTI_ROOM_PAUSE_STOP_REASONS` 手动切换哪些异常会触发“暂停整个任务 + ntfy 提醒”。默认值是 `login_required,blocked_or_verification,abnormal_page`；如果想让“服务器开小差了”或直播已结束也暂停并通知，把 `server_error` 或 `live_ended` 加进去；如果只想记录不暂停，设为 `none`。
- 如果 PowerShell 出现 `>>`，按 `Ctrl+C` 退出续行状态，再重新粘贴单行命令。
- 如果真实运行中浏览器无法打开，先执行干跑命令确认项目骨架，再检查 Patchright、Edge 和账号 profile。
