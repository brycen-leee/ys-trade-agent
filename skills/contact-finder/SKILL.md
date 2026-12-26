---
name: contact-finder
description: 为已评估入围（A/B 档）的公司查找公开商务联系人：按角色优先级找创始人、供应链、采购、产品/工程负责人，从官网与领英定位姓名职位，判断邮箱置信并分五级标注，写入联系人表并设唯一主联系人。当用户说「找联系人」「这家公司谁负责采购」「挖邮箱」「有没有 WhatsApp」时使用。推测邮箱只能标待验证，绝不编造邮箱或电话。
---

# 联系人调研（contact-finder v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

找到「能拍板的人」，不是 `info@` 信箱。每条联系方式都要说得清**来源**和**置信**。

## 输入

| 字段 | 来源 | 说明 |
|---|---|---|
| 线索 | `data/leads.jsonl`（A/B 档：`grade in A/B` 或 `decision in prioritize/qualify`） | `lead_id`、`domain`、`company_name`、国家、`email_brief.their_product` |
| 目标角色 | `kb scenario CODE --short` 的 `titles` + `kb rules --set buyers` | 按公司规模选角色 |
| 预算 | 每家 ≤1.5K tokens | 只查两个来源，找不到就停 |

## 步骤

### 第 1 步：定目标角色（按优先级，一家最多找 2 人）

| 优先级 | 角色 | `decision_role`（模板） | `buying_role` | 适用 |
|---|---|---|---|---|
| 1 | Founder / CEO / Owner | 决策人(Founder/CEO) | decision_maker | 小公司（<50 人）亲自管采购 |
| 2 | Head of Operations / Supply Chain / Manufacturing | 采购/供应链 | procurement | 中型公司 |
| 3 | Purchasing / Sourcing Manager / Buyer | 采购/供应链 | sourcing | 有正式采购职能 |
| 4 | Product Manager / Hardware Engineer / NPI | 技术/工程 或 产品 | technical_evaluator / engineering_influencer | 硬件初创、产品驱动 |
| 5 | info@ / sales@ / contact form | 客服(兜底) | general_contact | 找不到具名时的兜底（回复率低） |

### 第 2 步：按来源顺序查（只查官网 + 领英两个来源）

1. **官网**：Contact / About / Team / Press / Imprint（德企 Impressum 常有法人姓名）页 → 人名、职位、邮箱、电话、WhatsApp。
2. **领英**：`公司名 (founder OR "supply chain" OR purchasing OR sourcing OR "product manager")`；免费可见姓名与职位，记主页链接（不抓私人联系方式）。
3. 找到域名 + 人名但官网没邮箱：按常见格式列候选并标 `pattern_inferred`（**不得进入自动发送**）。
4. 域名 **MX 记录不存在** → 该域名邮箱格式全部放弃（无法验证时标 `unverified`，不猜）。
5. 其他第三方来源（展会名录、目录）可用，标 `third_party_listed` 并写来源链接。

### 第 3 步：标注置信（读 `references/contact_confidence.md`）

| `email_status` | 含义 | `outreach_eligible` |
|---|---|---|
| `published_official` | 官网公开的个人邮箱 | true |
| `published_business_contact` | 官网公开的商务联系人（姓名+职位+邮箱） | true |
| `third_party_listed` | 第三方公开（展会名录、目录、领英公开） | true（注明来源） |
| `pattern_inferred` | 按邮箱格式推测 | **false** |
| `unverified` | 找到但未核实 | **false** |
| `not_found` | 未找到 | false |

### 第 4 步：写入（必走工具）

```bash
python tools/yslg.py crm add-contact contact.json
```
必填：`lead_id`、`contact_source_url`，以及 `full_name`/`email` 至少一项；建议同时给：`job_title`、`department`、`decision_role`、`buying_role`、`email`、`email_format`、`email_status`、`email_source`、`email_source_url`、`linkedin_profile_url`、`phone`、`whatsapp`、`outreach_eligible`、`is_primary`、`checked_at`、`notes`。
- 工具自动生成 `contact_id`（`LEAD-…-C1`）；首个联系人为 `is_primary=true`，并同步回公司表的主联系人 4 列。
- 若线索原为 `已评估-入围` 且 `outreach_eligible=true`，工具自动把状态推进到 `已挖联系人` 并设下一步「发首封开发信」。

## 输出示例

```json
{"contact_id":"LEAD-20261220-001-C1","lead_id":"LEAD-20261220-001","full_name":"John Miller","job_title":"Founder & CEO",
 "department":"Management","decision_role":"决策人(Founder/CEO)","buying_role":"decision_maker",
 "email":"john@acmewheel.com","email_format":"first@","email_status":"published_official",
 "email_source":"官网About页","email_source_url":"https://www.acmewheel.com/about","linkedin_profile_url":"https://www.linkedin.com/in/johnmiller",
 "phone":"+13105550100","whatsapp":null,"outreach_eligible":true,"is_primary":true,
 "contact_source_url":"https://www.acmewheel.com/about","checked_at":"2026-12-20","notes":""}
```

## 质量红线

- 每个联系人必须有 `contact_source_url`；无来源不录入。
- 不编造姓名、职位、邮箱、电话、WhatsApp；邮箱状态如实填写。
- `pattern_inferred` / `unverified` 的 `outreach_eligible=false`，不得进发送清单。
- 同一线索只设一个主联系人（`is_primary=true`）；多家联系人按角色相关性排序。
- WhatsApp 只有号码未验证时记录但不作首选渠道；不做群发号码收集。
- 邮箱置信有效 90 天；`checked_at` 必填，超期重查。

## 失败处理

| 情况 | 处理 |
|---|---|
| 只有通用邮箱 | 接受兜底：`decision_role=客服(兜底)`，`outreach_eligible=true`，`notes` 写「请转采购/工程负责人」 |
| 有决策人但邮箱验证失败 | 保留领英链接，`email_status=unverified`，`outreach_eligible=false` |
| 全部渠道失败 | `notes` 记「未找到联系人」，线索留 `已挖联系人` 前一步（`已评估-入围`），转人工；不放弃线索 |
| 领英不可访问 | 用官网 + 公开目录，`notes` 注明「信息源有限」 |
| 联系人已离职/邮箱退信 | 更新 `email_status=invalid`，不再发送，换下一个联系人 |
