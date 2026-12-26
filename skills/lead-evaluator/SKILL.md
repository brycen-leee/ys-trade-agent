---
name: lead-evaluator
description: 对候选公司做官网七类页面调研、同行判定与 100 分五维评分：判断主营是卖产品还是卖加工服务，定客户类型，逐维打分（unknown 不按 0 分），用 yslg.py score 计算档位与决策，产出可写进开发信的切入点与 email_brief。当用户说「评估这批线索」「这家公司值不值得开发」「是不是同行」「打分」时使用。信息不足标 needs_manual_review，不得猜测补全。
---

# 线索调研与评估（lead-evaluator v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

把「看起来像客户」变成「值得花时间开发」。**分数、档位、决策由 `yslg.py score` 计算，你只负责按证据打分。**

## 输入

| 字段 | 来源 | 说明 |
|---|---|---|
| `candidates` | lead-search，每批 5 家 | 含 `lead_source_url`、`lead_id`、`domain` |
| 场景信息 | campaign-brief / `kb scenario CODE --short` | 目标客户类型、认证门槛、零件机会 |
| 能力档案 | `python tools/yslg.py kb profile --section capabilities` | 设备、精度、材料、批量 |

## 步骤（每家走一遍，5 家一批）

### 第 1 步：读七类页面，记录读了哪些

| 页面 | 判断什么 | 证据 `page` |
|---|---|---|
| About us | 主营、成立年份、规模、自有工厂 | `about` |
| Products | 有无具名产品系列、是否含金属件、是否按图定制 | `products` |
| Applications | 产品用在什么设备/场景 | `applications` |
| Manufacturing | 有无自有机加工、是否外购 | `manufacturing` |
| Supplier / Procurement | 供应商招募、采购岗位 | `supplier` |
| Contact | 所在国、联系人线索 | `contact` |
| Careers | 在招采购/工程/供应链/NPI 岗位 | `careers` |

- 记录 `pages_checked`（读到并用于判断的）与 `pages_unreachable`（打不开/JS 空壳/403）。
- 每条 `evidence`：`{"claim": 一句话, "source_url": 链接, "source_type": 枚举, "confidence": high|medium|low, "page": 类型}`；`source_type` 取 `official_website / careers_page / supplier_page / crowdfunding / trade_show / directory / linkedin / news / app_store / other`。
- **不要只看标题/首页就下结论**；页面打不开才降级（用领英/目录补充，`evidence` 注明「信息源有限」并进 `pages_unreachable`）。
- 原文不粘贴；每家只保留 ≤6 条 evidence。

### 第 2 步：客户类型分类（`kb rules --set buyers`）

`account_segment` 五选一：`direct_buyer`（产品 OEM/自有品牌/设备制造商/DTC 品牌）、`potential_buyer`（Tier1/2、private label、合同制造商，需查准入）、`channel_partner`（分销/进口，有自有品牌才优先）、`competitor`（主营对外加工服务）、`unknown`（信息不足）。
同时回填模板口径 `upstream_role`（终端品牌方 / OEM/ODM工厂 / 模块集成商 / 产品开发公司 / Tier1供应商 / Tier2供应商 / 合同制造商 / 分销商/贸易商 / 纯机加工厂 / 其他）。

### 第 3 步：同行判定（读 `references/competitor_filter.md`）

看三件事：① 主营（首屏/About 把什么放最前）；② 产品页有无具名产品系列；③ 文案说 `we machine parts for…` 还是 `our products are used in…`。
- `competitor` → `competitor_flag=true`，`competitor_reason` 引官网原文，`decision=exclude`，不进联系人挖掘。
- `not_competitor` → 有自用 CNC 线的产品公司照常评分。
- `suspected`（产品+加工并重、主次不清）→ `competitor_flag=true`，`decision=needs_manual_review`，不排除也不进 A/B 档。

### 第 4 步：五维打分（读 `references/scoring_rubric.md`）

| 维度 | 满分 | 判断 |
|---|---|---|
| `manufacturing_demand` | 30 | 对方产品是否可能需要非标精密金属件（按图定制） |
| `outsourcing_likelihood` | 25 | 外购信号：招聘采购/供应链/NPI、供应商页、众筹量产、无自有工厂、多 SKU |
| `process_capability_fit` | 20 | 材料/工艺/精度/批量是否落在甬升能力内（对照 `capability_match.md`） |
| `scale_and_repeatability` | 15 | 多产品线、复购、持续生产；>200 人降档 |
| `contactability` | 10 | 公开渠道能否找到相关商务联系人（未调研可记 unknown，由联系人阶段补） |

- 每个维度给 **分数或 `"unknown"`** + 一句依据（对应 evidence）。
- 打分后**必须**调用工具，以工具输出为准：
```bash
python tools/yslg.py score --input subscores.json
# {"lead_id":"LEAD-20261220-001","competitor":"not_competitor","cert_gate":"无强制认证",
#  "dims":{"manufacturing_demand":26,"outsourcing_likelihood":18,"process_capability_fit":16,
#          "scale_and_repeatability":10,"contactability":6},"evidence_count":4}
```
工具返回 `total_score`、`grade`、`tier`、`decision`、`recommended_status`、`unknown_dimensions`、`flags` —— 原样写回线索，**不自行改档**。

### 第 5 步：写切入点与 `email_brief`

- `hook` = 对方一个具体事实 → 需求推导 → 我方能力指标，≤2 句；同时记 `hook_source_url`。
- `email_brief`（交给 cold-email-writer，5 个字段，不写邮件）：
```json
{"their_product":"T6 forged wheel line with multi-fitment hub bores","part_hypothesis":"hub-centric spacers & adapters in 6061/7075, small batches per fitment",
 "buying_context":"Careers 页在招 Sourcing Manager；多 SKU 多配色","yongsheng_proof":"8 machining centers ±0.005 mm positioning accuracy, 100% CMM inspection",
 "hook":"multi-fitment wheels need several spacer sizes in small batches","hook_source_url":"https://www.acmewheel.com/products"}
```

### 第 6 步：写回线索库

```bash
python tools/yslg.py crm update-lead LEAD-20261220-001 eval.json     # 覆盖评估字段
python tools/yslg.py crm status LEAD-20261220-001 --to 已评估-入围    # 或 已评估-剔除 / 保持待筛选（needs_manual_review）
```
`eval.json` 至少含：`account_segment`、`upstream_role`、`main_business`、`employees`、`competitor_flag`、`competitor_reason`、`pages_checked`、`pages_unreachable`、`score_components`、`total_score`、`fit_score`、`grade`、`tier`、`decision`、`component_opportunities`、`custom_part_demand_evidence`、`outsourcing_signal`、`capability_gap`、`hook`、`hook_source_url`、`email_brief`、`rationale`、`iso_requirement`、`evidence`（合并原 evidence）、`demand_evidence`。

## 输出示例（单家）

```json
{"lead_id":"LEAD-20261220-001","account_segment":"direct_buyer","upstream_role":"终端品牌方",
 "competitor_flag":false,"competitor_reason":null,"pages_checked":["about","products","careers","contact"],"pages_unreachable":[],
 "score_components":{"manufacturing_demand":26,"outsourcing_likelihood":18,"process_capability_fit":16,"scale_and_repeatability":10,"contactability":6},
 "total_score":76,"grade":"B","tier":"B","decision":"qualify","recommended_status":"已评估-入围",
 "component_opportunities":[{"component_name":"hub-centric spacer / wheel adapter","fit_level":"high"}],
 "custom_part_demand_evidence":"Products 页列出多孔距 spacer 与 adapter 系列，按车型适配",
 "outsourcing_signal":"Careers 页在招 Sourcing Manager","capability_gap":[],
 "hook":"T6 forged line 按车型多孔距适配，需要多品种小批量垫片","hook_source_url":"https://www.acmewheel.com/careers",
 "email_brief":{"their_product":"...","part_hypothesis":"...","buying_context":"...","yongsheng_proof":"...","hook":"...","hook_source_url":"..."},
 "rationale":"需求与能力匹配，外购信号明确，规模适中",
 "evidence":[{"claim":"产品含锻造轮毂与适配垫片","source_url":"https://www.acmewheel.com/products","source_type":"official_website","confidence":"high","page":"products"}]}
```

## 质量红线

- 无 `evidence` 不得评分；`claim` 必须能对应 `source_url`。
- 确认同行一律排除；疑似同行不进 A/B 档。
- 高认证门槛（ISO13485/IATF16949/AS9100/HAF601）最高 B、标「需用户确认」（工具会自动处理）。
- 不得把「查不到」写成「不匹配」：要么给分 + 依据，要么写 `unknown`。
- 切入点必须基于对方页面上的具体事实，不编造。
- 档位/决策与 `score` 输出不一致 → 以工具为准，重跑。
- 需要用户判断时（`needs_manual_review` / 疑似同行 / 高认证门槛），清单每行必须带**公司名、官网、档位/分数、待判断的维度或理由**；不得只给 `lead_id` 或只写「信息不足」。

## 失败处理

| 情况 | 处理 |
|---|---|
| 官网打不开 | 用领英/目录评估，`pages_unreachable` 记录，`evidence` 注明信息源有限 |
| 信息太少无法判断 | 相关维度记 `unknown` → 工具返回 `needs_manual_review` |
| 规模明显过大（>200 人） | 仍记录，规模维度低分，tools 输出 B/C，备注「产能不完全匹配」 |
| 疑似同行不确定 | `competitor:"suspected"` → `needs_manual_review`，交用户 |
| 页面信息矛盾 | 以官方页面为准，矛盾点写 `rationale` |
