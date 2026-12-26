---
name: taxonomy-curator
description: 维护获客知识库：把每轮复盘的命中词、废弃词、新零件、新场景、认证门槛变化写成结构化补丁（data/patches.jsonl），月度经用户批准后并入 knowledge/ 并升版。当用户说「复盘类目」「这个词没用」「把这个零件加进类目」「类目升版」「更新场景库」时使用。这是独立的知识维护技能，不在每轮获客流程里自动执行；补丁必须附证据，不凭空建类。
---

# 类目与知识维护（taxonomy-curator v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

让知识库成为「活的经验库」而不是一次性分类表。**只在周复盘 / 月度升版 / 用户点名时运行**，日常获客不加载本技能。

## 知识资产（`$PACK/knowledge/`）

| 文件 | 内容 | 读取方式（禁止整读） |
|---|---|---|
| `market_taxonomy.json` | 23 个 L1 → 67 个 L2 → L3 场景码（仅分类树与别名） | `kb resolve "<词>"` |
| `acquisition_index.jsonl` | 84 个场景的获客规则（tier、buyers、titles、product_terms、base_query、negatives、regions…） | `kb scenario CODE --short`、`kb terms CODE --region R` |
| `component_catalog.json` | 场景 → 零件形状 / 零件名 | `kb scenario CODE --short`（返回 parts） |
| `company_profile.json` | 甬升能力与表述红线 | `kb profile --section ...` |
| `search_rules.json` / `buyer_profiles.json` | 关键词卫生规则 / 买家角色与同行信号 | `kb rules --set search|buyers` |

补丁与版本记录存放在 `$PACK/data/patches.jsonl`（只追加）。

## 输入

| 字段 | 来源 | 说明 |
|---|---|---|
| `funnel` / `conversion_pct` / `wasted_keywords` | `python tools/yslg.py crm review --campaign CAM-…` | 本轮漏斗与零入围关键词 |
| 线索明细 | `data/leads.jsonl`（只筛 `query_used`、`scenario_code`、`grade`、`status`、`lost_reason`） | 用于归因，不整表复述 |
| 新证据 | 搜索/评估过程 | 客户官网原文、询盘、图纸沟通里的新零件表述、认证要求 |
| 当前场景 | `kb scenario CODE --short` | 补丁的 `old_value` 来源 |

## 步骤

### 第 1 步：汇总四类证据（只保留聚合与少量代表例）

| 证据 | 取法 | 用途 |
|---|---|---|
| 命中词 | `leads.jsonl` 中 `grade in A/B` 的 `query_used` 计数 | 标 `hit`，提升场景排序/变体 |
| 废弃词 | `crm review` 的 `wasted_keywords`（≥3 线索 0 入围）；或连续 2 轮搜出同行占比 >50% / 零结果 | 标 `deprecated` |
| 新零件 | 评估 `component_opportunities` 中现有 `parts_zh`/`shapes` 未覆盖的零件名 | `add_component` |
| 新场景 | 现有 L3 归不进的客户（≥3 家同类，或 1 家 + 1 条行业搜索证据） | `add_scenario`（待评审） |
| 认证门槛变化 | 客户邮件/官网明确要求的认证 | `update_cert_gate` |

### 第 2 步：判断变更类型（六选一）

| `change_type` | 触发条件 | `field` 示例 |
|---|---|---|
| `update_search_template` | 某场景 `base_query` 连续带来同行或零结果 | `base_query` |
| `deprecate_keyword` | 单词连续 2 轮无效 | `negatives` 或 `product_terms` |
| `downgrade_tier` | 场景连续两轮 0 入围或回复率为 0 | `tier` |
| `add_component` | 出现新的零件表述 | `parts_zh` / `shapes` |
| `update_cert_gate` | 客户明确要求某认证 | `cert_gate` |
| `add_scenario` | 新客户类型无法归入现有 L3 | 新场景整条（`new_value` 为对象） |

### 第 3 步：校验补丁再写入

1. 改关键词类的补丁，先用工具验证新查询：`python tools/yslg.py lint terms --query "<new base_query>"`（必须 `ok:true`，否则含同行词或缺排除词）。
2. 把补丁写入/追加到 `data/patches.jsonl`（一行一个 JSON，`status:"pending_review"`），并在汇报里给出补丁表。
3. **不直接改 `knowledge/`**：等用户批准（月度升版或点名批准）后再合并。

### 第 4 步：月度升版（仅用户要求时）

1. 只合并 `status=approved` 的补丁；`applied=false` 的不要重复合并。
2. 逐条落到对应文件：
   - `update_search_template` / `downgrade_tier` / `update_cert_gate` / `deprecate_keyword` → 改 `acquisition_index.jsonl` 对应 `code` 行的 `base_query` / `tier` / `cert_gate` / `negatives`（或 `product_terms`）；`status` 由 `untested` 可视情况保留，`runs` 记录轮次。
   - `add_component` → 追加到 `component_catalog.json` 的 `by_scenario[code].parts` 或 `shapes`（去重）。
   - `add_scenario` → 在 `acquisition_index.jsonl` 追加新行（新 `code` 不得与现有重复），并在 `market_taxonomy.json` 对应 L2 的 `scenarios` 里挂上新码；如所属 L2 不存在，先新增 L2 并更新 `meta.counts`。
3. 每合并一条把补丁的 `status` 改为 `applied`、`applied_at` 填日期（`patches.jsonl` 行内更新）。
4. 更新 `market_taxonomy.json` 的 `meta.version`（如 `v3.0` → `v3.1`）与 `meta.counts`。
5. 验证：`kb resolve` 新场景关键词应能命中；`kb scenario <code> --short`、`kb terms <code>` 返回正常；`kb profile --section summary` 正常。
6. 记录版本说明：`from`、`to`、`changes`、`summary`、`date`。

## 输出（`taxonomy_patch` + `version_note`）

```json
{
  "taxonomy_patch": [
    {"change_type": "update_search_template", "code": "APP-AUTO-002", "field": "base_query",
     "old_value": "\"wheel hub manufacturer\"", "new_value": "(\"wheel spacer\" OR \"hub-centric spacer\") (brand OR \"forged wheel\") -alibaba -\"machine shop\" -\"CNC machining services\"",
     "evidence": "CAM-US-HUB-02 第 1 轮：该词 8 条线索 0 入围，同行占比 60%；lint terms ok", "status": "pending_review"},
    {"change_type": "deprecate_keyword", "code": "APP-AUTO-002", "field": "negatives",
     "old_value": null, "new_value": "-\"wheel hub manufacturer\"", "evidence": "连续 2 轮无效", "status": "pending_review"},
    {"change_type": "add_component", "code": "APP-MIC-001", "field": "parts",
     "old_value": null, "new_value": "microphone grille ring", "evidence": "LEAD-20261220-004 询盘图纸", "status": "pending_review"}
  ],
  "version_note": {"from": "v3.0", "to": "v3.1", "changes": 3, "summary": "替换 1 个同行词，新增 1 个零件表述"}
}
```

## 质量红线

- 新增场景必须有客户证据或搜索证据，不得凭空建类；编码只增不改。
- 认证门槛变更必须附来源（客户邮件、官网、行业规范链接）。
- 不删除历史数据，只标「废弃」/降档。
- 补丁只描述变更，不重写整份文件；`knowledge/` 只在用户批准后由本技能合并。
- 证据不足 → `status:"needs_more_evidence"`，不升版。
- 补丁写库前校验关键词（`lint terms`），不得把同行词引入 `base_query`。

## 失败处理

| 情况 | 处理 |
|---|---|
| 无法判断归哪个 L3 | 新建「待归类」场景草稿（`status:"needs_more_evidence"`），不硬塞 |
| 同一零件对应多个场景 | 允许多对多；主场景 `add_component`，其余记 `notes` |
| 场景编码与线索库不一致 | 以 `knowledge/acquisition_index.jsonl` 的 `code` 为准（`l3_code` 只作旧版映射） |
| 补丁与已合并补丁冲突 | 保留最新值，旧值进 `evidence` / `version_note` |
| `patches.jsonl` 写入失败 | 报告未写入的补丁内容，不重复追加；先读文件尾部确认 |
