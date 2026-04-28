# 低频单直播间风控摸底流程

## 适用阶段

本流程用于单直播间截图和 JSON 已经跑通之后，进入小规模批量采集之前的风控摸底。当前阶段只跑单个直播间，不执行 `capture-csv`。

## 前置条件

- 已通过 `login-profile` 完成账号登录。
- 已确认账号 profile 目录存在，例如 `.\data\profiles\douyin-002-edge`。
- 目标直播间必须正在直播；如果直播已结束，请更换正在直播的 URL 后再执行摸底。

## 推荐执行方式

在 PowerShell 中执行一行：

```powershell
.\scripts\risk-probe-single.cmd "https://live.douyin.com/732146168843" room-001 douyin-002-edge 3 600 10
```

参数含义：

- 第 1 个参数：直播间 URL。
- 第 2 个参数：本地记录用的 `room_id`。
- 第 3 个参数：登录 profile 对应的 `account_id`。
- 第 4 个参数：摸底轮数，默认建议 `3`。
- 第 5 个参数：轮次间隔秒数，默认建议 `600`。
- 第 6 个参数：页面打开后截图前等待秒数，默认建议 `10`。

该命令会输出进度，例如：

```text
risk-probe round 1/3 started room_id=room-001
risk-probe round 1/3 success room_id=room-001
risk-probe waiting 600 seconds before round 2/3
```

3 轮会有两次 600 秒等待，总耗时约 20 分钟，属于预期行为。

## PowerShell 出现 `>>` 时

如果终端左侧出现 `>>`，说明 PowerShell 认为命令还没输入完，Python 程序并没有启动。常见原因是粘贴时多了未闭合的引号、行尾反引号，或半截换行。

处理方式：

1. 按 `Ctrl+C` 退出 `>>` 续行状态。
2. 重新执行上面的 `.cmd` 一行命令。
3. 不要把命令拆成多行粘贴。

## 直播已结束时

直播结束不是 `>>` 的原因。直播结束时应先按 `Ctrl+C` 停止当前输入或运行中的摸底，再替换为正在直播的 URL 重新执行：

```powershell
.\scripts\risk-probe-single.cmd "新的直播间URL" room-001 douyin-002-edge 3 600 10
```

## 异常页时

如果截图显示“服务器开小差了”，不要把本轮当作有效风控通过。先确认 URL 和直播状态：

1. 手动打开该直播间 URL。
2. 如果页面仍然异常或直播已结束，替换为新的正在直播 URL。
3. 如果手动打开正常，再重新执行本流程。

系统会把“服务器开小差了”“直播已结束”“扫码登录”等页面识别为无效截图，不写成功 JSON。

## 输出位置

- 截图和元数据 JSON：`.\data\output`
- 风控摸底报告：`.\docs\risk-control\douyin-risk-control-probe-report.md`

只有报告中 3 轮均成功，且人工检查截图没有登录失效、验证页、访问限制或异常页面，才进入下一阶段。

## 下一阶段

低频单直播间摸底通过后，进入同账号多直播间矩阵摸底：

```powershell
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge
```

矩阵摸底默认从多个直播间开始，频率按 `300,180,120,60,30,20,10` 秒递进，默认 `wait_seconds=8`。详细报告写入 `.\docs\risk-control\douyin-risk-control-matrix-report.md`。
