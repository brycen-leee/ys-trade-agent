---
name: cold-email-writer
description: 个性化开发信撰写（v3.2）。先判邮箱类型选标准/通用两套骨架（通用邮箱加转达句），写≤100词首封与3/7/14跟进、过lint并出五段确认卡，人工批准后手动发送。
agent_created: true
---

# 开发信撰写（cold-email-writer v3.2）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。不代发、不群发、不编造事实。

## 1. 输入与按需加载
- 必给 3 样：`email_brief` **6 字段**（`their_product, part_hypothesis, buying_context, yongsheng_proof, hook, hook_source_url` 非空）、**可发主联系人**（`outreach_eligible=true`、`email_status` 为 `published_official/published_business_contact/third_party_listed`、邮箱合法）、`contact_id`。
- 写前查一次 `$Y kb profile --section proofs`（`safe_proof_points`+`must_qualify`），需要禁写全集再查 `--section guardrails`。示例与禁写对照按需 Read `references/email_playbook.md` 与 `references/company_profile.md`（**不要和本页混着重复背全文**）。
- `pattern_inferred/unverified/not_found/invalid` 不进正常 S5、不进确认点②；用户单独要试写参考稿时标注「参考稿不可发」。

## 2. 首封：先判邮箱类型，再选骨架（lint 强制）
**第 0 步 · 邮箱类型判定**（看 ③ 联系人段的 `email` 与 `title`，判不准按 `generic` 处理）：

| 邮箱类型 | 判定依据 | 骨架 | 称呼 |
|---|---|---|---|
| 具名采购岗 `purchasing_named` | 有真实姓名且 title 为采购/寻源/供应链 | 标准骨架 | `Hi {FirstName},` |
| 采购职能邮箱 `purchasing_role` | `purchasing@ / procurement@ / sourcing@ / buyer@ / supplychain@` | 标准骨架 | `Hi Purchasing team,` |
| 通用邮箱 `generic` | `info@ / contact@ / sales@ / support@ / service@ / office@ / admin@ / hello@ / enquiry@ / inquiry@ / marketing@ / hr@ / export@` 等非采购通用邮箱 | 通用邮箱骨架 | `Hi Team,` |
| 具名非采购岗 | 有真实姓名但 title 为销售/客服/技术等 | 通用邮箱骨架 | `Hi {FirstName},` |

- **标准骨架**：称呼（禁 Dear Sir/Madam）→ 1 句对方具体产品观察 → 1 句带限定能力 → 1 句同行业经验（不点客户品牌名）→ 退出句 `If this isn't relevant, just reply "no" and I won't follow up.`
- **通用邮箱骨架**：称呼 → 观察 → 带限定能力 → 同行业经验 → **转达句** `If purchasing is handled by someone else, could you forward this to them?` → 退出句。
- 签名默认留空（邮箱客户端自动追加）。

| 项目 | 硬性上限与禁项 |
|---|---|
| 首封正文 | **≤100 词**（实测标准版约 66 词、通用邮箱版约 79 词，余量充足）；末尾必须含退出句（缺退出句 `no_opt_out_line` 硬报错） |
| 转达句（仅通用邮箱） | 只在 `generic` / 具名非采购岗写 **1 句**（上面那句；备选 `Not the right contact? Could you pass this along to whoever handles purchasing?`）；采购本人/采购职能邮箱**不写**；仅首封写 1 次，跟进不重复；禁祈使句 `Please forward this email to...`，禁写 `your purchasing manager` 等假设职位 |
| 低门槛请求（v3.2 暂不启用） | 首封与跟进**都不得写** `free DFM` / `send a drawing` / `free review` 类免费服务承诺（工厂当前不提供免费 DFM）；保留句见 `references/email_playbook.md` §七，未来启用时再恢复 |
| 标题 `subject` 与 2 个 `alt_subjects` | `alt_subjects` 恰好 2 个；每条 **≤60 字符、不含 `FREE`、不含 `!`、不全大写** |
| ±0.005 mm | 只能写 `positioning accuracy`（如 `machining centers with ±0.005 mm positioning accuracy`）且同篇含 `final part tolerance ... per drawing`；禁 `holding/guaranteed ±0.005`（报 `tolerance_overclaim`） |
| Ra 0.4 | 提到就必须带 `small` 与 `turned`（如 `on small turned parts`），否则 `roughness_overclaim` |
| 认证名 | **任何认证缩写都不写**（`ISO9001/13485、IATF16949、AS9100、NADCAP/NDCAP、ISO14001、HAF601`，**连「没有」也不写**）；资格审核改写 `we can align with your supplier qualification process` |
| 占位符与 HTML | 禁止 `{FirstName}`、`{{name}}`、`[Name]` 残留（`unfilled_placeholder`）与 HTML 标签 |
| 其他禁写 | 具体交期天数、MOQ 数字、`leading manufacturer/world-class/high quality/best price`、自有磨削/阳极氧化/热处理产线、未授权客户品牌名；员工总数 30–40 默认不写（官网未披露，除非用户本轮授权） |

## 3. 跟进序列（`followups` 恰好 3 项，day 为 3/7/14）
- `day:3` ≤50 词补新能力细节；`day:7` ≤40 词换角度问是否寻源某零件（通用邮箱可改「找对人」问法：`Are you the right contact for hub spacers? If not, could you point me to purchasing? Not interested? Reply "no".`，不重复转达句）；`day:14` ≤40 词礼貌收尾留门。
- **3 封跟进也逐封过**认证、公差、Ra、套话、占位符、HTML 与词数检查（工具强制）。建议每封带短退出句 `Not relevant? Reply "no".` 消除 warning。默认无签名。跟进同样不得出现免费 DFM 承诺。

## 4. 签名预设（仅用户明确要求正文含签名时）
- 默认**不写签名**。若用户明确要求写入正文：取 `$Y kb profile --section contacts` 的 `signature_presets`（无占位符），选与发件邮箱一致的 `liyonggui`（默认 CRM owner）或 `lizhanzheng`（官网联系人），首行 `Best regards,` 单独成行（lint 从此行切分不计词），并提醒用户核对发件箱。

## 5. 必跑流程（工具强制闭环）

1. **本地 lint**：草稿写 UTF-8 临时文件，跑 `$Y lint email <file>`（多封可一次传多个文件），必须退出码 0、`ok:true`。
2. **提交审核并生成确认卡（总控/直接模式）**：把草稿（含 `lead_id`、目标 `contact_id`、`draft_status:"needs_review"`）写到 `{{PACK_ROOT}}/data/drafts/<lead_id>.json`，执行：
   ```
   $Y crm submit-review <lead_id> --markdown
   ```
   工具一条命令完成：lint 复检、官网/概况检查、草稿 `contact_id` 精确匹配（不存在不会偷偷换人）、邮箱可发/90 天新鲜度/suppression、30 天同正文防重发检查、保存规范草稿与 `active_draft_hash`、从 `已挖联系人` 合法转 `信待审核`（已处 `信待审核` 则刷新草稿并重置旧批准）并输出规范五段确认卡 Markdown（需要 JSON 时去掉 `--markdown`）。返回 `review_gate_blocked` 时按 `readiness` 补上游，不要绕过。
3. **五段展示 + 硬停**：直接用 `--markdown` 返回的五段卡原文（或按返回 JSON 同序渲染）：
   - ① 公司：`company.name / website / country / overview / customer_type` + 来源渠道/词/链接 + `scenario.code`；
   - ② 评估：`grade / total_score / their_product / part_hypothesis / buying_context / hook` + `hook_source_url` + ≤3 条 `evidence`；
   - ③ 联系人：`contact.name / title / email / confidence / email_status / checked_at` + 来源 URL（第三方公开注明非官网直证）；**通用邮箱时在 ③ 段末补一行「邮箱类型：通用邮箱 → 已含转达句」，标准骨架标「采购角色 → 无需转达句」**；
   - ④ 邮件：语言、`subject` + `alt_subjects`×2、`body` 全文、词数与 `lint.ok`；
   - ⑤ 跟进：Day 3/7/14 正文全文。
   末尾输出**固定句**并结束本轮：「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」
4. **批准后凭据 + 手动发送**：用户逐封批准 → 总控 `$Y crm approve-email <lead_id>`；**用户在邮箱客户端手动发送后** → `$Y crm status <lead_id> --to 已发送`。工具强制核对草稿哈希与批准凭据一致、收件人此刻可发；改稿必须重跑 `submit-review` 再批。

## 红线
- 同一线索同时只推进一个活跃线程/一份规范草稿（换联系人用总控 `crm reassign-contact`）。本地化非英文开发信退出句写目标语言自然等价句（lint 支持常见德/法/西/阿表达；特殊语言可同时附一句英文退出句）。通用邮箱把信转给采购后若由新联系人/新邮箱回信，按总控 `crm reassign-contact` / `log-reply` 处理，不得同时给同一家公司再发第二封首封。
