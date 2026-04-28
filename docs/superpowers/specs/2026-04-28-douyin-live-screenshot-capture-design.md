# 抖音直播间定期截图采集系统 V1.0 设计 Spec

> 状态：Draft，等待人工 review 后再进入实施计划。

## 1. 背景与目标

根据源文档 `D:\lyx\抖音直播间定期截图采集系统（V1.0）.docx`，本项目要完成一套脚本系统：使用 Patchright 登录抖音小号，按直播间清单定期巡回截图，将截图文件与采集元数据分别写入 OSS 与 PostgreSQL，供后续侵权取证使用。

V1 的目标不是建设完整爬虫平台，而是在 7 天节奏内交付一个可灰度运行的、可观测的、可扩展的单机采集系统。系统需要支持从单直播间截图原型逐步演进到 500 个直播间清单批量采集，并以日均 2000-5000 条截图记录作为容量目标。

## 2. 非目标

V1 不做以下事情：

- 不做验证码自动破解、风控绕过、账号批量注册或任何对抗式规避能力。
- 不做抖音接口逆向、私有 API 抓取、视频流下载、评论/私信采集。
- 不做多机器分布式调度；后续如果单机容量不够，再升级到队列和 worker 集群。
- 不做完整后台管理系统；V1 的操作入口以 CLI、配置文件、CSV 清单、数据库记录和 Grafana 看板为主。

## 3. 关键默认决策

这些是当前 spec 的默认选择，review 时可调整：

- 技术栈：Python 3.11+、Patchright、PostgreSQL、阿里云 OSS SDK、APScheduler、Grafana。
- 调度形态：单机常驻调度进程，按直播间的 `interval_seconds` 巡回产生采集任务。
- 并发模型：一个账号对应一个独立浏览器持久化目录；多账号并发使用多进程；单个 Patchright `page` 不跨线程或跨进程传递。
- 截图类型：默认采集直播间可视区域截图，固定 viewport 为 `1280x720`，输出 PNG。
- 存储路径：OSS key 使用 `douyin/live/yyyy/mm/dd/{room_id}/{captured_at}_{record_id}.png`。
- 验收阈值：对有效且可访问的直播间，端到端截图成功率默认不低于 90%；成功截图的元数据入库完整率为 100%。
- 告警方式：低成功率、连续登录失效、OSS/PG 写入失败通过飞书机器人 webhook 告警；webhook 地址从 `.env` 读取。

## 4. 方案比较

### 方案 A：CLI + 单机调度 + 模块化采集 worker（推荐）

该方案按源文档的 7 天任务节奏推进：先完成单 URL 本地截图，再支持 CSV 批量采集，随后接入 PostgreSQL、OSS、调度、监控和告警。它的复杂度最低，最适合 V1 快速验证，也便于把风控摸底结果反哺到采集间隔、账号冷却和失败分类。

代价是横向扩展能力有限。如果后续日采集量明显超过单机承载，需要引入任务队列和分布式 worker。

### 方案 B：从第一天引入任务队列和分布式 worker

该方案使用 Redis/RabbitMQ/Celery 或同类队列，把调度、执行、重试、监控拆开。它更适合高并发与多机器运行，但会显著增加环境、部署、排障和测试成本，不适合当前 7 天 V1 的交付节奏。

### 方案 C：购买或套用通用浏览器自动化平台

该方案可以减少部分调度和浏览器管理代码，但对 Patchright 技术约束、账号目录隔离、截图证据链和本项目的数据模型适配不一定充分。V1 不推荐作为主路线，可作为后续替代执行层的评估项。

## 5. V1 范围

V1 交付以下能力：

- 登录态管理：使用 `launch_persistent_context(user_data_dir=profile_path)`，一账号一目录，账号信息和 Cookie 不进入代码仓库。
- 单直播间截图：给定直播间 URL，打开页面、等待直播间可见、截图、生成元数据 JSON。
- 批量采集：读取 500 个直播间 CSV 清单，按优先级和间隔巡回采集。
- 本地落盘：在 PostgreSQL/OSS 接入前，截图和元数据可落到本地目录，便于原型验证。
- OSS 存储：截图上传到 OSS，记录 bucket、key、etag、sha256、文件大小。
- PostgreSQL 元数据：记录直播间、账号、任务、截图、状态、错误分类和采集时间。
- 调度：按 `interval_seconds` 循环调度，支持任务超时、有限重试和账号冷却。
- 监控看板：展示任务量、成功率、失败分类、账号状态、OSS/PG 写入失败数。
- 告警：成功率低于阈值、连续登录失效、存储写入异常时触发飞书机器人 webhook。
- 验收灰度：端到端连续 3 轮稳定达标后进入灰度运行。

## 6. 输入与配置

### 6.1 CSV 直播间清单

CSV 默认字段：

```csv
room_id,url,priority,interval_seconds,enabled,account_group,notes
```

字段约束：

- `room_id`：业务侧直播间唯一标识；如果没有稳定 ID，先使用可读 slug 或 URL hash。
- `url`：抖音直播间 URL，必须非空。
- `priority`：整数，数值越小优先级越高，默认 `100`。
- `interval_seconds`：采集间隔，默认 `1800`，最小值由风控摸底报告确定；在报告产出前 V1 默认不低于 `600`。
- `enabled`：`true` 或 `false`。
- `account_group`：账号分组，可为空；为空时由调度器按可用账号轮询。
- `notes`：人工备注，不参与调度逻辑。

### 6.2 `.env` 配置

敏感配置全部通过 `.env` 或部署环境变量注入，并由 `.gitignore` 覆盖：

```dotenv
DATABASE_URL=postgresql://capture_user:change-me@localhost:5432/douyin_capture
OSS_ENDPOINT=https://oss-cn-hangzhou.aliyuncs.com
OSS_BUCKET=douyin-capture-screenshots
OSS_ACCESS_KEY_ID=change-me-access-key-id
OSS_ACCESS_KEY_SECRET=change-me-access-key-secret
FEISHU_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/change-me
CAPTURE_OUTPUT_DIR=./data/output
BROWSER_PROFILE_ROOT=./data/profiles
TZ=Asia/Shanghai
```

系统不得把账号、Cookie、数据库连接串、OSS 密钥输出到日志或提交到仓库。

## 7. 架构设计

### 7.1 模块边界

系统拆成以下模块：

- `config`：读取 `.env`、默认值、路径、阈值和运行模式。
- `room_list`：解析 CSV、校验字段、过滤禁用直播间、生成采集计划输入。
- `accounts`：管理账号 profile 目录、账号状态、登录有效性、冷却时间。
- `browser_worker`：封装 Patchright 浏览器上下文、页面打开、等待、截图。
- `capture`：编排单次采集，产出截图文件和标准化元数据。
- `storage`：提供本地文件、OSS、PostgreSQL 三类存储适配器。
- `scheduler`：生成周期任务、分配账号、控制并发、处理重试。
- `monitoring`：输出指标、写入运行日志、生成 Grafana 所需数据。
- `alerting`：根据成功率、连续失败、账号状态和存储错误触发飞书机器人告警。

### 7.2 数据流

1. 调度器读取 CSV 清单和账号状态。
2. 调度器按优先级、采集间隔、账号可用性生成待采集任务。
3. worker 使用对应账号的持久化浏览器上下文打开直播间 URL。
4. 页面完成基础加载后，worker 截取可视区域 PNG。
5. capture 模块生成元数据，包含时间、URL、账号、截图 hash、页面标题、状态和错误分类。
6. 本地模式下，截图和 JSON 写入本地目录。
7. 生产模式下，截图上传 OSS，元数据写入 PostgreSQL。
8. monitoring 聚合任务成功率、失败原因、账号健康度。
9. alerting 在阈值触发时发送飞书机器人 webhook。

### 7.3 时间规范

所有业务时间字段必须使用：

```python
datetime.now(tz=ZoneInfo("Asia/Shanghai"))
```

禁止使用 `datetime.utcnow()`。数据库字段使用 `timestamptz`，写入时统一携带 Asia/Shanghai 对应的时区感知时间。

## 8. PostgreSQL 数据模型

### 8.1 `live_rooms`

存储直播间清单。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | bigserial primary key | 内部主键 |
| room_id | text unique not null | 业务直播间 ID |
| url | text not null | 直播间 URL |
| priority | integer not null default 100 | 调度优先级 |
| interval_seconds | integer not null default 1800 | 采集间隔 |
| enabled | boolean not null default true | 是否启用 |
| account_group | text | 指定账号分组 |
| notes | text | 备注 |
| created_at | timestamptz not null | 创建时间 |
| updated_at | timestamptz not null | 更新时间 |

### 8.2 `account_profiles`

存储账号运行状态，不存储密码或 Cookie 明文。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | text primary key | 账号 ID 或内部代号 |
| display_name | text | 展示名 |
| user_data_dir | text not null | Patchright 持久化目录 |
| account_group | text | 账号分组 |
| status | text not null | `available`、`login_required`、`cooling_down`、`disabled` |
| last_login_at | timestamptz | 最近确认登录时间 |
| cool_down_until | timestamptz | 冷却结束时间 |
| notes | text | 备注 |
| created_at | timestamptz not null | 创建时间 |
| updated_at | timestamptz not null | 更新时间 |

### 8.3 `capture_jobs`

记录调度批次。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid primary key | 任务批次 ID |
| scheduled_for | timestamptz not null | 计划执行时间 |
| started_at | timestamptz | 开始时间 |
| finished_at | timestamptz | 结束时间 |
| status | text not null | `pending`、`running`、`success`、`partial_failed`、`failed` |
| total_count | integer not null default 0 | 总任务数 |
| success_count | integer not null default 0 | 成功数 |
| failure_count | integer not null default 0 | 失败数 |
| created_at | timestamptz not null | 创建时间 |

### 8.4 `capture_records`

记录每次直播间截图结果。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | uuid primary key | 采集记录 ID |
| job_id | uuid references capture_jobs(id) | 所属任务 |
| room_id | text references live_rooms(room_id) | 直播间 ID |
| account_id | text references account_profiles(id) | 使用账号 |
| captured_at | timestamptz not null | 截图时间 |
| status | text not null | 见失败分类 |
| source_url | text not null | 输入 URL |
| final_url | text | 跳转后的 URL |
| page_title | text | 页面标题 |
| viewport_width | integer not null | 截图宽度 |
| viewport_height | integer not null | 截图高度 |
| oss_bucket | text | OSS bucket |
| oss_key | text | OSS key |
| local_path | text | 本地路径 |
| screenshot_sha256 | text | 文件 hash |
| screenshot_bytes | bigint | 文件大小 |
| error_code | text | 错误码 |
| error_message | text | 脱敏错误信息 |
| metadata_json | jsonb not null default '{}'::jsonb | 扩展元数据 |
| created_at | timestamptz not null | 创建时间 |

## 9. 失败分类与处理策略

标准状态：

- `success`：截图和元数据均落库成功。
- `offline`：页面可访问，但直播间未开播或不可截图。
- `login_required`：账号登录态失效，需要人工重新登录。
- `navigation_timeout`：页面打开或核心元素等待超时。
- `screenshot_failed`：页面可访问但截图失败。
- `storage_failed`：截图成功，但 OSS 或 PostgreSQL 写入失败。
- `blocked_or_verification`：页面出现验证、限制访问或异常风控提示；系统只记录状态并告警，不做自动绕过。
- `invalid_url`：URL 缺失、格式错误或无法识别。

重试策略：

- `navigation_timeout`、`screenshot_failed`：同账号最多重试 1 次，再换账号重试 1 次。
- `storage_failed`：不重复截图，保留本地文件后重试上传或入库。
- `login_required`、`blocked_or_verification`：账号进入不可用或冷却状态，并触发告警。
- `invalid_url`：不重试，等待清单修正。

## 10. 风控摸底产出

源文档要求 Day 2-3 产出《风控摸底报告》。报告至少固定以下参数：

- 单账号建议最小截图间隔。
- 单账号每日建议最大采集次数。
- 同账号连续失败多少次后进入冷却。
- `blocked_or_verification` 出现后的人工处理流程。
- 账号 profile 目录备份和恢复策略。
- 不同直播间优先级的采集节奏建议。

在报告完成前，系统采用保守默认值：单账号并发为 1，单直播间间隔不低于 600 秒，账号连续 3 次登录或验证异常后进入冷却并告警。

## 11. 监控与告警

### 11.1 看板指标

Grafana 默认展示：

- 最近 1 小时、24 小时采集总数。
- 最近 1 小时、24 小时截图成功率。
- 失败分类占比。
- 各账号状态和最近一次成功时间。
- OSS 上传失败数、PostgreSQL 写入失败数。
- 每个直播间最近一次截图时间。

### 11.2 告警规则

默认告警规则：

- 最近 30 分钟有效直播间截图成功率低于 90%。
- 任一账号连续 3 次 `login_required` 或 `blocked_or_verification`。
- OSS 上传连续失败 3 次。
- PostgreSQL 写入连续失败 3 次。
- 调度进程 10 分钟没有产生心跳。

## 12. 安全与合规约束

- `.env`、账号 profile、Cookie、截图产物、本地元数据输出目录必须被 `.gitignore` 覆盖。
- 日志必须脱敏，不输出 Cookie、账号密码、数据库连接串、OSS 密钥。
- 系统仅执行人工提供的直播间清单，不自动扩展抓取目标。
- 对平台验证、登录失效、限制访问等状态只做记录、冷却和告警，不做自动绕过。
- 用于取证的截图需要保留采集时间、URL、账号代号、sha256 和 OSS key，便于后续核验。

## 13. 开发里程碑

### Day 1：环境与 Git 协作

产出：

- Python、Patchright、PostgreSQL 客户端、OSS SDK 开发环境就绪。
- 初始化仓库结构、`.gitignore`、`.env.example`、README。
- 完成一次 PR 练手合入。

### Day 2-3：单脚本截图原型

产出：

- 给定一个直播间 URL，本地输出 PNG 截图。
- 同步输出元数据 JSON。
- 验证登录态持久化目录可复用。
- 遵守 Patchright `response.body()` 禁用约束。

### Day 2-3：风控摸底

产出：

- 《风控摸底报告》。
- 采集节奏默认参数。
- 账号冷却和人工处理策略。

### Day 4：批量采集

产出：

- 读取 500 个直播间 CSV。
- 批量任务跑通，产物仍落本地。
- 输出批次级统计：总数、成功数、失败数、失败分类。

### Day 5：PostgreSQL + OSS

产出：

- 建表 SQL 提交评审。
- 截图上传 OSS。
- 元数据写入 PostgreSQL。
- 支持 `storage_failed` 的本地保底记录。

### Day 6：调度 + 监控 + 告警

产出：

- 周期调度进程运行。
- Grafana 成功率看板可用。
- 低成功率、登录失效、存储失败告警生效。

### Day 7：联调验收 + 灰度

产出：

- 端到端连续 3 轮达标。
- 灰度运行清单、账号清单、风险处理 SOP 就绪。

## 14. 验收标准

V1 验收通过需要满足：

- 单直播间 URL 可输出可打开的 PNG 截图和完整元数据 JSON。
- 500 个直播间 CSV 清单可以完成一轮批量采集。
- 生产模式下，成功截图存在于 OSS，元数据存在于 PostgreSQL。
- `capture_records` 中每条成功记录都包含 `captured_at`、`room_id`、`account_id`、`source_url`、`oss_key` 或 `local_path`、`screenshot_sha256`。
- 端到端连续 3 轮，对有效且可访问直播间的截图成功率不低于 90%。
- 低成功率、账号登录失效、OSS/PG 连续失败可以触发告警。
- 所有时间字段使用 Asia/Shanghai 时区感知时间。
- 仓库不包含 `.env`、Cookie、账号密码、profile 目录、截图产物或数据库连接串。

## 15. 测试策略

### 15.1 单元测试

覆盖：

- CSV 解析和字段默认值。
- `interval_seconds` 最小值校验。
- Asia/Shanghai 时间生成。
- OSS key 生成。
- 失败分类映射。
- 元数据 JSON 结构。
- 敏感信息脱敏。

### 15.2 集成测试

覆盖：

- 本地存储模式写入截图和 JSON。
- OSS adapter 使用 mock 客户端验证上传参数。
- PostgreSQL adapter 使用测试库或容器验证建表 SQL 和插入逻辑。
- scheduler 在模拟账号和直播间清单下生成正确任务。

### 15.3 手工验收

覆盖：

- 使用测试账号人工完成登录态初始化。
- 对 1 个直播间完成单次截图。
- 对小规模 CSV 完成一轮批量采集。
- 对 500 个直播间完成一轮批量采集。
- 验证 Grafana 看板数据和飞书机器人 webhook 告警。

## 16. 已确认决策

以下默认决策已经按 review 反馈确认：

- 是否确认使用 Python + Patchright 作为 V1 技术栈。
- OSS 是否确认为阿里云 OSS；如果不是，需要替换 SDK 和配置字段。
- 截图尺寸是否使用 `1280x720` 可视区域截图，还是需要全页截图或其他尺寸。
- 有效直播间截图成功率验收阈值是否使用 90%。
- 调度是否先采用单机 APScheduler，而不是第一版就引入 Redis/Celery。
- 看板是否接受 Grafana 方案，还是需要单独开发页面。
- 告警 webhook 目标为飞书机器人。
