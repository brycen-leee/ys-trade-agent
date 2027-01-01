# MCP 接入指南（zcode / Kimi Code / DeepSeek Harness）

`yslg` 通过 **MCP stdio** 暴露确定性工具与卡片资源。内核、门禁、跟进时钟全部在 `src/yslg`，
各宿主只负责发起工具调用并展示返回的 Markdown / 结构化结果。

## 0. 准备

```bash
cd <pack>                      # 本仓库根目录（含 knowledge/ schemas/ data/ tools/yslg.py）
uv sync --extra mcp            # 或：pip install -e ".[mcp]"
uv run python tools/yslg.py mcp   # 自测：stdio 上启动 MCP server（Ctrl-C 退出）
```

环境变量：

| 变量 | 含义 |
|---|---|
| `YSLG_HOME` | 数据根目录（默认 = pack 根）。`data/`、`schemas/`、`knowledge/` 都在其下或被回退读取 |
| `YSLG_PACK` | 显式指定 pack 根（一般不需要，自动向上找含 `knowledge/` + `schemas/` 的目录） |

## 1. 通用 mcpServers 配置（zcode / Kimi Code / 通用 JSON 配置）

在宿主项目的 MCP 配置文件里加入（路径替换为你的 pack 绝对路径；`command` 用装好 mcp extra 的解释器）：

```json
{
  "mcpServers": {
    "yslg": {
      "command": "/path/to/pack/.venv/bin/python",
      "args": ["/path/to/pack/tools/yslg.py", "mcp"],
      "env": {
        "YSLG_HOME": "/path/to/pack"
      }
    }
  }
}
```

- **zcode**：同上 `mcpServers` 结构写入其 MCP 配置（项目级/.zcode 配置，按其文档放置）；或在会话内用其 MCP 管理命令添加同名 server。
- **Kimi Code**：同上；将 `mcpServers.yslg` 放入 Kimi Code 的 MCP 配置段即可，工具名与下表一致。
- **DeepSeek Harness**：Harness 若已有自己的 MCP 加载入口，按同样的 stdio 命令接入；原有 `workflows/harness_workflow.py` 仍可直接使用（它按 `tools/yslg.py` CLI 调用，不依赖 MCP）。

> 终端类 coding agent 展示的是工具返回的 text 内容；本项目约定：**卡片型工具（`get_card` / `today` / `tick` / `review_lead` / `submit_review`）的 text 内容就是 Markdown 卡片**，`structuredContent` 同时给出 `CardView` JSON 供需要字段级处理的宿主使用。

## 2. 工具清单

只读 / 计算：

| 工具 | 说明 |
|---|---|
| `kb_resolve(text, top)` / `kb_pack(text, region, top)` | 知识库检索（场景码、关键词变体） |
| `score(payload)` | 五维评分（严格类型校验；unknown≠低分） |
| `lint_email(draft)` | 开发信 lint（≤100 词 / 2 备选标题 / 3 跟进 / 退出句 / 红线词） |
| `today(date)` / `tick(date)` | 今日队列 / 跟进时钟（同源、只读、幂等），返回 Markdown 卡片列表 |
| `get_card(lead_id, date)` | 线索卡片：状态、序列步序、跟进第几天、下次跟进、逾期、序列完成度 |
| `review_lead(lead_id)` | S5 确认卡（五段 + readiness） |

带门禁的写操作（全部走内核强校验，绕过无效）：

| 工具 | 说明 |
|---|---|
| `add_campaign(campaign)` | S1 建档（含 keyword_matrix 自检） |
| `add_lead(lead, owner, allow_historical)` | S2 线索入库（domain 去重、来源必填） |
| `update_lead(lead_id, patch, force)` | 补证 / 修订 |
| `apply_evaluations(payload)` | S3 评估落地（算分、档位、推荐状态） |
| `add_contact(contact)` | S4 联系人（`outreach_eligible` 强制重算） |
| `submit_review(lead_id, draft)` | S5 草稿提交审核 → 信待审核 + 确认卡 |
| `approve_email(lead_id, operator)` | 确认点② 逐封批准（draft_hash 绑定） |
| `set_status(lead_id, to, ...)` | 状态流转（已发送需已批准草稿；报价中需 decide_quote） |
| `log_reply(lead_id, reply_type, ...)` | 回复/退信/退订分流（含 suppression / 换联系人） |
| `decide_quote(lead_id, quote, ...)` | 确认点③ 报价拍板 |

## 3. 资源（Markdown 卡片）

| URI | 内容 |
|---|---|
| `yslg://today` | 今日跟进队列卡片 |
| `yslg://lead/{lead_id}` | 单条线索卡片 |
| `yslg://review/{lead_id}` | S5 确认卡 |

## 4. 典型 Agent 用法

1. `today()` → 看今日到期卡片（含「第 N 天」「下次跟进」「逾期」）；
2. `get_card(lead_id)` 或资源 `yslg://lead/{lead_id}` → 深入单条；
3. 到点跟进：`submit_review` → 展示确认卡 → 用户批准 `approve_email` → 用户手动发信 → `set_status(..., to="已发送")`；
4. 下次到期由内核按 `knowledge/sequences.json`（默认 D+3/7/14）计算，不需要模型记天数。

## 5. 常见问题

- `mcp_dependency_missing`：未装 mcp extra，`uv sync --extra mcp` 即可；纯 CLI 模式不需要它。
- 工具返回 `is_error: true`：text/structure 为内核错误 JSON（如 `send_gate_blocked` / `review_gate_blocked` / `lead_not_found`），按其中 `hint` 修复，不要绕过。
- 卡片里的「工作台」深链在 M4 本地工作台完成后启用（`YSLG_WORKBENCH_URL`）。
