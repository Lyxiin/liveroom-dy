# 抖音直播间定期截图采集系统 V1.0

这是按 `docs/superpowers/specs/2026-04-28-douyin-live-screenshot-capture-design.md` 搭建的 V1 工程骨架。

## 当前能力

- CSV 直播间清单解析与默认值处理。
- Asia/Shanghai 时区工具。
- 截图元数据模型与失败状态枚举。
- OSS key 生成。
- 本地截图与元数据落盘。
- PostgreSQL V1 建表 SQL 与记录参数映射。
- 飞书机器人 webhook payload 与发送客户端。
- 调度辅助函数。
- Patchright 浏览器执行边界，运行时再导入外部依赖。

## 本地验证

```powershell
python -m unittest discover -s tests -v
```

## CLI

```powershell
python -m douyin_capture.cli validate-csv .\rooms.csv
python -m douyin_capture.cli feishu-test-payload --title "低成功率告警" --line "success_rate=0.82"
python -m douyin_capture.cli capture-url --dry-run --url "https://live.douyin.com/room-1" --room-id room-1 --account-id account-1 --output-dir .\data\output
python -m douyin_capture.cli login-profile --account-id account-1 --profile-root .\data\profiles --url "https://www.douyin.com/"
python -m douyin_capture.cli login-profile --account-id account-1 --profile-root .\data\profiles --url "https://www.douyin.com/" --browser-channel msedge --login-timeout-seconds 300 --debug-dir .\data\debug
python -m douyin_capture.cli capture-url --url "https://live.douyin.com/room-1" --room-id room-1 --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output --wait-seconds 10
.\scripts\risk-probe-single.cmd "https://live.douyin.com/room-1" room-1 account-1 3 600 10
python -m douyin_capture.cli risk-probe --url "https://live.douyin.com/room-1" --room-id room-1 --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output --rounds 3 --interval-seconds 600 --wait-seconds 10 --browser-channel msedge --report-path .\docs\risk-control\douyin-risk-control-probe-report.md
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv account-1
python -m douyin_capture.cli risk-probe-matrix --rooms-csv .\risk-probe-rooms.csv --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output --intervals 300,180,120,60,30,20,10 --rounds-per-room-per-interval 2 --wait-seconds 8 --browser-channel msedge --report-path .\docs\risk-control\douyin-risk-control-matrix-report.md
python -m douyin_capture.cli capture-csv --rooms-csv .\rooms.csv --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output --wait-seconds 10 --browser-channel msedge
python -m douyin_capture.cli capture-csv --dry-run --rooms-csv .\rooms.example.csv --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output
.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge
```

## Multi-room hot reload

After the 50s single-room test passes, use `.\scripts\run-multi-room.cmd .\single-room-rooms.csv douyin-002-edge` for horizontal expansion. The old `run-single-room.cmd` remains available for rollback.

Multi-room reports use timestamped filenames by default, and screenshots/JSON keep unique timestamp+UUID names, so previous run results are preserved. Edit `single-room-rooms.csv` while the process is running: add an `enabled=true` row to add a room, set `enabled=false` or remove a row to stop future captures for that room.

To hot-reload timing, add the optional wait columns and edit values while the process is running:

```csv
room_id,url,enabled,interval_seconds,wait_min_seconds,wait_max_seconds,notes
room-001,https://live.douyin.com/first,true,50,8,10,first live room
room-002,https://live.douyin.com/second,true,80,5,7,second live room
```

Changing `interval_seconds` recalculates that room's next capture from its last capture finish time. Changing `wait_min_seconds` / `wait_max_seconds` takes effect on that room's next screenshot. CSV files without the wait columns still use the command defaults.

For phone alerts on risk-control pauses, install ntfy on your phone, subscribe to a private topic, and set:

```powershell
$env:MULTI_ROOM_PAUSE_NTFY_URL = "https://ntfy.sh/your-private-topic"
```

Use `MULTI_ROOM_PAUSE_STOP_REASONS` to choose which stop reasons pause all rooms and send the ntfy notification. Supported values are `login_required`, `blocked_or_verification`, `abnormal_page`, `server_error`, `live_ended`, `manual_review_required`, `all`, and `none`.

```powershell
$env:MULTI_ROOM_PAUSE_STOP_REASONS = "login_required,blocked_or_verification,abnormal_page"
```

If a configured stop reason is captured, the scheduler pauses all rooms, writes pause details to JSON/report, and sends the ntfy notification. It does not try to solve or bypass verification. By default, "直播已结束" and "服务器开小差了" are not configured pause reasons, so the scheduler records them as failures and continues with the next room/round.

For manual control per abnormal condition, copy `multi-room-abnormal-rules.example.csv` to `multi-room-abnormal-rules.csv`. The `multi-room` command now auto-loads `.\multi-room-abnormal-rules.csv` from the current working directory when it exists. You can also set an explicit path:

```powershell
$env:MULTI_ROOM_ABNORMAL_RULES_CSV = ".\multi-room-abnormal-rules.csv"
```

Edit that CSV while the scheduler is running. `record=false` suppresses scheduler result/report entries plus OSS/PostgreSQL writes for that abnormal capture, but the local abnormal screenshot and metadata JSON are still kept for debugging. `pause=true` stops all rooms, and `notify=true` sends ntfy even when `pause=false`.

The run log prints `multi-room abnormal rules loaded ...` and `multi-room abnormal action ...` so you can verify the exact rule that was applied. If a rule has `notify=true` but no ntfy URL is configured, the log prints that the alert target is missing.

## PostgreSQL and OSS persistence

Set these environment variables before running `capture-url` or `multi-room` when screenshots should be uploaded to OSS and written to PostgreSQL in real time:

```powershell
$env:DATABASE_URL = "postgresql://CHANGE_ME_DB_USER:CHANGE_ME_DB_PASSWORD@pgm-2zeixqyn767o3x3y.pg.rds.aliyuncs.com:5432/lexagent"
$env:OSS_ENDPOINT = "https://oss-cn-beijing.aliyuncs.com"
$env:OSS_BUCKET = "lexsystem-raw"
$env:OSS_ACCESS_KEY_ID = "your-access-key-id"
$env:OSS_ACCESS_KEY_SECRET = "your-access-key-secret"
$env:OSS_PUBLIC_BASE_URL = "https://lexsystem-raw.oss-cn-beijing.aliyuncs.com"
$env:MULTI_ROOM_PAUSE_NTFY_URL = "https://ntfy.sh/your-private-topic"
$env:MULTI_ROOM_PAUSE_STOP_REASONS = "login_required,blocked_or_verification,abnormal_page"
$env:MULTI_ROOM_ABNORMAL_RULES_CSV = ".\multi-room-abnormal-rules.csv"
```

Each capture writes a row to `live_room_capture_records` with `platform`, room URL, optional room name, capture timestamp, status, local path, OSS bucket/key/URL, checksum, screenshot size, final URL, title, and error fields. The Alembic-style migration template is at `db/alembic/versions/20260430_0001_create_live_room_capture_records.py`; copy it into `LexAgent/Backend` (`/mnt/cpfs1/backend` on ECS), adjust `down_revision` to the backend's current Alembic head, then run `alembic upgrade head`.

A local ignored production env file has the same LexAgent resource defaults at `.env.production`. Fill only the `CHANGE_ME_*` secrets locally before a real OSS/DB run; do not commit that file.

Production repository mapping:

- Backend: `https://github.com/LexAgent/Backend`, ECS path `/mnt/cpfs1/backend`
- Frontend: `https://github.com/LexAgent/Frontend`, ECS path `/mnt/cpfs1/frontend`
- Host-Agent: `https://github.com/LexAgent/Host-Agent`
- OSS bucket: `lexsystem-raw` in `oss-cn-beijing`
- RDS: PostgreSQL instance `pgm-2zeixqyn767o3x3y`

## 单直播间采集快速启动

推荐先使用专用骨架入口，默认按 `50s` 间隔采集 `3` 轮；每次截图前页面等待随机 `8~10s`：

```powershell
cd D:\initdemo
.\scripts\login-single-room.cmd douyin-002-edge
.\scripts\run-single-room.cmd "https://live.douyin.com/替换成直播间ID" douyin-002-edge room-001
```

输出目录为 `.\data\single-room\output`，报告为 `.\data\single-room\reports\single-room-report.md`。完整目录结构和干跑调试方式见 `docs/single-room-600x3-runbook.md`。

风控摸底阶段优先执行 `.\scripts\risk-probe-single.cmd`，详细步骤见 `docs/risk-control/low-frequency-single-room-probe.md`。如果 PowerShell 出现 `>>`，先按 `Ctrl+C` 退出续行状态，再重新粘贴单行命令。

单直播间低频摸底通过后，执行 `.\scripts\risk-probe-matrix.cmd` 进入同账号多直播间矩阵摸底。默认频率为 `300,180,120,60,30,20,10` 秒，默认 `wait_seconds=8`。

可以通过 `MULTI_ROOM_PAUSE_STOP_REASONS` 手动切换哪些异常会触发“暂停整个任务 + ntfy 提醒”。默认值是 `login_required,blocked_or_verification,abnormal_page`；如果想让“服务器开小差了”或直播已结束也暂停并通知，把 `server_error` 或 `live_ended` 加进去；如果只想记录不暂停，设为 `none`。

## 约束

- `.env`、Cookie、账号 profile、截图产物和本地运行数据不得提交。
- 所有业务时间使用 `Asia/Shanghai` 时区感知时间。
- Patchright `page` 不跨线程传递。
- 不在 `page.on("response", ...)` 回调中调用 `response.body()`。
- 对登录失效、验证或限制访问只做记录、冷却和飞书告警，不做自动绕过。
