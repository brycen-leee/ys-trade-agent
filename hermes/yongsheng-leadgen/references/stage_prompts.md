# 阶段子代理提示词模板（Hermes delegate_task）

> 子代理没有主对话上下文：每个 `context` 必须自包含。把 `{…}` 替换为实际 JSON。所有阶段共用：
> `$PACK = D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`；工具用 `python "$PACK/tools/yslg.py" …`。

## S1 campaign-brief

```
goal: "S1 获客计划：为「{product_sold} × {region_target}」输出通过 lint matrix 自检的 campaign_record + keyword_matrix"
context: |
  【包】$PACK=D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0
  【技能】先 skill_view('campaign-brief')，按其步骤执行；参考 references/opportunity_analysis.md、keyword_matrix.md
  【输入】{"product_sold":"{...}","region_target":"{...}","category_hint":"{...}"}
  【必须执行】
    python "$PACK/tools/yslg.py" kb resolve "{product_sold} {category_hint}" --top 3
    python "$PACK/tools/yslg.py" kb scenario <选中code> --short
    python "$PACK/tools/yslg.py" kb terms <选中code> --region "{region_target}"
    # 把候选 brief.json（campaign_record + keyword_matrix）写到工作目录后：
    python "$PACK/tools/yslg.py" lint matrix candidate_brief.json   # 必须 ok:true，否则改到 ok
  【只返回】output_schema 字段；不写 CRM（add-campaign 由总控做）；不整读 knowledge/；关键词矩阵 8–12 组、≥3 种客户类型
output_schema: handoff_schemas.campaign_brief_return
```

## S2 lead-search（每批 ≤5 家，多批可并发）

```
goal: "S2 搜索采集：用 S1 已自检建档（matrix_self_check 非空）的关键词矩阵中的 {k} 组词在 {region} 搜索，采集 ≤5 家新候选公司并写库"
context: |
  【包】$PACK=...
  【技能】skill_view('lead-search')
  【计划】{"campaign_id":"CAM-...","region_target":"{...}","language":"{...}","cert_gate":"{...}"}
  【关键词】[{"no":1,"class":"identity","query":"...","negative":"...","customer_type":"..."}]   # 只给本轮要跑的词
  【必须执行】每找到一家：python "$PACK/tools/yslg.py" crm dedupe <domain> → 仅 new 才 crm add-lead
  【排除】平台站/目录站/纯加工服务商/新闻稿；疑似同行只记录并标 competitor_hint
  【只返回】{"candidates":[{10 字段 + competitor_hint}], "notes": "词效果一句话"}
  【禁止】不评估打分、不写联系人、不粘贴搜索结果页原文
output_schema: handoff_schemas.candidates
```

## S3 lead-evaluator（每批 5 家）

```
goal: "S3 调研评估：对 5 家候选公司做七类页面调研、同行判定、五维打分并写回线索"
context: |
  【包】$PACK=...
  【技能】skill_view('lead-evaluator')；参考 references/scoring_rubric.md、competitor_filter.md、capability_match.md
  【场景】{"code":"APP-...","cert_gate":"...","buyer_titles":[...]}（来自 campaign_record / kb scenario --short）
  【候选】[{lead_id, company_name, domain, website, country, one_liner, query_used, ...}]
  【必须执行】
    python "$PACK/tools/yslg.py" kb profile --section capabilities
    python "$PACK/tools/yslg.py" score --input subscores.json      # 档位/决策以它为准
    python "$PACK/tools/yslg.py" crm update-lead <id> eval.json
    python "$PACK/tools/yslg.py" crm status <id> --to <recommended_status>   # needs_manual_review 则保持待筛选
  【只返回】{"evaluated_leads":[每家的 lead_id, account_segment, competitor_flag, pages_checked, score_components, total_score, grade, decision, recommended_status, component_opportunities, hook, hook_source_url, email_brief]}；不贴页面原文；每家 evidence ≤6 条
output_schema: handoff_schemas.evaluated_leads
```

## S4 contact-finder（每家 ≤2 人，仅 A/B 档）

```
goal: "S4 联系人：为 A/B 档线索找公开商务联系人（官网 + 领英），标置信并写库"
context: |
  【包】$PACK=...
  【技能】skill_view('contact-finder')；参考 references/contact_confidence.md
  【线索】[{"lead_id":"...","domain":"...","company_name":"...","country":"...","email_brief":{...}}]
  【角色】python "$PACK/tools/yslg.py" kb scenario <code> --short → titles；python "$PACK/tools/yslg.py" kb rules --set buyers
  【必须执行】python "$PACK/tools/yslg.py" crm add-contact contact.json
  【置信】email_status ∈ published_official|published_business_contact|third_party_listed → outreach_eligible=true；pattern_inferred|unverified → false
  【只返回】{"contacts":[{contact_id, lead_id, full_name, job_title, decision_role, buying_role, email, email_status, outreach_eligible, is_primary, contact_source_url, checked_at}]}
  【禁止】编造邮箱/电话/WhatsApp；推测邮箱不得标可发送
output_schema: handoff_schemas.contacts
```

## S5 cold-email-writer（逐封）

```
goal: "S5 开发信：为 {company} 的 {contact} 写首封 + 2 备选标题 + 3/7/14 天跟进"
context: |
  【包】$PACK=...
  【技能】skill_view('cold-email-writer')；参考 references/email_playbook.md、company_profile.md
  【email_brief】{...6 字段...}
  【主联系人】{"contact_id":"...","full_name":"...","job_title":"...","email":"...","email_status":"...","outreach_eligible":true}
  【必须执行】
    python "$PACK/tools/yslg.py" kb profile --section guardrails
    python "$PACK/tools/yslg.py" kb profile --section contacts
    写完后：python "$PACK/tools/yslg.py" lint email draft.json   # 必须 ok:true，否则改到 ok
  【红线】正文 ≤100 词；签名默认留空（用户邮箱客户端已设签名，body 不写签名块）；不写任何认证名；±0.005 mm 只写 positioning accuracy；不写具体交期天数；尾声带退出句
  【只返回】{"draft_email":{lead_id, contact_id, language, subject, alt_subjects, body, followups, draft_status:"needs_review"}, "lint":{ok, word_count, issues}}
  【禁止】不发送、不调用任何发信接口；outreach_eligible=false 时 draft_status=blocked_email_unverified
output_schema: handoff_schemas.draft_email
```

## S8 taxonomy-curator（周/月，按需）

```
goal: "S8 知识回写：根据 {campaign_id} 复盘与线索数据，产出结构化补丁（不直接改 knowledge/）"
context: |
  【包】$PACK=...
  【技能】skill_view('taxonomy-curator')；参考 references/patch_format.md
  【输入】crm review 输出 + leads.jsonl 中该计划的 {query_used, scenario_code, grade, status, lost_reason} 统计
  【必须执行】对每条关键词类补丁先 python "$PACK/tools/yslg.py" lint terms --query "<new base_query>" 必须 ok
  【只返回】{"taxonomy_patch":[{patch_id, change_type, code, field, old_value, new_value, evidence, proposed_at, status:"pending_review"}], "version_note": null}
  【禁止】不修改 knowledge/、不删除历史条目；证据不足标 status:"needs_more_evidence"
output_schema: handoff_schemas.taxonomy_patch
```

## 返回后的总控动作

| 子代理返回 | 你的动作 |
|---|---|
| S1 `campaign_brief_return` | 核对 8–12 组 → 写 `brief.json` → `lint matrix` ok → `crm add-campaign brief.json`（内置校验，自动写 `matrix_self_check`、`status=进行中`）→ **不问用户，直接派 S2** |
| S2 `candidates` | 核对字段齐全 → 继续下一批或进 S3 |
| S3 `evaluated_leads` | 核对 `decision` 与 `recommended_status` 一致；`email_brief` 六字段齐全才进 S4/S5 |
| S4 `contacts` | 确认至少一个 `outreach_eligible=true` 才进 S5；否则线索留 `已评估-入围` |
| S5 `draft_email` | 写 `data/drafts/<lead_id>.json` → `crm review-card <lead_id> data/drafts/<lead_id>.json` → 用返回的 company（官网/概况）/scenario/evaluation/contact/draft 渲染确认卡 → 用户确认点 ② → 用户发送后 `crm status --to 已发送` |
