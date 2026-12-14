---
name: campaign-brief
description: >
  把一句自然语言获客指令解析为战役记录，并在类目框架中匹配 L1/L2/L3/应用场景，
  判断该品类是否存在 CNC 非标定制需求，输出关键词矩阵。所有获客动作的第一步。
when_to_use: >
  用户说「我销售X零件，想开发Y地区的Z品类客户」，或需要为新一轮搜索建立战役时。
inputs:
  - instruction_raw      # 用户原话
  - product_sold         # 我方销售的零件品类
  - region_target       # 目标地区
  - category_hint       # 可选的品类提示
  - taxonomy_runtime    # 品类框架v4_运行时索引.xlsx
outputs:
  - campaign_record     # 战役记录（16字段）
  - taxonomy_match      # L1/L2/L3/应用场景/认证门槛/优先级
  - keyword_matrix      # 10组关键词（含排除词与信息源）
tools: [read_file, search, taxonomy_lookup]
---

# Skill · campaign-brief（战役解析）

## 目标
把模糊的生意指令变成可执行的战役：卖什么、去哪找、找谁、用什么词找。

## 执行步骤

1. **抽取三要素**：`product_sold` / `region_target` / `category_hint`。
   缺失任一项 → 向用户追问一句，不猜。
2. **类目匹配**：在《运行时索引》的《零件反查》中按零件名/英文名检索；
   若无直接命中，按产品所属成品反查 L3。输出：
   - L1 行业 / L2 产品线 / L3 细分场景 / 应用场景 Code
   - 客户类型 + 采购职位词（用于后续领英找人）
   - 认证门槛（AS9100/HAF601/ISO13485 需用户确认后才可投入）
   - 甬升适配档（S/A/B/C）与切入理由
3. **需求判断**：回答「这个品类为什么要非标定制」——
   是精度/结构/小批量/轻量化驱动，还是标准件就能满足？
   需求不成立 → 建议换品类，不浪费一轮搜索。
4. **生成战役**：`campaign_id = CAM-{区域缩写}-{品类缩写}-{两位序号}`，
   写入《战役》表 16 字段（见 lead_schema_v2.json）。
5. **生成关键词矩阵**：10 组，结构 = 终端产品词 × 采购意图词 × 地区，
   每组附排除词与信息源类型。
6. **停下**：把矩阵交给检查点①，未确认不得进入搜索。

## 关键词矩阵提示词（可直接用）

```
你是B2B外贸获客专家。我工厂：宁波30人CNC非标精密加工（35+车床/8加工中心/
6走刀式自动车床，±0.005mm，Ra0.4），成功案例：手持美容仪铝外壳。
目标客户：海外中小品牌方/硬件初创（1-50人，单笔$5k-$50k），不是加工同行。

战役：销售{product_sold}，开发{region_target}的{L3细分场景}客户。
客户类型：{客户类型}；采购职位词：{职位词}；认证门槛：{认证门槛}。

请生成10组Google搜索词：
1. 结构=终端产品词 × 采购意图词 × 地区(可选)
2. 禁止出现 CNC machining / machine shop / parts supplier 等会搜出同行的词
3. 每组附排除词：-alibaba -made-in-china -1688 -"machine shop" -"CNC machining services"
4. 每组标注信息源：Google / 展会名录 / 众筹平台 / 企业目录
5. 输出：编号 | 搜索词 | 排除词 | 信息源 | 预期客户类型
```

## 输出格式（campaign_record）

```json
{
  "campaign_id": "CAM-US-HUB-01",
  "instruction_raw": "我销售定制轮毂，想开发美国的 automobile wheel hub 客户",
  "product_sold": "定制铝合金轮毂",
  "region_target": "United States (TX,CA,OH)",
  "industry_l1": "IND-AUTO 汽车与新能源车",
  "segment_l3": "IND-AUTO-01-01",
  "app_code": "APP-WH-001",
  "cert_gate": "无强制认证",
  "fit_tier": "S",
  "keyword_source": "WB-12 + 扩充2组",
  "target_count": 10
}
```

## 质检规则

- L3 与应用场景 Code 必须来自《运行时索引》，不得自造。
- 认证门槛为「其他强制认证」时必须在战役备注中标「需用户确认」。
- 关键词矩阵中不得出现会搜出加工同行的词；出现即退回重写。
- 每组关键词必须能对应到具体客户类型，不能是泛泛的 "manufacturer"。

## 失败处理

| 情况 | 处理 |
|---|---|
| 零件反查无命中 | 用成品关键词反查 L3；仍无 → 新建 L3 草稿标「待补」，战役照跑 |
| 品类无定制需求 | 输出「不建议开发」及理由，换品类 |
| 用户指令缺地区/品类 | 追问一句，不猜 |
| 认证门槛高 | 建议改走售后/维修市场，或换场景 |

> 注：部分内容可能由AI生成
