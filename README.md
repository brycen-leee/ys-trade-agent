# 甬升机械 · 外贸获客 Agent 技能包 v3.0

> 面向 **非标精密 CNC 零件** 外贸获客的「技能 + 工具 + 知识 + 数据契约」包。
> 依据 `D:\CNC_Foreign_Trade\gpt advices\optimized_advice.md` 的架构建议重构，替代 v2.0。
> 适用平台：WorkBuddy、Hermes Agent、DeepSeek Harness（共享同一份 `skills/`、`knowledge/`、`schemas/`、`tools/`）。

## 一、30 秒上手

```bash
# 在包目录（$PACK）下执行；yslg.py 仅用 Python 标准库
cd "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0"

python tools/yslg.py kb resolve "wheel hub Germany"          # 找场景
python tools/yslg.py kb scenario APP-HUB-002 --short         # 看场景规则
python tools/yslg.py kb terms APP-HUB-002 --region Germany   # 取关键词变体
python tools/yslg.py kb profile --section guardrails         # 对外表述红线
python tools/yslg.py kb rules --set search                   # 关键词卫生规则
python tools/yslg.py lint terms --query '"hub centric spacer" (brand OR OEM) -alibaba -"machine shop"'
python tools/yslg.py crm dedupe acmewheel.com
python tools/yslg.py crm today
python tools/yslg.py crm review-card LEAD-20261220-001 draft.json   # 确认点②确认卡（官网/概况+前序依据+草稿）
python tools/yslg.py crm review --campaign CAM-US-HUB-02
python tools/yslg.py crm export-xlsx "D:/CNC_Foreign_Trade/线索导出.xlsx"   # 需 openpyxl
```

在支持技能的 Agent 里，只需说：**「我销售定制轮毂转接法兰，想开发德国客户」** —— 总控 `lead-gen-orchestrator` 会带你走完：机会分析 → 关键词矩阵（Agent 自检，无需你确认即可开搜）→ 搜索采集 → 调研评估 → 找联系人 → 开发信（**你审核、你发送**）→ 跟进 → 复盘。

## 二、目录结构

```
外贸获客Agent技能包_v3.0/
├── README.md                       本文件
├── skills/                         8 个技能（过程型知识，按需加载）
│   ├── lead-gen-orchestrator/      总控：调度、确认点②③、矩阵自检门、上下文纪律、汇报格式
│   ├── campaign-brief/             S1 机会分析 + 五类关键词矩阵（+3 参考）
│   ├── lead-search/                S2 搜索采集（5 家/批，10 字段）
│   ├── lead-evaluator/             S3 七类页面调研 + 同行三态 + 五维评分（+3 参考）
│   ├── contact-finder/             S4 五级置信联系人（+1 参考）
│   ├── cold-email-writer/          S5 ≤100 词开发信（签名留空）+ 3/7/14 跟进（+2 参考）
│   ├── crm-keeper/                 S6/S7 CRM 命令、状态机、今日任务、复盘、导出（+2 参考）
│   └── taxonomy-curator/           S8 知识补丁与月度升版（+1 参考）
├── tools/
│   └── yslg.py                     确定性工具层（kb / score / crm / lint，仅标准库）
├── knowledge/                      按需检索，不整读
│   ├── market_taxonomy.json        维度 A：23 L1 → 67 L2 → L3 场景码
│   ├── acquisition_index.jsonl     84 个场景的获客规则（29 列/行）
│   ├── component_catalog.json      维度 B：场景 → 零件形状 / 零件名
│   ├── company_profile.json        维度 C：能力、精度限定、红线、待核实项
│   ├── buyer_profiles.json         维度 D：客户类型、角色、采购信号、同行信号、认证门槛
│   └── search_rules.json           五类关键词、否定词、禁用词、来源类型、地区语言
├── schemas/
│   ├── campaign_brief.v3.schema.json
│   ├── lead_record.v3.schema.json
│   ├── contact.v3.schema.json
│   ├── activity.v3.schema.json
│   ├── template_fields.json        模板 78 字段 / 17 枚举 / 漏斗 / 状态流 + v3 建议增量
│   └── template_to_v3_mapping.json 模板 48/16/14 列 → v3 字段逐列映射
├── workflows/
│   ├── lead_generation.md          S1–S8 主流程、契约、确认点、异常路径
│   └── adapters/                   workbuddy.md / hermes.md / deepseek_harness.md
├── hermes/
│   └── yongsheng-leadgen/          Hermes 专用总控（delegate_task + terminal + cron）+ 子代理提示词与 handoff schema
├── docs/
│   ├── PAINPOINT_FIX_MAP.md        逐条对照 optimized_advice.md 的落地与验证
│   ├── SKILL_MAP.md                哪些做成 Skill / 哪些不做 / 各平台能力映射
│   └── TOKEN_DESIGN.md             token 设计与实测数据
└── data/                           运行期数据（首次运行自动创建；jsonl 为唯一事实来源）
```

## 三、技能与阶段

| 阶段 | 技能 | 你要做的 | Agent 交付 |
|---|---|---|---|
| S1 | campaign-brief | 说出产品/地区（矩阵不用你确认） | 机会分析、场景匹配、8–12 组关键词 + 排除词、`lint matrix` 自检建档、`campaign_record` |
| S2 | lead-search | — | 候选公司（每批 5 家，去重入库，`待筛选`） |
| S3 | lead-evaluator | 处理 `needs_manual_review` / 疑似同行 | 场景分类、同行判定、`score` 五维分与档位、`email_brief` |
| S4 | contact-finder | — | 主联系人 + 备选，五级置信，`outreach_eligible` |
| S5 | cold-email-writer | 看**确认卡**（公司官网/概况 + 前 5 步依据 + 邮件）后**逐封审核并亲自发送** | ≤100 词首封（签名默认留空）、2 备选标题、+3/+7/+14 跟进，`lint ok` |
| S6/S7 | crm-keeper | 每日确认发送/跟进；**拍板报价** | `crm today` 清单、状态推进、报价与成交记录 |
| S8 | taxonomy-curator | 批准补丁（月度） | `patches.jsonl` 补丁、升版说明 |

**两个硬停确认点**：② 开发信逐封审核（用户手动发送，Agent 不代发）；③ 报价拍板（价格/账期/MOQ 由用户定）。**关键词矩阵不再人工确认**：S1 生成 8–12 组后 `lint matrix` 自检，`crm add-campaign` 强制校验并自动写 `matrix_self_check`，通过即直接搜索；`matrix_self_check` 为空的计划 `crm add-lead` 拒绝入库。

## 四、关键规则（写死在技能与工具里）

- **评分 100 分 / 五维**：定制需求 30、外购可能 25、能力匹配 20、规模复购 15、可触达 10；A≥80 / B 65–79 / C 50–64 / D<50（模板 `tier` S/A/B/C 由工具给出）。
- **未知 ≠ 0 分**：有维度 `unknown` → `decision=needs_manual_review`，留 `待筛选`。
- **同行硬排除**：主营对外加工服务 → `exclude`；疑似同行不进 A/B，交用户判断。
- **高认证门槛**（ISO13485/IATF16949/AS9100/HAF601）最高 B，标「需用户确认」。
- **关键词矩阵自检**：8–12 组、≥3 种客户类型、每组带排除词、阳性部分无同行词、来源合法；`lint matrix` 与 `crm add-campaign` 用同一套校验。
- **确认点②确认卡**：`crm review-card <lead_id> draft.json` 汇总公司官网/概况 + S1–S4 依据 + 联系人 + 草稿；不得只贴正文或只给 `lead_id`；草稿签名默认留空（邮箱客户端已设签名）。
- **对外表述**：±0.005 mm 只写 *positioning accuracy*（具体公差按图评估）；Ra 0.4 仅限小件车削；不提任何未核实认证；不写具体交期天数。
- **证据**：每条线索至少 1 条 `evidence` + `lead_source_url`；没有来源不录入。
- **邮箱**：`pattern_inferred` / `unverified` 的 `outreach_eligible=false`，不进发送清单。
- **状态机**：14 状态只正向流转；`已放弃` 必填原因；只经 `crm status` 写入。
- **不手改 `data/*.jsonl` 与 xlsx**；xlsx 一律由 `crm export-xlsx` 从模板派生。

## 五、输出格式

- **JSONL（事实来源）**：`data/leads.jsonl`、`contacts.jsonl`、`activities.jsonl`、`campaigns.jsonl`、`patches.jsonl`、`dedupe_domains.txt`。字段兼容用户模板 `线索库` 48 列 / `联系人` 16 列 / `战役` 14 列的 key。
- **Excel（视图）**：`python tools/yslg.py crm export-xlsx out.xlsx [--campaign ID] [--template 路径]`，以 `【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx` 为模板，回填 `线索库/联系人/战役` 三表（第 3 行起），保留 `使用说明/字段字典/选项/漏斗看板`。
- **字段字典 JSON**：`schemas/template_fields.json`（78 字段、17 枚举、漏斗指标、状态流）与 `schemas/template_to_v3_mapping.json`。

## 六、安装到各平台

| 平台 | 做法 | 详见 |
|---|---|---|
| WorkBuddy | 把 `skills/*` 复制到 `~/.workbuddy/skills/`；命令用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" …` | `workflows/adapters/workbuddy.md` |
| Hermes Agent | 把 `hermes/yongsheng-leadgen` 与 7 个阶段技能复制到 `$HERMES_HOME/skills/leadgen/`；`hermes skills list` 能看到 8 个 `leadgen` 技能 | `workflows/adapters/hermes.md` |
| DeepSeek Harness | 技能目录放入 Harness 的 skills 路径；Workflow 脚本按阶段起子 Agent，只传交接字段 | `workflows/adapters/deepseek_harness.md` |

### 本机安装状态（2026-12-20 已验证）

| 位置 | 状态 |
|---|---|
| `C://Users//brycen//.workbuddy//skills//` | v3 的 8 个技能已覆盖安装；v2 旧副本备份在 `D://CNC_Foreign_Trade//_旧技能备份_v2_20261220//` |
| `C://Users//brycen//AppData//Local//hermes//skills//leadgen//` | 8 个技能（总控 `yongsheng-leadgen` + 7 阶段技能），`hermes skills list` 显示 Category=`leadgen`、Source=`local`、Status=`enabled` |
| DeepSeek Harness | 包已就绪（`skills/` 按目录接入），Workflow 脚本样例见 `workflows/adapters/deepseek_harness.md`（未在本机安装 Harness） |

## 七、相对 v2.0 的主要变化

1. **新增工具层 `yslg.py`**：检索、评分/档位、去重、状态机、今日任务、复盘、导出、关键词与开发信 lint 全部确定性执行。
2. **知识从「技能引用整表」改为「按需检索」**：v2 的 `scenarios.jsonl`(53.5 KB)+`component_index.json`(22.4 KB) 等不再加载；v3 84 个场景规则统一进 `acquisition_index.jsonl`，每次只返回 1–3 条（单次 0.2–1.6 KB）。
3. **修复 v2 已知缺陷**：乱码场景、泛化的 `(integrator OR "module supplier" OR OEM …)` 买家词、含加工服务词的 `base_query`、冲突的交期/公差表述（±0.01mm、3–5 天）、缺失的 8 个用户场景。
4. **能力档案带来源与红线**：`verified` 标志、`must_qualify`、`never_claim`、`open_verifications`；lint 硬拦未核实认证与公差过度声明。
5. **新增数据契约**：4 份 v3 schema + 模板字段字典 + 模板到 v3 的逐列映射。
6. **新增编排与平台适配**：`workflows/` 三适配器 + Hermes 专用总控（`delegate_task` 子代理 + `cron` 每日跟进）。
7. **CRM 落为 jsonl + 导出 xlsx**，兼容既有模板列与中文枚举。

## 八、已知限制

- 真实搜索/浏览依赖平台的浏览器能力；本包不含爬虫。无搜索能力时 Agent 必须停下说明，不得凭记忆造公司。
- 不自动发信（防伤域名/错发）：确认点 ② 后由用户手动发送。
- 多地区并行/自动重试由各平台执行层承担，本包不提供跨平台调度器。
- 导出 xlsx 需 `pip install openpyxl`；其余命令零依赖。
- `company_profile.json` 中 5 项待核实（自动车床机型、是否持有认证、打样交期/MOQ、表面处理外协、工厂到港距离）需向工厂确认后更新。

## 九、相关文档

- `docs/PAINPOINT_FIX_MAP.md` —— 每条建议落在哪、怎么验证
- `docs/SKILL_MAP.md` —— 模块职责与平台能力映射
- `docs/TOKEN_DESIGN.md` —— 三层加载、实测字节数、阶段预算
- `workflows/lead_generation.md` —— 主流程与交接契约
