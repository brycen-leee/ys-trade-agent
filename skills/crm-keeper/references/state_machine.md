# 线索状态机（v3.1）

> `status` 是当前进度真相；累计转化看里程碑/活动历史（见 `crm review`）。所有状态变化走 `crm status` 或专用工具命令（`apply-evaluations`、`add-contact`、`submit-review`、`log-reply`、`decide-quote`、`reassign-contact`），全部在同一文件锁事务内完成并写 `activities.jsonl`。

## 一、14 个状态与工具默认下一动作

| 状态 | 含义 | 典型进入方式 | 工具默认 `next_action`（日期基准） |
|---|---|---|---|
| 待筛选 | 未评估 / 人工复核或 C 档培育队列 | `add-lead` 默认；`apply-evaluations` 结果 `needs_manual_review` 或 `nurture` | 新线索：`S3 调研评估`；`needs_manual_review`：具体复核动作（高认证/疑似同行/补证）；`nurture`：C 档复核（均**今天到期**，确保进入 `crm today` 不丢单） |
| 已评估-入围 | A/B 开发池（可进 S4） | `apply-evaluations` 为 `prioritize/qualify`；或 `approve-hold cert_gate` 放行 | `挖联系人（仅A/B档，S4）`（**今天到期**，旧版 +1 天已改为即刻可执行） |
| 已评估-剔除 | 确认同行/无需求/低优先淘汰 | `apply-evaluations` 为 `exclude/low_priority` | 空（无跟进任务） |
| 已挖联系人 | 有可发送主联系人 | 主联系人合规时 `add-contact` 自动流转；或 `reassign-contact` 开新线程 | `写首封开发信并 submit-review 出确认卡`（今天） |
| 信待审核 | 草稿已校验待用户确认 | `crm submit-review`（或合法 `crm status --to 信待审核`） | `确认点②：逐封展示确认卡，用户批准后 approve-email`（今天） |
| 已发送 | 首封已由用户发出并记录 | `crm status --to 已发送`（强制校验批准凭据与哈希） | `跟进1`（本轮首封 `thread_first_sent_date` +3 天） |
| 跟进1 | 跟进 1 已发出 | 用户确认发出后 `crm status --to 跟进1`（写 `followup1_date`） | `跟进2`（本轮首封 +7 天，不按录入日漂移） |
| 跟进2 | 跟进 2 已发出 | `crm status --to 跟进2`（写 `followup2_date`） | `跟进3`（本轮首封 +14 天） |
| 跟进3 | 第 14 天收尾信已发出 | `crm status --to 跟进3`（写 `followup3_date`） | `宽限期（3天）后仍无回复则转已放弃-无回复`（本轮首封 +17 天，避免发出当天就判放弃） |
| 已回复 | 收到人工正向/一般询盘 | `crm log-reply --type positive/info`（或合法 `crm status --to 已回复`） | `整理需求，确认点③报价拍板（decide-quote）`（今天 +1 天） |
| 报价中 | 已报价待客户决定 | `crm decide-quote`（或用户确认金额后 `crm status --to 报价中 --amount ...`） | `跟进报价结果`（报价日 +3 天） |
| 已成交 | 订单确认 | `crm status --to 已成交 [--amount ...]` | 终态，清空 next_action |
| 已放弃 | 停止开发 | `crm status --to 已放弃 --reason ...` / `log-reply` 拒绝或暂无需求 | 终态，必填合法 `lost_reason` |
| 暂停 | 挂起 | `crm status --to 暂停 --reason ... [--until 日期]` | 若有 `pause_until`，`crm today` 到期列「暂停到期：确认恢复或继续暂停」 |

## 二、迁移表（`TRANSITIONS`）

| 当前状态 | 允许的 `crm status --to` 目标 |
|---|---|
| 待筛选 | 已评估-入围、已评估-剔除、暂停、已放弃 |
| 已评估-入围 | 已挖联系人、暂停、已放弃 |
| 已评估-剔除 | 已放弃（重评错误线索需用户明确指示 `--force --reason`） |
| 已挖联系人 | 信待审核、暂停、已放弃 |
| 信待审核 | 已发送、已挖联系人、暂停、已放弃 |
| 已发送 | 跟进1、已回复、暂停、已放弃 |
| 跟进1 | 跟进2、已回复、暂停、已放弃 |
| 跟进2 | 跟进3、已回复、暂停、已放弃 |
| 跟进3 | 已回复、暂停、已放弃 |
| 已回复 | 报价中、暂停、已放弃 |
| 报价中 | 已成交、暂停、已放弃 |
| 暂停 | `paused_from`（原状态）、已放弃 |
| 已成交 / 已放弃 | 无（终态；特殊人工修复须用户明确 `--force --reason`） |

补充规则：
- **同状态幂等**：`crm status --to <当前状态>` 默认返回 `unchanged:true`，不重复写 `status_changed` 活动、不重排 `first_email_date` 或里程碑日期（只按显式 `--next-action/--next-date` 更新）。
- **专用命令开新线程**：`reassign-contact`（换联系人）与退信 `log-reply` 自动切换可以把非终态线索重置回 `已挖联系人` 开发新联系人。这不属于日常跳状态，工具在活动中写 `new_thread:true`、`reason` 和原状态。旧 `first_email_date` 保留为生涯首次发送日，新线程跟进锚点 `thread_first_sent_date` 在该新线程下一次进入 `已发送` 时更新。
- **`--force` 审计**：仅限用户明确指示的补录/纠错，必须同时给 `--reason`，活动 `payload` 记录 `force:true` 与 `force_reason`。
- **`log-reply` 自动归位**：如果用户忘了先把某线索推进到 `已发送` 就直接报「客户已回复」，工具对 `positive/info` 自动执行带原因的归位迁移到 `已回复` 并写审计，不用人工卡状态。

## 三、原因字段（与 Excel 模板严格一致）

- `已放弃`：`--reason` 必填且必须是以下 7 个值之一（`LOST_REASONS`，与模板 `opt_lost` 完全一致）：
  `邮箱失效` / `无回复` / `明确拒绝` / `无认证资质` / `价格不匹配` / `同行` / `其他`。
  （旧数据迁移会把旧枚举 `无需求/联系不上` 映射到 `其他` 并把原值保留在 `lost_reason_detail`，保证导出 xlsx 不触发下拉验证报错。）
- `暂停`：`--reason` 必填（自由文本原因），可选 `--until` 写入 `pause_until`；工具保存 `paused_from`、`paused_next_action`、`paused_next_action_date`，恢复时默认还原暂停前的下一动作与日期，不打乱跟进节奏。
- `暂停` 到期：`pause_until <= 今天` 时出现在 `crm today`，由用户决定恢复原状态（`crm status <id> --to <paused_from>`）还是继续暂停（重新 `--to 暂停 --until 新日期 --reason ...`）或放弃。

## 四、活动流水（`activities.jsonl`）

每次状态流转追加 `activity_type="status_changed"` 记录，字段：
`activity_id`（`ACT-YYYYMMDD-NNNN` 在文件锁内按当日最大序号递增，**全局唯一不重复**）、`lead_id`、`campaign_id`、`activity_date`、`summary`、`operator`（用户确认动作传 `user`）、`payload:{from,to,...}`。

专用命令同时写语义事件：
- `submit-review` / 进入审核：`email_drafted`（含 `draft_hash`、`subject`、`word_count`）；
- `approve-email`：`email_approved`（`payload:{approved:true, draft_hash, contact_id, recipient}`，`operator="user"`）——确认点②发送前强制查这条且 `draft_hash` 与当前草稿一致；
- 进入 `已发送` 的 `status_changed`：`payload` 额外含 `subject`、`body_hash`、`recipient`、`contact_id`（累计漏斗与 30 天同正文拦截都读它）；
- `log-reply`：`replied`（含 `reply_type`；`auto_reply:true` 与 `bounce:true` 分别表示不中断序列与退信，不当作有效询盘回复计入回复率分子）；
- `decide-quote`：`quoted`（含 `quote_amount_usd` 与用户确认要素）。

`crm today` 与 `crm review` 在文件锁内读取一致快照；跨进程并发调用不会读到写了一半的 JSONL。
