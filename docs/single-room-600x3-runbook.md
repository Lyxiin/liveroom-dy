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

When a verification page, login-required page, or abnormal risk-control page appears, the scheduler pauses every room, records pause details in JSON/report, and sends an ntfy notification for manual review. It does not solve or bypass verification. If a room shows "直播已结束" or "服务器开小差了", the scheduler records that capture as a failure and continues with the next room/round.

## 异常处理

- 如果截图显示“服务器开小差了”或直播已结束，本轮会记录为可跳过失败并继续后续直播间/轮次；如果出现扫码登录、验证码、安全验证等风控页面，则暂停整个任务并触发 ntfy 提醒。
- 如果 PowerShell 出现 `>>`，按 `Ctrl+C` 退出续行状态，再重新粘贴单行命令。
- 如果真实运行中浏览器无法打开，先执行干跑命令确认项目骨架，再检查 Patchright、Edge 和账号 profile。
