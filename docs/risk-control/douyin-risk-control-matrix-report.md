# 抖音直播间多维风控摸底报告

> 状态：待执行 `risk-probe-matrix` 后更新。此文件由矩阵摸底命令生成或覆盖。

## 执行原则

- 从同账号多直播间开始，不再重复同账号同直播间低频摸底。
- 默认间隔递进：`300,180,120,60,30,20,10` 秒。
- 默认页面等待：`wait_seconds=8`。
- 不做验证码破解、风控绕过、自动换 IP 或对抗式规避。
- 出现登录失效、验证页、访问限制、异常跳转或连续失败时停止继续压测。
- 截图内容出现“服务器开小差了”“直播已结束”“扫码登录”等异常页时，不视为频率通过。

## 推荐命令

```powershell
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge
```

干跑验证命令：

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN = "1"
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.example.csv douyin-002-edge 1
Remove-Item Env:\DOUYIN_CAPTURE_DRY_RUN
```

如果要临时缩短干跑间隔集合，用 Python CLI：

```powershell
python -m douyin_capture.cli risk-probe-matrix --dry-run --rooms-csv .\risk-probe-rooms.example.csv --account-id douyin-002-edge --output-dir .\data\output --report-path .\docs\risk-control\douyin-risk-control-matrix-report.md --intervals 300,180 --rounds-per-room-per-interval 1
```

## 输入 CSV

复制 `risk-probe-rooms.example.csv` 的格式，准备至少 2 个正在直播的 URL：

```csv
room_id,url,role,enabled,notes
room-001,https://live.douyin.com/example-first,primary,true,replace with a live room URL
room-002,https://live.douyin.com/example-second,secondary,true,replace with a live room URL
```

## 异常页处理

如果第一次采集截图显示“服务器开小差了”，先按 URL 或直播间状态异常处理，不继续向 `180s/120s/60s` 降频。

1. 按 `Ctrl+C` 停止当前运行。
2. 手动打开该 URL，确认直播间仍在直播且不是平台异常页。
3. 如果该直播已结束或重复出现异常页，在 `risk-probe-rooms.csv` 中替换 URL，或把该行 `enabled` 改为 `false`。
4. 至少保留 2 个正在直播的 `enabled=true` URL 后，重新执行推荐命令。

系统会把这类结果记录为 `stop_reason=abnormal_page`，并在失败记录里保留现场截图路径。

## 进入下一阶段条件

- 同账号多直播间频率递进至少通过 `180s`。
- 无登录失效、验证页、访问限制或异常跳转。
- 所有成功记录均有 PNG 和 JSON。
- 人工抽查截图确认内容为直播间页面。
