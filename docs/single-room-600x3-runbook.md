# 单直播间递进采集骨架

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

- 轮次间隔递进：`600s -> 500s -> 400s -> 300s`
- 每个间隔采集轮数：`3`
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

## 异常处理

- 如果截图显示“服务器开小差了”、直播已结束或扫码登录页，本轮不会写成功 JSON。
- 如果 PowerShell 出现 `>>`，按 `Ctrl+C` 退出续行状态，再重新粘贴单行命令。
- 如果真实运行中浏览器无法打开，先执行干跑命令确认项目骨架，再检查 Patchright、Edge 和账号 profile。
