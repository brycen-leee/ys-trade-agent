# 架构说明（yslg v3.2 · 外贸获客工作台）

一句话：**一个确定性内核 + 三个薄适配器（CLI / MCP / HTTP 工作台）+ 一个调度器**。
状态、时间、门禁全部由内核计算与强制，LLM/Agent 只是发起调用并按 schema 拿结果的步骤函数。

## 1. 分层与依赖规则

```
src/yslg/
  config.py output.py util.py          # 路径/配置、stdout JSON、时间与归一化（纯标准库）
  contracts/  validate.py schema.py    # 轻量 JSON Schema 校验 + 门禁断言
  domain/                              # 纯规则（无 IO）：状态机投影、评分、lint、记录归一化、卡片投影
    rules.py constants               state_machine.py lifecycle 投影
    schedule.py                      sequences.json 时钟计算
    cards.py                         CardView 投影
    scoring.py lint.py records.py suppression.py
  knowledge/  loader.py resolve.py queries.py patches.py
  store/      jsonl.py                 # 文件锁 + 原子写（当前唯一存储后端）
  services/                            # 用例层 = 唯一写入口
    crm_core.py campaigns.py leads.py contacts.py review.py reply.py quote.py
    queries.py cards.py views.py export.py doctor.py
  scheduler.py                         # 周期 tick（只读投影，幂等）
  adapters/
    cli.py                             # argparse + 全部既有子命令 + card/tick/mcp/serve
    capture.py                         # 进程内调用 services：捕获 emit()/fail()
    render/card_md.py                  # Markdown 卡片渲染（CLI/MCP/页面共用）
    mcp_server.py                      # MCP stdio（工具 + 资源）
    http_api.py  web/templates/        # FastAPI API + Jinja2 页面 + SSE
```

依赖只朝内（`tests/test_layers.py` 守护）：`domain` 不导入 `store/services/adapters`；
`services` 不导入 `adapters`；只有 `services` 写库；CLI/MCP/HTTP 都是薄壳。

## 2. 卡片模型（CardView）

`domain.cards.build_card(lead, date, seq, recent_activities)` 从线索记录派生（不落库，单一事实源）：

| 字段 | 含义 |
|---|---|
| `lifecycle` | 生命周期：待筛选 / 已评估-入围 / 已评估-剔除 / 已挖联系人 / 信待审核 / 联系中 / 已回复 / 报价中 / 已成交 / 已放弃 / 暂停 |
| `status` | v3.1 状态枚举（保留用于 xlsx 模板与旧契约兼容） |
| `sequence_step` | 首封已发 / 跟进1 / 跟进2 / 跟进3（仅 已发送/跟进N 状态有值） |
| `touch_anchor` | 本轮首封日期（`thread_first_sent_date`，回退 `first_email_date`） |
| `followup_day` | 跟进第几天 = as_of − touch_anchor（天），不是模型数的 |
| `next_touch_at` | 下次触达日（= 既有 `next_action_date`，由 `domain.schedule.next_dates` 计算） |
| `overdue` / `overdue_days` | 到期未处理（非终态/非剔除且有 next_touch_at < as_of） |
| `schedule` | 每步 `{step, day, due, done}`，due = anchor + day |
| `contact` | 主联系人、邮箱、置信度、`outreach_ready`（由 email_status 派生） |
| 其它 | company/domain/website/country/campaign/owner、tier/grade/fit_score、hook、source_url、draft_hash、recent_activities、workbench_url |

**跟进时钟**：`knowledge/sequences.json` 配置 `followups[{step,day}]`（默认 跟进1=D+3 / 跟进2=D+7 / 跟进3=D+14）、`grace_days`（默认 3，宽限期后放弃 = D+17）、`reply_next_days`、`quote_next_days`。`followups[].step` 必须取自 status 枚举（跟进1/2/3…）。坏配置自动回退默认值。改配置即改时钟，不用改代码、不用改提示词。

**状态机投影**：`status` 仍是存储字段；`lifecycle` 与 `sequence_step` 由 `domain/state_machine.py` 投影（已发送/跟进1-3 → 联系中）。这样 v3.1 schema、`export-xlsx`、`template_to_v3_mapping.json` 零改动。

## 3. 三个适配器

### CLI（零依赖，保持 v3.1 契约）
- 全部原有子命令不变；`tools/yslg.py` 是薄壳（pack 布局兼容 `harness_workflow.py` / `install.py` / 旧测试）。
- 新增：`card <lead_id> [--date] [--format json|md]`、`tick [--date] [--format json|md]`、`crm today --format md`、`mcp`、`serve`。

### MCP stdio（zcode / Kimi Code / DeepSeek Harness）
- `yslg mcp`（mcp 2.x `MCPServer`）；工具薄包既有 services，所有门禁不绕过；卡片工具 text=Markdown 卡片、structuredContent=CardView，错误返回 `isError` JSON。
- 资源：`yslg://today`、`yslg://lead/{lead_id}`、`yslg://review/{lead_id}`。
- 详见 `docs/mcp-setup.md`。

### 本地工作台（FastAPI + Jinja2 + SSE + 调度器）
- `yslg serve [--host 127.0.0.1] [--port 8765] [--interval 60] [--no-scheduler]`（需 `serve` extra）。
- API：`/api/health /api/today /api/tick /api/leads/{id} /api/board /api/calendar /api/review-queue /api/review/{id} /api/campaigns /api/patches`；
  写操作：`POST /api/review/{id}/approve`、`POST /api/review/{id}/request-changes`、`POST /api/leads/{id}/status`、`POST /api/leads/{id}/reply` —— 全部走与 CLI/MCP 相同的 `services` 入口与门禁。
- 页面：今日队列 `/today`、线索卡 `/leads/{id}`（字段+序列+时间线+快捷动作）、审核 `/review`、`/review/{id}`、看板 `/board`、日历 `/calendar`、`/campaigns`、`/patches`、`/settings`。
- 实时刷新：`GET /events`（SSE）轮询 `data/*.jsonl` 与 `data/drafts` 的 mtime/数量，变化即 `event: refresh`；跨进程（CLI/MCP 写入）同样生效，无需共享内存。
- 安全边界：仅监听 `127.0.0.1`（单人本地工作台，未内置多用户鉴权）。
- 调度器：`serve` 内后台循环调用 `services.cards.tick`（只读、幂等），记录 `tick date=… due=… overdue=…`；到期/逾期状态本身是派生值，不写库。
- 深链：`serve` 设置 `YSLG_WORKBENCH_URL`；CLI/MCP 进程设置同一环境变量后卡片会带 `工作台：…/leads/{id}` 链接。

## 4. 存储策略（含 SQLite 的取舍）

当前保持 v3.1 的 **JSONL + 跨进程文件锁 + 原子替换 + 写前 schema 校验**：单人本地、数百到数千线索规模完全够用，且与既有测试、xlsx 导出、`data/README.md` 约定完全一致。

原计划 M2.5 的 SQLite(WAL) 升级**未在本次实施**（有意后置）：在引入它之前，先把 `store` 边界收口（目前读写分散在 `store/jsonl.py` + `services/crm_core.py` 的集合读写函数）。升级触发条件：线索/活动到万级导致全量读成为瓶颈，或出现多写者并发（例如多 daemon）。届时新增 `store/sqlite.py` 实现同一读写接口 + `jsonl→sqlite` 迁移器，JSONL 保留为导出格式，services/CLI/MCP/页面不需要改。

## 5. 门禁清单（与 v3.1 等价，全部在内核）

- `submit-review` / `status --to 信待审核`：review_gate（website/overview/email lint/contact 可发/90 天/30 天同文/suppression）。
- `approve-email`：draft_hash 必须等于 `active_draft_hash`；`status --to 已发送` 必须有对应 `email_approved` 凭据。
- `decide-quote` / `status --to 报价中`：正数报价金额凭据（确认点③）。
- `add-contact` / `today`：`outreach_eligible` 由 email_status + 90 天 + suppression 强制重算。
- `add-lead` / `add-campaign` / `kb propose/approve/apply-patches`：schema 校验、矩阵自检、批准后才动知识库。

## 6. 仓库组织：Prompt 层与代码同仓，以及拆分路径

**为什么同仓**：v3.1 的设计单位就是一个"技能包（pack）"——`pack-manifest.json` 的 `entry_tool` 指向 `tools/yslg.py`，`install.py` 把 `skills/` 拷到各 Agent 技能目录并把 `{{PACK_ROOT}}` 替换回本包根，`workflows/harness_workflow.py` 按 `tools/yslg.py` 寻址，`knowledge/` 与 `schemas/` 也按包根相对定位（`config.py` 向上找含 `knowledge/`+`schemas/` 的目录）。因此 prompt 说明书、确定性工具、知识/契约同仓是原设计；v3.2 沿用并在内部划清边界：

| 层 | 位置 | 角色 |
|---|---|---|
| 内核 | `src/yslg`、`tools/yslg.py` | 确定性状态/时钟/门禁/存储；不依赖任何 prompt |
| Prompt 消费层 | `skills/`、`workflows/`、`hermes/` | Agent 执行说明，经 CLI 或 MCP 调内核 |
| 知识/契约 | `knowledge/`、`schemas/`、`templates/` | 四维知识、Schema、跟进序列、xlsx 模板 |
| 数据 | `data/`（或 `YSLG_HOME`） | JSONL 业务数据 |

**若未来拆分**（触发：以 MCP 为主要入口、内核需独立发版、多人协作冲突）：
1. `yslg-core` Python 包：`src/yslg` + 默认 `knowledge/`/`schemas/` 作 package data，独立发 `yslg mcp` / `yslg serve`；
2. `ys-trade-agent-skills` 薄仓库：`skills/` `workflows/` `hermes/` `install.py` `pack-manifest.json`，入口改为已安装的 `yslg` 命令或 MCP；
3. 过渡无需改内核：`YSLG_HOME` 已允许在数据根覆盖 `knowledge/`、`schemas/`，prompt 层只依赖 CLI/MCP 契约。

当前不拆，避免破坏 v3.1 兼容面（`install.py`、Hermes 包、`harness_workflow.py`、既有测试）。
