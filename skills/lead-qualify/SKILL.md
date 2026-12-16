---
name: lead-qualify
description: 给候选公司打分排序，分出 A/B/C 档并给出下一步动作和卡点。拿到一批候选公司、需要判断先打谁时使用。
---

# 线索打分

读 `02-candidates.csv` 和 `knowledge/capability.md`，按 `references/scoring.md` 的维度打分。

每维 0–3 分，加权求和，100 分制。

## 输出 03-scored.csv

列固定：

`company, country, city, type, website, score_total, grade, score_breakdown, evidence, next_action, blocker`

- `score_breakdown` 写成 `采购证据=3;零件匹配=3;供应商开放度=2;规模=2;渠道可达=3;同行风险=3`
- `grade` A/B/C：A 立即做，B 排期做，C 只留档
- `blocker` 写清卡在哪：没有可验证邮箱、品类太窄、疑似同行、毛坯来源待确认等

## 停点

A+B 不足 5 家时报告缺口，不要为了凑数把 C 提档。
