---
name: campaign-brief
description: 获客计划与关键词矩阵（v3.1）。用于分析产品非标零件机会、生成8–12组关键词矩阵、lint自检并建档后直接开搜。
agent_created: true
---

# 获客计划（campaign-brief v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。临时 JSON 用 Write 写 UTF-8。

## 输入
- `product_sold`（必填，我方定制零件/品类）、`region_target`（必填，目标国家/地区）、`category_hint`（可选客户品类英文词）。缺前两项一次问全。

## 步骤

1. **零件机会四问**：按需 Read `{{PACK_ROOT}}/skills/campaign-brief/references/opportunity_analysis.md`。判断：① 非标金属定制件；② 可 CNC 车/铣；③ 中小批量适配；④ 有外购可能；⑤ 认证/材质门槛。
   - ① 或 ② 为低 → 输出「不建议开发」+ 理由 + 替代切入件，**不建计划**。
   - 产出 `component_hypotheses` ≤5 条：`component_name, synonyms(英文), likely_materials, likely_processes, customization_reason, fit_level(high/medium/low)`（可加 `evidence_or_assumption`）。
2. **一次命令检索**：`$Y kb pack "<product_sold> <category_hint或英文提示>" --region "<region_target>" --top 3`。
   - 返回首选 `scenario`（含 `parts/product_terms/buyers/titles/base_query/negatives/signals/cert_gate/tier/origin`）与 `terms.variants` 三组词变体。
   - 未命中换英文产品词再试一次 `kb pack`；仍无命中走 `new_draft`（见下）。
   - 选主场景优先 `origin=user` 或贴合零件假设的高 `tier` 场景。若场景 **`tier="D"`**（高准入暂不推荐）：停下向用户说明门槛与替代场景，用户明确要求继续才往下做。
   - `cert_gate` 为高认证（ISO13485/IATF16949/AS9100/HAF601）时在 `notes` 标「S3 默认 hold，需 approve-hold 放行」。
3. **生成 8–12 组矩阵**：结构细则按需 Read `{{PACK_ROOT}}/skills/campaign-brief/references/keyword_matrix.md`。
   - `class` 五类执行组：`base/identity/signal/scene/channel`（`base+identity` 至少 1 组；`base` 若 `needs_rewrite=true` 先按场景 `buyers` 改写阳性买家块）。
   - 每组必含 7 键：`no`（唯一整数）、`class`、`query`、`negative`、`source`、`customer_type`、`expected_yield`：
     - `query` = `("产品A" OR "产品B") (身份词) (采购信号) <Region> -alibaba -made-in-china -"machine shop" ...`（多词地区加引号）。**不要 `-CNC` 一刀切**，阳性不含 `CNC machining/machine shop` 等同行词。
     - `negative` 只写 `-` 排除词原文（如 `-alibaba -"machine shop"`），且**必须逐字出现在 `query` 里**。
     - `source` 限 `Google / 展会名录 / 众筹平台 / 行业目录 / LinkedIn / App Store / 海关数据`。
     - `customer_type` 写具体客户类型（≥3 种不同类），禁只写 `manufacturer/supplier`。
     - `expected_yield` 必填且数字 ≥5（如 `"≥8"`）。
4. **写 `brief.json` 并自检**：
   - 外层包含 `campaign_record`（或平铺）、`keyword_matrix`、`component_hypotheses`、`taxonomy_match`。
   - `campaign_record` 必填：`campaign_id`（`CAM-{2-4位大写字母地区}-{2-6位品类字母数字}-{2位序号}`，如 `CAM-DE-HUB-01`）、`product_sold`、`region_target`、`region_codes`（如 `["DE"]`）、`industry_l1`（`IND-...`）、`scenario_code`、`app_code`（=scenario_code）、`market_path`、`search_language`、`cert_gate`（schema 9 枚举）、`fit_tier`（场景 tier）、`target_count`（默认 30）、`notes`（可写门槛/备选说明）。`instruction_raw` 可省（工具自动补）。
   - `taxonomy_match` 含 `scenario_code, scenario_name, l1, l2, customer_types, buyer_titles, cert_gate, fit_tier, origin`（`origin` 枚举 `user/legacy/new_draft/curated`）。
   - 跑 `$Y lint matrix brief.json`（已内含逐组 lint terms），`ok:true`（退出码 0）才进下一步；不过按 `issues` 改到通过。
5. **建档/交接**：
   - 子代理模式：只返回上述 4 字段对象，由总控写文件并跑 `$Y crm add-campaign`。
   - 直接模式：自己跑 `$Y crm add-campaign brief.json`（工具再强制矩阵自检、写 `matrix_self_check` 与 `status="进行中"`，自动补 `app_code/target_count/instruction_raw` 等并做 Schema 校验），成功即直接进 S2，不问用户确认矩阵。

### `new_draft` 未命中规则
用未被占用的 `APP-...` 码（可用 `$Y kb scenario <码>` 返回退出码 2 验证未占用），挂现有最接近的 `IND-*` L1 与 L2，`taxonomy_match.origin="new_draft"`、`notes` 写「框架未覆盖新草稿，交 taxonomy-curator 评审」。计划照常过 `lint matrix` 开搜，不在本步手改 `knowledge/`。

## 红线
- 矩阵未过 `lint matrix` 绝不建档、绝不搜索；禁止编造看似存在的库内场景码。
- 用户改词后重跑 `lint matrix` 与 `crm add-campaign`（同 `campaign_id` 覆盖矩阵），再继续补搜。
