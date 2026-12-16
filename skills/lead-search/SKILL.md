---
name: lead-search
description: 按已确认的关键词矩阵逐条搜索，产出候选公司清单 candidates.json，含域名去重与证据链接。由 leadgen 编排器在 SEARCH 阶段调用。只采公开商业信息，不编造公司。
---

# 候选搜索

输入：`runs/<run_id>/campaign_brief.json` 里 `gate1.confirmed` 为 true 的 `queries`。
输出：`runs/<run_id>/candidates.json`。

## 1. 前置检查

- `gate1.confirmed` 不是 true 就停，不许开搜。
- `opportunity.verdict` 是 `no_go` 就停。

## 2. 执行

按 query 顺序逐条搜，每条记录用了哪条 query、命中几条。

- 工具不可用时立刻停下来报告缺口，**不许凭记忆写公司名**。
- 只采公开商业信息：官网、展会名录、企业目录、公开的 LinkedIn 公司页。不挖私人隐私。
- 每家候选必须打开官网确认它真的卖这个终端产品，不靠搜索摘要下结论。

## 3. 去重

三层去重，命中任何一层就跳过：

1. 本场已收录的域名。
2. `knowledge/history/domains.csv` 里的历史域名。
3. 同一公司的不同域名（品牌站 + 商城站）按根域名合并。

## 4. 每家候选留的字段

| 字段 | 要求 |
|---|---|
| company_name | 官网上的公司名 |
| domain | 根域名 |
| country | 实际所在国家 |
| source_url | 确认它卖这个产品的具体页面 |
| found_by_query | 哪条 query 命中的 |
| product_evidence | 原文摘录或明确描述，证明它卖这类终端产品 |
| is_competitor | 初步判断，判据见 `knowledge/search_rules.md` 第 5 节 |
| notes | 可疑之处、需要进一步确认的点 |

查不到的字段写"待核实"，不许推断。

## 5. 预算

候选总数 ≤ 50。到了上限就停，报告已用掉几条 query、还剩几条没跑。

S/A 级线索不足 `target_count` 且候选未到上限时，由编排器决定补搜，最多补 1 轮。

## 6. 收尾

写盘后报告：跑了多少条 query、候选多少家、其中疑似同行几家、有哪些工具或信息缺口。
