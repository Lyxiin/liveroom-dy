# 抖音直播间多维风控摸底设计 Spec

> 状态：Draft，等待人工 review 后再进入实施计划。

## 1. 背景与目标

当前项目已经完成单直播间低频风控摸底：同一账号、同一直播间、3 轮采集、每轮间隔 600 秒，真实运行结果为 3 次成功、0 次失败。下一阶段需要在不做验证码破解、风控绕过或对抗式规避的前提下，进一步摸清稳定采集边界。

本 spec 的目标是新增一套“多维递进风控摸底”流程，用来判断当前账号与采集方式在更接近生产的场景下是否稳定，并输出可执行结论：

- 推荐生产采集间隔。
- 是否允许进入小规模 CSV 批量采集。
- 哪个维度触发风险或失败。
- 失败现场截图与 JSON 路径。
- 账号是否需要冷却或人工复核。

## 2. 非目标

本阶段不做以下事情：

- 不做验证码自动识别、自动破解、自动绕过、自动换 IP 或任何对抗式规避。
- 不做高并发压力测试，不模拟异常流量放大。
- 不做全量 500 直播间批量采集。
- 不引入新账号池策略；本阶段仍以已登录的单个账号 profile 为主。
- 不把“截图成功”直接等同于“内容有效”，需要保留人工检查入口。

## 3. 总体方案

采用 B 方案：中等强度、多维递进、带硬停止条件。

测试矩阵分为三个维度：

1. 频率递进：同账号、同直播间，从 `600s -> 300s -> 180s -> 120s` 逐级降低间隔。
2. 同账号多直播间：同一账号依次采集 2-3 个正在直播的 URL，用于观察账号在切换直播间时是否出现限制。
3. 同直播间跨时段：同一直播间在不同时间段重新执行一组摸底，用于观察账号状态是否随时间累积变差。

系统以“阶段性放行”为原则：只有上一维度稳定通过，才进入下一维度；任一维度触发硬停止条件时，停止该维度后续测试，并把结果写入增强版风控摸底报告。

## 4. 测试矩阵

### 4.1 频率递进

输入：

- `account_id`：已登录账号 profile，例如 `douyin-002-edge`。
- `primary_room_id`：主直播间本地 ID，例如 `room-001`。
- `primary_url`：正在直播的抖音直播间 URL。
- `intervals`：默认 `[600, 300, 180, 120]`。
- `rounds_per_interval`：默认 `3`。
- `wait_seconds`：默认 `10`。

执行方式：

- 每个间隔单独跑 3 轮。
- 每个间隔完成后生成该间隔的汇总。
- 只有该间隔 3 轮均成功，且无异常页面，才进入下一个更短间隔。

判定：

- 如果 `120s` 仍稳定通过，推荐生产间隔不低于 `120s`，但小规模批量阶段默认仍建议从 `180s` 或更保守值开始。
- 如果某个间隔失败，推荐生产间隔回退到上一个稳定间隔；如果 `600s` 失败，禁止进入批量。

### 4.2 同账号多直播间

输入：

- 同一 `account_id`。
- 2-3 个正在直播的 URL。
- 每个 URL 有独立的 `room_id`。
- `interval_seconds` 使用频率递进阶段得出的推荐值；如果推荐值低于 `180s`，本维度默认使用 `180s`。

执行方式：

- 使用同一账号 profile。
- 按 CSV 顺序依次采集多个直播间。
- 每个直播间默认采集 2 轮。
- 直播间之间不并发，不同时打开多个页面。

判定：

- 所有直播间都能截图和写 JSON，且无验证页、登录失效、异常跳转，视为通过。
- 如果只有某个 URL 失败，报告中标记为“直播间级异常”，不直接判定账号不可用。
- 如果多个 URL 连续失败或出现验证/限制，标记为“账号级风险”，账号进入冷却。

### 4.3 同直播间跨时段

输入：

- 同一 `account_id`。
- 同一 `primary_room_id` 和 `primary_url`。
- 两个或更多手动触发的时间点。
- 每次执行默认 2 轮，间隔使用上一阶段推荐值。

执行方式：

- 工具不主动创建定时任务，先提供可手动重复执行的命令。
- 每次执行把 `probe_run_id`、开始时间、结束时间写入报告。
- 报告保留多次运行结果，不覆盖上一时段结论。

判定：

- 多个时段均成功，说明账号状态未在短期内明显劣化。
- 如果后续时段开始失败，报告中标记“疑似状态累积风险”，建议账号冷却并人工复核登录状态。

## 5. 硬停止条件

任一维度出现以下情况，应立即停止该维度后续测试：

- 登录失效，需要重新扫码或重新确认登录。
- 出现验证码、安全验证、访问限制、异常风控提示页。
- 页面跳转到非目标直播间、登录页、精选页、错误页或空白页。
- 连续 2 次采集失败。
- 当前维度成功率低于 90%。
- 截图文件或元数据 JSON 未落盘。
- 截图成功但人工检查确认画面不是直播间内容。

停止后不自动尝试绕过，不自动提升频率，不自动切换账号。系统只记录现场、建议冷却或人工复核。

## 6. 输入文件

新增一个多直播间摸底 CSV，建议命名为 `risk-probe-rooms.example.csv`：

```csv
room_id,url,role,enabled,notes
room-001,https://live.douyin.com/example-primary,primary,true,主摸底直播间
room-002,https://live.douyin.com/example-secondary,secondary,true,同账号切换测试
room-003,https://live.douyin.com/example-third,secondary,true,同账号切换测试
```

字段说明：

- `room_id`：本地记录 ID。
- `url`：正在直播的直播间 URL。
- `role`：`primary` 或 `secondary`。频率递进和跨时段使用 `primary`；多直播间维度使用所有 enabled 记录。
- `enabled`：是否参与本次摸底。
- `notes`：人工备注。

约束：

- 必须且只能有一个 `primary`。
- 至少有一个 enabled 直播间。
- 多直播间维度建议 2-3 个直播间，不建议超过 3 个。

## 7. 命令形态

推荐新增脚本：

```powershell
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge
```

该脚本内部调用一个新的 CLI 子命令，例如：

```powershell
python -m douyin_capture.cli risk-probe-matrix --rooms-csv .\risk-probe-rooms.csv --account-id douyin-002-edge --profile-root .\data\profiles --output-dir .\data\output --report-path .\docs\risk-control\douyin-risk-control-matrix-report.md --intervals 600,300,180,120 --rounds-per-interval 3 --multi-room-rounds 2 --wait-seconds 10 --browser-channel msedge
```

同时支持干跑验证：

```powershell
$env:DOUYIN_CAPTURE_DRY_RUN = "1"
.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.example.csv douyin-002-edge
Remove-Item Env:\DOUYIN_CAPTURE_DRY_RUN
```

干跑只验证命令、CSV、报告和本地落盘链路，不代表真实风控结论。

## 8. 数据与报告

增强版报告路径：

```text
docs/risk-control/douyin-risk-control-matrix-report.md
```

报告内容包括：

- 摸底运行 ID、账号、开始时间、结束时间。
- 输入直播间列表。
- 频率递进结果：每个间隔的轮数、成功数、失败数、停止原因。
- 多直播间结果：每个直播间的轮数、成功数、失败数、截图路径、JSON 路径。
- 跨时段结果：每次手动执行的时段、结论、与上一时段对比。
- 风险分类：`none`、`room_level`、`account_level`、`login_required`、`manual_review_required`。
- 推荐生产间隔。
- 是否允许进入小规模 CSV 批量采集。
- 账号处理建议：继续使用、冷却、人工复核、暂停使用。

每条采集仍沿用现有截图和元数据结构，继续写入：

```text
data/output/douyin/live/yyyy/mm/dd/{room_id}/...
```

## 9. 结果判定

允许进入小规模 CSV 批量的最低条件：

- 频率递进至少通过 `300s`。
- 同账号多直播间维度全部通过。
- 无登录失效、验证页、访问限制或异常跳转。
- 所有成功记录均有 PNG 和 JSON。
- 人工抽查截图确认内容为直播间页面。

推荐策略：

- 如果通过 `120s`：报告可推荐生产间隔 `180s` 起步，后续灰度再评估是否降到 `120s`。
- 如果通过 `180s` 但未通过 `120s`：报告推荐 `300s` 或 `180s`，默认取更保守的 `300s`。
- 如果通过 `300s` 但未通过 `180s`：报告推荐 `600s`。
- 如果 `600s` 失败：禁止进入批量，账号冷却并人工复核。

## 10. 错误处理

错误记录沿用 `BatchCaptureFailure` 思路，但多维摸底报告需要补充上下文：

- `phase`：`interval_ramp`、`multi_room`、`cross_time`。
- `interval_seconds`：当前间隔。
- `round_index`：当前轮次。
- `room_id` 和 `url`。
- `error_code` 和 `error_message`。
- `screenshot_path`：如果失败前能截图，记录现场截图路径。
- `stop_reason`：触发硬停止时的原因。

对浏览器启动失败、Patchright 不可用、CSV 不合法这类本地配置问题，命令直接返回非 0，并不写“真实风控失败”结论。

## 11. 测试策略

需要新增自动化测试：

- CSV 解析：校验 `primary` 唯一、enabled 过滤、字段缺失报错。
- 频率递进：通过 fake browser 验证间隔顺序、轮数、上一个间隔失败后不再压低频率。
- 多直播间：验证同账号依次采集多个 URL，不并发。
- 硬停止：连续 2 次失败、成功率低于 90%、异常分类时停止当前维度。
- 报告生成：验证报告包含推荐生产间隔、是否进入批量、失败上下文。
- CLI 干跑：验证 `risk-probe-matrix --dry-run` 能从仓库根目录执行并生成报告。
- `.cmd` 脚本：验证参数缺失时返回用法，`DOUYIN_CAPTURE_DRY_RUN=1` 时透传干跑。

真实抖音页面测试仍由人工执行，不纳入自动化测试。

## 12. 验收标准

实现完成后，需要满足：

- 可以通过 `.\scripts\risk-probe-matrix.cmd .\risk-probe-rooms.csv douyin-002-edge` 执行。
- 命令有清晰进度输出，能看出当前维度、间隔、直播间和轮次。
- 出现硬停止条件时，不继续压测该维度。
- 报告能给出明确的生产频率建议和是否允许进入小规模批量。
- 全量单元测试通过。
- 不提交 `.env`、账号 profile、截图产物、真实运行数据。

## 13. 实施顺序

建议按以下顺序实现：

1. 新增多维摸底 CSV 解析和模型。
2. 新增矩阵执行器，先支持 dry-run 和 fake browser 测试。
3. 接入现有 `capture_single_url`。
4. 新增报告生成器。
5. 新增 CLI 子命令和 `.cmd` 脚本。
6. 更新 README 与风控流程文档。
7. 运行 dry-run、单元测试和一次人工真实摸底。
