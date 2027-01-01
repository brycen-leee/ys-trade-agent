# 联系方式置信等级（v3.1：五级来源公开度 + 可发判定）

> `email_status` 描述「这个邮箱是从哪里看到的」，与 `outreach_eligible`（工具能否允许进入开发审核）分开。原则：不编造、不冒认验证、推测邮箱绝不自动发送。

## 一、状态定义与工具行为

| `email_status` | 定义 | 必要证据 | 工具强制 `outreach_eligible` |
|---|---|---|---|
| `published_official` | 官网公开的个人邮箱（如 `john@company.com`） | 官网页面 URL | 条件为 `true`（见下方「真实可发四条件」） |
| `published_business_contact` | 官网公开的商务联系人邮箱或部门邮箱（姓名+职位+邮箱，或 `sourcing@`、`info@`） | 官网 Contact/Team/页脚 URL | 条件为 `true`（确认卡展示「商务公开」提醒是否部门邮箱） |
| `third_party_listed` | 第三方公开渠道列出的邮箱（官方展会参展商名录、Europages/Kompass 等企业自填页、LinkedIn 公开联系方式） | 第三方页面 URL + 来源说明 | 条件为 `true`（确认卡明确显示「第三方公开」，非官网直证，人工批准时重点核对） |
| `pattern_inferred` | 已知域名 + 人名，按格式推测的候选邮箱（`first@` / `first.last@` / `flast@`） | 推测依据（域名+姓名+格式规则），最好附 MX 检查说明 | **永远 `false`**（工具强制覆盖输入的 `true`） |
| `unverified` | 找到邮箱但来源不清或验证失败，未达公开直证标准 | 失败/待核说明 | **永远 `false`** |
| `not_found` | 查过未找到邮箱（可仅记 LinkedIn/电话线索） | 查找说明 | `false`（`email` 应为 null/省略） |
| `invalid` | 已退信、邮箱失效或联系人明确离职导致原邮箱不可用 | 退信通知/错误信息（由 `update-contact` 或 `log-reply bounce` 写入） | `false` |

> Schema `contact.v3.schema.json` 已包含全部 7 个 `email_status` 值（v3.0 缺 `invalid` 导致退信状态无法合法写库，v3.1 已补齐）。导出到 xlsx 时：前三类 → 模板「已验证」（仅为模板列口径映射，确认卡展示真实 `confidence` 文案区分官网/商务/第三方）；`pattern_inferred/unverified` → 「未验证」；`not_found` → 空白/未找到；`invalid` → 「失效」。

## 二、「当前真实可发」四条件（工具在审核与发送时逐项强制检查）
1. `outreach_eligible=true`（由 `email_status ∈ 前三类` + 合法非空 `email` 推出）；
2. 邮箱格式符合基本地址规则且不在 `data/suppression.jsonl`（个人退订封邮箱地址，域名禁发封整域）；
3. `checked_at`（`YYYY-MM-DD`）距**真实当前日期 ≤90 天**（且不为未来日期，补录历史 `--date` 不影响此项判断）；
4. 草稿精确指定的 `contact_id` 存在且属于该 `lead_id`（工具不会因为你传了失效 `contact_id` 就悄悄换成另一个人）。

## 三、查找与记录顺序

1. 官网 Contact / About / Team / Imprint（Impressum）/ Press / 页脚。
2. LinkedIn 公开姓名与职位（记录主页 URL 作 `linkedin_profile_url`，邮箱只有公开可见才记 `third_party_listed`）。
3. 官方展会参展商名录与权威行业目录中企业自填的公开邮箱（`third_party_listed`）。
4. 格式推测（`pattern_inferred`，仅作候选参考；先尽量确认域名有 MX 记录，无 MX 直接放弃该域名所有猜测）。
5. 专业邮箱验证工具（如团队后续配备 Hunter/ZeroBounce 等）：验证通过也只代表投递可达；若是非公开来源验证所得，如实记 `notes` 并在确认卡如实告知用户来源性质，不冒充官网公开链接。

## 四、角色匹配与换联系人

- 小公司优先个人邮箱（Founder/Owner），中大型优先 `purchasing@/sourcing@` 或采购负责人个人邮箱；通用 `info@/sales@` 可作兜底，邮件里加一句礼貌请转采购/工程负责人。
- 同一公司主联系人只有一个：具名邮箱与部门邮箱并存时，通常把具名采购/负责人邮箱设为 `is_primary:true`，部门邮箱作备选。
- 退信/失效处理：运行 `crm log-reply <lead_id> --type bounce --contact-id <cid>`（自动把原邮箱标 `invalid`、加入 email suppression 并尝试切换到下一位可发联系人），或手动 `crm update-contact <cid> '{"email_status":"invalid"}'`。切勿为了掩盖退信而直接手改 `contacts.jsonl`。
- 超 90 天复验：重新打开来源页面确认邮箱仍在，运行 `crm update-contact <cid> '{"checked_at":"今天日期","email_source_url":"当前确认页面URL"}'` 刷新核查记录后再提审。
