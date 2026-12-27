# CRM 命令完整参数参考（v3.1 · 按需查阅）

> 日常速查在 `SKILL.md`，本文件只在需要确认某条命令的具体参数、返回字段或特殊选项时读取。
> 全局：所有 CRM 命令在进程内获取跨进程文件排他锁（`data/.crm.lock`），写文件用同目录临时文件 + `os.replace` 原子替换；每次写入前对新增/修改记录跑内置 JSON Schema 校验（无需 `jsonschema` 包）。

## 1. 计划与线索

### `crm add-campaign [input|-]`（默认 stdin）
- 输入支持两种 JSON：
  - 平铺：`{campaign_id, product_sold, ..., keyword_matrix:[...]}`；
  - 包装：`{campaign_record:{...}, keyword_matrix:[...], component_hypotheses:[...], taxonomy_match:{...}}`（工具自动把 `campaign_record` 与外层字段合并）。
- 强制检查：`campaign_id, product_sold, region_target, region_codes, industry_l1, scenario_code, market_path, keyword_matrix` 非空；`_matrix_check` 通过（8–12 组、≥3 客户类型、`expected_yield≥5`、`negative` 字段与 `query` 一致、无同行阳性词、含真实 `-` 排除项、无 `—` 占位、无重复）。
- 工具写入：`matrix_self_check=当前ISO时间`、`status="进行中"`；默认补 `app_code=scenario_code, created_date=今天, instruction_raw="产品 × 地区", keyword_source="场景码 + 矩阵自检", target_count=30`；最后按 `campaign_brief.v3.schema.json` 校验后落库。同 `campaign_id` 覆盖计划定义。

### `crm add-lead [input|-] [--owner liyonggui|lizhanzheng] [--allow-historical]`
- 单对象返回 `{"saved":"lead","lead_id":...,"domain":...,"status":"待筛选"}`；数组返回 `{"saved":"leads","count":N,"items":[...],"skipped":[{domain,reason}]}`。
- 拒绝条件：`lead_id` 自带、`status` 非空且非 `待筛选`（报 `lead_id_is_tool_generated` / `initial_status_must_be_pending`）；`campaign_id` 不存在（`campaign_not_found`）或无 `matrix_self_check`（`campaign_matrix_not_checked`）；缺 `company_name/country/source_channel/query_used/lead_source_url/evidence`（`missing_required`）；Schema 不过（`schema_validation_failed`，**整批零写入**）。
- 去重跳过（数组模式计入 `skipped`）：批内重复域名（`duplicate_in_batch`）、库内已有域名（`duplicate_domain`）、`dedupe_domains.txt` 历史域名（`historical_duplicate`，除非 `--allow-historical`）、域名 suppression（`domain_suppressed`）。
- 自动从 campaign 带入缺省 `scenario_code/segment_l3/industry_l1/market_path`；规范化 `source_channel` 别名、`batch_no`、`demand_evidence`、`evidence.page` 等；默认设 `next_action="S3 调研评估（七类页面+同行三态）"` 与今日 `next_action_date`。入库后为每条新线索写一条 `search` 活动。

### `crm update-lead <lead_id> [input|-]`
- 保护字段 `lead_id / domain / status / created_date` 不可改（返回 `protected_fields`）；其余键整体替换（数组需传合并后的完整列表）。自动做字段规范化与 Schema 校验后落库。改 `notes` 请传合并后完整 notes 文本。

### `crm apply-evaluations [input|-]`（别名 `apply-evaluation`）
- 输入单对象或数组：`{lead_id, dims(或 score_components), competitor: "not_competitor|suspected|competitor", cert_gate, no_metal_need?, no_verifiable_product?, ...评估字段, email_brief}`。
- 严格输入校验（`invalid_score_input` 退出码 2）：五维值须整数或 `"unknown"` 且在 `0..满分` 内；`competitor` 必须是三态字符串。
- 先全部试算与校验（所有目标 `lead_id` 存在、`evidence` 非空；正常 S3 调用时若结果为 `prioritize/qualify` 则要求合并后的 `email_brief` 6 字段全为非空字符串），任一失败整批不写。
- 当前状态正常从 `待筛选` 流转（或对仍在 `已评估-入围` 的同档结果做刷新）；若目标线索已处于后续阶段且目标状态不同，返回 `re_evaluation_status_conflict` 提示先人工处理状态，避免静默回退状态机。
- 写入字段：`score_components, total_score, fit_score, grade, tier, decision, competitor_state, competitor_flag, iso_requirement, holds, user_approved_holds, rationale` 及评估分析字段；状态与 `next_action/next_action_date` 按评分路由自动设置并写 `evaluate` 活动。
- 返回单条对象或 `{evaluated:N, results:[{lead_id,grade,tier,total_score,decision,status,next_action,next_action_date,flags}]}`。

### `crm approve-hold <lead_id> cert_gate`
- 用户批准解除高认证门槛 hold：读取该线索当前 `score_components` 与 `competitor_state`，合并 `user_approved_holds=["cert_gate"]` 重跑评分并写库（最高 B、`qualify`），从 `待筛选` 可流转进 `已评估-入围`（若评分为 nurture 仍留待筛选）。返回 `{approved_hold:"cert_gate", lead_id, result}`。

## 2. 联系人

### `crm add-contact [input|-]`
- 对象或数组。必填：`lead_id`（线索必须存在）、`contact_source_url`，以及 `full_name`/`email` 至少一项；邮箱非空须符合基本地址格式（`invalid_email_format`）。
- 新记录 `contact_id` 由工具按该线索现有最大 `C<n>` +1 生成；忽略输入自带 `contact_id`。
- 幂等：同 `lead_id` 下 `email` 忽略大小写相同或 `linkedin_profile_url` 相同 → 更新已有记录非空字段（返回 `merged:true`，保留原 `contact_id` 与主联系人属性，除非显式传 `is_primary:true`）。
- `is_primary`：新记录无其他主联系人时自动 `true`；显式 `is_primary:true` 时原子切换其他联系人为 `false`；显式 `is_primary:false` 且非首条时保留 `false`。
- `outreach_eligible` 强制按 `email_status ∈ 三类公开` 且 `email` 非空计算。
- 线索处于 `已评估-入围` 且 `grade ∈ {A,B}` 且主联系人当前可发（含 90 天新鲜度与 suppression）→ 自动转 `已挖联系人`（写 `status_changed` 活动）。

### `crm update-contact <contact_id> [input|-]`
- 保护 `contact_id/lead_id`；其余字段合并更新并重算 `outreach_eligible`。`email_status` 支持 `invalid`（自动 `outreach_eligible=false`）。切 `is_primary:true` 会同步降其他联系人并回写公司主联系人摘要；把当前唯一主联系人设为 `false` 时自动提升该公司第一条其他联系人为兜底主联系人。写一条 `note` 活动（`payload.event="contact_updated"`）。

### `crm reassign-contact <lead_id> [--contact-id CID] --reason "..."`
- `--reason` 必填。指定 `contact_id` 或未指定时自动挑下一位可发备选联系人（优先 `buying_role ∈ decision_maker/procurement/sourcing`）。目标必须当前可发（`no_eligible_replacement_contact`）。
- 将该联系人设唯一 `is_primary=true` 并同步线索主联系人摘要，把 `lead.status` 设为 `已挖联系人`、`active_contact_id` 设为目标，写 `status_changed` 活动（`payload.new_thread=true, reason, from_contact_id, to_contact_id`）。

## 3. 审核与发送门禁

### `crm submit-review <lead_id> [draft_file|-] [--markdown]`
- `--markdown` 直接输出规范五段确认卡文本（含 `draft_hash` 与固定确认句）；默认输出确认卡 JSON。
- 前置状态必须是 `已挖联系人` 或 `信待审核`（其他状态报 `submit_review_status_invalid`）。
- `draft_file` 缺省读取 `data/drafts/<lead_id>.json`；`-` 读 stdin；草稿 `lead_id` 与命令不一致报 `draft_lead_mismatch`（未写 `lead_id` 自动补）。
- 依次校验：`website`（可由 domain 推导）、`overview`（`main_business` 或 `one_liner`）、草稿存在且 `_email_lint` `ok=true`、`draft_status` 为 `needs_review`（或空，工具补默认 `needs_review`）、`draft.contact_id` 若指定则必须精确存在（否则 `draft_contact_not_found`，绝不回退换人）、联系人可发四条件（公开置信状态、`checked_at` 按真实今天 ≤90 天、不在 suppression）、30 天内同收件人未发相同正文哈希（`same_body_sent_within_30d`）。
- 全部通过才原子写入 `data/drafts/<lead_id>.json`、设置 `active_contact_id` 与 `active_draft_hash`，已挖联系人→`信待审核`（刷新场景保持 `信待审核`），追加 `email_drafted` 活动（以及首次进入审核的 `status_changed`），输出五段确认卡 JSON + `draft_hash`。

### `crm review-card <lead_id> [draft_file] [--markdown]` / `crm review-cards <id1> <id2> ... [--markdown]`
- `--markdown` 输出同款五段卡文本；`review-cards` 只读批量预览多张卡（缺任意 id 报 `lead_not_found`）。
- **只读预览**，永远退出码 0（找不到线索除外），固定返回 `company / scenario / evaluation / contact / draft / lint / readiness` 键（缺草稿时 `draft=null`、lint 报 `draft_missing`，不用空值裁剪删掉关键字段）。`readiness.ok` 表示是否满足提审条件。

### `crm approve-email <lead_id> [--operator user]`
- 要求当前 `status=="信待审核"`、规范草稿存在且哈希等于 `lead.active_draft_hash`、`readiness.ok=true` → 追加 `activity_type="email_approved"`（`operator="user"`，`payload:{approved:true, draft_hash, contact_id, recipient, subject}`），**状态仍保持 `信待审核`**，返回下一步提示。

### `crm status <lead_id> --to <状态> [options]`
参数：`--reason`、`--until`（暂停恢复日期）、`--date`（业务发生日期，默认今天）、`--next-action`、`--next-date`、`--operator`（默认 agent，用户动作传 user）、`--draft`（提审草稿路径）、`--amount`（报价或成交金额数字）、`--force`（必须配 `--reason`）。
- 进入 `信待审核` 同样强制跑提审检查并保存草稿与哈希；进入 `已发送`（从 `信待审核`）强制检查草稿哈希未变、存在匹配 `draft_hash` 的 `email_approved` 活动、收件人此刻可发、无 30 天同正文冲突，写入 `first_email_date`（仅首次）与 `thread_first_sent_date`（本轮锚点），清空旧 `followup*_date`，活动 `payload` 记录 `subject/body_hash/recipient/contact_id`。
- 进入 `报价中` 要求 `lead.quote_amount_usd` 已有值或传入 `--amount`；进入 `已成交` 写 `order_date` 并可用 `--amount` 写 `order_amount_usd`。
- 从 `暂停` 恢复到 `paused_from`：默认还原暂停保存的 `next_action/next_action_date`，不清除跟进里程碑日期；若恢复到的是 `已发送` 不再重跑新发门禁。

## 4. 回复、报价、事件与维护

### `crm log-reply <lead_id> --type <类型> [--summary ...] [--contact-id CID] [--email E] [--date D] [--operator user] [--suppress-domain]`
类型与内部处理见 `SKILL.md` 第 4 节表格与 `state_machine.md`；工具自动保证 `replied` 活动 `payload` 带 `reply_type`（以及 `auto_reply` 或 `bounce` 标记），累计漏斗据此区分真实询盘与自动/退信/婉拒。

### `crm decide-quote <lead_id> [quote_json|-] [--date D] [--record-only]`
`quote_amount_usd` 或 `amount` 必须为正的数值（`>0`）。可附加 `currency, payment_terms, moq, delivery_terms, quote_note`。写入线索与 `quoted` 活动（`operator="user"`）；当前状态为 `已回复` 且未加 `--record-only` 时自动流转到 `报价中`。

### `crm log-event [event_json|-]`
输入 `activity_type`（非法值转 `note` 并把原值存 `payload.original_type`）、`lead_id`（必须存在）、`summary`、`activity_date`（默认今天）、`payload`（可选 dict）。自动补 `campaign_id`、移除外部 `activity_id` 并在锁内分配新唯一 ID，Schema 校验后追加。返回 `{logged:true, activity_id, activity_type}`。

### `crm suppress / unsuppress / suppressions / import-historical / migrate / today / review / export-xlsx`
`today --compact` 产出 `{count, overdue_count, by_action, by_status, tasks[]}`（tasks 仅保留 lead_id/company/website/status/action/due/overdue/send_ready/recipient）；`lint email` 支持一次传多个文件（`{ok,count,failed,results[]}`）；`export-xlsx` 默认模板取包内 `templates/*.xlsx`。参数与返回字段见 `crm-keeper/SKILL.md` 及 `state_machine.md` 对应小节；所有子命令均支持在命令任意位置加 `--pretty` 美化输出（默认紧凑单行 UTF-8 JSON）。
