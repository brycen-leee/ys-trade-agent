---
name: buyer-search
description: 按品类和地区组合关键词矩阵，搜索潜在客户并排除同行，产出候选公司表。需要找海外买家、跑海关数据或展商名录、筛掉机加工同行时使用。
---

# 找候选公司

读 `01-fit.md` 拿品类词和首选渠道，再读 `references/keywords-and-channels.md` 和 `references/peer-exclusion.md`。

## 渠道顺序

按这个顺序跑，前面的渠道证据最强：

1. 海关提单（谁在从中国进口这类零件）
2. 展会展商名录（按展品类别筛）
3. 协会、商会会员名录
4. 行业黄页、Google Maps
5. 搜索引擎、LinkedIn 公司搜索

跑完前三条还不到 10 家，再开后两条。

## 关键词

四轴相乘，每轮只用 2–3 个轴的组合，不要一次全铺开。矩阵模板和排除词见 `references/keywords-and-channels.md`。

## 每家候选必填

公司名、官网、国家与城市、来源渠道、来源链接、一句话证据、初步类型。

证据必须是查到的事实（提单记录、展品类别、协会名录条目、官网产品线），不能是推测。

## 排除同行

按 `references/peer-exclusion.md` 逐条判。排除的也要写进表里并给理由，方便人工复核。

拿不准的标 `type=unknown`，写一句理由，不要直接丢。

## 停点

- 候选少于 10 家：停下，报告是渠道不够还是品类太窄。
- 候选超过 80 家：停下，先收窄条件。

## 输出 02-candidates.csv

列固定：

`company, website, country, city, source_channel, source_url, evidence, type, exclude_reason, notes`

- `type`：品牌商 / OEM / 经销商 / 工程承包 / 同行 / unknown
- 被排除的同行 `exclude_reason` 必填，其余行留空
