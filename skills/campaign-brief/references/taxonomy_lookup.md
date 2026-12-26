# 四维知识检索指南（v3.1 · 省 token 版）

> 四维模型保持：**A 市场分类**（`market_taxonomy.json`）· **B 零件目录**（`component_catalog.json` + 场景 `parts_zh`）· **C 能力匹配**（`company_profile.json`）· **D 客户与采购**（`buyer_profiles.json`）· **规则**（`search_rules.json`）。
> 行业与零件是**多对多关系**：零件（Shaft/Flange/Housing）跨行业复用，所以场景（L3）是挂 L1/L2 的业务节点，`parts` 挂零件族，不把零件硬塞进一棵唯一行业树。

## 一、S1 首选：一条命令拿全（`kb pack`）
```bash
python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" kb pack "轮毂转接法兰 wheel brand" --region "Germany" --top 3
```
一次返回（约 2–3 KB JSON，替代旧版分别跑 `resolve` + `scenario --short` + `terms` 三次工具往返）：
- `matches[]`：`code, name, tier, origin, matched`；
- `scenario`：`code, name, tier, origin, l1, l2, cert_gate, buyers[:5], titles[:8], product_terms[:6], parts[:6], shapes[:4], signals(已过滤占位), base_query, negatives, regions, langs, channels, fairs`；
- `terms.variants`：`base / identity / signal` 三组查询（附 `needs_rewrite` 布尔值与统一排除词 `negative`）；多词地区自动加引号；
- `component_hint`：该场景零件 `parts` 与几何形态 `shapes` 前 4–6 项。

## 二、其他按需检索命令（不要整读文件）
| 目的 | 命令 | 说明 |
|---|---|---|
| 只看最可能场景列表 | `kb resolve "<query>" --top 3` | 支持中文二字元包含匹配（`轮毂/法兰/光伏` 均可命中）与英文短语/词重叠 |
| 已知场景码查精简规则 | `kb scenario APP-HUB-002 --short` | v3.1 已直接返回 `parts`（来自 `component_catalog`）与过滤后的 `signals` |
| 已知场景码查三组变体 | `kb terms APP-HUB-002 --region Germany` | signal 变体已锚定前两个 `product_terms`，避免宽泛信号跑偏行业 |
| 公司能力（S3 算匹配分） | `kb profile --section capabilities` | 设备/材料/精度/批量事实与 `verified` 标记 |
| 写信卖点（S3 proof/S5） | `kb profile --section proofs` | 只返回 `safe_proof_points` 与 `must_qualify`（比整读 guardrails 更小） |
| 表述红线与认证禁写 | `kb profile --section guardrails` | `never_claim / must_qualify / safe_proof_points` |
| 公司身份/联系方式 | `kb profile --section identity` / `--section contacts` | v3.1 已修复 `identity` 段，返回真实身份对象；contacts 含无占位符 `signature_presets` |
| 待确认事项 | `kb profile --section opens` | v3.1 剩余 4 项（走刀式机型已关闭） |
| 买家角色与分类 | `kb rules --set buyers --compact` | 约 2–3KB，够 S3/S4 用（去掉不常用冗余字段） |
| 关键词禁令与矩阵类型 | `kb rules --set search --compact` | 含 `keyword_classes`（构件）与 `matrix_classes`（执行组）区分、更新后的否定词与禁用阳性词 |

## 三、字段怎么映射到 Campaign 记录

| 场景返回字段 | 用途 |
|---|---|
| `code` | `scenario_code` 与 `app_code`（计划必填一致） |
| `l1` / `l2` | `industry_l1`（`IND-...`）/ 记录到 `taxonomy_match.l2`（计划顶层 `l2` 非必填） |
| `tier`（S/A/B/C/D） | `fit_tier`；`tier="D"` 触发 S1 高门槛刹车（先向用户说明，不自动开搜） |
| `origin`（`user` / `legacy` / `curated`；新建未入库草稿用 `new_draft`） | 写入 `taxonomy_match.origin`（v3.1 schema 枚举允许 `user/legacy/new_draft/curated`） |
| `cert_gate` | 写入 `cert_gate`（只能是 schema 9 个枚举值：`无强制认证 / ISO9001 / ISO13485 / IATF16949 / AS9100 / HAF601 / ASME/PED / 其他 / 待核实`） |
| `buyers`（中文客户类型）+ `identity_terms_en`（英文买家词） | `component_hypotheses` 典型客户与关键词 `identity` 块、`customer_type` 来源 |
| `titles` | 写入 `taxonomy_match.buyer_titles` 并传给 S4 联系人优先级 |
| `product_terms` + `parts` | `component_hypotheses` 的 `synonyms` 与 `component_name`、矩阵产品/零件块 |

## 四、未命中与 `new_draft` 规则

1. 先用英文同义词/更具体产品词再试一次 `kb pack`（例如中文「美容仪铝壳」改 `beauty device aluminum housing`）。
2. 只命中 `l2_candidates`：从该 L2 的 `scenarios` 列表里用 `kb scenario <code> --short` 看最接近的一个；都不贴才新建草稿。
3. 新建 `new_draft`：选一个**当前不存在的 `APP-...` 编码**（可跑 `kb scenario APP-XXX-999` 返回退出码 2 确认未占用，不用自造同名码），挂在最接近的现有 `IND-*` 与 L2 下，`taxonomy_match.origin="new_draft"`、`campaign_record.notes` 写明「框架未覆盖新草稿，交 taxonomy-curator 复盘评审」。计划本身只要 `lint matrix` 通过即可 `add-campaign` 开搜，不必预先改 `knowledge/`。月度复盘时若有足够证据再由 curator 通过 `add_scenario` 正式入库（正式码由用户批准补丁决定）。

## 五、禁止事项
- 禁止 `Read`/`cat` 整份 `acquisition_index.jsonl`（约 100KB）、`market_taxonomy.json`、`component_catalog.json` 或 `data/*.jsonl` 进对话。
- 禁止把 `component_catalog.json` 里的 `parts` 当成「该场景一定外购的零件」写进开发信断言——零件是**需求假设**（`part_hypothesis`），开发信措辞用推导/可能性口吻，具体事实只引用 `evidence` 里对方真实产品。
