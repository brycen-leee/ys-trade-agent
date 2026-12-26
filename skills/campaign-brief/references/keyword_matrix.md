# 关键词矩阵参考（v3.1 · 拼词构件 vs 执行组）

> 目的：搜到「做产品、可能外购非标零件的公司」，而不是卖加工服务的同行或 B2B 平台店。
> 组合公式：**客户身份词 + 客户产品/设备词 + 零件/应用词 + 采购信号词 (+ 地区)**，每组必须实际带排除词。

## 一、两套「五类」不要混淆（v3.1 文档已明确区分）

1. **拼词构件**（`search_rules.json` 的 `keyword_classes`）——你往查询里填什么词：
   - 客户身份词（`brand / manufacturer / OEM / ODM / product development / private label / distributor`）；
   - 产品/设备词（场景 `product_terms` 前 3–4 个）；
   - 零件词（场景 `parts` / `part_hypothesis` 的英文零件名，如 `hub adapter / spacer / valve housing`）；
   - 采购信号词（`sourcing / procurement / "second source" / "new supplier" / "suppliers wanted" / "private label" / "new product"`）；
   - 地区词（国家名，多词国家加双引号，如 `"United Arab Emirates"`、`"United States"`；优先国家名而非小城市，除非专做本地改装店）。
2. **矩阵执行组 `class`**（`lint matrix` 校验的 5 个枚举值）——这一轮安排哪类打法：
   - `base`：以场景 `base_query` 为底（v3.1 已将 legacy 通用 `(integrator OR "module supplier" OR ...)` 买家块替换为按 `buyers` 推导的场景买家词，全部 84 场景 `base` 默认 `needs_rewrite=false`）；
   - `identity`：聚焦某 1–2 类具体客户身份（如改装轮毂品牌 vs 越野装备 OEM）+ 产品词；
   - `signal`：产品词 + 场景信号 + 采购动作（`sourcing / second source / procurement`）；
   - `scene`：展会参展商（`fairs` 名称或行业展会词 + 零件词）、众筹量产项目（`Kickstarter / Indiegogo` + 产品词）、新品发布场景；
   - `channel`：分销/进口渠道（`distributor / importer` + 具体零件词；S3 评估时注意核验是否有自有品牌）。

## 二、合格矩阵搭配建议（共 8–12 组）

- `base` 1–2 组 + `identity` 3–4 组（打底，确保 `base+identity ≥1` 的硬条件远超标）；
- `signal` 2–3 组（覆盖采购信号差异）；
- `scene` 1–2 组（展会/众筹，适合拓展中小买家）；
- `channel` 0–1 组（补渠道型自有品牌客户）；
- `customer_type` 至少覆盖 **3 种具体类型**（例如 `改装轮毂品牌`、`越野改装件OEM`、`自有品牌汽配分销商`，别只写 `manufacturer`/`supplier`）。

### 三组可直接参考的 query 形态
```
("wheel spacer" OR "hub adapter") ("wheel brand" OR "tuning brand") (sourcing OR "private label") Germany -alibaba -made-in-china -"machine shop" -"CNC machining services"
("forged wheel accessories" OR "wheel spacer") ("product development" OR OEM) "second source" Germany -alibaba -made-in-china -"machine shop"
("wheel adapter" OR "hub centric spacer") (Kickstarter OR Indiegogo) (launch OR manufacturing) -alibaba -"machine shop"
```
每组对象里 `negative` 字段写上述 `-alibaba -made-in-china -"machine shop"`（**必须原样出现在 `query` 中**），`expected_yield` 写 `"≥8"`（数字 ≥5）。

## 三、排除词策略（v3.1 更新）

- **默认平台排除**（已去掉误伤品牌独立站的 `-shop`、`-store`）：
  `-alibaba -made-in-china -1688 -aliexpress -dhgate`
- **默认加工服务排除**：
  `-"machine shop" -"CNC machining service" -"CNC machining services" -"precision machining" -"custom machining" -"machining supplier" -"CNC parts supplier"`（一行全写太长时保留核心的 3–5 个，且确保 `negative` 与 `query` 一致）。
- **可选追加**（结果被特定来源淹没才加，不塞满每组基础词）：
  - 被 Amazon/eBay 商品页淹没：`-amazon -ebay`（或搜索时用 `-site:amazon.com -site:ebay.com` 重搜一次）；
  - 同行结果仍多：`-site:alibaba.com -site:made-in-china.com` 重搜一次；
  - **永远不要写 `-CNC`**：带自用 CNC 车间的品牌厂正是高价值潜客，`-CNC` 会把它们全杀掉。

## 四、校验规则（`lint terms` / `lint matrix` 现在检查什么）

- `lint terms`：每条 `query` 阳性部分无 `banned_positive_terms`（按词边界匹配 `custom machining / cnc machining service / machine shop / cnc parts / contract machining` 等），必须含真实 `-` 排除项（`hub-centric` 里的连字符不算排除项！），**不得含 `"—"` 占位符**。
- `lint matrix`（`crm add-campaign` 内置同一函数）：
  - 组数 8–12；`no` 唯一；`class ∈ base/identity/signal/scene/channel`；`source` 在 7 个合法来源内；
  - 7 个必填字段齐全（**含 `expected_yield`**），`expected_yield` 含数字且 ≥5；
  - `negative` 字段里的每个 `-xxx` / `-"..."` 原子排除项**都能在 `query` 里找到**（修掉旧版只检查 `negative` 非空导致字段与查询不一致的问题）；
  - 每组 query 过上面的 `lint terms` 检查、query 不重复（忽略大小写与连续空白）；
  - ≥3 种具体 `customer_type`、`base+identity` 至少 1 组。

`ok:false` 时按 `issues` 里的 `no`（第几组）精确改那一组，改完重跑 `lint matrix` 再交 `crm add-campaign`。
