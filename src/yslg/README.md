# src/yslg — 外贸获客工作台内核

`yslg` v3.2.0.dev0（由 v3.1 `tools/yslg.py` 分层拆分而来）。
确定性内核负责**状态、任务时钟、门禁、存储**，LLM / Agent 只是发起调用并按 schema 拿结果的步骤函数。

- 总体架构与设计取舍：`docs/architecture.md`
- 从 v3.1 的拆分映射与偏差：`docs/migration.md`
- MCP 接入（zcode / Kimi Code / DeepSeek Harness）：`docs/mcp-setup.md`
- 业务数据模型说明（v3.1 起沿用）：`data/README.md`

## 分层目录

| 目录/文件 | 职责 | 约束 |
|---|---|---|
| `config.py` `output.py` `util.py` | pack 根/数据路径（`YSLG_PACK`/`YSLG_HOME`）、stdout JSON、`emit/fail`、时间与归一化、`workbench_url` | 纯标准库 |
| `contracts/` | 轻量 JSON Schema 子集校验（`validate.py`）、schema 加载与门禁断言（`schema.py`） | 纯标准库 |
| `domain/` | 纯规则、无 IO：`rules.py`（状态枚举/迁移表）、`state_machine.py`（lifecycle×step 投影）、`schedule.py`（跟进时钟）、`cards.py`（CardView）、`scoring.py`、`lint.py`、`records.py`、`suppression.py` | 不导入 `store/services/adapters` |
| `knowledge/` | 四维知识加载与检索：`loader.py`、`resolve.py`、`queries.py`（kb 命令）、`patches.py`（补丁提案/批准/合并） | 不导入 `services/adapters` |
| `store/` | `jsonl.py`：跨进程文件锁 + 原子写（当前唯一存储后端） | 不导入 `domain/services/adapters` |
| `services/` | **唯一写入口**（用例层）：`crm_core.py` 事务内部件、`campaigns/leads/contacts/review/quote/reply/queries/export/doctor.py` 各命令族、`cards.py`（卡片/队列/tick 读视图）、`views.py`（看板/日历/审核队列/Campaign/补丁） | 不导入 `adapters` |
| `scheduler.py` | 后台周期 `tick`（只读、幂等），由 `serve` 启动 | — |
| `adapters/` | 三个薄壳 + 共用件：`cli.py`（argparse，全部子命令 + `card/tick/mcp/serve`）、`capture.py`（进程内调 services 捕获 `emit/fail`）、`render/card_md.py`（Markdown 卡片，CLI/MCP/页面共用）、`mcp_server.py`（MCP stdio）、`http_api.py` + `web/templates/`（FastAPI + Jinja2 + SSE） | 可以导入任意下层 |

依赖方向只朝内，由 `tests/test_layers.py` 守护。

## 入口与命令

入口：`tools/yslg.py`（兼容薄壳，保持 pack 布局与 `harness_workflow.py`/`install.py` 寻址）与 console script `yslg` 等价。

```bash
uv sync --extra dev --extra export --extra mcp --extra serve   # core/CLI 无需 extras
uv run yslg doctor
uv run yslg card <lead_id> [--date YYYY-MM-DD] [--format json|md]   # 线索卡片
uv run yslg tick [--date YYYY-MM-DD] [--format json|md]             # 跟进时钟队列（只读幂等）
uv run yslg crm today [--date] [--compact] [--format json|md]
uv run yslg mcp                                                     # MCP stdio（需 mcp extra）
uv run yslg serve [--host 127.0.0.1] [--port 8765] [--interval 60] [--no-scheduler]  # 本地工作台
```

原有 v3.1 全部子命令（`kb/score/lint/crm/doctor`）输出契约不变；缺可选依赖时对应命令返回 `mcp_dependency_missing` / `serve_dependency_missing`，不影响其他入口。

环境变量：`YSLG_HOME`（数据根，默认 pack 根）、`YSLG_PACK`（显式 pack 根，可选）、`YSLG_WORKBENCH_URL`（卡片深链前缀，`serve` 自动设置）。

## 卡片与跟进时钟（核心概念）

CardView 由 `domain.cards.build_card` 从线索记录派生（不落库）：`lifecycle`、`sequence_step`、`touch_anchor`、`followup_day`（距首封第几天）、`next_touch_at`、`overdue/overdue_days`、`schedule[{step,day,due,done}]`、`contact`、`tier/grade/fit_score` 等。

时钟配置在 `knowledge/sequences.json`（默认 跟进1=D+3 / 跟进2=D+7 / 跟进3=D+14、宽限 3 天、报价跟进 3 天）；`followups[].step` 取自 status 枚举，坏配置自动回退默认。旧 `status` 仍是唯一持久字段，保证 schema 与 xlsx 模板零改动。

## 门禁（全部在内核强制）

`review_gate`（submit-review / 信待审核）、确认点② `draft_hash + approve_email + status→已发送`、确认点③ `decide_quote / 报价中`、`outreach_eligible` 强制重算（邮箱置信 + 90 天 + suppression）、schema 校验、知识补丁需先批准才合并。

## 测试

```bash
uv run pytest -q          # v3.1 兼容回归 + 分层守护 + 卡片/时钟 + MCP stdio + 工作台 API
```

- `tests/test_v31.py` `tests/test_portability.py`：v3.1 基线回归（保持原样，1 项依赖历史 tag 的测试按需跳过）
- `tests/test_layers.py`：分层依赖规则与纯领域单测
- `tests/test_cards.py`：生命周期投影、可配置序列、`card/tick/today --format md` 端到端
- `tests/test_mcp.py`：真实 stdio 客户端跑通卡片与门禁
- `tests/test_api.py`：真实 `yslg serve` 子进程跑通 API/页面/SSE/调度器
