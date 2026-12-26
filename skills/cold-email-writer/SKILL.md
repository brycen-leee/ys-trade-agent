---
name: cold-email-writer
description: 基于 email_brief、主联系人与公司能力红线，写 ≤100 词个性化英文开发信、2 个备选标题和第 3/7/14 天跟进邮件，必须通过 yslg.py lint email 校验后停在人工审核。当用户说「写开发信」「给这家公司写信」「跟进邮件怎么写」「改一下这封邮件」时使用。不代发、不群发、不编造对方信息，推测邮箱不作为收件人。
---

# 开发信撰写（cold-email-writer v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

让海外品牌方**回复询盘**，不是把邮件写成群发广告。**只拿 `email_brief` + 主联系人 + 红线**，不读整份公司档案，不重看网页原文。

## 输入（缺一项就不写）

| 字段 | 来源 | 说明 |
|---|---|---|
| `email_brief` | lead-evaluator | `their_product`、`part_hypothesis`、`buying_context`、`yongsheng_proof`、`hook`、`hook_source_url` |
| 主联系人 | contact-finder（`contacts.jsonl`，`is_primary=true`） | `contact_id`、`full_name`、`job_title`、`email`、`email_status`、`outreach_eligible` |
| 表述红线 | `python tools/yslg.py kb profile --section guardrails` | 只能引用 `safe_proof_points` 与 `must_qualify` 的限定写法 |
| 签名 | **默认留空**（用户在邮箱客户端已设置统一签名） | 不在 `body` 写签名块；仅当用户明确要求写入时才取 `kb profile --section contacts` → `signature_sender` |

**收件人门槛**：`email_status` 为 `pattern_inferred` / `unverified` / `not_found` 或 `outreach_eligible=false` → 只留草稿，`draft_status="blocked_email_unverified"`，不进发送清单。

## 写前五问（任一答不出 → 回 lead-evaluator 补证据，不编造）

1. 对方**具体产品/系列**是什么？（要能写进第一句）
2. 可能需要的**零件**与推导是否成立？（`part_hypothesis`）
3. 有没有**采购/研发背景**？（招聘、供应商页、新品、众筹）
4. 我方哪项**可核实能力**对应这个需求？（只能从 `safe_proof_points` 取）
5. 切入点有**页面证据**吗？（`hook_source_url` 必填）

## 首封（正文 ≤100 词，纯文本，无附件无图片）

| 段 | 内容 | 句数 |
|---|---|---|
| 称呼 | `Hi {FirstName}`（无姓名用 `Hi {JobTitle} team`，**禁止** Dear Sir/Madam / To whom it may concern） | — |
| 开场 | 对方具体产品 + 一个具体观察 | 1 句 |
| 我方 | 对应能力 + 一个可核实指标（带限定，见下） | 1 句 |
| 证据 | 同类案例或工艺细节（写行业，不点名客户） | 1 句 |
| 请求 | 低门槛行动：免费 DFM 反馈 / 按图报价 | 1 句 |
| 退出 | `If this isn't relevant, just reply "no" and I won't follow up.` | 1 句 |
| 签名 | **默认不写（留空，由用户邮箱客户端追加）**；用户明确要求时：`Best regards,` + 姓名 / 公司全称 / 邮箱 / 电话 / 网站 | — |

**词数**：默认无签名块时全文计词；若用户要求写入签名块，`lint email` 只计 `Best regards` 行之前的正文（>105 报错）。

### 能力表述（只能照这个口径写）

| 可以写 | 不能写 |
|---|---|
| `machining centers with ±0.005 mm positioning accuracy — final part tolerance confirmed per drawing` | `holding ±0.005 mm` / `guaranteed ±0.005 mm`（定位精度 ≠ 零件保证公差） |
| `surface finish down to Ra 0.4 on small turned parts` | 泛化为所有零件的粗糙度保证 |
| `35+ CNC lathes, 8 CNC machining centers, 6 Japanese automatic lathes` | 编造机型或产能 |
| `100% dimensional & geometric tolerance inspection with CMM and projectors` | 说成有某认证 |
| `incoming raw-material inspection → finished-part inspection, full traceability` | 自有磨削/阳极氧化/热处理（外协） |
| `since 2004, Ningbo, shipping to Europe / America / Japan / South Korea` | `20+ years of experience` 这类轰炸式自夸 |
| 手头有项目时：`we machine aluminum housings for handheld beauty devices` | 点名客户品牌（未授权） |

**绝不写**：任何未核实认证名（ISO 9001 / ISO 13485 / IATF 16949 / AS9100 / NDCAP / ISO 14001 —— 工具检测到即报错，连「我们没有 ISO」也不要提）；具体交期天数（除非用户本轮确认）；MOQ 数字；大货量产能力；`leading manufacturer` / `world-class` / `high quality` / `best price` 等套话。

### 标题（1 主 + 2 备选）

- 公式：`{对方产品/零件} + {具体点}`，≤60 字符，**不全大写**，不用 `FREE`、不用感叹号。
- 例：`CNC hub spacers for your T6 forged line` / `Spacers & adapters for the T6 line` / `Small-batch CNC spacers for Acme Wheel Works`
- 禁用：`Precision CNC Machining Services` / `HIGH QUALITY CNC PARTS` / `FREE QUOTE!!!`

## 跟进序列（写在同一 `draft_email.followups`）

| `day` | 目的 | 长度 | 写法 |
|---|---|---|---|
| 3 | 补一条**新信息**（新能力点或案例细节） | ≤50 词 | 不重复首封 |
| 7 | **换角度**：问是否在寻源该零件，给出具体件名 | ≤40 词 | 不催问「为什么没回」 |
| 14 | **礼貌收尾**：留门 | ≤40 词 | `I'll close the loop here — happy to help whenever you need a second source.` |

跟进正文同样遵守红线与退出句；第 14 天仍无回复 → 由 crm-keeper 转「已放弃-无回复」。

## 输出（`draft_email`）

```json
{
  "lead_id": "LEAD-20261220-001",
  "contact_id": "LEAD-20261220-001-C1",
  "language": "English",
  "subject": "CNC hub spacers for your T6 forged line",
  "alt_subjects": ["Spacers & adapters for the T6 line", "Small-batch CNC spacers for Acme Wheel Works"],
  "body": "Hi John,\n\nSaw the T6 forged line on your site — multi-fitment wheels usually need several spacer sizes in small batches.\nWe run 8 CNC machining centers with ±0.005 mm positioning accuracy — final part tolerance is confirmed per drawing — and inspect every part on CMM.\nWe already machine wheel hubs and adapters for aftermarket wheel brands.\nIf you send a drawing, I'll come back with a free DFM review and a quote for 50–500 pcs.\nIf this isn't relevant, just reply \"no\" and I won't follow up.",
  "followups": [
    {"day": 3, "body": "..."},
    {"day": 7, "body": "..."},
    {"day": 14, "body": "..."}
  ],
  "approval_required_before_sending": true,
  "draft_status": "needs_review"
}
```

> 示例 `body` 默认不含签名块（签名由用户在邮箱客户端统一追加）；不要把签名联系人写成发件人。

## 必跑校验（不通过不发确认点）

把草稿存成 `draft.json`，在 `$PACK` 下执行：

```bash
python tools/yslg.py lint email draft.json
```

- 返回 `{"ok": true, "word_count": 78, "issues": [...]}` → 可进入确认点 ②。
- `ok=false`（退出码 1）→ 按 `issues` 修正后重跑，直到 `ok=true`；`no_opt_out_line` 只是 `warn`，也必须补齐退出句。
- 常见 `issues`：`body_too_long`（>105 词）、`banned_phrase`、`unverified_certification_claim`、`tolerance_overclaim`、`need_2_alt_subjects`、`subject_all_caps`、`unfilled_placeholder`、`html_in_body`、`missing_subject`。

## 确认点 ②（硬停）：先出「确认卡」，不能只给邮件正文

逐封生成确认卡：**必须展示公司信息与前 5 步（S1–S5）收集到的关键依据**，不允许只给「收件人+正文」，也不允许只给 `lead_id`。

```bash
python tools/yslg.py crm review-card LEAD-20261220-001 draft.json
# 紧凑 JSON：company / scenario / evaluation / contact / draft / lint
```

按工具输出渲染为用户可读的 5 段（数字与字段以工具为准，不重读网页、不复述原文；缺失写「未记录」并回上游补）：

| 段 | 必须展示（来自 `review-card`） | 对应步骤 |
|---|---|---|
| 公司 | `company.name`、**`company.website`（官网）**、`country`、**`overview`（公司概况/主营）**、`customer_type` | S2 搜索 + S3 评估 |
| 来源与场景 | `company.source.channel` / `query`（搜索词）/ `url`；`scenario.code`、`market_path` | S1 场景 + S2 搜索 |
| 评估依据 | `evaluation.grade` / `total_score`、`their_product`、`part_hypothesis`、`buying_context`、`hook` + `hook_source_url`、`opportunities`、`evidence`（≤3 条含链接）、`why` | S3 调研评估 |
| 联系人 | `contact.name`、`title`、`email`、`confidence`（+ `email_status`）、`email_source_url` / `contact_source_url`、`phone` / `whatsapp` / `linkedin_profile_url`（有则显示） | S4 联系人 |
| 开发信 | `draft.language`、`subject` + `alt_subjects`×2、`body` 全文（默认无签名）、`followups`（day + 摘要）、`lint.word_count`、`lint.ok` | S5 开发信 |

- **前置**：`lint.ok=true`、`contact.outreach_eligible=true`；否则回去改稿/补验证，不进确认。
- 渲染示例（公司信息在前，邮件在最后；不要省略官网与概况）：

```
公司：Acme Wheel GmbH（Germany）｜官网：https://www.acmewheel.de
概况：锻造轮毂与中心孔垫片，面向改装品牌与分销｜客户类型：终端品牌方 / direct_buyer
来源：Google搜索｜词：「…」｜场景：APP-HUB-002｜路径：…
评估：B 档 76 分｜对方产品：T6 forged wheel line｜零件机会：hub-centric spacer（high）
切入点：…（依据：https://…）｜证据：…（https://…）
联系人：John Miller · Founder & CEO｜john@acmewheel.de（已验证，来源：https://…）
邮件：English｜主题「…」｜备选：「…」「…」｜88 词（lint ok）
【正文全文，默认不含签名】
跟进：D3 …｜D7 …｜D14 …
```

- 末尾输出固定句「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」
- 确认后：**由用户手动发送**（用户邮箱客户端会自动追加签名）；Agent 不调用任何发信接口、不群发。发送后由 crm-keeper 执行 `crm status … --to 已发送`。

## 质量红线

- 正文必须提到对方**具体产品或零件**，否则退回重写。
- 同一份正文不得用于两家公司；每封至少一句对方专属内容。
- 同一个收件人 30 天内不重复发送相同内容（先查 `data/activities.jsonl` 或线索状态）。
- 签名默认留空（用户在邮箱客户端已设置签名），不得主动代写签名块；用户明确要求写入时，须用 `signature_sender` 的真实姓名 + 官网公开邮箱/电话 + 网站，其他发件人需用户确认。
- 不写未核实认证、客户名、产能数字、交期承诺。
- 不代发、不群发、不买名单；不做任何自动化群发脚本。

## 失败处理

| 情况 | 处理 |
|---|---|
| `email_brief` 缺字段或切入点空泛 | 退回 lead-evaluator 补证据，不硬写 |
| 确认卡缺官网或公司概况 | 回 S2/S3 补 `website` / `main_business` 后再出卡；不得只凭域名开写或只贴正文 |
| 收件人是通用邮箱（`decision_role=客服(兜底)`） | 正常写，正文末加一句请转采购/工程负责人 |
| 客户有语言偏好（`language` 非 English） | 按线索 `language` 本地化（德/西/法/阿），措辞仍守红线 |
| 邮箱 `pattern_inferred` / `unverified` | 只出草稿，`draft_status=blocked_email_unverified`，不列发送清单；先补验证 |
| 修改已有草稿 | 只重写被点名的部分，其余保持；改完重跑 `lint email` |
| 客户回复 | 停止自动跟进序列；交总控走确认点 ③（报价拍板） |
