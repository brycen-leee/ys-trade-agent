# 甬升机械 · 外贸获客工作台（yslg v3.2.0.dev0）

> 面向**非标精密 CNC 零件**外贸获客的「确定性内核 + 三适配器（CLI / MCP / 本地工作台）」项目，
> 与 v3.1 的 Agent 技能包（`skills/` + `workflows/` + `knowledge/` + `schemas/`）同仓库交付。
> v3.1 原始技能包说明已归档至 [`docs/v31-pack-readme.md`](docs/v31-pack-readme.md)。

## 这是什么

- **内核**（`src/yslg`）：状态机、跟进时钟、门禁（确认点②/③、邮箱可发判定、suppression）、JSONL CRM、schema 校验 —— 全部由代码强制，不让模型"自觉"。
- **卡片**：线索是一张卡，字段由内核派生：`lifecycle`（生命周期）、`sequence_step`（序列步序）、`followup_day`（距首封第几天）、`next_touch_at`（下次跟进）、`overdue`（逾期）、`schedule`（D+3/7/14 完成度）。
- **三适配器**：
  - **CLI**：`tools/yslg.py` 保持 v3.1 全部子命令与输出契约，新增 `card` / `tick` / `today --format md`；
  - **MCP stdio**（`yslg mcp`）：接入 zcode / Kimi Code / DeepSeek Harness，卡片以 Markdown + structuredContent 返回；
  - **本地工作台**（`yslg serve`）：React SPA（`/app`，Twenty 风格：icon rail + 工作区切换 + 二级面板（含保存视图）、紧凑记录表格（hover 复选框/列头筛选/状态色点/列显隐与拖拽列宽/行内改状态）、批量操作条、看板拖拽、右侧 Side Panel 不跳页详情、Cmd+K 命令面板（cmdk）、可删除筛选 chips；内容视图覆盖 今日队列/线索/联系人/审核/日历/Campaigns/知识补丁/设置；克制动效）+ 经典 Jinja 页（`/today` 等）；SSE 跨进程刷新 + 后台调度器。前端源码在 `web/`（Vite+React+TS），构建产物在 `src/yslg/adapters/web/spa/` 随包提交，运行时不需要 Node。
- **Prompt 层**（`skills/` `workflows/` `hermes/`）：仍是 Agent 侧的执行说明书，通过 CLI 或 MCP 消费内核；与 v3.1 等价可用。

## 快速开始

```bash
# 环境（core/CLI 纯标准库；extras 按需）
uv sync --extra dev --extra export --extra mcp --extra serve

uv run yslg doctor                                   # 环境/知识库/Schema/技能/模板/数据锁自检

# 卡片 / 跟进时钟
uv run yslg card <lead_id> --format md               # 状态｜第N天｜下次跟进｜逾期｜序列
uv run yslg tick --format md                         # 今日到期队列（只读幂等）
uv run yslg crm today --date 2027-06-05 --format md

# 接入你的 coding agent（MCP stdio）
uv run yslg mcp                                      # 配置样例见 docs/mcp-setup.md

# 本地工作台（React SPA 在 /app，经典 Jinja 版在 /today）
uv run yslg serve                                    # http://127.0.0.1:8765 → /app/
```

环境变量：`YSLG_HOME`（数据根，默认 pack 根）、`YSLG_PACK`（显式 pack 根，可选）、`YSLG_WORKBENCH_URL`（卡片深链前缀，`serve` 自动设置）。

## 目录结构

```
.
├── src/yslg/                 # 内核代码（分层包；说明见 src/yslg/README.md）
│   ├── domain/               #   纯规则：状态机投影、跟进时钟、卡片投影、评分、lint
│   ├── contracts/            #   JSON Schema 校验与门禁断言
│   ├── knowledge/ store/     #   知识加载检索；JSONL 锁+原子写
│   ├── services/             #   唯一写入口（用例层）
│   ├── adapters/             #   cli / mcp_server / http_api + web 模板 / render
│   └── scheduler.py
├── tools/yslg.py             # 兼容薄壳（转发到 src/yslg，保持 pack 入口路径）
├── skills/ hermes/ workflows/# Prompt 层：v3.1 技能与工作流（Agent 执行说明）
├── knowledge/ schemas/       # 四维知识资产、Schema 契约、sequences.json 跟进序列
├── templates/                # Excel 导出模板（xlsx 只是视图）
├── data/                     # 业务数据（JSONL；说明见 data/README.md）
├── docs/                     # architecture / migration / mcp-setup / v31-pack-readme
├── tests/                    # 兼容回归 + 分层守护 + 卡片 / MCP / 工作台 API
├── install.py                # 技能包统一安装器（到 zcode/Kimi Code/DSH/WorkBuddy/Hermes 等）
└── pack-manifest.json
```

## 文档

| 文档 | 内容 |
|---|---|
| [`src/yslg/README.md`](src/yslg/README.md) | 代码目录：分层职责、入口命令、卡片与时钟、门禁、测试 |
| [`docs/architecture.md`](docs/architecture.md) | 架构与取舍：分层规则、CardView、三适配器、存储策略、同仓理由与拆分路径 |
| [`docs/migration.md`](docs/migration.md) | 从 v3.1 单脚本到分层包的映射、验证与偏差 |
| [`docs/mcp-setup.md`](docs/mcp-setup.md) | zcode / Kimi Code / DeepSeek Harness 的 MCP 配置、工具与资源清单 |
| [`docs/v31-pack-readme.md`](docs/v31-pack-readme.md) | v3.1 技能包原始说明（安装器、工作流、确认点、模板交付物等，仍有效） |

## 为什么 Skills / Workflow 与代码同仓

v3.1 最初的设计就是 **单仓技能包（pack）**：`pack-manifest.json` 的 `entry_tool` 指向 `tools/yslg.py`，
`install.py` 把 `skills/` 拷进各 Agent 的技能目录并把 `{{PACK_ROOT}}` 替换回本包根路径，
`harness_workflow.py` 按 `tools/yslg.py` 寻址，`knowledge/` 与 `schemas/` 也由包根相对定位。
所以"prompt 说明书 + 确定性工具 + 知识/契约"放在一个仓库是原设计，不是巧合。

v3.2 沿用了同仓，但职责已分层：**`src/yslg` 是内核，`skills/` `workflows/` 是 Agent 侧消费层**
（通过 CLI 或 MCP 调用内核）。这样 v3.1 的安装器、Hermes/WorkBuddy 生态与既有测试零改动。
若未来以 MCP 为主要入口、需要独立发版，可按 `docs/architecture.md §6` 的拆分路径把内核抽成
可发布 Python 包、prompt 层留作薄"agent pack"——当前不做，避免破坏 v3.1 兼容。

## 测试

```bash
uv run pytest -q     # 51 passed, 1 skipped（v3.1 回归 + 分层 + 卡片/时钟 + MCP + 工作台 API）
```

## 分支导航

| 分支 | 内容 |
|---|---|
| `main` | 初代 workflow / YAML 版本（原样保留） |
| `v3.0` | v3.0 基线导入 |
| `v3.1` | v3.1 单脚本技能包（`tools/yslg.py` + skills/workflow） |
| `3.2.0.dev0` | 本次工作台化改造：`src/yslg` 分层包 + 卡片/跟进时钟 + MCP + 本地工作台 |
