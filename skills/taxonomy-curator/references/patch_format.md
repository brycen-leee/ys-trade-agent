# 类目补丁格式（v3.0）

> 补丁只描述变更，不重写文件；所有变更必须附证据。存放于 `$PACK/data/patches.jsonl`，一行一个 JSON，只追加。

## 一、补丁记录结构

```json
{
  "patch_id": "PATCH-20261220-001",
  "change_type": "add_scenario | update_search_template | downgrade_tier | add_component | deprecate_keyword | update_cert_gate",
  "code": "APP-AUTO-002",
  "field": "base_query",
  "old_value": "旧值；新增类补丁为 null",
  "new_value": "新值；delete 类写 \"\" 并在 evidence 说明",
  "evidence": "证据：线索ID / crm review 聚合数字 / 客户原文与链接",
  "proposed_at": "2026-12-20",
  "proposed_by": "taxonomy-curator",
  "status": "pending_review | approved | applied | rejected | needs_more_evidence",
  "applied_at": ""
}
```

- `patch_id`：`PATCH-YYYYMMDD-NNN`（当天序号）。
- `status` 流转：`pending_review` →（用户批准）→ `approved` →（月度升版合并）→ `applied`；用户否决 → `rejected`；证据不足 → `needs_more_evidence`。
- `applied` 的补丁不得重复合并；`rejected` 保留作历史。

## 二、变更类型 → 落点字段

| `change_type` | 用途 | `field` | 落点文件 |
|---|---|---|---|
| `update_search_template` | 模板带来大量同行/零结果 | `base_query` | `acquisition_index.jsonl` |
| `deprecate_keyword` | 词连续 2 轮无效 | `negatives` / `product_terms` | `acquisition_index.jsonl` |
| `downgrade_tier` | 场景连续两轮 0 入围/0 回复 | `tier` | `acquisition_index.jsonl` |
| `update_cert_gate` | 客户明确要求认证 | `cert_gate` | `acquisition_index.jsonl` |
| `add_component` | 出现新零件表述 | `parts` / `shapes` | `component_catalog.json` → `by_scenario[code]` |
| `add_scenario` | 新客户类型归不进现有 L3 | （整条对象） | `acquisition_index.jsonl` 新行 + `market_taxonomy.json` 的 L2 `scenarios` |

`add_scenario` 的 `new_value` 至少含：`code`（新码，不得与现有码重复）、`name`、`l1`、`l2`、`tier`、`buyers`、`titles`、`product_terms`、`base_query`、`negatives`、`cert_gate`、`why`。`code` 命名沿用现有风格：`APP-<域>-NNN`。

## 三、证据要求（不足 → `needs_more_evidence`）

| 类型 | 最低证据 |
|---|---|
| 命中词/模板 | `crm review` 聚合（≥3 条线索）或 ≥1 条 A/B 档线索的 `query_used`，并附 `lint terms` 结果 |
| 废弃词 | 连续 2 轮 `wasted_keywords` 记录（≥3 条线索 0 入围），或同行占比 >50% / 零结果的搜索记录 |
| 新零件 | 客户官网原文、询盘原文或图纸沟通记录（带链接或线索ID） |
| 认证变更 | 客户邮件、官网说明或行业规范链接 |
| 新场景 | ≥3 家同类客户，或 1 家客户 + 1 条行业搜索证据 |

## 四、月度升版合并规则

1. 只合并 `status=approved` 的补丁；先读 `patches.jsonl` 排除 `applied`。
2. 词/模板/档位/认证类：改 `acquisition_index.jsonl` 对应 `code` 行的字段；`base_query` 变更必须附 `lint terms ok` 的依据。
3. 零件类：追加到 `component_catalog.json` → `by_scenario[code].parts`（去重）；形状类追加到 `shapes`。
4. 新场景：追加 `acquisition_index.jsonl` 新行（必填字段对齐现有 29 列：`code,name,l1,l2,tier,origin:"curated",buyers,titles,product_terms,parts_zh,shapes,trigger,entry_barrier,cert_gate,competition,edge,risk,regions,langs,channels,fairs,signals,base_query,negatives,why,runs:0,status:"untested",l3_code:""`），并把 `code` 挂到 `market_taxonomy.json` 对应 L2 的 `scenarios`（无对应 L2 先新增，更新 `meta.counts`）。
5. 合并后把补丁 `status` 改 `applied`、`applied_at` 填日期。
6. 更新 `market_taxonomy.json` 的 `meta.version`（主版本.次版本，如 `v3.0` → `v3.1`）与 `meta.counts`。
7. 验证三条：`python tools/yslg.py kb resolve "<新场景词>"` 命中新码；`kb scenario <code> --short`、`kb terms <code>` 正常返回；`kb profile --section summary` 正常。
8. 输出 `version_note`：`from`、`to`、`date`、`changes`、`summary`、`patches`（补丁 ID 列表）。旧版本知识文件可由用户自行备份（如 `*.bak-v3.0`）。

## 五、质量检查

- 补丁不改变已有编码；编码只增不改。
- 同一字段一个月内多次变更时只合并最终值，历史留在补丁记录里。
- 废弃不等于删除：场景与词条保留，标「废弃」/降档。
- 合并后 `acquisition_index.jsonl` 必须仍是「一行一个合法 JSON、`code` 唯一」；合并前先备份该文件副本。
