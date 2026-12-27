---
name: taxonomy-curator
description: 知识库与类目经验维护（v3.1，非每轮运行）。复盘产出补丁提案，经用户批准后由工具原子合并knowledge。
agent_created: true
---

# 类目与知识维护（taxonomy-curator v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。
> 独立按需运行（周/月复盘后或用户点名），日常获客 S1–S6 不加载。六类补丁的精确字段规则与 `add_scenario` 30 字段见 `references/patch_format.md`（写提案前读一次即可）。

## 1. 补丁生命周期（全程工具写，禁止手改文件）

1. **提案**（LLM 生成补丁数组写 UTF-8 `proposals.json`）：
   ```
   $Y kb propose-patches proposals.json
   ```
   工具校验每条 `change_type / code / new_value / evidence`（关键词类自动跑 lint），自动分配唯一 `patch_id`（`PATCH-YYYYMMDD-NNN`），以 `status="pending_review"` 原子写入 `data/patches.jsonl`。**不改 `knowledge/` 任何文件。** 校验失败整批拒绝，不产生半截记录。
2. **用户批准**：把提案表展示给用户后停下。用户明确批准具体编号后运行：
   ```
   $Y kb approve-patches --ids PATCH-...001,PATCH-...003 --approved-by "<批准人>"
   ```
   只把指定补丁状态改为 `approved`，仍不改 `knowledge/`。
3. **预演与原子合并**：
   ```
   $Y kb apply-patches --ids PATCH-...001          # dry-run 预览（不写盘；不带 --apply 可预览 approved/pending_review）
   $Y kb apply-patches --apply --approved-by "<批准人>" --ids PATCH-...001
   ```
   - `--apply` 默认只合并 `approved` 补丁（不给 `--ids` 时合并全部 `approved`），必须给 `--approved-by`。工具检查全局不变量（场景码唯一、`l1/l2` 有效、30 字段齐），先备份 3 个知识文件和 `patches.jsonl` 到 `data/backups/kb-<时间戳>/`，再原子写入知识文件并把对应补丁标为 `applied`（带 `applied_at`）。`applied` 不会重复合并。

## 2. 证据输入与采集（不整读知识库/线索表）
- 复盘：`$Y crm review [--campaign <ID>]`（拿漏斗、`sent_to_replied`、`wasted_keywords`、`overdue_a_details`）。
- 场景现状：`$Y kb scenario <CODE> --short`；改词先自测 `$Y lint terms --query "<新 base_query>"`。
- 需要词级线索归因时：写一个短 Python 临时脚本在本地聚合 `leads.jsonl` 的 `query_used`（剥离 `@p\d+`）、`grade`、`status`，只把 **≤30 行聚合结果**打印进上下文，不整表 `Read/cat`。
- 新场景候选先看 `$Y kb pack "<关键词>"` 是否真能归进现有场景（**能归进就不新建场景码**）。

## 3. 六类补丁触发与一句话结构（细则以 `patch_format.md` 为准）

| `change_type` | 触发条件 | `field` / `new_value` 摘要 |
|---|---|---|
| `update_search_template` | `base_query` 连续两轮同行 >50% 或零有效产出 | `field="base_query"`，`new_value` 新查询串（过 lint） |
| `deprecate_keyword` | 单词连续 2 轮零入围/高同行干扰 | `field="negatives"` 给排除词（自动拼进 base_query 生效）；或 `field="product_terms"` 移除词（**该词不得在 base_query 里**，先改模板再移） |
| `downgrade_tier` | 连续两轮 0 入围或 0 回复且样本 ≥10 | `field="tier"`，只能降档（S>A>B>C>D），不能升 |
| `update_cert_gate` | 官网/客户邮件明确要求或确认取消认证 | `field="cert_gate"`，`new_value` 为 9 个认证枚举之一，`evidence` 附链接 |
| `add_component` | 新零件名未被该场景覆盖 | `field="parts"`（或 `shapes`），`new_value` 为词或数组（工具同步 catalog 与 `parts_zh`） |
| `add_scenario` | 现有 L3 归不进的新客户群（≥3 家同类，或 1 客户+1 行业证据） | 外层 `code` 为新码（不与现有重复），`field="scenario"`，`new_value` 为新场景对象（必填 `name/l1/l2/base_query/product_terms`；`l2` 必须属于 `l1`） |

## 4. 工作流（给用户看的汇报格式）
1. 跑 `propose-patches` 后输出补丁表：`patch_id | change_type | code | 变更内容摘要 | 证据 | lint`；明确写「当前均为 pending_review，**尚未修改知识库**，请确认批准哪几条」，并停轮。
2. 用户批准后执行 `approve-patches` → `apply-patches`（先 dry-run 再 `--apply`）→ 轻量回归：
   - `$Y kb pack "<新场景或改动场景词>" --region Germany` 能命中目标场景；
   - `$Y kb scenario <CODE> --short` 与 `$Y kb terms <CODE> --region Germany` 返回正常。
3. 汇报版本号与已应用 `patch_id`、备份目录路径，并提示用户 git 提交知识库变更。

## 红线
- 补丁必须有可追溯证据；不凭空造场景、不借降档命令升档、不把同行词写进阳性查询。
- 不手改 `knowledge/*.json`、`acquisition_index.jsonl` 或 `patches.jsonl` 行内 `status`。
