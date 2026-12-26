# 开发信写法与常见错误（v3.0）

> 目标：让对方觉得「这家工厂研究过我们」，而不是「又一封群发邮件」。所有示例均通过 `yslg.py lint email` 与 `company_profile.json` 红线。

## 一、首封骨架（正文 ≤100 词）

```
Hi {FirstName},

{对方具体产品/系列 + 一个具体观察}                          ← 1 句，来自 email_brief.hook
{我方对应能力 + 一个可核实指标（带限定）}                    ← 1 句，来自 yongsheng_proof
{同类案例或工艺细节，写行业不点名客户}                        ← 1 句
{低门槛请求：免费 DFM 反馈 / 按图报价}                        ← 1 句
If this isn't relevant, just reply "no" and I won't follow up.

（签名块默认留空：用户在邮箱客户端已设置统一签名，正文不要写 Best regards/姓名/电话/网站）
```

合格示例（正文 88 词，`lint email` 实测；签名留空）：

```
Hi John,

Saw the T6 forged line on your site — multi-fitment wheels usually need several spacer sizes in small batches.
We run 8 CNC machining centers with ±0.005 mm positioning accuracy — final part tolerance is confirmed per drawing — and inspect every part on CMM.
We already machine wheel hubs and adapters for aftermarket wheel brands.
If you send a drawing, I'll come back with a free DFM review and a quote for 50–500 pcs.
If this isn't relevant, just reply "no" and I won't follow up.
```

## 二、标题

好标题 = 对方产品/零件 + 一个具体点，≤60 字符，首字母大写，不全大写。

| 好 | 差 |
|---|---|
| `CNC hub spacers for your T6 forged line` | `Precision CNC Machining Services` |
| `Spacers & adapters for the T6 line` | `HIGH QUALITY CNC PARTS` |
| `Small-batch CNC spacers for Acme Wheel Works` | `FREE QUOTE!!!` |
| `Aluminum mic housings — small batches OK` | `Best CNC manufacturer in China` |

## 三、切入点（hook）写法

公式：**对方具体事实 → 需求推导 → 我方对应能力**，≤2 句。

| 类型 | 对方事实（证据页） | 写法 |
|---|---|---|
| 新品/新系列 | Products 页新系列、多配色/多型号（`products`） | `Saw the T6 forged line — multi-fitment wheels usually need several spacer sizes in small batches.` |
| 招聘信号 | Careers 页在招 Sourcing / NPI / 供应链（`careers`） | `Noticed you're hiring a Sourcing Manager — if you're qualifying a second supplier for machined hubs...` |
| 产品痛点 | 评论/页面提到间隙、装配、公差问题（`products`/`other`） | `Reviews mention gap issues on the center cap — tighter bore control usually fixes that.` |
| 众筹量产 | Kickstarter/Indiegogo 量产交付（`crowdfunding`） | `Congrats on the campaign — moving from prototypes to 500+ units is usually where machined part consistency matters.` |
| 认证门槛 | 行业强制认证（`products`/`supplier`） | 不主动承诺认证：`we can align with your supplier qualification process`。**不要写认证缩写** |

禁止的空泛开场：
- `We are a professional CNC machining company with 20 years of experience.`
- `We provide high quality products at competitive prices.`
- `We are a leading manufacturer of CNC parts.`

## 四、跟进序列

| 时点 | 目的 | 示例写法（≤50 / 40 / 40 词） |
|---|---|---|
| day 3 | 补一条新信息 | `Quick add: we also run 6 Japanese automatic lathes for Ø1–Ø32 mm turned parts, surface finish down to Ra 0.4 — useful if any spacers are small.` |
| day 7 | 换角度，问寻源 | `Are you currently sourcing spacers or adapters for the T6 line? Send a drawing and I'll return a DFM note and price for 50–500 pcs.` |
| day 14 | 礼貌收尾 | `I'll close the loop here — happy to be a second source whenever you need small-batch machined parts.` |

规则：每封只推进一个信息点；不催问「为什么没回」；跟进也带退出句；第 14 天后仍无回复 → crm-keeper 转「已放弃-无回复」。

## 五、常见错误 → 后果 → 改法

| 错误 | 后果 | 改法（lint 对应项） |
|---|---|---|
| 通篇自我介绍 | 对方没兴趣 | 第一句必须写对方产品（人工检查） |
| `holding ±0.005 mm` / `guaranteed` | 无法兑现 | 写 `positioning accuracy`+`final tolerance per drawing`（`tolerance_overclaim`） |
| 提 ISO 9001/13485/IATF 16949/AS9100 | 合规风险 | 认证名一个都不写；改说检验流程与配合资格审核（`unverified_certification_claim`） |
| 写 `sample in 5 days` / `3–5 days` | 交期无依据 | 删天数，改 `schedule confirmed with the quote` |
| `Dear Sir/Madam` / `To whom it may concern` | 群发感 | `Hi {FirstName}` 或 `Hi {JobTitle} team`（`banned_phrase`） |
| `world-class` / `high quality` / `leading manufacturer` | 套话 | 换成设备/检测具体数字（`banned_phrase`） |
| 正文 >100 词、长段落 | 没人读完 | 每段 1 句，总分 → 分母压到 ≤100（`body_too_long`） |
| HTML / 图片 / 附件 / 未填 `{{name}}` | 进垃圾箱或露馅 | 纯文本、无占位符（`html_in_body`、`unfilled_placeholder`） |
| 主题全大写 / 带 `FREE!!!` | 触发垃圾过滤 | 按第二节公式重写（`subject_all_caps`） |
| 没写退出句 | 合规与送达风险 | 末尾固定句（`no_opt_out_line`） |

## 六、发送与节奏（人工执行）

- 签名默认留空，由用户邮箱客户端统一追加；不要在正文里重复姓名/电话/网站。
- 确认点②按 SKILL 的确认卡展示（`crm review-card`：公司官网/概况 + S1–S4 依据 + 联系人 + 草稿），不只贴正文。
- 首封发出后第 3、7、14 天各一封跟进；发送时间按对方工作日上午。
- 同一收件人 30 天内不重复发送相同内容。
- 同一域名同时最多 1 封在途首封；每日发送量由用户控制，建议新域名从 ≤10 封/天起。
- 连续 3 封无回复，第 14 天后停止 → `--to 已放弃 --reason 无回复`。
- 回复到达 → 立即停序列，交总控走确认点 ③。
