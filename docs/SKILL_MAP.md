# 模块地图：哪些做成 Skill，哪些不做（v3.0）

> 结论：**7 个过程型 Skill + 1 个总控编排 + 1 个确定性工具层 + 4 类知识资产 + 1 套数据契约**。
> 判断标准：需要「判断/写作/沟通」的做成 Skill；需要「一致、可复算」的做成工具；会随经验变化的做成知识资产；跨阶段顺序/审批做成 Workflow。

## 一、分层总览

```
用户一句话（产品 / 地区 / 客户类型）
        │
        ▼
[Workflow 层]  lead-gen-orchestrator（总控）──── 2 个硬停确认点 + S1 矩阵自检门
        │  只调度、守门、控上下文；不亲自搜索/评分/写信
        ├── S1 campaign-brief ──► S2 lead-search ──► S3 lead-evaluator
        │                                               │
        │                                               ▼
        │                                          S4 contact-finder
        │                                               │
        │                                               ▼
        │                                          S5 cold-email-writer
        │                                               │
        │                                               ▼
        └────────────────────────────── S6/S7 crm-keeper ──► S8 taxonomy-curator（月度/按需）
        │
        ▼
[Tool 层] tools/yslg.py（kb / score / crm / lint）— 纯标准库，输出即事实
[Knowledge 层] knowledge/*.json(l) — 只检索不整读
[Contract 层] schemas/*.v3.schema.json + template_fields.json + template_to_v3_mapping.json
```

## 二、Skill 清单（8 个）

| Skill | 角色 | 主要判断（LLM 做） | 必须调用的工具（LLM 不做） |
|---|---|---|---|
| `lead-gen-orchestrator` | 总控 / Workflow 入口 | 解析槽位、调度阶段、守确认点②③与 S1 矩阵自检门、压缩汇报 | 不直接调；只转述子技能的工具结果 |
| `campaign-brief` | S1 获客计划 | 产品→零件机会分析（四问）、场景选择、关键词矩阵编排、排除词取舍、矩阵自检把关 | `kb resolve`、`kb scenario`、`kb terms`、`lint terms`、`lint matrix`、`crm add-campaign` |
| `lead-search` | S2 搜索采集 | 用浏览器执行搜索、判断哪家值得记录、抽取 10 字段、识别明显同行 | `crm dedupe`、`crm add-lead`、`lint terms` |
| `lead-evaluator` | S3 调研评估 | 读七类页面取证、判客户类型、同行三态判断、给五维子分（或 unknown）、写 `hook`/`email_brief` | `kb profile`、`score`、`crm update-lead`、`crm status` |
| `contact-finder` | S4 联系人 | 选目标角色、在官网/领英定位人名与邮箱、标五级置信 | `kb scenario --short`、`kb rules --set buyers`、`crm add-contact` |
| `cold-email-writer` | S5 开发信 | 写 ≤100 词个性化首封（签名默认留空）、2 个备选标题、+3/+7/+14 跟进、按语言本地化；用确认卡展示前 5 步信息 | `kb profile --section guardrails/contacts`、`lint email`、`crm review-card` |
| `crm-keeper` | S6/S7 CRM 与跟进 | 选择正确命令、读懂 `crm today/review`、向用户解释异常 | `crm dedupe/add-*/update-lead/status/today/review/export-xlsx` |
| `taxonomy-curator` | S8 知识维护（独立） | 从复盘里找证据、决定六类补丁、写补丁、批准后合并 | `crm review`、`kb scenario/terms`、`lint terms` |

## 三、不做成 Skill 的部分（以及为什么）

| 模块 | 为什么不做成 Skill | 放在哪里 |
|---|---|---|
| 评分公式、档位边界、认证门槛规则 | 规则必须每次一致、可复算；LLM 心算会飘 | `tools/yslg.py score` + `skills/lead-evaluator/references/scoring_rubric.md`（解释用） |
| 去重、ID 生成、状态迁移、跟进日期计算 | 确定性逻辑，错了会污染 CRM | `tools/yslg.py crm` |
| 关键词禁用词校验、开发信红线校验 | 可枚举、必须硬拦 | `tools/yslg.py lint` |
| 类目树 / 场景规则 / 零件目录 / 能力档案 | 数据不是过程；应可更新、可版本化 | `knowledge/`（只检索） |
| 字段字典、模板映射、枚举 | 数据契约 | `schemas/` |
| 跨平台流程编排 | 平台各异（WorkBuddy 任务 / Hermes delegate_task+cron / DeepSeek Workflow） | `workflows/lead_generation.md` + `workflows/adapters/` |
| 搜索/浏览/发信 | 属于工具与账号权限，不是技能文本能替代的 | 平台浏览器工具；发信由用户手动 |

## 四、知识资产（四维模型）

| 维度 | 文件 | 内容 | 服务技能 |
|---|---|---|---|
| A 市场分类 | `market_taxonomy.json` | 23 L1 → 67 L2 → L3 场景码与别名 | campaign-brief |
| B 零件目录 | `component_catalog.json` + `acquisition_index.jsonl` 的 `parts_zh/shapes` | 场景 → 零件形状/零件名 | campaign-brief、lead-evaluator |
| C 能力匹配 | `company_profile.json` + `skills/lead-evaluator/references/capability_match.md` | 设备、精度（带限定）、材料、批量、检测、红线、待核实 | lead-evaluator、cold-email-writer |
| D 客户与采购 | `buyer_profiles.json` | 客户类型→segment、模板角色→segment、采购角色优先级、采购信号、同行信号、认证门槛 | campaign-brief、lead-evaluator、contact-finder |
| 规则 | `search_rules.json` | 五类关键词、默认否定词、禁用阳性词、术语卫生、来源类型、地区语言提示 | campaign-brief、lead-search（lint） |

## 五、数据契约（`schemas/`）

| 文件 | 用途 |
|---|---|
| `campaign_brief.v3.schema.json` | S1 → S2 的获客计划（含 `keyword_matrix`、`matrix_self_check`） |
| `lead_record.v3.schema.json` | 线索全字段（48 列模板口径 + v3 新增） |
| `contact.v3.schema.json` | 联系人 + 置信级别 + `outreach_eligible` |
| `activity.v3.schema.json` | 活动流水（搜索/评估/写信/发送/回复/报价/状态变化） |
| `template_fields.json` | 从用户 Excel 模板机械提取的 78 个字段、17 组选项、漏斗指标、状态流，以及 `recommended_v3_delta` |
| `template_to_v3_mapping.json` | 模板 48/16/14 列 → v3 字段的逐列映射（direct/rename/derived/mapped）与枚举映射 |

## 六、每个 Skill 的「什么时候用 / 什么时候不用」

| Skill | 用 | 不用 |
|---|---|---|
| lead-gen-orchestrator | 每次用户提出获客/跟进/复盘 | 单纯问公司介绍、单点规则问题 |
| campaign-brief | 新计划或增量搜索前 | 矩阵已自检建档（`matrix_self_check` 非空）且只是补搜 |
| lead-search | S1 自检建档后（`matrix_self_check` 非空） | 矩阵未建档或未过 `lint matrix`（`crm add-lead` 会拒绝） |
| lead-evaluator | 有待筛选线索 | 已评估且档位明确、只是补联系人 |
| contact-finder | A/B 档线索 | C/D 档或已确认同行 |
| cold-email-writer | 有 `email_brief` + 可用主联系人 | 邮箱 `outreach_eligible=false`（只留草稿） |
| crm-keeper | 任何写入/查询进度/导出 | 知识维护 |
| taxonomy-curator | 周复盘、月度升版、用户点名 | 每轮获客自动跑 |

## 七、按平台的能力映射

| 能力 | WorkBuddy | Hermes Agent | DeepSeek Harness |
|---|---|---|---|
| Skill 发现 | `~/.workbuddy/skills/<name>/SKILL.md` | `$HERMES_HOME/skills/leadgen/<name>/SKILL.md`（`skills_list` / `skill_view`，分类显示为 `leadgen`） | Skill 目录发现 + 按需加载 |
| 流程控制 | 总控技能 + 任务/待办 | 总控技能 + `delegate_task`（子代理） | Workflow 编排脚本 |
| 定时（每日跟进） | 自动化任务 | `cron` 工具 | 平台定时/Workflow 触发 |
| 执行工具 | `Bash` 运行 `python tools/yslg.py` | `terminal` 工具运行同一命令 | 子 Agent bash |
| 浏览器搜索 | 内置浏览器/浏览器技能 | 平台浏览器/搜索工具 | 平台浏览器工具 |
| 发信 | 用户手动 | 用户手动 | 用户手动 |

同一份技能正文 + `tools/` + `knowledge/` + `schemas/` 三平台共用；平台差异只在 `workflows/adapters/` 与 Hermes 专用总控技能（`hermes/yongsheng-leadgen/SKILL.md`）。
