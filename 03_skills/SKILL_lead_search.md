---
name: lead-search
description: >
  按关键词矩阵执行 Google/展会名录/众筹平台搜索，翻页抓取候选客户，
  排除平台站与加工同行，输出带来源链接的候选线索。
when_to_use: >
  检查点①确认关键词矩阵后；或对已有战役做增量补搜。
inputs:
  - keyword_matrix      # 已确认的10组关键词
  - region_target
  - taxonomy_match      # 客户类型/职位词/搜索模板
outputs:
  - raw_candidates     # 候选线索（未评估）
tools: [web_search, browser_automation]
---

# Skill · lead-search（线索开发）

## 目标
用最低成本把「可能买我们零件的公司」抓出来，并保证每一条都能溯源。

## 搜索执行规则

1. **翻页**：每个关键词翻 3-5 页；第 1 页大品牌只记录不深挖，
   **第 2-4 页的中小公司是主力**（30 人厂承接不了大厂产能）。
2. **抓取字段**：公司名 / 网址 / 域名 / 国家 / 一句话简介 / 首见链接。
3. **记录命中**：`query_used` 写成 `搜索词 @p2`，`query_source_row` 写词库行号。
4. **排除**（命中即跳过）：
   - 域名含 alibaba / made-in-china / 1688 / amazon / aliexpress
   - 标题或简介含 "machine shop"、"CNC machining services"、"custom machining supplier"
   - 纯 B2B 平台页、行业媒体、招聘页
5. **去重**：同域名只保留一条；与《线索库》+ 历史清单比对，
   重复标 `dedup_status`。

## 免费渠道清单（按优先级）

| 渠道 | 适用 | 抓取要点 |
|---|---|---|
| Google 搜索 | 主力 | 用关键词矩阵；加 site: 限定展会/目录站 |
| 展会参展商名录 | 精准 | CES/MEDICA/Hannover Messe/IDS 等官网 exhibitor list，全是采购方 |
| 众筹平台 | 初创硬件 | Kickstarter/Indiegogo 筹款成功项目 = 立刻需要量产供应商 |
| 企业目录 | 补量 | Europages、ThomasNet 免费版、Kompass |
| Google Maps | 本地小厂 | 搜目标城市 + 品类，小城市小公司更好切入 |
| 海关数据 | 付费 | 零预算阶段跳过 |

## 输出格式

```json
{
  "lead_id": "LEAD-20261214-001",
  "campaign_id": "CAM-US-HUB-01",
  "domain": "acmewheel.com",
  "company_name": "Acme Wheel Works LLC",
  "website": "https://www.acmewheel.com",
  "country": "United States",
  "dedup_status": "唯一",
  "source_channel": "Google搜索",
  "query_used": "(\"forged wheel\" OR \"custom wheels\") manufacturer -alibaba @p2",
  "query_source_row": "WB-12",
  "lead_source_url": "https://...",
  "status": "待筛选"
}
```

## 质检规则

- 每条必须有 `lead_source_url`；抓不到来源链接的线索作废。
- `dedup_status` 必填；历史重复不得进入评估。
- 单轮候选不足 10 家 → 追加变体词（换行业词/换意图词），**不降低质量凑数**。
- 同一轮内同一公司最多出现一次。

## 失败处理

| 情况 | 处理 |
|---|---|
| 某关键词搜出的全是同行 | 该词标「废弃」，记入复盘清单 |
| 搜索结果被平台站淹没 | 加排除词 `-site:alibaba.com -site:made-in-china.com` 重搜 |
| 网站打不开 | 仍记录域名与首见链接，交评估 Agent 降级处理 |
| 连续 2 轮候选不足 | 回到 campaign-brief 换关键词矩阵 |

> 注：部分内容可能由AI生成
