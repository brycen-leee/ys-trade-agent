# Hermes 阶段子代理提示词模板（v3.1 · `delegate_task(tasks=[...])`）

> 用法：主会话读 `handoff_schemas.json`，取对应 schema 对象传给 `tasks[i].output_schema`。
> 每个 `context` 必须自包含：子代理看不到主对话；工具路径写**完整绝对路径**（本机默认 `D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py`），不要依赖跨 `terminal` 环境变量。
> **所有子代理共同禁令**：禁止执行任何 `crm add-*`、`crm update-*`、`crm status`、`crm submit-review`、`crm approve-email` 等写库命令（CRM 由主会话串行写）；禁止整读 `knowledge/`、`data/*.jsonl`；禁止粘贴网页原文；`web_extract` 传 `char_limit: 2500`；临时 JSON 用 `write_file(path, content)` 写 UTF-8，禁止 PowerShell `>` 重定向中文 JSON。

## S1 `campaign-brief`（`output_schema = handoff_schemas["campaign_brief_return"]`）

```json
{
  "goal": "S1 获客计划：为「{product_sold} × {region_target}」做零件机会分析并输出通过 lint matrix 的 campaign_record + keyword_matrix",
  "context": "【技能】先调 skill_view(name=\"campaign-brief\") 按其步骤执行；需要细节再 skill_view(name=\"campaign-brief\", file_path=\"references/keyword_matrix.md\")。\n【输入】{\"product_sold\":\"...\",\"region_target\":\"...\",\"category_hint\":\"...\"}\n【工具】Y = python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\"\n【必跑】\n1. Y kb pack \"<产品+客户品类提示>\" --region \"<目标地区>\"（一条命令返回场景、parts、3 个词变体；不够再换 query 跑一次 kb pack）\n2. Y kb profile --section guardrails\n3. 做零件机会四问（见 references/opportunity_analysis.md）：若前两问为低输出 notes 说明不建议开发（但 output_schema 仍需最小合法骨架或说明）；命中场景 fit_tier=D 时在 campaign_record.notes 写「D档高门槛场景，需用户确认开搜」。\n4. 写 8–12 组 keyword_matrix（class ∈ base/identity/signal/scene/channel，≥3 种具体客户类型，source 用 Google/展会名录/众筹平台/行业目录/LinkedIn 等枚举；每组 negative 字段里的词必须也出现在 query 中，expected_yield 如 '≥6'）。legacy 场景 base 若 needs_rewrite=false 可直接用或微调。\n5. 用 write_file 把 {campaign_record, component_hypotheses, taxonomy_match, keyword_matrix} 写到 UTF-8 临时文件，跑 Y lint terms（逐组 --query）和 Y lint matrix <临时文件>，必须退出码 0 / ok:true。\n【只返回】output_schema 定义的 4 个字段；campaign_record 不要填 matrix_self_check/status（由主会话 add-campaign 自动写）；不写 CRM。",
  "output_schema": "（填 handoff_schemas.campaign_brief_return 完整对象）"
}
```

## S2 `lead-search`（`output_schema = handoff_schemas["lead_search_return"]`）

```json
{
  "goal": "S2 搜索采集：执行指定的 2–4 组关键词，返回最多 5 家新候选公司（不写库）",
  "context": "【技能】skill_view(name=\"lead-search\")\n【计划】campaign_id={campaign_id}, scenario_code={scenario_code}, region={region_target}, language={search_language}, cert_gate={cert_gate}\n【本轮分配的词】[{no, class, query, source, customer_type}]\n【工具与方式】优先用 web_search(query=..., limit=8) 搜索（搜索词用上面 query；平台站太多时追加 -site:alibaba.com 重搜一次）；可用 web_extract(urls=[候选官网URL], char_limit=2000) 核验一句话业务。若只能用 browser_exec 则只抽字段。\n【抽取与排除】返回 ≤5 家非重复候选：排除 B2B 平台店（alibaba/made-in-china/1688/amazon/aliexpress/ebay 店铺页）与标题/简介主营对外加工服务（CNC machining service / machine shop / contract machining）的公司；有自用 CNC 但主营卖产品的保留；产品+加工并重标 competitor_hint=suspected。头部超大厂只记不深挖（员工远超大厂承接范围跳过）。\n【字段】company_name, domain(小写去www), website, country, one_liner, customer_type_guess, metal_part_signal(具体金属件线索), query_used(含实际页码 @p1/@p2), lead_source_url(具体产品/首见页链接), source_channel(必须中文枚举如 Google搜索/展会名录/众筹平台/行业目录/LinkedIn), evidence(1–2条含 claim/source_url/source_type='official_website' 或 'search_snippet')。不要输出 lead_id/status（主会话 add-lead 生成）。\n【只返回】{candidates:[...], query_stats:[{query_no,found,peer_hits,note}], notes}",
  "output_schema": "（填 handoff_schemas.lead_search_return 完整对象）"
}
```

## S3 `lead-evaluator`（`output_schema = handoff_schemas["evaluations"]`）

```json
{
  "goal": "S3 调研评估：对这批最多 5 家候选做七类页面取证、同行三态、五维评分与 email_brief（不写库）",
  "context": "【技能】skill_view(name=\"lead-evaluator\")；评分锚点按需 skill_view(name=\"lead-evaluator\", file_path=\"references/scoring_rubric.md\")、同行规则 file_path=\"references/competitor_filter.md\"\n【场景】code={scenario_code}, cert_gate={campaign_cert_gate}, parts={scenario_parts}, titles={buyer_titles}\n【候选】[{lead_id, company_name, domain, website, country, main_business, query_used, lead_source_url, evidence}]\n【能力查询】python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\" kb profile --section capabilities 和 --section guardrails（每子代理各跑一次即可，不重复）\n【七页取证】About / Products / Applications / Manufacturing / Supplier / Contact / Careers。用 web_extract(urls=[同公司≤5个URL], char_limit=2500) 分批抽正文，只摘事实；读不到的写 pages_unreachable。pages_checked 用 about/products/applications/manufacturing/supplier/contact/careers 标准值。\n【同行三态】competitor ∈ not_competitor | suspected | competitor（competitor=主营对外加工服务；suspected=产品+加工主次不清）。不要用 boolean 代替 competitor。\n【五维子分】dims 五键：manufacturing_demand(0-30), outsourcing_likelihood(0-25), process_capability_fit(0-20), scale_and_repeatability(0-15), contactability(0-10)。contactability 依据 Contact 页/领英公开联系方式给分（具名商务/创始人 8-10、通用邮箱 5-7、仅表单 2-4、完全无 0-1），只有连 Contact/领英/目录都查不到时才写 \"unknown\"。其他维度无证据写 \"unknown\" 不按 0 分。\n【试算】把单家输入（lead_id, dims, competitor, cert_gate, no_metal_need）写临时 JSON 后跑 python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\" score --input <file> 确认可算分（invalid_score_input 要改合法再返回）。不需要自己猜 grade/decision，主会话 apply-evaluations 以工具为准。\n【A/B 预备 email_brief】必须 6 字段齐全：their_product, part_hypothesis, buying_context, yongsheng_proof（只能用 safe_proof_points/must_qualify 口径：±0.005 mm positioning accuracy — final part tolerance confirmed per drawing，Ra 0.4 限 small turned parts，不写认证名），hook（具体事实→需求→能力 ≤2句）, hook_source_url（真实来源URL）。若为确认同行/明显低分，email_brief 可填已查到的事实字符串，不得编造。\n【只返回】{evaluations:[每家完整对象，evidence ≤6 条]}；不写 CRM。",
  "output_schema": "（填 handoff_schemas.evaluations 完整对象）"
}
```

## S4 `contact-finder`（`output_schema = handoff_schemas["contacts"]`）

```json
{
  "goal": "S4 联系人挖掘：为给定 A/B 档入围公司各找最多 2 名公开商务联系人（不写库）",
  "context": "【技能】skill_view(name=\"contact-finder\")；置信说明按需 skill_view(name=\"contact-finder\", file_path=\"references/contact_confidence.md\")\n【线索】[{lead_id, company_name, domain, website, country, scenario_code, email_brief_their_product}]\n【角色】可用 python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\" kb scenario <code> --short 一次取 titles（多线索合并场景只查一次）。优先级：小公司 Founder/CEO/Owner → Supply Chain/Operations → Purchasing/Sourcing/Buyer → Product Manager/Engineering；找不到具名时可用官网公开 info@/sales@ 作兜底（decision_role='客服(兜底)'、buying_role='general_contact'、full_name 填部门名如 'Sales Department'，notes 注明部门邮箱兜底）。\n【来源】官网 Contact/About/Team/Impressum + LinkedIn 公开资料（可用 web_extract char_limit=2500）或公开展会名录。邮箱必须有来源链接；可按 first.last@domain 推测格式但必须标 pattern_inferred 且邮箱仍如实写出；无 MX/无来源不编造。域名 MX 可用 terminal 跑 python 标准库 socket/dns 不可用时只检查官网是否公布。\n【email_status】published_official(官网个人邮箱)|published_business_contact(官网商务/部门邮箱)|third_party_listed(展会/目录/领英公开)|pattern_inferred(格式推测)|unverified(未核实)|not_found。\n【只返回】{contacts:[{lead_id, full_name, job_title, decision_role(枚举), buying_role(枚举), email(或null), email_status, email_source_url, linkedin_profile_url, phone, whatsapp, contact_source_url, is_primary(首选那个填true其余false或不填), checked_at(YYYY-MM-DD), notes}]}。不要输出 outreach_eligible（工具强制计算）；每家最多 1 个 is_primary=true。找不到就不返回该公司的 contact（由主会话记 notes）。",
  "output_schema": "（填 handoff_schemas.contacts 完整对象）"
}
```

## S5 `cold-email-writer`（`output_schema = handoff_schemas["draft_email"]`）

```json
{
  "goal": "S5 开发信：为单家公司的一个已验证联系人写首封+2备选标题+3/7/14跟进并通过 lint email",
  "context": "【技能】skill_view(name=\"cold-email-writer\")；写法示例按需 skill_view(name=\"cold-email-writer\", file_path=\"references/email_playbook.md\")\n【email_brief 6字段】{...}\n【主联系人】{contact_id, full_name, job_title, email, email_status}（主会话已确认 outreach_eligible=true，未通过不会派你）\n【红线与词数】首封正文 ≤100 词（务必压到 ≤95 词保险）；subject ≤60 字符不含 FREE/感叹号/全大写；alt_subjects 恰好 2 个同样规则；followups 恰好 3 项 day 为 3,7,14，词数上限分别 ≤50/≤40/≤40，每封尽量带简短退出句（如 Not relevant? Reply \"no\".）以便 lint 零 warning。首封必须有英文退出句 If this isn't relevant, just reply \"no\" and I won't follow up.（或对应目标语言等效句）。\n【能力表述】±0.005 mm 只能写 machining centers with ±0.005 mm positioning accuracy 且附近带 final part tolerance confirmed per drawing（任何 holding/guaranteed ±0.005 都会报错）；Ra 0.4 必须带 on small turned parts；绝不出现任何 ISO/IATF/AS9100/NADCAP/认证词；不写具体交期天数、MOQ 数字、客户品牌名、{FirstName} 等花括号占位符；正文默认不写签名块（Best regards 留空由邮箱客户端追加）。称呼用 Hi {真实FirstName},（填入真实名字，不能留字面花括号）。\n【必跑校验】用 write_file(path=\".../draft_<lead_id>.json\", content=...) 把 draft_email 对象写入临时文件，运行 python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\" lint email <临时文件>，退出码必须为 0 且返回 ok:true（若 issues 里只有 severity=warn 也可通过，但建议补退出句清零 warning）。不 ok 必须改到 ok。\n【只返回】{\"draft_email\":{lead_id, contact_id, language, subject, alt_subjects, body, followups}, \"lint\":{\"ok\":true, \"word_count\":N}}。不发送、不写 CRM。",
  "output_schema": "（填 handoff_schemas.draft_email 完整对象）"
}
```

## S8 `taxonomy-curator`（`output_schema = handoff_schemas["taxonomy_patch"]`）

```json
{
  "goal": "S8 经验回写：根据指定 Campaign 的复盘与关键词表现提出结构化知识补丁（只提案不合并）",
  "context": "【技能】skill_view(name=\"taxonomy-curator\")；格式说明可用 skill_view(name=\"taxonomy-curator\", file_path=\"references/patch_format.md\")\n【复盘 JSON】{crm review 紧凑 JSON}\n【词表现样本】[{query_base, leads, qualified_count, lost_reasons}]（主会话从 leads 按剥离 @p 后的 query_base 聚合提供，避免子代理整读 leads.jsonl）\n【规则】六类 change_type：update_search_template(field=base_query, new_value 必须过 lint terms)、deprecate_keyword(field=negatives 加排除词 或 product_terms 移除词但不得与 base_query 冲突)、downgrade_tier(只能降不能升)、update_cert_gate(标准认证枚举)、add_component(field=parts 或 shapes)、add_scenario(需真实客户证据，给 code 不与现有重复，l1/l2 必须在现有 taxonomy 中且归属一致)。每条必须附具体证据（线索ID+链接或聚合数字）。不填 patch_id/status（kb propose-patches 自动生成）。\n【只返回】{\"taxonomy_patch\":[...]}。",
  "output_schema": "（填 handoff_schemas.taxonomy_patch 完整对象）"
}
```

## 主会话收到子代理返回后的固定处理顺序

| 返回类型 | 主会话动作 |
|---|---|
| `campaign_brief_return` | 检查四槽位与 tier=D 门槛 → `write_file` 写 `data/work/<cid>/brief.json` → `lint matrix` ok → `crm add-campaign` → 直接派 S2 |
| `lead_search_return` | 合并多批候选（同域名只留一条）→ `write_file` 写数组 → `crm add-lead` → 用返回 `items` 建立 `domain→lead_id` 映射，把含 `lead_id` 的完整候选传给 S3 |
| `evaluations` | `write_file` 写数组 → `crm apply-evaluations` → 工具输出覆盖 grade/decision/status；检查返回数组长度是否等于送入 lead_id 数，缺漏用主会话代补或重派缺的那几家（子代理没写库所以重派安全） |
| `contacts` | `write_file` 写数组 → `crm add-contact` → 从工具返回 `outreach_eligible/is_primary` 选每家公司首选可发联系人（必要时先 `crm update-contact <cid> {"is_primary":true}` 指定）→ 才派 S5 |
| `draft_email` | 校验返回 `lint.ok=true`（总控仍可抽查一次 `lint email`）→ `write_file` 写 `data/drafts/<lead_id>.json`（加 `draft_status:"needs_review"`）→ `crm submit-review <lead_id>` → 五段渲染 `review_card` 停在确认点 ② |
