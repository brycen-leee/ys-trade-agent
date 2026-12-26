---
name: campaign-brief
description: 把一句自然语言获客指令变成可执行的获客计划：解析产品、地区、客户类型，先做非标 CNC 零件机会四问判断，再在四维知识库中按需检索（市场分类/零件目录/能力匹配/客户采购），生成 8–12 组关键词矩阵并校验排除词。当用户说「我销售 X，想开发 Y 地区的 Z 客户」「帮我做获客计划」「这个产品有哪些零件机会」「生成搜索关键词」时使用。输出通过 lint matrix 自检并建档后直接进入搜索，无需用户确认。
---

# 获客计划（campaign-brief v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

一次完成三件事：**零件机会分析 → 类目定位 → 关键词矩阵**；`lint matrix` 自检 + `crm add-campaign` 建档后直接进入 S2，不打断用户。

## 输入

| 槽位 | 必填 | 说明 |
|---|---|---|
| `product_sold` | 是 | 我方销售的零件/品类（如 定制法兰、轮毂、金属档把、麦克风壳体、美容仪铝外壳） |
| `region_target` | 是 | 目标国家/州/城市 |
| `category_hint` | 否 | 客户品类英文词；缺失时由检索推断 |

## 步骤

### 第 1 步：零件机会四问（先判断值不值得搜）

读 `references/opportunity_analysis.md`，回答：**这个产品背后有没有非标精密金属件的采购需求？**

1. 有没有非标金属零件（按图定制，而非标准件）？
2. 这些零件可能 CNC 车/铣吗（回转体、腔体、板件、螺纹、精密配合面）？
3. 是中小批量吗（打样 1–50 / 小批 50–500 / 中批 500–2000；单一品种年产十万+ 走专机线）？
4. 有外购可能吗（品牌方/设备厂/硬件初创，无自有完整机加工车间）？

前三问为「高」且第四问不排除 → 进入关键词步骤；第 1 或第 2 问为「低」→ 输出「不建议开发」及理由，**不生成关键词、不建计划**。
警惕：产品用到金属 ≠ 有 CNC 定制需求（如家用美容仪外壳多为塑料注塑，只有金属外观件/内部精密件才成立）。

输出 ≤5 条 `component_hypotheses`（`component_name`、`synonyms`、`likely_materials`、`likely_processes`、`customization_reason`、`fit_level`、`evidence_or_assumption`），按 `fit_level` 降序。

### 第 2 步：类目定位（只检索，不整读）

```bash
python tools/yslg.py kb resolve "<product_sold> <category_hint>"
python tools/yslg.py kb scenario <CODE> --short
```
- 取前 1–3 个命中场景；用一个主场景（`scenario_code`），必要时在 `notes` 记备选。
- 读 `references/taxonomy_lookup.md` 了解结果字段与未命中处理。
- 记下 `market_path`（L1 > L2 > 场景）、`customer_types`、`buyer_titles`、`cert_gate`、`tier`、`origin`、`channels`、`fairs`。
- 未命中 → 不硬塞；新建 L3 草稿（标 `new_draft`，挂最近 L2），计划照跑，复盘交 `taxonomy-curator`。**禁止自造已被占用的编码**。

### 第 3 步：计划记录

`campaign_id = CAM-{地区缩写}-{品类缩写}-{两位序号}`，如 `CAM-US-HUB-02`。字段见输出格式与 `schemas/campaign_brief.v3.schema.json`。
`cert_gate` 为 ISO13485 / IATF16949 / AS9100 / HAF601 / ASME/PED 时，`notes` 标「需用户确认」，建议改走售后/维修市场或换场景。

### 第 4 步：关键词矩阵（8–12 组）

```bash
python tools/yslg.py kb terms <CODE> --region "<region_target>"
```
以返回的 `base` 为第 1 组，再按 `references/keyword_matrix.md` 补 identity / signal / scene / channel 类，每组含：`no`、`class`、`query`、`negative`、`source`、`customer_type`、`expected_yield`。
- 结构：**客户身份词 + 产品/设备词 + 零件词 + 采购信号词 (+ 地区)**；每组必须指向具体客户类型。
- 阴性词默认带平台站 + 加工服务词；**不要用 `-CNC` 一刀切**。
- `origin=legacy` 的场景：`base` 的 buyer-block 是通用占位（如 integrator/module supplier），优先用 identity/signal 变体或按 `buyers/titles` 改写 buyer-block。
- 全部 query 必须过校验：`python tools/yslg.py lint terms --query "<q1>" --query "<q2>" ...` → `ok:true`。
- 把 `campaign_record` + `keyword_matrix` 写成 `brief.json`，跑整表自检：`python tools/yslg.py lint matrix brief.json` → `ok:true`（8–12 组、class/source 合法、≥3 种客户类型、无禁用同行词、带排除词、`expected_yield` ≥5、query 不重复、至少 1 组 base/identity）。

### 第 5 步：自检并建档（不停，直接进 S2）

```bash
python tools/yslg.py lint matrix brief.json          # ok:true 才继续
python tools/yslg.py crm add-campaign brief.json     # 内置同一套校验；自动写 matrix_self_check、status=进行中
```
- 被拒（`keyword_matrix_invalid`）→ 按 `issues` 改词后重跑，不建档、不搜索。
- 建档成功即完成 S1：把 `campaign_id` + 关键词矩阵交给 `lead-search`。**不再向用户要确认**；汇报只写一行「关键词矩阵 N 组已自检通过（`lint matrix ok`），已建档 `CAM-…`，开始搜索」。
- 用户若主动要求看词或改词：给出计划摘要 + 关键词矩阵两张表，改完重跑 `lint matrix` 与 `crm add-campaign`（同 `campaign_id` 覆盖）。

## 输出（示例）

```json
{
  "campaign_record": {
    "campaign_id": "CAM-DE-HUB-01", "product_sold": "轮毂转接法兰与垫片",
    "region_target": "Germany", "region_codes": ["DE"],
    "industry_l1": "IND-AUTO", "scenario_code": "APP-HUB-002", "app_code": "APP-HUB-002",
    "market_path": "Vehicle Parts & Accessories > Wheels, Hub Caps & Tire Hardware > 轮毂转接法兰与垫片",
    "search_language": "English, Deutsch", "cert_gate": "无强制认证", "fit_tier": "S",
    "target_count": 30, "matrix_self_check": "2026-12-20T22:30:00", "status": "进行中"
  },
  "component_hypotheses": [
    {"component_name": "轮毂转接法兰/垫片", "synonyms": ["wheel adapter", "hub centric spacer", "wheel spacer"],
     "likely_materials": ["6061-T6", "7075-T6"], "likely_processes": ["CNC turning", "CNC milling", "anodizing(外协)"],
     "customization_reason": "按车型 PCD/中心孔/厚度定制，标准件无法覆盖改装孔距", "fit_level": "high",
     "evidence_or_assumption": "场景 APP-HUB-002 our_parts=定制法兰/轮毂转接法兰/垫片"}
  ],
  "taxonomy_match": {"scenario_code": "APP-HUB-002", "scenario_name": "轮毂转接法兰与垫片", "l1": "IND-AUTO",
    "l2": "AU-WHL", "customer_types": ["越野改装件品牌", "轮毂垫片分销商", "改装件电商", "车队"],
    "buyer_titles": ["Product Manager", "Purchasing Manager", "Founder", "Buyer"],
    "cert_gate": "无强制认证", "fit_tier": "S", "origin": "user"},
  "keyword_matrix": [
    {"no": 1, "class": "base", "query": "(\"wheel spacer\" OR \"wheel adapter\" OR \"hub centric\") (brand OR supplier OR \"off-road\" OR \"tuning\") -alibaba -made-in-china -1688 -\"machine shop\" -amazon -ebay Germany",
     "negative": "-alibaba -made-in-china -1688 -\"machine shop\" -amazon -ebay", "source": "Google", "customer_type": "越野改装件品牌/改装件电商", "expected_yield": "≥8"}
  ]
}
```

> 示例只列 1 组；实际 `keyword_matrix` 必须 8–12 组并通过 `lint matrix`，否则 `crm add-campaign` 会拒绝。

## 质量红线

- 关键词阳性部分出现同行词（custom machining / CNC machining service / machine shop / CNC parts…）→ `lint terms` 不过即重写。
- 每组词必须对应具体客户类型，不能只写 `manufacturer`。
- `component_hypotheses.customization_reason` 必须可追溯到产品结构或场景，不编造。
- 类目编码必须来自 `kb` 返回；未命中就标 `new_draft`，不自造。
- `cert_gate` 高门槛未确认前不得开始搜索。

## 失败处理

| 情况 | 处理 |
|---|---|
| 四问全部低 / 前两问低 | 「不建议开发」+ 理由 + 建议换品类，不生成关键词 |
| `kb resolve` 未命中 | 新建 L3 草稿（`new_draft`），挂最近 L2，计划照跑，复盘提交 curator |
| 缺地区或产品 | 追问一句，不猜 |
| 高认证门槛 | 标「需用户确认」，建议售后/维修市场或换场景 |
| 关键词不过 `lint terms` | 回退重写，不进入 `lint matrix` |
| 矩阵不过 `lint matrix` / `crm add-campaign` 返回 `keyword_matrix_invalid` | 按 `issues`（组数、客户类型、禁用词、排除词、重复）改写后重跑；不建档不搜索 |
