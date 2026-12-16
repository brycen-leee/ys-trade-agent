---
name: campaign-brief
description: 把一句开发指令变成 campaign_brief.json：判该品类有没有非标金属件需求（五问）、定客户类型、生成关键词矩阵。由 leadgen 编排器在 CARD 和 KEYWORDS 阶段调用。产出必须过 schemas/campaign_brief.schema.json。
---

# 战役立项书

输入：`product_sold`、`region_target`、`category_hint`（可空）、`target_count`（默认 15）、`language`（默认 English）、`instruction_raw`。
输出：`runs/<run_id>/campaign_brief.json`，符合 `schemas/campaign_brief.schema.json`。

## 1. 命中场景卡

1. 用 grep 在 `knowledge/playbooks/_index.csv` 里按零件名、品类、行业查。
2. 命中就读 `knowledge/playbooks/<app_code>.md`，把 `app_code` 写进 brief。
3. 查不到就按 `knowledge/search_rules.md` 的五问现场推导，`app_code` 填 null，并在 `opportunity.gaps` 里写"无对应场景卡，本次为现场推导"。

索引只 grep，不整表读。

## 2. 五问

逐问填 `opportunity` 下的五个对象，每问都要有 `answer` 和 `evidence`。

- 判据见 `knowledge/search_rules.md` 第 1 节。
- 工艺能不能做、认证有没有，只看 `knowledge/company_profile.md`，不许凭印象。
- 任一问答 `unknown` → 停下来去查，查不到就写进 `gaps`，不要开搜。

## 3. verdict

| 结论 | 条件 |
|---|---|
| go | 非标定制 + 无硬认证门槛 |
| go_with_caveat | 能做，但认证由客户承担，或客户自有部分机加 |
| no_go | 标准件 / 核心工艺我们没有 / 硬认证过不去 |

`no_go` 时写清 `verdict_reason` 然后停止，不生成 queries。

## 4. 客户类型

`customer_types` 要写具体公司形态，不许写"manufacturer"这种泛词。

- 参照命中场景卡的客户类型表。
- 排除卡里标了"排除"的类型（例如轮毂锻造厂）。
- 排除对外提供机加服务的同行形态。

## 5. 关键词矩阵

总数 ≤ 30，按 `knowledge/search_rules.md` 第 2 节的五类词组织。

每条 query 必须写清：

| 字段 | 要求 |
|---|---|
| query | 完整搜索式，不含禁止词 |
| intent | 这条词想找到什么 |
| expected_type | 必须是 `customer_types` 之一 |
| channel | Google / Google Maps / 展会名录 / 众筹平台 / 企业目录 / LinkedIn / B2B平台 |
| language | 搜索语言 |

配比建议：终端产品词 + 客户身份词 + 地区 约 10 条，本地语言词约 8 条，名录词约 6 条，其余按品类补。

## 6. 收尾

`gate1.confirmed` 一律先填 false。等用户看过矩阵并确认后才由编排器改 true。

写盘后向编排器报告：场景卡命中情况、verdict、关键词条数、有哪些 gaps。
