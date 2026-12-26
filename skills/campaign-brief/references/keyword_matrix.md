# 关键词矩阵（五类词 + 排除词 + 校验）

> 目的：搜到「做产品、可能外购零件的公司」，而不是「卖加工服务的同行」或平台店。
> 公式：**客户身份词 + 产品/设备词 + 零件词 + 采购信号词 (+ 地区)**；每组必带排除词。

## 一、五类词

| 类 | 作用 | 轮毂场景示例 | 常见错误 |
|---|---|---|---|
| 客户身份词 | 限定对方是谁 | wheel brand, forged wheel manufacturer, tuning brand, product development | 用 `supplier`/`distributor` 单独当身份词（搜出同行与平台店） |
| 产品/设备词 | 限定对方做什么 | forged wheels, wheel spacers, hub adapters | 用自己卖的词（如 custom CNC parts） |
| 零件词 | 需求落点 | hub centric spacer, wheel adapter, center cap | 只写大品类（auto parts） |
| 采购信号词 | 有寻源/采购行为 | sourcing, private label, new product, second source, OEM | 把 `supplier` 当信号又当身份 |
| 地区词 | 目标市场 | Germany, "United States", Bayern | 跨国家开发用城市名（覆盖太窄） |

## 二、组合逻辑与示例

```
(产品词 OR 产品词) (身份词 OR 身份词) (信号词 OR 信号词) <region> <negatives>
```

```
("wheel spacer" OR "wheel adapter" OR "hub centric") (brand OR manufacturer OR tuning) (sourcing OR "private label" OR OEM) Germany -alibaba -made-in-china -"machine shop"
("beauty device" OR "facial device" OR "handheld beauty device") (brand OR startup OR "product development") (sourcing OR "new product" OR OEM) "United States" -alibaba -amazon -"CNC machining services"
```

- 先看 `kb terms <CODE> --region <R>` 返回的 `base / identity / signal` 三组，再扩到 8–12 组：
  - 1–3 组 `base`/`identity`：核心客户类型；
  - 4–6 组 `signal`/相邻客户类型（配件品牌、private label、改装品牌）；
  - 7–8 组 `scene`：展会参展商、众筹项目、新品发布（用场景的 `fairs` 与 `channels`）；
  - 9–10 组 `channel`：分销商/进口商（需判断是否有自有品牌）。
- 若场景 `origin=legacy`：`base` 的 buyer-block 是通用占位（如 integrator/module supplier），按 `buyers`（中文客户类型）与 `titles` 改写成真实身份词后再搜；identity/signal 变体可直接用。

## 三、排除词（每组默认带）

平台站：`-alibaba -made-in-china -1688 -amazon -aliexpress -ebay -shop -store`
加工服务：`-"machine shop" -"CNC machining service" -"CNC machining services" -"precision machining" -"custom machining" -"machining supplier" -"CNC parts supplier"`

**不要用 `-CNC` 一刀切**：有自用 CNC 产线的品牌厂仍可能是客户；要排除的是「对外加工服务」的表述，不是设备本身。

## 四、硬校验（生成后立刻跑，替代人工确认）

```bash
python tools/yslg.py lint matrix brief.json            # 整表：组数/类目/来源/客户类型/禁用词/排除词
python tools/yslg.py lint terms --query "<q1>" --query "<q2>" ...
```
- `lint matrix` 检查：8–12 组；`class ∈ base/identity/signal/scene/channel`；`source` 合法；≥3 种客户类型；`customer_type` 不能只写 manufacturer/supplier；每组带排除词；阳性部分无禁用同行词；`expected_yield` ≥5；query 不重复；至少 1 组 `base` 或 `identity`。
- `ok:false` 的 `banned_positive_term`（阳性部分含 custom machining / CNC parts / machine shop / CNC machining service…）→ 必须重写；
- `no_negative_terms` → 补排除词；`too_few_customer_types` → 补相邻客户类型。
- 通过后 `crm add-campaign brief.json` 会再跑同一套校验并写 `matrix_self_check`；**自检通过即开搜，不需用户确认**。

## 五、质量检查

- 覆盖 ≥3 种客户类型，不能全部指向同一类。
- 每组 `expected_yield` ≥5 家新公司，预期过低的组删掉或改写。
- `source` 只在 Google / 展会名录 / 众筹平台 / 行业目录 / LinkedIn / App Store / 海关数据 里选。
- `customer_type` 写具体客户类型（如「改装轮毂品牌」），不写 `manufacturer`。
- 结果被平台站淹没时：追加 `-site:alibaba.com -site:made-in-china.com` 重搜一次，不改主 query。
