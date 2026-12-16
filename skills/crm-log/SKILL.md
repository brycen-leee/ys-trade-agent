---
name: crm-log
description: 把本轮公司、联系人、线索和跟进记录整理成 CRM 可导入的 JSONL，并列出还缺的字段。跑完一轮客户开发、需要落库时使用。
---

# CRM 落库

读 `03-scored.csv`、`04-contacts.csv`、`05-emails/`，按 `references/crm-fields.md` 的字段和 `references/crm.schema.json` 的结构生成 `06-crm.jsonl`。

## 规则

- 一行一个 JSON 对象，用 `record_type` 区分 company / contact / lead / activity / quote / order
- 每个对象带 `record_id`，外键写清 company_id、lead_id
- 缺失字段写 `null`，不留空字符串，不编造
- 只写了没发的邮件记 `status=draft`，发了才建 activity
- 附件和图纸写相对路径，不写绝对路径

## 收尾

输出三张表：

1. 本轮新增公司、联系人、线索数
2. `stage` 分布
3. 必填字段为 null 的清单
