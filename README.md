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
python -m douyin_capture.cli capture-csv --rooms-csv .\rooms.csv --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output --wait-seconds 10 --browser-channel msedge
python -m douyin_capture.cli capture-csv --dry-run --rooms-csv .\rooms.example.csv --account-id account-1 --profile-root .\data\profiles --output-dir .\data\output
```

## 约束

- `.env`、Cookie、账号 profile、截图产物和本地运行数据不得提交。
- 所有业务时间使用 `Asia/Shanghai` 时区感知时间。
- Patchright `page` 不跨线程传递。
- 不在 `page.on("response", ...)` 回调中调用 `response.body()`。
- 对登录失效、验证或限制访问只做记录、冷却和飞书告警，不做自动绕过。
