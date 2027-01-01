---
name: contact-finder
description: 公开商务联系人挖掘（v3.1）。为A/B档入围公司找邮箱电话，五级置信与工具强制outreach_eligible、唯一主联系人。
agent_created: true
---

# 联系人调研（contact-finder v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。每个联系方式都要有公开来源链接，宁缺毋滥。

## 0. 两种模式
- **子代理模式**：只返回 `{"contacts":[...]}`（**不输出 `outreach_eligible`**，由工具强制计算；不写 CRM）。
- **直接/总控模式**：跑 `$Y crm add-contact <file或stdin>`（支持对象或数组），工具自动去重合并、设主联系人并同步线索摘要。

## 1. 准入与目标角色
- **标准输入**：仅 `grade ∈ {A,B}` 且 `status="已评估-入围"`（含已批准 `cert_gate` hold 放行后入围）的线索；C 档与疑似同行 hold 不自动挖。
- 按场景 `titles` 选角色（每个不同 `scenario_code` 只查一次 `$Y kb scenario <code> --short`；买家角色规则可查一次 `$Y kb rules --set buyers --compact`）。
- **每家最多 2 人**，按优先级：
  1. 小公司（<50 人）Founder / CEO / Owner → `decision_role="决策人(Founder/CEO)"`、`buying_role="decision_maker"`；
  2. Supply Chain / Operations / Manufacturing 负责人 → `采购/供应链`、`procurement`；
  3. Purchasing / Sourcing / Buyer → `采购/供应链`、`sourcing`；
  4. Product Manager / Hardware Engineer / NPI → `产品`（`technical_evaluator`）或 `技术/工程`（`engineering_influencer`）；
  5. 兜底：官网公开 `sourcing@/purchasing@` 或 `info@/sales@` → `decision_role="客服(兜底)"`、`buying_role="general_contact"`、`full_name` 写部门英文名（如 `Sales Department`），**不冒充人名**。

## 2. 查找来源（限长抽取）
官网 Contact/About/Team/Press/Impressum → LinkedIn 公开姓名职位主页（不绕登录抓隐私）→ 官方展会名录/权威行业目录（Europages 等）企业公开信息。网页抽取限长（每页 ≤2500 字符或只抽字段 ≤250 字；工具见 capability_map）：只取人名/职位/邮箱/电话/WhatsApp 与来源 URL。

## 3. `email_status` 五级公开置信 + 未找到（详细定义见 `references/contact_confidence.md`）

| `email_status` | 含义 | 工具强制 `outreach_eligible` |
|---|---|---|
| `published_official` | 官网直接公开的个人邮箱 | `true`（须邮箱合法、90 天内核查、不在 suppression） |
| `published_business_contact` | 官网公开的商务/部门邮箱（含 `sourcing@`、`info@`） | `true`（确认卡标「商务公开」供人工判断） |
| `third_party_listed` | 展会官方名录/权威目录/领英公开字段的邮箱 | `true`（确认卡标「第三方公开」，非官网直证） |
| `pattern_inferred` | 域名+人名按格式推测（如 `first.last@`） | **强制 `false`**（即使你传 `true` 也会改回 `false`） |
| `unverified` | 找到但来源不清/验证失败 | **强制 `false`** |
| `not_found` | 未找到邮箱（只找到 LinkedIn 可留此条） | `false`（`email` 为 null） |
| `invalid` | 退信/离职失效（由 `update-contact` 或退信流程写） | `false` |

- 推测邮箱只有已知域名+人名时才可记 1 个最可能格式，`notes` 写明格式推测；尽量确认 MX 存在，无 MX 不猜。`whatsapp`/`phone` 只记公开商务号码（E.164），不编造。
- **字段要求**：`lead_id`、`contact_source_url`（必填，证明该联系人/邮箱来源的页面）、`full_name`、`job_title`、`decision_role`（7 枚举）、`buying_role`（7 枚举）、`email`、`email_status`、`email_source_url`（邮箱出现的具体页）、`linkedin_profile_url`、`phone`、`whatsapp`、`checked_at`（`YYYY-MM-DD`，默认今天）、`is_primary`、`notes`。

## 4. 主联系人、幂等与失效处理
- **唯一主联系人**：线索无主联系人时第一个入库自动 `is_primary:true`；你给更合适的联系人传 `is_primary:true`（或 `$Y crm update-contact <cid> '{"is_primary":true}'`）→ 工具原子把其他人改为 `false` 并同步主联系人 4 个摘要字段。有具名采购/老板邮箱时优先作 `is_primary`，`info@` 留备选不同时群发起跑。
- **幂等去重**：同 `lead_id` 下相同 `email`（忽略大小写）或相同 LinkedIn URL 重跑 `add-contact` 自动合并更新（返回 `merged:true`），不会重复生成联系人。
- **自动推进**：A/B 入围线索的主联系人满足工具可发条件 → `add-contact` 自动把状态推进到 `已挖联系人`（设今日写首封任务）；若主联系人不可发但有备选可发，先切主再推进。
- **退信/失效/超 90 天**：
  - 改邮箱状态：`$Y crm update-contact <contact_id> '{"email_status":"invalid","notes":"退信/离职"}'`（`invalid` 已在 schema 枚举中）。
  - 退信自动全流程：总控用 `$Y crm log-reply <lead_id> --type bounce --contact-id <cid>`（标失效 + suppression + 切备选开新线程）。
  - 超 90 天：重新打开官网核实后 `$Y crm update-contact <cid> '{"checked_at":"今天日期","email_source_url":"确认页URL"}'`。
- 全渠道找不到人：留 `已评估-入围`，总控用 `update-lead` 在 `notes` 记「未找到公开联系人，转人工补查」，不放弃线索、不塞假邮箱。
