---
name: contact-mining
description: 为目标公司找采购、供应链、工程负责人或老板的邮箱、LinkedIn、WhatsApp，并标注来源和可信度。拿到公司名单、要挖联系方式时使用。
---

# 联系人挖掘

读 `03-scored.csv`，只处理 A 和 B 档。

## 找谁

| 公司规模 | 首选岗位 | 备选 |
|---|---|---|
| 1–20 人 | 老板、创始人、总经理 | 销售负责人 |
| 21–100 人 | 采购经理、供应链经理 | 工程经理 |
| 100 人以上 | 采购经理、品类采购、Sourcing Manager | 供应商质量工程师 |

## 顺序

1. 官网 Contact / About / Team 页
2. 邮箱格式推断：先从公开邮箱推出格式（如 `first.last@`），再套到人名上
3. LinkedIn 公司页 → 员工 → 按岗位筛
4. 第三方邮箱库：Hunter、Apollo、Snov、RocketReach
5. WhatsApp：只在官网或社媒公开时记录，不猜号

## 记录要求

- 每个邮箱写 `email_source`（官网 / 推断 / 第三方库）和 `email_verified`（是 / 否）
- 未验证的邮箱不进开发信
- 通用邮箱（info@、sales@、contact@）可以留，标 `is_generic=是`
- 找不到就写 `missing`，不编造

## 输出 04-contacts.csv

列固定：

`company, full_name, title, department, email, email_source, email_verified, is_generic, phone, whatsapp, linkedin_url, language, timezone, is_decision_maker, notes`
