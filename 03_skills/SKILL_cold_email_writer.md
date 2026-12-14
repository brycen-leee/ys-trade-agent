---
name: cold-email-writer
description: >
  基于线索档案、联系人角色与我方能力案例，生成个性化冷邮件与
  第3/7/14天跟进修列；产出必须经人工审核后由用户手动发送。
when_to_use: >
  联系人挖掘完成、线索进入「信待审核」前；或需要生成跟进邮件时。
inputs:
  - evaluated_leads   # 含 hook/parts_demand/tier
  - contacts          # 收件人
  - company_profile   # 我方能力与案例
outputs:
  - draft_emails      # 首封 + 跟进1/2/3
tools: [read_file]
---

# Skill · cold-email-writer（开发信撰写）

## 目标
让海外硬件品牌方回复询盘，而不是把它当成群发广告。

## 首封开发信提示词

```
你是外贸开发信专家。目标：让海外硬件品牌方回复询盘，不是推销介绍工厂。

我方素材：{company_profile 中的能力/案例/精度/MOQ}
对方档案：{公司名/国家/主营产品/parts_demand/hook/estimated_qty}
收件人：{姓名+职位}；若为通用邮箱，末尾加一句请转采购负责人。

写一封≤100词纯文本开发信：
1. 第一句提对方具体产品或切入钩子（证明我研究过他们）
2. 第二句给对应能力+案例（美容仪铝外壳±0.02mm）
3. 第三句给低门槛CTA：免费DFM反馈或报价（只需发图纸/样品需求）
要求：称呼用真人名；不用Dear Sir/Madam；不用HTML/图片/附件；
不用we are the leading manufacturer这类套话；语气=工程师同行，不是销售。
同时给出2个备选标题（具体、提到产品名或零件类型，不用全大写，不用FREE）。
```

## 结构模板（可按品类微调）

```
Subject: CNC {零件类型} for {对方产品名} — {一个具体价值点}

Hi {FirstName},

Saw your {具体产品} — {一句针对产品的观察/钩子}。
We machine {对应零件} in 6061/304 for brands like {案例或同类},
holding ±0.005mm with CMM inspection (sample in 3-5 days).
Happy to run a free DFM review or quote if you send the drawing.

Best,
{姓名}
{公司} | {邮箱} | {网站/WhatsApp}
```

## 跟进序列

| 时点 | 内容 | 长度 |
|---|---|---|
| 第3天 | 简短补充：加一条新的能力点或案例细节 | ≤50词 |
| 第7天 | 换角度：问「是否正在寻源外壳/结构件供应商」 | ≤40词 |
| 第14天 | break-up 信：礼貌收尾+留门（「今后有需求随时联系」） | ≤40词 |

## 质检规则（发出前逐条过）

- 是否提到对方具体产品/零件？没有 = 退回重写
- 是否 ≤100 词、纯文本、无附件
- 是否有可执行的低门槛 CTA
- 签名是否已替换真实姓名/邮箱/网站
- 同一收件人邮箱 30 天内未被发过（查 CRM 状态）
- 不同客户不得共用同一封正文（个性化度不足 = 退回）

## 输出格式

```json
{
  "lead_id": "LEAD-20261214-001",
  "contact_id": "LEAD-20261214-001-C1",
  "subject": "CNC wheel housings for your forged series — sample in 5 days",
  "body": "...",
  "alt_subjects": ["...", "..."],
  "followups": [
    {"day": 3, "body": "..."},
    {"day": 7, "body": "..."},
    {"day": 14, "body": "..."}
  ],
  "status": "信待审核"
}
```

## 失败处理

| 情况 | 处理 |
|---|---|
| 对方信息不足，写不出钩子 | 回到 lead-evaluator 补证据；不得编造 |
| 收件人为通用邮箱 | 正常写，末尾加「请转采购负责人」 |
| 客户所在行业有语言偏好 | 按 `language` 字段本地化（德/西/法/阿） |
| 连续 3 封未回复 | 第 14 天后转「已放弃-无回复」，不再打扰 |

> 注：部分内容可能由AI生成
