---
name: contact-finder
description: 给 S/A 级线索找采购决策人的公开联系方式，产出 contacts.json。由 leadgen 编排器在 CONTACTS 阶段调用。只采公开商业信息，不猜邮箱，找不到就留空。
---

# 联系人挖掘

输入：`runs/<run_id>/qualified.json` 里 tier 为 S 或 A 的线索。
输出：`runs/<run_id>/contacts.json`。

## 1. 范围

只做 S/A 级，上限 20 家。超限停下来报告，不许降低标准凑数。

## 2. 找谁

按命中场景卡的"采购职位词"找，通用优先级：

Founder / Owner → Head of Product → Product Development Manager → Sourcing Manager → Purchasing Manager

## 3. 怎么找

只用公开商业信息：

- 官网的 about / team / contact 页
- 公司公开的 LinkedIn 员工页
- 展会名录、新闻稿、公开的采购公告

**不许**：买数据、爬私人账号、猜私人邮箱、用人名拼域名。

## 4. 邮箱规则

| 情况 | 处理 |
|---|---|
| 官网上直接公开的决策人邮箱 | 采，标 verified |
| 通用邮箱（info@ / hello@ / contact@ / sales@） | 采，标 generic，**不算决策人邮箱** |
| 只有关键表单没有邮箱 | 记表单 URL，邮箱留空 |
| 需要拼规则猜出来的 | 不采 |

有可用的邮箱验证工具就调用并记录验证结果。没有工具就标 `unverified`，不许把未验证的邮箱当已验证用。

## 5. 每条联系人字段

| 字段 | 要求 |
|---|---|
| company_name、domain | 沿用线索 |
| person_name | 官网或公开页面上出现的名字 |
| title | 原文职位 |
| email | 没有就留空 |
| email_type | personal / generic / none |
| email_verified | true / false |
| source_url | 这个联系方式出现在哪个页面 |
| linkedin_url | 公开公司页或个人公开页，没有就留空 |
| notes | 可疑之处 |

**找不到就留空并写"待核实"。** 历史数据里 13 家全部只有通用邮箱，0 个决策人邮箱——这正是本阶段要解决的问题，不许用通用邮箱充数。

## 6. 欧盟客户

`country` 属于欧盟时，在联系人记录里标 `gdpr_applicable: true`，提醒 EMAIL 阶段首封信必须说明信息来源并给退订方式。

## 7. 收尾

报告：挖了多少家、拿到决策人邮箱几家、只有通用邮箱几家、完全没找到几家。
