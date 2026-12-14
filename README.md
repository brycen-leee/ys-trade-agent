# CNC 非标零件外贸获客 · Agent 系统包 v3

宁波甬升机械（2004 年成立，约 30 人，35+ CNC 车床 / 8 台加工中心 / 6 台走刀式自动车床，
精度 ±0.005mm / Ra0.4）的海外线索开发自动化系统。零预算，全部使用免费渠道。

## 这个包解决什么问题

| 痛点 | v3 方案 |
|---|---|
| 工作流散落在对话里，换一个会话就断 | 固化为标准 workflow YAML + 7 个可复用 Skill |
| 行业类目框架建了但没在用 | 压缩成 77 行「运行时索引」，Agent 开搜前先查它 |
| 每次开发客户都从零开始 | 资产层：公司能力档案 / 类目索引 / 排重清单 / 开发信素材 |
| 表格字段各家各叫各的 | lead_schema_v2.json + Excel 模板，Agent 与人共用一套字段 |
| 人工介入点不清晰 | 三个强制检查点：关键词确认 / 开发信审核 / 报价拍板 |

## 目录结构

```
leadgen_agent_system_v3/
├── README.md                       ← 本文件：怎么用
├── 01_架构与执行路径.md             ← 三层架构、5 条执行路径、检查点、失败处理
├── 02_workflow_lead_generation.yaml ← 标准工作流文件（harness 可直接执行）
├── 03_skills/                       ← 7 个 Skill，可被 Work Buddy / DeepSeek harness 调用
│   ├── SKILL_campaign_brief.md      ← 战役解析 + 品类需求分析
│   ├── SKILL_lead_search.md         ← 搜索翻页 + 反同行 + 排重
│   ├── SKILL_lead_evaluator.md      ← 背景分析 + 评分分层
│   ├── SKILL_contact_finder.md      ← 决策人 + 邮箱/WhatsApp
│   ├── SKILL_cold_email_writer.md   ← 开发信 + 跟进序列
│   ├── SKILL_crm_keeper.md          ← CRM 写入 + 状态机 + 今日任务
│   └── SKILL_taxonomy_curator.md    ← 类目框架回写与月度升版
├── 04_taxonomy/
│   ├── 品类框架v4_诊断与优化.md      ← v3 的问题、v4 的修法、首批战役清单
│   └── 品类框架v4_运行时索引.xlsx    ← 首批战役/运行时索引/L3桥接/零件反查
├── 05_lead_schema/
│   ├── lead_schema_v2.json          ← 字段定义（Agent 读写契约）
│   └── lead_generation_template_v2.xlsx ← 54+18+16 列的 CRM 模板
└── 06_assets/
    └── company_profile.md           ← 公司能力档案（所有 Agent 的固定素材）
```

## 三种运行方式（按投入从低到高）

### 方式 A · 本对话直接跑（零配置）
对我说一句标准指令：
```
我销售[零件]，想开发[地区]的[品类]客户
例如：我销售定制法兰和轮毂，想开发美国的 automobile wheel hub 客户
```
主 Agent 充当 Orchestrator，按 `02_workflow_lead_generation.yaml` 逐步执行：
战役解析 → 检查点①（关键词矩阵确认）→ 搜索 → 排重 → 评估 → 挖联系人 → 开发信 → 检查点②（人工审核发送）→ CRM 更新。

### 方式 B · Work Buddy / DeepSeek harness（标准 workflow 文件）
1. 把 `02_workflow_lead_generation.yaml` 导入 harness 的 workflow 目录。
2. 把 `03_skills/` 下 7 个 SKILL.md 安装到技能库（保留 frontmatter）。
3. 把 `06_assets/company_profile.md` 与 `04_taxonomy/品类框架v4_运行时索引.xlsx` 作为
   workflow 的 assets 挂载。
4. 触发指令后，harness 按 steps 顺序调用 skill；遇到 `gates` 停下等人工确认。
   YAML 里的 `on_fail` 定义了每步失败后的降级路径，不需要人工盯全流程。

### 方式 C · 定时自动化（n8n / Dify / Coze 免费版）
把 YAML 的 steps 映射为节点， gates 映射为人工审批节点或 webhook 通知。
建议每周一自动跑「增量搜索」，每天早上跑「今日任务」。

## 首批战役建议（从类目框架 v4 的 9 个 S 档场景中选）

| 优先 | 场景 | 为什么适合 30 人厂 |
|---|---|---|
| 1 | 自动化产线转接/安装件（IND-INDU-02-02） | 无认证门槛、小批量、快交期，纯加工能力驱动 |
| 2 | 机床夹具与定位件（IND-INDU-01-03） | 精度匹配 ±0.005mm，维修/补货需求稳定 |
| 3 | 工装夹具与检具（IND-INDU-05-03） | 定位销/分度销是强项，样品 3-5 天 |
| 4 | 模具导柱导套/紧固件（IND-INDU-05-04/05-01） | 模具维修市场，复购率高 |
| 5 | 建筑钢结构连接件（IND-CONST-01-01） | 无 ISO 门槛，中东/东南亚/南美需求大 |

完整 44 个 S/A 场景见 `04_taxonomy/品类框架v4_运行时索引.xlsx` 的《首批战役清单》。

## 硬规则（所有 Agent 必须遵守）

1. **排重**：新增 domain 必须与《线索库》及历史清单比对；历史重复不再开发。
2. **证据**：每条线索必须有 evidence + 来源链接；无法核实写「待核实」，禁止编造。
3. **证据分级**：零件需求默认「潜在匹配」，不得写成「正在采购」。
4. **同行否决**：加工服务商/CNC 加工厂 → status=已评估-剔除。
5. **状态机**：只许正向流转或转「已放弃」（必填原因）。
6. **人工检查点不可跳过**：关键词确认、开发信审核、报价拍板。

## 与 v1 套件（agent_workflow_kit）的关系

v1 的 6 个 md 文件是「方法论 + 提示词」；v3 把它们固化为可执行的 workflow + skill，
并新增类目运行时索引与字段模板 v2。v1 仍可作为学习材料，实际执行以 v3 为准。

> 注：部分内容可能由AI生成
