---
name: contact-finder
description: >
  对 S/A 级线索找真人决策人，挖掘并验证邮箱、电话、WhatsApp，
  按决策角色优先级输出联系人记录。
when_to_use: >
  线索评估为 S/A 后；或对「已评估-入围」线索补挖联系方式。
inputs:
  - evaluated_leads   # S/A级线索
outputs:
  - contacts          # 联系人记录（18字段）
tools: [browser_automation, web_search, email_verification]
---

# Skill · contact-finder（联系人挖掘）

## 目标
找到「能拍板的人」，而不是一个 info@ 信箱。

## 联系人优先级（从高到低）

1. **Founder / CEO / Owner**——小公司创始人通常亲自管采购
2. **Head of Operations / Supply Chain / Manufacturing**
3. **Product Manager / Hardware Engineer**——硬件初创常由产品负责人寻源
4. **info@ / hello@ / support@**——兜底，回复率约低一半

> 经验教训：上一批 13 家线索多用通用邮箱（support@/hello@），
> 新客户应优先挖决策人，通用邮箱只作兜底。

## 执行步骤

1. **官网扫描**：Contact / About / Team / Press 页，提取人名+职位+邮箱。
2. **领英搜索**：`公司名 + (founder OR "supply chain" OR operations OR purchasing)`；
   免费账号可见姓名与职位；记录个人主页 URL。
3. **邮箱格式推测**（见下方提示词）。
4. **验证**：Hunter.io 免费额度 / 免费邮箱验证工具；记录 `email_status` 与
   `email_verified_date`；90 天后需复验。
5. **WhatsApp/电话**：优先带国家码的号码；记 `best_channel`（email/whatsapp/phone/linkedin）。

## 邮箱格式推测提示词

```
公司域名：{domain}，联系人：{姓名+职位}。
列出该域名最可能的5种邮箱格式（first@ / first.last@ / flast@ / first_@ 等），
按海外SaaS/消费品公司常见程度排序，标注最可能用于商务/采购联系的一种。
不确定处标注「需验证」，不得声称已验证。
```

## 输出格式

```json
{
  "contact_id": "LEAD-20261214-001-C1",
  "lead_id": "LEAD-20261214-001",
  "name": "John Miller",
  "title": "Founder & CEO",
  "decision_role": "决策人(Founder/CEO)",
  "email": "john@acmewheel.com",
  "email_format": "first@",
  "email_status": "已验证",
  "email_verified_date": "2026-12-14",
  "email_source": "官网Team/About页",
  "linkedin": "https://www.linkedin.com/in/…",
  "phone": "+12125550123",
  "whatsapp": "+12125550123",
  "best_channel": "email",
  "is_primary": "是",
  "source_url": "https://acmewheel.com/about"
}
```

## 质检规则

- 每个联系人必须有 `source_url`；无来源不得录入。
- 邮箱状态只能如实填写：未验证/已验证/退信/失效；不得把推测写成已验证。
- 一条线索仅一个主联系人（is_primary=是）。
- 邮箱域名 MX 记录不存在 → 直接放弃该格式。

## 失败处理

| 情况 | 处理 |
|---|---|
| 只有通用邮箱 | 接受兜底，email_type=客服，开发信末尾加「请转采购负责人」 |
| 决策人存在但邮箱验证失败 | 保留领英链接，status=待核实，走领英 connect 备选 |
| 全部失败 | status=已放弃，lost_reason=邮箱失效 |
| WhatsApp 只有号码无验证 | 记录但 best_channel 不选 whatsapp，先走邮件 |

> 注：部分内容可能由AI生成
