# 类目检索（四维知识库怎么查、怎么看结果）

> 四维：**A 市场分类**（market_taxonomy）· **B 零件目录**（component_catalog）· **C 能力匹配**（company_profile.capabilities）· **D 客户与采购**（buyer_profiles）。
> 都只按需检索，单次返回 1–3 条命中，**不整读文件**。

## 一、检索命令与返回字段

```bash
python tools/yslg.py kb resolve "wheel hub Germany" --top 3
```
返回：
- `scenarios[]`：`code`（APP-xxx，计划里填 `scenario_code/app_code`）、`name`、`l1`（IND-xxx）、`l2`（如 AU-WHL）、`l2_en`、`tier`（场景适配档 S/A/B/C/D）、`origin`（`user`=重点打磨过；`legacy`=继承数据）、`matched`（命中的词）、`parts`（该场景可能外购的零件，来自 component_catalog）。
- `l2_candidates[]`：只命中品类、未命中场景时的候选 L2 及它下面的场景码列表。
- `l1[]`：市场大类。
- `hint`：未命中时的处理提示。

```bash
python tools/yslg.py kb scenario APP-HUB-002          # 完整场景
python tools/yslg.py kb scenario APP-HUB-002 --short  # 只取计划要用的字段
python tools/yslg.py kb terms APP-HUB-002 --region Germany
```

## 二、怎么选场景

| 情况 | 做法 |
|---|---|
| 命中 1 个 `origin=user` 场景且 `matched` 含产品词 | 直接用它 |
| 命中多个 | 选 `matched` 与 `product_sold` 最贴近的；`tier` 高的优先；备选写进 `notes` |
| 只命中 `legacy` 场景 | 可用，但注意其 `base_query` 的 buyer-block 是通用占位，关键词需改写 |
| 只命中 `l2_candidates` | 从它的 `scenarios` 里选最接近的；都不像就新建 L3 草稿（`new_draft`） |
| 无命中 | 新建 L3 草稿：命名 `待补-<产品名>`，挂到最近的 L2（无则挂 `IND-GEN`），`origin=new_draft`，复盘交 curator |

## 三、场景字段含义（`kb scenario` 全量）

| 字段 | 含义 | 计划里怎么用 |
|---|---|---|
| `buyers` | 客户类型（中文） | 写确认表；决定关键词 identity 词 |
| `titles` | 采购/决策职位（英文） | 联系人调研的角色优先级、领英搜索词 |
| `product_terms` | 产品/设备英文词 | 关键词的 product 块 |
| `parts_zh` / `shapes` | 该场景客户可能外购的非标件与几何形态 | `component_hypotheses` 的参考；评估时 `component_opportunities` |
| `trigger` | 需求触发场景 | 判断外购信号、写切入点 |
| `entry_barrier` / `cert_gate` | 准入门槛与认证 | `notes` 标注；高门槛需用户确认 |
| `competition` / `edge` / `risk` | 竞争度、我方差异点、风险 | 确认表备注；开发信可用的 proof point |
| `regions` / `langs` | 优先市场与语言 | 地区词、`search_language` |
| `channels` / `fairs` | 渠道与展会 | 关键词的 `source`、`scene` 组 |
| `signals` | 官网常见信号词（英文） | signal 变体；评估时识别"是不是这类公司" |
| `base_query` / `negatives` | 起手查询与排除词 | 矩阵第 1 组；变体由 `kb terms` 生成 |
| `tier` / `origin` / `runs` / `status` | 适配档、来源、被用次数、状态 | 决策参考；复盘时更新 |

## 四、什么时候查别的维度

- 需要零件层面例子 / 形状：`kb resolve` 已带 `parts`；更多用 `component_catalog.json` 里对应 `code` 一条（只读一条）。
- 评估能力匹配或写开发信：`kb profile --section capabilities` / `guardrails`。
- 判断客户类型/同行特征/认证门槛：`kb rules --set buyers`。
- 组合关键词的词库与禁令：`kb rules --set search`。

## 五、禁止

- 禁止 `cat` / 整读 `acquisition_index.jsonl`（84 行 ~35K tokens）、`market_taxonomy.json`、`component_catalog.json`、`company_profile.json` 全文。
- 禁止凭记忆写场景码或 `l1`；编码只能来自 `kb` 返回。
- 禁止把 `legacy` 场景的 `base_query` 原样当唯一关键词（buyer-block 多为占位）。
