---
name: lead-evaluator
description: 线索调研与五维评估（v3.1）。七类页面取证、同行三态判定、能力匹配评分与email_brief，调apply-evaluations写库。
agent_created: true
---

# 线索调研评估（lead-evaluator v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。分数、档位、决策以 `score` / `apply-evaluations` 输出为准。

## 0. 两种模式
- **子代理模式**：只返回 `{"evaluations":[...最多5家]}` JSON（**不写 CRM、不用自己猜 grade/decision**）。
- **直接/总控模式**：把 `evaluations` 数组交 `$Y crm apply-evaluations <file>`（或 stdin 传数组），工具原子完成算分、合并、Schema 校验、状态流转与活动记录。

## 1. 一次加载（省 token）
- 每个子代理只查一次能力：`$Y kb profile --section capabilities`（算工艺匹配）和 `$Y kb profile --section proofs`（拿 `safe_proof_points`+`must_qualify` 写 proof）。客户分类映射需要时再查一次 `$Y kb rules --set buyers --compact`。禁止每家重复查或整读 `company_profile.json`。
- 网页抽取限长（工具见 capability_map 的 `web_fetch` 行）：每家公司 ≤5 个 URL、每页 ≤2500 字符，或 prompt 限定「只提主营/材质/工艺/规模/采购岗位/公开联系方式事实 ≤250 字带 URL，不贴原文」。

## 2. 七类页面取证
七类对应 `page` 枚举：`about`（About）、`products`（Products）、`applications`（Applications）、`manufacturing`（Manufacturing/Production）、`supplier`（Supplier/Procurement）、`contact`（Contact/Impressum）、`careers`（Careers）。
- 填入 `pages_checked`（读到并用于判断的标准枚举值）与 `pages_unreachable`（403/打不开/无独立入口）。重点看：主营卖产品还是卖加工、具名产品系列与金属材质、自有机加还是外协、规模与复购、供应商招募/采购岗位信号。
- `evidence` 每家 ≤6 条最代表性事实：`{"claim":"一句事实","source_url":"https://...","source_type":"official_website 等合法枚举","confidence":"high|medium|low","page":"上述7值或 other"}`（`source_type` 合法枚举：`official_website/official_doc/careers_page/supplier_page/crowdfunding/trade_show/directory/linkedin/news/app_store/search_snippet/other`）。每条 `claim` 必须能对应来源链接，无证据不打分。

## 3. 分类与同行三态
- `account_segment`：`direct_buyer`（品牌/OEM/设备厂）/ `potential_buyer`（Tier1/2、私标代工，需查准入）/ `channel_partner`（分销，有自有品牌优先）/ `competitor` / `unknown`。
- `upstream_role`：模板中文值（`终端品牌方 / OEM/ODM工厂 / 模块集成商 / 产品开发公司 / Tier1供应商 / Tier2供应商 / 合同制造商 / 分销商/贸易商 / 纯机加工厂 / 其他`）。
- `competitor` **字段传三态字符串**（工具自动派生 `competitor_flag`）：
  - `"competitor"`：主营对外加工服务（只有加工能力页无具名自有产品线、文案主语是替人加工）→ 一票否决进 `已评估-剔除`；
  - `"suspected"`：产品与加工并重主次不清 → hold 在 `待筛选` 人工判断；
  - `"not_competitor"`：主营卖自有产品（哪怕有自用 CNC 车间）→ 正常评分。
- `competitor_reason` 写简短事实与 URL（不用整段摘原文）。

## 4. 五维 `dims`（整数或 `"unknown"`）
五个键及满分：`manufacturing_demand`(30)、`outsourcing_likelihood`(25)、`process_capability_fit`(20)、`scale_and_repeatability`(15)、`contactability`(10)。详细锚点按需读 `references/scoring_rubric.md`。
- **严格类型**：只给 `0..满分` 的整数或字符串 `"unknown"`；工具拒绝 `"abc"`、小数、负数或超上限（不会按残缺分硬算）。
- **`contactability` 默认给数值**：既然已查 Contact 页，按公开联系渠道打分——具名负责人/创始人邮箱或对应职位 LinkedIn 8–10，通用 `info@/sales@` 5–7，仅表单 2–4，完全无公开方式 0–1；只有全网渠道都没查到才 `"unknown"`（避免卡在待筛选又进不了 S4）。
- 其他维度查不到证据写 `"unknown"`（不按 0 分；工具自动留待筛选并进今日复核队列）。
- 补充字段：`main_business`（一句话主营，回填进线索供确认卡用）、`employees`、`competitor_reason`、`pages_checked/unreachable`、`component_opportunities`（`[{component_name, fit_level: high|medium|low|unknown}]`）、`custom_part_demand_evidence`、`outsourcing_signal`、`capability_gap`、`hook`（事实→需求→能力 ≤2 句）、`hook_source_url`、`rationale`。`cert_gate` 用场景值或客户官网明确门槛值（工具同步写 `iso_requirement`）。

## 5. `email_brief`（固定 6 字段，A/B 必填非空）
`their_product, part_hypothesis, buying_context, yongsheng_proof, hook, hook_source_url` 六个键全写真实非空字符串（`email_brief` 结构详见 `references/scoring_rubric.md`）。
- `part_hypothesis` 用推导口吻写零件/材质/规格机会；`yongsheng_proof` 从 `proofs` 选并带限定（±0.005 mm 写定位精度+按图确认公差、Ra 0.4 限 small turned parts、**不写任何认证名**）；`hook_source_url` 必须是真实页面 URL。
- `apply-evaluations` 会强制：结果达 A/B（`prioritize/qualify`）时若 6 字段缺一则整批拒绝（`email_brief_incomplete_for_ab`）。若信息不足写不出可靠 brief，把对应无证据维度标 `unknown` 先走人工复核，不要编 URL。

## 6. 工具结果路由（`apply-evaluations` 自动执行）
- `prioritize/qualify`（A/B 无 hold）→ `已评估-入围`（下一动作挖联系人，今天到期）。
- `needs_manual_review`（含高认证未批、`suspected`、维度 unknown）和 `nurture`（C 档）→ 留 `待筛选` 并生成具体 `next_action` + 今日复核任务。
- `exclude/low_priority` → `已评估-剔除`（无跟进任务）。
- 高认证 hold 经用户批准 → 总控 `$Y crm approve-hold <lead_id> cert_gate`；疑似同行核实后由总控重新对该 `lead_id` 调 `apply-evaluations`（仍在 `待筛选` 可直接重评）。
- 汇报需人工判断项时带**公司名+官网+档位/原因**，不只贴 `lead_id`。
