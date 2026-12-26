# 数据模型（v3.0 · jsonl 为源，模板 xlsx 为视图）

> 原则：一家公司一条 `leads.jsonl`；联系人与活动作为子记录；所有写入走 `yslg.py crm`。
> 字段完整定义见 `schemas/lead_record.v3.schema.json`、`contact.v3.schema.json`、`activity.v3.schema.json`、`campaign_brief.v3.schema.json`；与模板 48/16/14 列的对应见 `schemas/template_to_v3_mapping.json`。

## 一、`leads.jsonl`（对应模板「线索库」48 列）

### 1. 身份与来源（入库必填）

| 字段 | 类型 | 说明 | 模板列（key） |
|---|---|---|---|
| `lead_id` | string | `LEAD-YYYYMMDD-NNN`，工具生成 | lead_id |
| `campaign_id` | string | 所属计划 | campaign_id |
| `domain` | string | 去重主键（归一化：去协议/www/端口/路径） | domain |
| `company_name` | string | 公司名 | company_name |
| `website` | uri | 官网 | website |
| `country` | string | 国家（中文或英文名） | country |
| `country_iso2` | string | 两位国家码 | country_iso2 |
| `region_state` | string | 州/省 | region_state |
| `source_channel` | enum | Google搜索 / Google Maps / Europages / ThomasNet / Kompass / 展会名录 / 众筹平台 / 海关数据 / LinkedIn / B2B平台 / 行业目录 / 转介绍 / App Store | source_channel |
| `query_used` | string | 命中的完整搜索词 | query_used |
| `query_source_row` | string | 关键词矩阵第几组/来源 | query_source_row |
| `batch_no` | int | 采集批次 | batch_no |
| `lead_source_url` | uri | 首见链接 | lead_source_url |
| `evidence` | array | `[{claim, source_url, source_type, confidence, page}]` | evidence |
| `status` | enum | 见 `state_machine.md`（默认 `待筛选`） | status |
| `owner` | enum | `liyonggui` / `lizhanzheng` | owner |
| `created_date` / `last_updated` | date/datetime | 工具写入 | created_date / last_updated |

### 2. 分类与画像（搜索/评估填写）

| 字段 | 类型 | 说明 |
|---|---|---|
| `industry_l1` / `segment_l3` / `scenario_code` | string | 一级行业 / L3 场景码 / 场景编码（与 `acquisition_index.jsonl` 的 `code` 一致） |
| `market_path` | string | 市场路径（如 `vehicle parts > wheels > wheel hub`） |
| `main_business` / `product_lines` | string / array | 一句话主营 / 产品线 |
| `upstream_role` | enum | 终端品牌方 / 模块集成商 / Tier1供应商 / Tier2供应商 / OEM/ODM工厂 / 合同制造商 / 产品开发公司 / 分销商/贸易商 / 纯机加工厂 / 其他 |
| `account_segment` | enum | `direct_buyer` / `potential_buyer` / `channel_partner` / `competitor` / `unknown` |
| `employees` / `employee_estimate` | string / object | 规模（原文或估计 {min,max,source,confidence}） |
| `part_ids` / `parts_demand` | string / string | 零件机会编码 / 需求描述 |
| `materials` / `processes` | string | 对方常用材料/工艺 |
| `demand_evidence` | enum | 已核实事实 / 强采购信号 / 采购信号 / 潜在匹配 / 待核实 |
| `iso_requirement` | string | 无强制认证 / ISO9001 / ISO13485 / IATF16949 / AS9100 / HAF601 / ASME/PED / 其他 / 待核实 |
| `competitor_flag` / `competitor_reason` | bool / string | 同行标记与依据 |
| `pages_checked` / `pages_unreachable` | array | 读过的七类页面 / 打不开的页面 |
| `custom_part_demand_evidence` / `outsourcing_signal` / `capability_gap` | string / string / array | 需求证据 / 外购信号 / 能力缺口 |
| `hook` / `hook_source_url` | string / uri | 切入点与证据链接 |
| `email_brief` | object | `{their_product, part_hypothesis, buying_context, yongsheng_proof, hook, hook_source_url}` |
| `rationale` | string | 评估理由 |
| `campaign_tags` | array | 标签 |

### 3. 评分（`score` 工具返回值原样写回）

| 字段 | 类型 | 说明 |
|---|---|---|
| `score_components` | object | `{manufacturing_demand, outsourcing_likelihood, process_capability_fit, scale_and_repeatability, contactability}`，缺证据的维度为 `"unknown"` |
| `fit_score` / `total_score` | int / null | 0–100（有 unknown 时 `total_score` 为 null，`fit_score` 记已知小计或留空） |
| `grade` / `tier` | enum | A / B / C / D（`tier` 为模板口径 S/A/B/C，来自工具的 `tier`） |
| `decision` | enum | prioritize / qualify / nurture / needs_manual_review / low_priority / exclude |
| `component_opportunities` | array | `[{component_name, fit_level}]` |

### 4. 主联系人摘要（由 `add-contact` 自动同步，勿手填）

`contact_name`、`contact_title`、`contact_email`、`contact_email_status`。

### 5. 状态与日期

`status`、`next_action`、`next_action_date`、`lost_reason`、`paused_from`、`pause_reason`、`pause_until`、`first_email_date`、`followup1_date`、`followup2_date`、`followup3_date`、`reply_date`、`reply_type`、`quote_date`、`quote_amount_usd`、`order_date`、`order_amount_usd`、`notes`。

## 二、`contacts.jsonl`（对应模板「联系人」16 列）

| 字段 | 类型 | 说明 |
|---|---|---|
| `contact_id` | string | `LEAD-…-C1`，工具生成 |
| `lead_id` / `campaign_id` | string | 所属公司/计划 |
| `full_name` / `job_title` / `department` | string | 姓名 / 职位 / 部门 |
| `decision_role` | enum | 决策人(Founder/CEO) / 采购/供应链 / 技术/工程 / 产品 / 运营/商务 / 客服(兜底) / 其他 |
| `buying_role` | enum | decision_maker / procurement / sourcing / technical_evaluator / engineering_influencer / general_contact / unknown |
| `email` / `email_format` | string | 邮箱 / 格式（`first@`、`f.last@`…） |
| `email_status` | enum | published_official / published_business_contact / third_party_listed / pattern_inferred / unverified / not_found |
| `email_source` / `email_source_url` | string / uri | 邮箱出处 |
| `linkedin_profile_url` / `phone` / `whatsapp` | uri / string / string | 其他联系方式 |
| `is_primary` / `outreach_eligible` | bool | 唯一主联系人 / 可发送 |
| `contact_source_url` / `checked_at` / `notes` | uri / date / string | 联系人来源（必填）/ 核查日期 / 备注 |

## 三、`activities.jsonl`（新增，模板无对应表）

| 字段 | 类型 | 说明 |
|---|---|---|
| `activity_id` | string | `ACT-YYYYMMDD-<序号>` |
| `lead_id` / `campaign_id` | string | 关联线索/计划 |
| `activity_type` | enum | search / evaluate / contact_found / email_drafted / email_approved / email_sent / followup_sent / replied / quoted / status_changed |
| `activity_date` | date | 动作日期 |
| `summary` | string | 一句话 |
| `related_id` | string | 关联对象（联系人、草稿、报价） |
| `operator` | string | `agent` / `user` / 技能名 |
| `payload` | object | 结构化载荷（如 `{from,to}`、主题、金额） |

`crm status` 自动追加 `status_changed`；其余事件（发信、回复、报价）由总控在用户确认后用同样的 JSON 行追加（`python - <<` 或临时脚本），或直接记入线索日期列与 `notes`。

## 四、`campaigns.jsonl`（对应模板「战役」14 列）

`campaign_brief.v3.schema.json` 定义；关键：`campaign_id`、`created_date`、`instruction_raw`、`product_sold`、`region_target`、`region_codes`、`industry_l1`、`scenario_code`、`app_code`、`market_path`、`search_language`、`cert_gate`、`fit_tier`、`target_count`、`keyword_source`、`matrix_self_check`（S1 自检时间；为空不得入库线索）、`status`（进行中/已完成/暂停/复盘完成；`待确认` 仅历史兼容）、`component_hypotheses`、`taxonomy_match`、`keyword_matrix`、`notes`。

## 五、日期与迁移

- 跟进日期：首封 +3 天 → `跟进1`；首封 +7 天 → `跟进2`；首封 +14 天 → `跟进3`；之后无回复 → `已放弃-无回复`。
- 超过 30 天无动作且未放弃 → `暂停`，写 `pause_reason`。
- 模板 xlsx 第 1 行中文名、第 2 行 key、第 3 行起数据；`crm export-xlsx` 按第 2 行 key 回填。导出时自动做中文枚举映射：`contacts.email_status` → 已验证/未验证/失效，`decision_role` 的 `客服(兜底)` → `客服/通用`，布尔列 → 是/否；`leads.iso_requirement` 的 `其他` → `其他认证`、`lost_reason` 的 `价格不合` → `价格不匹配`（仅影响 xlsx 视图，jsonl 原值不变）。模板 xlsx 读入方向的中文→英文枚举映射见 `schemas/template_to_v3_mapping.json` 的 `enum_maps`（人工迁移用）。
