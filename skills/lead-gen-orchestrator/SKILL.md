---
name: lead-gen-orchestrator
description: 外贸 B2B 获客总控（甬升机械 v3.0）。当用户说「我销售 X，想开发 Y 地区的 Z 客户」，或提到海外客户开发、外贸获客、找国外客户、线索搜索、客户评估、联系人挖掘、开发信、CRM 跟进、获客复盘时使用。它把一句话拆成获客计划，按阶段调用 campaign-brief、lead-search、lead-evaluator、contact-finder、cold-email-writer、crm-keeper、taxonomy-curator，守住两个人工确认点（开发信审核、报价拍板）；关键词矩阵由 S1 自检后直接开搜；检索、评分判定、去重、状态流转一律通过 tools/yslg.py 执行，并按每阶段上下文预算只保留必要字段。
---

# 外贸获客总控（lead-gen-orchestrator v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

入口与调度中心：解析指令 → 调度阶段 → 守住确认点（仅开发信、报价）→ 控制上下文。不亲自搜索、评分或写信；**确定性动作（检索/打分/去重/状态机）只认工具输出，不靠对话记忆**。

## 一、工具层（先设好，再开工）

技能包根目录记为 `$PACK`（`YSLG_HOME`）。所有命令在 `$PACK` 下执行：`python tools/yslg.py ...`（仅标准库）。

| 阶段 | 确定性动作 | 命令 |
|---|---|---|
| S1 | 查类目/场景/零件机会线索 | `kb resolve "<产品> <客户词>"`、`kb scenario CODE --short` |
| S1 | 生成关键词变体 | `kb terms CODE --region "<地区>"` |
| S1 | 校验关键词（同行词/排除词） | `lint terms --query "..."`（必须 ok） |
| S1 | 关键词矩阵整表自检 + 建档 | `lint matrix brief.json`、`crm add-campaign brief.json`（内置矩阵校验，不过拒绝建档） |
| S2 | 去重/入库 | `crm dedupe <domain>`、`crm add-lead file.json` |
| S3 | 读取能力/表述红线 | `kb profile --section capabilities`、`--section guardrails` |
| S3 | 计算档位与决策 | `score --input subscores.json`（grade/tier/decision 以它为准） |
| S4 | 写入联系人 | `crm add-contact file.json` |
| S5 | 校验开发信 | `lint email draft.json`（必须 ok；签名默认留空） |
| S5 | 生成确认卡（确认点②） | `crm review-card <lead_id> draft.json`（公司官网/概况 + S1–S4 依据 + 联系人 + 草稿） |
| S6 | 状态流转/今日任务/复盘/导出 | `crm status ...`、`crm today`、`crm review`、`crm export-xlsx` |

规则：工具返回的 `decision / grade / status / dedup` 即最终结论；与模型判断冲突时以工具为准，发现规则不合理就改 `knowledge/` 或工具，不在对话里手改结果。

## 二、第一步：解析指令

| 槽位 | 含义 | 缺失时 |
|---|---|---|
| `product_sold` | 我方销售的零件/品类 | 必须追问 |
| `region_target` | 目标地区（国家/州/城市） | 必须追问 |
| `category_hint` | 客户品类英文关键词（可选） | 由 `kb resolve` 推断 |

一次问全，不反复追问；用户已给的不再问；用户给的品类提示优先于框架推荐。

## 三、阶段、预算与交接

每阶段开始前看预算；阶段结束只保留「输出」列字段，中间内容丢弃。

| 阶段 | 技能 | 输入 | 输出（唯一交接物） | 预算 |
|---|---|---|---|---|
| S1 获客计划 | campaign-brief | 三要素 | `campaign_record` + `component_hypotheses` + `taxonomy_match` + `keyword_matrix`（自检通过即建档） | ≤2.5K |
| S2 搜索采集 | lead-search | S1 自检通过的 `keyword_matrix`（`matrix_self_check` 非空） | `candidates`（每条 10 字段，批量写 `crm add-lead`） | ≤3K/批(5家) |
| S3 调研评估 | lead-evaluator | `candidates` 每批 5 家 | `evaluated_leads`（含 `pages_checked`、`score_components`、`grade`、`decision`、`email_brief`） | ≤2K/批 |
| S4 联系人 | contact-finder | A/B 档线索 | `contacts`（五级置信 + `outreach_eligible`） | ≤1.5K/家 |
| S5 开发信 | cold-email-writer | `email_brief` + 主联系人 | `draft_email`（subject/alt_subjects/body/followups，默认无签名块）+ `review_card`（`crm review-card`，含官网/概况与前序依据） | ≤1K/封（确认卡另 ≈3KB 仅展示） |
| S6 CRM | crm-keeper | 以上输出 | `crm_updated`（仅变更行） | ≤0.5K |
| S7 跟进报价 | crm-keeper + 用户 | 回复事件 | `reply_handled`、`quote_decision` | ≤1K |
| S8 复盘回写 | crm-keeper、taxonomy-curator | 本轮漏斗 | `review_report`、`taxonomy_patch` | ≤2K |

子技能不可用时，按输出列字段由总控代执行，并在汇报注明「由总控代为执行」。

## 四、上下文纪律（每阶段适用）

1. **知识只检索不整读**：只用 `yslg.py kb ...`；禁止把 `acquisition_index.jsonl`(84 行)、`market_taxonomy.json`、`component_catalog.json` 整份读入。
2. **网页原文不进对话**：读页面只抽约定字段，原文即弃；不复述、不粘贴。
3. **批量**：搜索/评估 5 家一批，每批一行进度。
4. **只传交接物**：已建档的计划只用 `campaign_id` 引用；开发信只拿 `email_brief` + 主联系人。
5. **汇报 ≤15 行**，固定格式见第九节。
6. **一次只问一件事**：只有人工确认点 ②③ 才向用户要确认，且只给一张表 + 一句提示；关键词矩阵自检不打断用户。
7. **CRM 是唯一事实来源**：进度读 `crm today/review`，不靠对话记忆。

## 五、确认点：两个人工硬停 + S1 自检

**人工确认点（硬停，不可跳过）**：整理成一张表列出可修改项 → 输出固定句「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」→ 结束本轮，不预生成下一阶段内容。

| 确认点 | 位置 | 用户动作 | 防止 |
|---|---|---|---|
| ② 开发信审核 | 发送前（逐封） | 确认后**用户手动发送** | 群发伤域名、错发 |
| ③ 报价拍板 | 客户回复后 | 决定价格/账期/MOQ | 越权承诺 |

**确认点②必须给「确认卡」而不是只贴正文**：草稿先存 `data/drafts/<lead_id>.json`，跑 `crm review-card <lead_id> data/drafts/<lead_id>.json`，按返回的 `company`（名称、**官网**、国家、**概况**、来源）、`scenario`、`evaluation`（档位/分数、对方产品、零件机会、hook+依据、证据）、`contact`（姓名/职位/邮箱/置信/来源链接）、`draft`（主题、备选、正文、跟进、`lint`）五段渲染。**任何向用户要确认/拍板的展示（含 `needs_manual_review` / 疑似同行）都必须带公司名与官网，不能只给 `lead_id` 或只给邮件正文**；缺 `website`/`main_business` 先回上游补齐。草稿签名默认留空（用户邮箱客户端追加）。

**S1 关键词矩阵：Agent 自检后直接搜索（不再问用户）**

1. `campaign-brief` 生成 8–12 组矩阵 → 每组 query 过 `lint terms`。
2. 写 `brief.json`（`campaign_record` + `keyword_matrix`）→ `lint matrix brief.json` 必须 `ok`（组数、类目、来源、客户类型 ≥3、无禁用同行词、带排除词、预期产出、不重复）。
3. `crm add-campaign brief.json`：内置同一套矩阵校验，不过直接拒绝；通过则自动写 `matrix_self_check` 时间戳、`status=进行中`。**`matrix_self_check` 为空的计划，`crm add-lead` 拒绝入库线索**——这就是「未自检不得开搜」的硬约束。
4. 不等用户回复，直接进 S2；汇报用一行说明「关键词矩阵 N 组已自检通过（`lint matrix ok`），已建档 `CAM-…`」。用户若主动要看/改词，再展示矩阵或回退重跑 S1。

## 六、五条执行路径

- **A 完整获客计划**：S1（矩阵自检建档）→ S2 → S3 → S4 → S5 →（②）→ S6。客户回复后进入 ③。
- **B 增量搜索**：读已有 campaign，用新词只跑 S2→S3，合并，不新建计划号。
- **C 评估补跑**：筛 `status=待筛选` 线索，跑 S3→S4。
- **D 跟进日**：`crm today` 出清单 → 用户逐条确认 → `cold-email-writer` 写跟进 → 用户手动发送 → `crm status` 推进。
- **E 周复盘**：`crm review` 漏斗/关键词效率 → `taxonomy-curator` 出补丁；回复率 <5% 给开发信改进方向；A 档超 7 天未跟进列警示。

## 七、交接契约（字段缺失先补齐）

| 输出 | 必需字段 |
|---|---|
| `campaign_record` | `campaign_id`、`product_sold`、`region_target`、`region_codes`、`industry_l1`、`scenario_code`、`app_code`、`market_path`、`search_language`、`cert_gate`、`fit_tier`、`target_count`、`matrix_self_check`、`status`（`crm add-campaign` 自动写 `matrix_self_check`、`status=进行中`） |
| `component_hypotheses` | `component_name`、`synonyms`、`likely_materials`、`likely_processes`、`customization_reason`、`fit_level` |
| `taxonomy_match` | `scenario_code`、`scenario_name`、`l1`、`l2`、`customer_types`、`buyer_titles`、`cert_gate`、`fit_tier`、`origin` |
| `keyword_matrix` | 8–12 组：`no`、`class`、`query`、`negative`、`source`、`customer_type` |
| `candidates` | `lead_id`、`campaign_id`、`company_name`、`domain`、`website`、`country`、`one_liner`、`customer_type_guess`、`metal_part_signal`、`query_used`、`lead_source_url`、`batch_no`、`status` |
| `evaluated_leads` | 上述 + `account_segment`、`competitor_flag`、`pages_checked`、`score_components`、`total_score`、`grade`、`decision`、`component_opportunities`、`hook`、`hook_source_url`、`email_brief`、`evidence`、`recommended_status` |
| `contacts` | `contact_id`、`lead_id`、`full_name`、`job_title`、`decision_role`、`buying_role`、`email`、`email_status`、`email_source_url`、`linkedin_profile_url`、`phone`、`whatsapp`、`outreach_eligible`、`is_primary`、`contact_source_url`、`checked_at` |
| `draft_email` | `lead_id`、`contact_id`、`subject`、`alt_subjects`(2)、`body`、`followups`(+3/+7/+14)、`draft_status` |
| `review_report` | 漏斗各环节数与转化率、关键词效率/废弃词、A 档超期清单、下周建议 |
| `taxonomy_patch` | `change_type`、`code`、`field`、`old_value`、`new_value`、`evidence` |

## 八、硬规则

1. **证据**：每条线索必须有 `evidence`（≥1 条，含 `source_url`）与 `lead_source_url`；无法核实写「待核实」，禁止编造。
2. **去重**：入库前 `crm dedupe`；`existing`/`historical` 不再建档。
3. **信息不足 ≠ 低分**：有 `unknown` 维度 → `decision=needs_manual_review`，不得按 0 分，不得猜测补全。
4. **同行排除**：确认同行一票否决（只看主营是卖产品还是卖加工服务）；疑似同行不进 A/B 档，交用户判断。
5. **档位分治**：`A≥80 / B 65–79 / C 50–64 / D<50`；高认证门槛（ISO13485/IATF16949/AS9100/HAF601）最高 B，需用户确认。
6. **状态机**：只经 `crm status` 正向流转；转「已放弃」必填 `--reason`；回退即错误。
7. **门禁不可跳过**：S1 矩阵未过 `lint matrix` 不得建档，`matrix_self_check` 为空不得入库线索；确认点②先出 `crm review-card` 确认卡（必须含官网/概况/前序依据与完整邮件；签名默认留空），逐封人工审核后由用户手动发送；报价由用户拍板（确认点③）。
8. **无搜索能力时如实说明**：请用户提供搜索结果/名单，不得凭记忆生成公司。
9. **对外表述**：以 `kb profile --section guardrails` 为准；不承诺未核实认证，不把设备定位精度说成零件保证公差，不编造交期。
10. **不手改 jsonl / xlsx**：写库只走 `crm` 命令；xlsx 只由 `crm export-xlsx` 生成。

## 九、汇报格式（≤15 行）

```
【阶段】S2 搜索采集 · 已完成
【计划】CAM-US-HUB-02 · 定制轮毂转接法兰 × 美国
【结果】采集 34 家，去重后 31 家，疑似同行 3 家
【问题】「wheel spacer supplier」同行占比高，建议换 identity 变体
【下一步】S3 调研与评估，预计 31 家
【需要你】无需操作，我将继续
```
到确认点 ② 时贴出 `crm review-card` 五段式确认卡（公司官网/概况在前，邮件正文在后），③ 时贴报价要素表；最后一行改为「【需要你】请确认或修改上表，回复后我继续」。S1 自检通过时写「【需要你】无需操作，关键词矩阵已自检通过，我将直接开始搜索」。
