---
name: crm-keeper
description: 把战役产物写进 CRM 三张表、回写词库表、更新排重名单、生成今日任务。由 leadgen 编排器在 CRM 阶段调用。字段定义见 00_设计方案.md §6，状态只许正向流转。
---

# CRM 落表

输入：`runs/<run_id>/` 下 qualified.json、contacts.json、emails/*.md、sent.json。
输出：CRM 三张表（线索 34 列、联系人 12 列、战役 14 列）+ 词库表 6 列 + `knowledge/history/domains.csv` + `runs/<run_id>/todays_tasks.md`。

字段定义和状态机见 `00_设计方案.md` §6.1–6.5。

## 1. 线索表

- 只写 tier 为 S / A / B 的线索。C 档只留域名，不进 CRM。
- `domain` 是排重主键，全库唯一。写入前先查已有记录，撞了就不写，报给用户。
- `demand_evidence` 默认写"潜在匹配"。
- `evidence` 必须是原文摘句 + 链接，不许写"官网有"。
- 没有来源链接的字段留空，不许填推测值。

## 2. 联系人表

- `email_status` 只有三种合法值：已验证 / 未验证 / 推测。
- 推测出来的邮箱标"推测"，**不进自动发送队列**。
- `source_url` 为空的联系人不得录入。

## 3. 战役表

- `campaign_id` 格式 `CAM-地区缩写-品类缩写-两位序号`。
- 战役结束时回填 `achieved_count`、`replied_count`，`notes` 写哪个词有效、哪个区域好聊。

## 4. 词库表

每条用过的 query 记一行：

| 判据 | status |
|---|---|
| 带来入围线索 | 有效 |
| 搜出同行或零结果，连续 2 轮 | 废弃，`note` 写原因 |
| 只跑过 1 轮 | 待验证 |

## 5. 排重名单

本场所有进 CRM 的公司，把 `domain`、`company_name`、`source`（写战役 id）、`added_date` 追加到 `knowledge/history/domains.csv`。同一域名只写一次。

## 6. 今日任务

`todays_tasks.md` 列三类，按优先级排：

1. 到期跟进（`next_action_date` ≤ 今天）
2. 待审核的开发信草稿
3. 刚回复、需要人工判断的线索

每条写清：哪家公司、做什么、依据是哪条记录。

## 7. 状态流转

只许正向流转。状态回退视为错误，必须人工确认后由用户改。

转"已放弃"时 `lost_reason` 必填。

## 8. 收尾

报告：新增线索几条、联系人几条、更新词库几条、写入排重名单几个域名、今日任务几条、有哪些字段因缺来源留空。
