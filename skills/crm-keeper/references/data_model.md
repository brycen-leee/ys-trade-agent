# 数据模型与契约（v3.1）

> 原则：一家公司一条 `leads.jsonl`；联系人与活动是子记录；所有写入走 `yslg.py crm`（文件锁 + 原子替换 + 内置 Schema 校验）；Excel xlsx 只是派生视图。完整 JSON Schema 在 `schemas/` 四份 `*.v3.schema.json`（文件名保持 v3 兼容，内容已升 v3.1）。

## 一、文件清单（`{{PACK_ROOT}}/data/`）

| 文件 | 粒度/主键 | 写入方式 |
|---|---|---|
| `leads.jsonl` | 一家公司，`lead_id = LEAD-YYYYMMDD-NNN`（工具在锁内生成，用户输入禁止自带） | `add-lead`（单对象/数组）、`update-lead`、`apply-evaluations`、`status` 及专用状态命令 |
| `contacts.jsonl` | 一个联系人，`contact_id = <lead_id>-C<n>`（新记录；兼容历史 `CT-...`） | `add-contact`（幂等合并同邮箱/LinkedIn）、`update-contact`（主联系人切换/失效更新） |
| `activities.jsonl` | 一次动作，`activity_id = ACT-YYYYMMDD-NNNN`（唯一递增） | `status` 自动写 `status_changed` 及审核/批准/报价/回复语义事件、`log-event`；**禁止手写 Python 追加** |
| `campaigns.jsonl` | 一个计划，`campaign_id = CAM-XX-YYYY-NN` | `add-campaign`（强制矩阵自检；同 ID 更新为覆盖当前矩阵定义） |
| `suppression.jsonl` | 一条禁发规则（`type=email|domain`, `value`, `active`） | `suppress` / `unsuppress` / `log-reply` 自动写；记录不物理删除 |
| `dedupe_domains.txt` | 一行一个历史已开发域名（支持 `#` 注释或 CSV `domain,` 头） | `import-historical`；只追加不重复（分支已预置仓库历史 17 个域名） |
| `patches.jsonl` | 一条知识补丁（`pending_review → approved → applied`） | `kb propose-patches` / `approve-patches` / `apply-patches` |
| `drafts/<lead_id>.json` | 该公司当前活跃线程草稿（一司一个当前线程） | `submit-review` 原子写入规范草稿；也可先由 Agent 写后交给 `submit-review` 校验入库 |
| `backups/`、`work/` | 自动备份与阶段临时 JSON | 工具自动建 `.gitignore` 排除；`work/` 可随时清理 |

## 二、`leads.jsonl` 核心字段与写入归属

### 1. 入库身份与来源（S2 → `add-lead`）
- 必填：`campaign_id`（必须已自检建档）、`company_name`、`domain`（或 `website` 可推导域名）、`country`、`source_channel`（13 个模板中文枚举，工具会归一 `Google/google_search → Google搜索`、`linkedin_search → LinkedIn` 等）、`query_used`、`lead_source_url`、`evidence`（`minItems:1`）。
- `evidence[]` 项：`claim, source_url, source_type`（必填三键，`source_type` 12 枚举）、可选 `confidence`（high/medium/low）、`page`（七页枚举 + `other`；旧数据 `home/news` 等自动转 `other` 并把原值存 `raw_page`）。
- 工具自动补：`lead_id, domain(去www/协议), created_date, last_updated, owner(默认 liyonggui), dedup_status="唯一", status="待筛选", website(缺省 https://domain), scenario_code/segment_l3/industry_l1/market_path(从所属 campaign 带入)` 和 `next_action`/`next_action_date`（今天到期，确保进 `crm today` 被评估）。
- `demand_evidence`：只允许模板 `opt_evid` 四值 `已核实事实/强采购信号/采购信号/潜在匹配`（可空/null）；搜索初筛最多写 `潜在匹配`。旧版误写进该字段的长句在规范化/迁移时移到 `custom_part_demand_evidence`。

### 2. 分类与评估（S3 → `apply-evaluations`）
`account_segment`（5 枚举）、`upstream_role`（模板中文枚举）、`main_business`（一句话主营，确认卡概况来源，优先于 `one_liner`）、`employees`、`competitor_state`（`not_competitor/suspected/competitor`，工具写入）、`competitor_flag`（工具同步 bool）、`competitor_reason`、`pages_checked`、`pages_unreachable`、`score_components`（五维，unknown 为 `"unknown"`）、`total_score` / `fit_score`（工具同步，`null` 当有 unknown）、`grade`（A/B/C/D）、`tier`（S/A/B/C 模板兼容映射）、`decision`（`prioritize/qualify/nurture/needs_manual_review/low_priority/exclude`）、`iso_requirement`（= `cert_gate`）、`component_opportunities`（`[{component_name, fit_level}]`）、`hook`、`hook_source_url`、`rationale`、`holds`、`user_approved_holds`。

`email_brief`：固定 **6 字段**（`their_product, part_hypothesis, buying_context, yongsheng_proof, hook, hook_source_url` 全部 required 字符串）。`apply-evaluations` 对结果为 A/B（`prioritize/qualify`）的条目强制 6 字段非空，保证 S5 拿到即可写。

### 3. 联系人与线程状态摘要（工具同步，勿手填）
- 主联系人摘要 4+1 列：`contact_name, contact_title, contact_email, contact_email_status, contact_source_url`（由主联系人记录自动同步）。
- 当前开发线程：`active_contact_id`（submit-review 设置）、`active_draft_hash`（提交审核的草稿哈希）、`first_email_date`（生涯首封日，仅首次 `已发送` 写）、`thread_first_sent_date`（当前线程首封日，每次从新线程进 `已发送` 更新）、`followup1_date/followup2_date/followup3_date`（实际发出跟进当天写入，开新线程重置为 null）、`reply_date/reply_type`、`quote_date/quote_amount_usd`、`order_date/order_amount_usd`、`lost_reason`（7 枚举）、`pause_reason/pause_until/paused_from`。

## 三、`contacts.jsonl`（对应模板 16 列 + 扩展）

- 必填：`contact_id`（工具生成，输入会被覆盖重算）、`lead_id`、`full_name`（缺名时工具补部门/角色名，不冒充人名）、`email_status`、`contact_source_url`。
- `email_status` 7 枚举：`published_official / published_business_contact / third_party_listed / pattern_inferred / unverified / not_found / invalid`（`invalid` 供退信/离职使用，导出 xlsx 映射为 `失效`）。
- `outreach_eligible`：**工具强制计算**，输入值被忽略——`email_status` 属于前三类且 `email` 非空合法才为 `true`。真正的「当前可发」还要过 `checked_at` 90 天内 + 不在 suppression 检查（工具在审核/发送时检查，`today` 的 `send_ready` 也会显示）。
- `is_primary`：每个 `lead_id` 恰好最多一个 `true`（有联系人时保持 1 个 `true`）。显式传 `is_primary:true` 给新/已有联系人会原子切换其他联系人为 `false`。
- `phone / linkedin_profile_url / whatsapp / email_source_url`：允许字符串或 `null`（兼容历史数据）。`decision_role` 7 中文枚举、`buying_role` 7 英文枚举。

## 四、`activities.jsonl`

Schema 字段：`activity_id, lead_id, activity_type, activity_date, summary`（必填）+ `campaign_id, related_id, operator, payload`。
`activity_type` 12 枚举：`search / evaluate / contact_found / email_drafted / email_approved / email_sent / followup_sent / replied / quoted / status_changed / note`。
v3.1 中：
- 批量 `add-lead` 写一条 `search` 批摘要活动（含本批 `lead_ids/domains`），避免 50 行重复流水膨胀；
- `apply-evaluations` 每条写 `evaluate`；`submit-review` 写 `email_drafted`；`approve-email` 写 `email_approved`；
- 所有状态变化写 `status_changed`（已发送的状态行携带 `subject/body_hash/recipient` 供去重与复盘，不再重复写两行）；
- 任意额外审计事件用 `crm log-event`（自动分配 `activity_id` 并校验 schema）。

## 五、模板字段与映射资产

用户原始诉求第 4 点（输出模板字段）继续由 `schemas/` 提供：
- `schemas/template_fields.json`：模板 `线索库` 48 列、`联系人` 16 列、`战役` 14 列（共 78 字段）的中文名/key/类型/必填说明、17 组枚举（`opt_*`）、状态流、漏斗指标定义。
- `schemas/template_to_v3_mapping.json`：逐列 `direct/rename/derived/mapped` 映射与 `enum_maps`。
- 运行 `python scripts/export_template_fields.py`（v3.1 新增，零依赖）可以把模板第 2 行实际 key 与 `template_fields.json` 重新核对，并导出到指定 JSON/CSV，方便单独交付字段字典。
