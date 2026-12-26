# 知识补丁格式与合并规则（v3.1）

> 所有提案、批准、合并一律通过 `yslg.py kb propose-patches / approve-patches / apply-patches` 执行。禁止手工编辑 `data/patches.jsonl` 或 `knowledge/` 文件。

## 一、生命周期（状态由工具写入）

```
提案 proposal (JSON/数组)
   │  kb propose-patches proposals.json   （工具校验+分配 patch_id，追加 pending_review 到 data/patches.jsonl）
   ▼
pending_review ── 用户批准后 kb approve-patches --ids ... --approved-by user ──► approved
   │                                                                                    │
   │ （kb apply-patches 不带 --apply：dry-run 预览 pending/approved，不写盘）                │ kb apply-patches --apply --approved-by user [--ids ...]
   │                                                                                    ▼
   │                                                                              applied（写入 applied_at，合并 knowledge 并自动备份）
   └─ 证据不足：不提案，或在沟通中说明需补证据；历史 applied/rejected 记录不删除。
```

`data/patches.jsonl` 中一条记录字段：
- `patch_id`：`PATCH-YYYYMMDD-NNN`（`propose-patches` 自动分配唯一值；提案输入传了已存在或冲突的 `patch_id` 时工具自动换新 ID）。
- `change_type`、`code`、`field`、`old_value`（提案可省略，工具原样存传入值；合并计划里计算真实 old_value）、`new_value`、`evidence`（必填非空）。
- `proposed_at`（YYYY-MM-DD）、`proposed_by`（默认 `taxonomy-curator`）、`status`（默认 `pending_review`）、`approved_by / approved_at / applied_at`（后续步骤写入）。

## 二、六类补丁精确语义（与 `_apply_one_patch` 一致）

| `change_type` | 允许的 `field` | `new_value` 类型与行为 | 工具硬校验 |
|---|---|---|---|
| `update_search_template` | 必须为 `"base_query"` | 字符串新查询。合并时工具自动补齐该场景 `negatives` 中缺失的排除词到查询尾部 | 提案和合并都跑 `_lint_one_query`（禁同行词、必须有 `-` 排除项、无 `"—"` 占位）；不过整批拒绝 |
| `deprecate_keyword` | `"negatives"` 或 `"product_terms"` | ① `field="negatives"`：`new_value` 为字符串或数组，裸词如 `job shop` 自动规范为 `-"job shop"`、单词 `foo` 规范为 `-foo`（已带 `-` 原样保留），追加到行 `negatives` 并**同时追加到 `base_query` 尾部使其立即生效**；② `field="product_terms"`：从 `product_terms` 移除给定词 | ① 合并后 `base_query` 仍需过 lint；② 若该词字符串出现在 `base_query` 中，工具拒绝并报 `term_in_base_query_needs_template_patch`（必须先出 `update_search_template` 改 base_query），也不能把 `product_terms` 删空 |
| `downgrade_tier` | 建议 `"tier"` | 字符串 `"S" / "A" / "B" / "C" / "D"` | 顺序 S>A>B>C>D；只能降档或平档，**升档报 `downgrade_only_cannot_raise_tier`** |
| `update_cert_gate` | 建议 `"cert_gate"` | 枚举字符串：`无强制认证 / ISO9001 / ISO13485 / IATF16949 / AS9100 / HAF601 / ASME/PED / 其他 / 待核实` | `new_value` 必须在上述枚举；`evidence` 必填（建议含官网/客户邮件链接） |
| `add_component` | `"parts"`（兼容 `"parts_zh"`）或 `"shapes"` | 单个字符串或字符串数组 | 去重追加到 `component_catalog.json` → `by_scenario[code]` 对应 `parts`/`shapes`；`parts` 同时追加去重到场景行 `parts_zh` |
| `add_scenario` | 任意非空标识（建议 `"scenario"`） | `new_value` 为新场景对象（见第三节） | 外层 `code` 不得在 84 个现有编码中；`base_query` 过 lint；`l1` 存在、`l2` 存在且 `l2` 的 `l1` 与 `new_value.l1` 一致 |

### `deprecate_keyword` 实例（正确写法）
```json
{"change_type":"deprecate_keyword","code":"APP-HUB-002","field":"negatives","new_value":["-\"used machinery\""],"evidence":"CAM-DE-HUB-02 第2轮该词带来 4 条二手设备商/同行，0 入围（lead_ids: ...）"}
```
这会把 `-"used machinery"` 加进 `APP-HUB-002` 的排除词并拼进 `base_query`。**不要**像旧示例那样写 `"new_value": "-\"wheel hub manufacturer\""` 却期望删除场景主产品词——排除词永远是 `-` 开头加在阴性部分。

## 三、`add_scenario` 的 `new_value` 与 30 字段标准行

`new_value` 必填核心键：`name`、`l1`、`l2`、`base_query`、`product_terms`。
推荐同时提供：`tier`（默认 `B`）、`buyers`、`titles`、`parts_zh`、`shapes`、`signals`（真实英文信号词数组，禁 `"—"`）、`aliases_zh`（中文短检索别名）、`identity_terms_en`（英文买家身份词）、`regions`、`langs`、`channels`、`negatives`（标准 `-` 形式数组）、`entry_barrier`、`trigger`、`edge`、`risk`、`why`。

合并后每一行在 `acquisition_index.jsonl` 统一有 **30 个标准字段**（v3.0 文档说 29 列但实际混有 27/28 列，v3.1 已统一补齐）：
`code, name, l1, l2, tier, origin, buyers, titles, product_terms, parts_zh, shapes, trigger, entry_barrier, cert_gate, competition, edge, risk, regions, langs, channels, fairs, signals, base_query, negatives, why, runs, status, l3_code, aliases_zh, identity_terms_en`。

工具自动填充的默认项：`origin="curated"`、`runs=0`、`status="untested"`、`l3_code=""`、`tier` 默认 `B`、`cert_gate` 默认 `无强制认证`、`aliases_zh` 默认取场景名去括号核心词、`signals` 自动过滤占位值。
合并时同时完成：
1. `acquisition_index.jsonl` 追加新行（行内 JSON 合法、`code` 全局唯一）；
2. `market_taxonomy.json` 对应 L2 的 `scenarios` 数组追加新码、`scenario_count` 更新、`meta.counts.L3` 更新；`meta.version` 保持主版本并由 curator 在月度版本说明里记录（如 v3.1 → v3.2 的说明可写入 `version_note`/git commit message）；
3. `component_catalog.json` → `by_scenario[code]` 写入 `{parts, shapes}`。

## 四、全局合并安全机制

- **预演**：`kb apply-patches`（不加 `--apply`）在内存副本上执行全部目标补丁和全局不变量检查，返回 `dry_run:true` 与 `changes` 预览，**不碰磁盘文件**。
- **原子与备份**：`--apply` 在数据锁内先把 `acquisition_index.jsonl`、`market_taxonomy.json`、`component_catalog.json` 和 `patches.jsonl` 复制到 `data/backups/kb-YYYYMMDD-HHMMSS/`，再原子写入三个知识文件，最后原子更新 `patches.jsonl` 中对应条目的 `status="applied"` 与 `applied_at`。任何一步失败不会留下半合并知识库。
- **已合并防重**：只有 `status="approved"` 且未变 `applied` 的补丁才会被 `--apply` 处理；已 `applied` 的补丁不会再次合并。

## 五、证据标准（写进 `evidence` 字段）

| 变更类型 | 最低证据要求 |
|---|---|
| `update_search_template` | ≥2 轮搜索 `query_stats` 或 ≥3 条该词线索中同行/无关占比 >50% 的具体线索 ID 与链接，并附 lint 通过说明 |
| `deprecate_keyword` | 连续 2 轮 `wasted_keywords`（≥3 线索 0 入围）或明确同行干扰词证据；`negatives` 类给具体误命中公司样例 |
| `downgrade_tier` | 该场景累计 ≥10 条线索且连续 2 轮 0 入围或 0 回复（区分是市场差还是开发信未发） |
| `update_cert_gate` | 客户邮件原文/官网 supplier requirement 链接/行业法规依据；取消门槛也必须有客户确认依据 |
| `add_component` | 具体客户官网产品页链接、询盘图纸零件描述或已评估线索 ID |
| `add_scenario` | ≥3 家可归并的新同类客户（附 lead_id/官网），或 1 家明确客户 + 1 条行业检索证据 |
