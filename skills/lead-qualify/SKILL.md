---
name: lead-qualify
description: 给候选公司打分分层，产出 qualified.json，并单独列出同行清单。由 leadgen 编排器在 QUALIFY 阶段调用。评分维度与分档见 knowledge/qualify_rules.md，地区不参与评分。
---

# 判客打分

输入：`runs/<run_id>/candidates.json`。
输出：`runs/<run_id>/qualified.json` 和 `runs/<run_id>/competitors.json`。

## 1. 先硬排除

逐家对照 `knowledge/qualify_rules.md` 第 1 节的五条。命中的写清排除理由，不打分。

- 同行进 `competitors.json`，不进 `qualified.json`，交用户判断。
- 命中历史排重名单的直接跳过，连同行清单都不进。

## 2. 打分

按 `knowledge/qualify_rules.md` 第 2 节五个维度打分，每维留一句话依据和 source_url。

- 能力覆盖只查 `knowledge/company_profile.md`，不许凭印象判我们能不能做。
- 需求证据默认"潜在匹配"，升级条件见规则文件。
- 分项查不到就写"待核实"，按规则给保守分，并在 `gaps` 里记下来。

## 3. 分层

按规则文件第 3 节分 S / A / B / C。C 档只留域名，不进 CRM。

## 4. 每条线索的字段

| 字段 | 要求 |
|---|---|
| company_name、domain、country | 沿用候选 |
| score_total | 五项相加 |
| score_breakdown | 五个分值 |
| score_evidence | 五条依据，各带 source_url |
| demand_evidence_level | 潜在匹配 / 明确需求 |
| tier | S / A / B / C |
| gaps | 没查清的点 |

## 5. 收尾

报告：候选多少家、排除多少家、同行多少家、S/A/B/C 各多少、S/A 合计是否达到 `target_count`。

没达到时由编排器决定是否补搜，规则见 `knowledge/qualify_rules.md` 第 5 节。
