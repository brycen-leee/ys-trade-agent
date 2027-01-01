# 模块地图与职责边界（v3.1）

> 结论（保持 `optimized_advice.md` 架构不变）：**7 个过程型阶段 Skill + 1 个通用总控 Skill（WorkBuddy/通用）+ 1 个 Hermes 专用总控 Skill（`yongsheng-leadgen`）+ 1 个确定性标准库工具层 `yslg.py` + 四维知识资产 + JSON Schema 契约 + JSONL CRM**。

## 一、分层图

```
用户一句话：我销售 {产品}，想开发 {地区} 的 {客户品类} 客户
   │
[Workflow / Orchestrator 层]
   ├── WorkBuddy / 通用：lead-gen-orchestrator（平台 Agent 子代理只返回 JSON，主会话串行调 yslg.py 写 CRM）
   ├── Hermes：hermes/yongsheng-leadgen（delegate_task(tasks=[...]) + output_schema；子代理不写 CRM；主会话 terminal 串行写 CRM；cronjob_manage 只读定时）
   └── DeepSeek Harness：共享 8 个 skills/ + workflows/harness_workflow.py（注入平台 spawn_fn 与 confirm_fn）
        │
        ├── S1 campaign-brief ──► S2 lead-search ──► S3 lead-evaluator ──► S4 contact-finder
        │                                                                  │
        ▼                                                                  ▼
   S8 taxonomy-curator（独立按需，提案-批准-工具合并） ◄── S6/S7 crm-keeper ◄── S5 cold-email-writer（确认点②硬停）
        │
[Tool 层] tools/yslg.py（kb / score / crm / lint，纯标准库）
        ├── 跨进程文件锁 + 原子替换 + 内置 JSON Schema 校验
        ├── 批次数组事务、唯一 ID、幂等与防重复提交
        └── 确认点②③凭据门禁、suppression、回复/退信分流、累计漏斗
[Knowledge 层] knowledge/（四维知识 + 检索规则，只经 kb 命令按需读，不整表入上下文）
[Contract 层] schemas/*.v3.schema.json + template_fields.json + template_fields_flat.json + template_to_v3_mapping.json
```

## 二、8 个共享 Skill 职责表（`skills/`）

| Skill | 定位 | LLM 负责（判断/写作/搜索判断） | 必须交给工具做（确定性/幂等） | 何时不自动跑 |
|---|---|---|---|---|
| `lead-gen-orchestrator` | 通用总控（非 Hermes 专用） | 解析三槽位、选 A–E 路径、派子代理并合并交接 JSON、五段展示确认卡、汇报 | 所有 `crm` 写命令串行执行 | 单纯问一句公司介绍/规则解释 |
| `campaign-brief` | S1 机会与矩阵 | 零件机会四问、场景取舍、8–12 组词编排与排除词取舍 | `kb pack`、`lint terms`、`lint matrix`、`crm add-campaign` | 机会前两问低、场景 `tier=D` 未获用户坚持确认 |
| `lead-search` | S2 发现与初筛 | 搜索、判平台店/独立品牌店/明显同行、抽 12 字段证据 | `crm dedupe`（预查）、`crm add-lead`（总控/直接模式） | 矩阵未自检建档；无搜索能力（停并要名单） |
| `lead-evaluator` | S3 调研评分 | 七页取证、客户类型分类、同行三态（`not_competitor/suspected/competitor`）、五维子分、`email_brief` | `kb profile --section capabilities/proofs`、`score` 试算、`crm apply-evaluations`（写库算分） | 已评估且无需重评 |
| `contact-finder` | S4 公开联系人 | 选角色优先级、官网/领英/名录定位人与邮箱、标 `email_status` | `crm add-contact`（算 `outreach_eligible`）、`crm update-contact`（切主/失效） | 非 A/B 入围（C/D/hold 档不自动进） |
| `cold-email-writer` | S5 开发信 | ≤100 词个性化首封、2 备选标题、+3/+7/+14 跟进、本地化 | `kb profile --section proofs`、`lint email`、`crm submit-review`（总控跑） | 缺 6 字段 brief、无来源 hook、邮箱不可发 |
| `crm-keeper` | S6/S7 CRM 与复盘 | 判断该走哪条命令、向用户解释状态/错误、组织报价要素 | 所有 `crm` 命令（尤其 `status`、`log-reply`、`decide-quote`、`today`、`review`、`export-xlsx`） | 知识库修改（归 curator） |
| `taxonomy-curator` | S8 知识维护（独立） | 从复盘证据归纳补丁提案与优先级 | `crm review`、`lint terms`、`kb propose-patches / approve-patches / apply-patches` | 每轮获客自动跑（明确禁止） |

## 三、为什么 LLM 与子代理都不能替代工具层

- **子代理直接写 JSONL 在并发下不可靠**：`_write_jsonl` 全量覆盖写若多进程并发会丢更新。v3.1 工具虽加了跨进程文件锁与原子替换，仍规定**子代理只做读与推理、主会话串行写**，从架构使用方式上消除竞态，并保证返回 schema 简洁（S2 子代理不用管 `lead_id`，S3 子代理不用猜 `grade/decision`）。
- **门禁必须代码强制而不是提示词祈求**：`pattern_inferred` 的 `outreach_eligible`、确认点②的草稿哈希与 `approve-email` 凭据、确认点③的正数报价金额、`matrix_self_check` 对应的**真实存在** `campaign_id`，全部由 `yslg.py` 硬校验，不靠模型自觉。
- **插件/外部包零依赖**：`yslg.py` 只用标准库（内置轻量 JSON Schema 子集校验器），Hermes 内置 Python 3.14 与 WorkBuddy Python 3.13 都能直接跑；只有导出 xlsx 需要 `openpyxl`。

## 四、知识四维与多对多关系（对应 `optimized_advice.md` §三）

| 维度 | 文件 | 内容 | 检索入口 |
|---|---|---|---|
| A 市场分类 | `market_taxonomy.json` | 23 个 L1（如 `IND-AUTO` Vehicle Parts & Accessories）→ 67 个 L2（如 `AU-WHL` Wheels）→ 84 个 L3 `APP-*` 场景码 | `kb pack` / `kb resolve`（支持中文二字元包含与拉丁特征词匹配） |
| B 零件目录 | `component_catalog.json` + 场景行 `parts_zh` | 场景 → 非标零件族（如 hub adapter/flange/housing）与几何形态；**零件跨行业多对多复用** | `kb pack` 或 `kb scenario --short` 直接返回 `parts` |
| C 能力匹配 | `company_profile.json` + `capability_match.md` | 设备/材料/工艺/精度限定/批量/质控/`verified` 与 `user_confirmed` 来源标记 | `kb profile --section capabilities`（评分）、`--section proofs`（写信） |
| D 客户与采购 | `buyer_profiles.json` | `account_segment` ↔ 模板 `upstream_role` 映射、采购角色优先级、采购信号、同行信号、认证门槛 | `kb rules --set buyers --compact` |
| 搜索规则 | `search_rules.json` | `keyword_classes`（5 个拼词构件）与 `matrix_classes`（5 个执行组类型）分开定义、默认否定词（已去 `-shop/-store`）、禁用阳性同行词 | `kb rules --set search --compact`、`lint terms/matrix` |

动态扩展原则不变：**不为凑数预建几千个静态类目**。84 个场景每次只检索 1–3 个；新场景先在 Campaign 里以 `new_draft` 运行（不污染正式库），跑出证据后由 `taxonomy-curator` 提 `add_scenario` 补丁经批准入库。

## 五、平台能力映射（v3.1 已按本机源码/环境核实）

> **共享技能已去平台化**：正文只声明能力（`web_search / web_fetch / subagent / shell / write_file / schedule`），平台工具名统一查 `workflows/capability_map.md`。
> **统一安装器**：包根 `install.py`（`--target auto|all|workbuddy,workbuddy-legacy,hermes,claude,agents,zcode,kimicode,dsh,custom,prompt`；`--dry-run`、`--mode copy|link`、`--project-dir`），目标路径来自 `pack-manifest.json`；`scripts/install.py` 保留为兼容入口。

| 平台 | 技能目录（用户级） | 项目级 | 备注 |
|---|---|---|---|
| Claude Code | `~/.claude/skills/` | `<project>/.claude/skills/` | Agent Skills 规范 |
| Codex | `~/.agents/skills/`（与 Kimi Code / ZCode 共用） | `<project>/.agents/skills/` | 目标名 `agents` |
| ZCode | `~/.zcode/skills/` | `<project>/.zcode/skills/` | 同时读取 `~/.agents/skills/` |
| Kimi Code | `~/.kimi-code/skills/`（`$KIMI_CODE_HOME/skills`） | `<project>/.kimi-code/skills/` | 同时读取 `~/.agents/skills/` |
| DeepSeek Harness | `~/.dsh/skills/` | — | 另有可运行编排参考 `workflows/harness_workflow.py` |

各平台具体工具绑定仍见下表（WorkBuddy / Hermes / DeepSeek Harness 为已实测重点平台）：

| 能力 | WorkBuddy | Hermes Agent | DeepSeek Harness |
|---|---|---|---|
| 技能安装路径 | `python install.py --target workbuddy` → `~/.workbuddy-ai/skills/`（旧版 `workbuddy-legacy` → `~/.workbuddy/skills/`） | `python install.py --target hermes` → `<HERMES_HOME>/skills/leadgen/`（总控 `yongsheng-leadgen` + 7 阶段技能，不装通用 orchestrator） | `python install.py --target dsh`（`~/.dsh/skills/`）或 `--target custom --dest <dir>` |
| 总控触发 | `lead-gen-orchestrator`（新开会话加载） | `yongsheng-leadgen`（已用临时 `HERMES_HOME` 实测 `hermes skills list` 显示 enabled） | `lead-gen-orchestrator` 或 `LeadGenWorkflow` |
| 阶段子代理 | `Agent` 工具（general-purpose），prompt 给 `$PACK/skills/<阶段>/SKILL.md` 绝对路径 | `delegate_task` 的 **`tasks` 数组** + `output_schema`（后台异步返回、`subagent_id` 控制） | Harness 子 Agent API 包进 `spawn_fn` 回调 |
| 搜索/正文工具 | `WebSearch`（count 6–8）+ `WebFetch`（定向短答 prompt），浏览器兜底 | `web_search`（limit 8）+ `web_extract`（`char_limit: 2000~2500`），`browser_exec` 兜底 | 平台浏览器/搜索工具（由 `spawn_fn` 子 Agent 使用） |
| CRM 写 | 主会话 `Bash` 串行执行 `yslg.py crm` | 主会话 `terminal` 串行执行（完整绝对路径，不依赖 `$PACK` 环境变量跨调用保留） | `LeadGenWorkflow.tool()` 用 `subprocess` 直接以 UTF-8 stdin 串行调用 |
| 人工确认②③ | 主对话五段确认卡硬停 + `submit-review / approve-email / decide-quote` 凭据 | 同左（主对话硬停结束本轮） | `confirm_fn`（Harness interrupt/await_human）+ 同一套工具凭据 |
| 每日/每周定时 | `automation_update`（只读 `today/review` prompt） | **`cronjob_manage`**（不是 `cron`；`schedule="weekdays at 9am"`，创建时 Hermes 弹用户审批；新会话自主运行不能问人，所以只做只读清单） | Harness 定时触发器跑只读 `crm today / review` |
