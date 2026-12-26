# Token 设计说明（v3.0）

> 原则：**技能按需加载、知识只检索不整读、网页原文不进上下文、阶段之间只传交接物、确定性判断交给工具。**
> 目标不是「省到极限」，而是把常驻上下文从「几十万字符的知识表」压到「每次几百到两千 token 的检索结果 + 一份交接 JSON」。

## 一、为什么 v2 会浪费 token

| v2 的做法 | 体积 | 后果 |
|---|---|---|
| `campaign-brief/references/scenarios.jsonl`（77 行完整场景） | 53.5 KB | 一旦按引用读入 ≈ 1.5–2 万 token |
| `campaign-brief/references/component_index.json` | 22.4 KB | 再 ≈ 6–8K token |
| `taxonomy_index.md`、`keyword_matrix.md`、`opportunity_analysis.md` | 约 14 KB | 再 ≈ 4K token |
| `cold-email-writer/references/company_profile.md` 全文 + `email_playbook.md` | 约 11 KB | 每次写信重复加载 |
| 网页原文、线索整表在对话里复述 | 不可控 | 多批之后上下文爆炸、指令漂移 |

v3 把上面这些全部移出「技能正文」：知识进 `knowledge/`（共 206 KB，**从不整读**），技能只保留「怎么做」+「什么时候调哪个命令」。

## 二、三层加载（渐进披露）

| 层 | 内容 | 何时进上下文 | 量级 |
|---|---|---|---|
| L0 描述 | 每个 `SKILL.md` 的 YAML `description`（name + 触发条件） | 会话开始时常驻技能列表 | 每个约 60–120 token，8 个技能合计约 0.6–1K |
| L1 正文 | `SKILL.md` 主体（步骤、命令、红线） | 该技能被触发时加载一次 | 2.5–9.5 KB ≈ 0.9–2.8K token |
| L2 参考 | `references/*.md` | 仅当正文明确指向（如「读 `references/scoring_rubric.md`」） | 2.5–5.9 KB ≈ 0.8–2K token |
| L3 知识 | `knowledge/*.json(l)` | **只通过 `tools/yslg.py kb …` 返回 1–3 条** | 单次 0.16–1.6 KB，最大 5.3 KB（`rules buyers`，仅评估/联系人时用） |

L1/L2 在一个阶段内读一次后即可丢弃；阶段交接只保留下表「输出」列字段。

## 三、实测的检索输出（Windows 实测字节数）

| 命令 | 输出字节 | 约 token | 替代了 v2 的什么 |
|---|---|---|---|
| `kb resolve "wheel hub Germany"` | 1,076 | ≈ 300 | 整份 scenarios.jsonl |
| `kb resolve "microphone housing" --top 2` | 754 | ≈ 220 | 同上 |
| `kb scenario APP-HUB-002 --short` | 944 | ≈ 280 | 场景整行 1/84 |
| `kb terms APP-HUB-002 --region Germany` | 1,174 | ≈ 350 | 人工拼关键词 + 整表 |
| `lint matrix brief.json`（8 组） | 119 | ≈ 35 | 人工逐组核对关键词矩阵（已替代确认点①） |
| `crm add-campaign brief.json`（含矩阵校验） | 236 | ≈ 70 | 确认后手工建档 + 台账 |
| `crm review-card LEAD-… draft.json` | ~3,033 | ≈ 1K | 用户反复追问「这家干嘛的/官网/为什么发」；仅确认点②生成一次 |
| `kb profile --section identity` | 164 | ≈ 50 | 公司档案全文（10.4 KB） |
| `kb profile --section capabilities` | 3,302 | ≈ 1.1K | 同上（S3 每家评估前取一次） |
| `kb profile --section equipment` | 810 | ≈ 240 | 同上 |
| `kb profile --section guardrails` | 1,587 | ≈ 480 | 同上 + 红线 md |
| `kb profile --section contacts` | 723 | ≈ 220 | 同上 |
| `kb profile --section opens` | 805 | ≈ 240 | 同上 |
| `kb rules --set buyers` | 5,325 | ≈ 1.6K | 买家角色/同行信号 md |
| `score --input subscores.json` | 450 | ≈ 130 | 评分规则推算（规则在 L2，工具出结论） |

对比：v2 写一封信要读 company_profile.md + email_playbook.md + 可能的 scenarios/component_index 片段；v3 写信只读 `email_brief`（6 字段）+ 主联系人 + `guardrails`（1.6 KB）+ 草稿本身。

## 四、阶段上下文预算（总控执行）

| 阶段 | 常驻交接物 | 预算 | 关键做法 |
|---|---|---|---|
| S1 获客计划 | `campaign_record` + `component_hypotheses` + `taxonomy_match` + `keyword_matrix` | ≤2.5K | 只留 8–12 组关键词；场景信息取 `--short`；`lint matrix` ok → `crm add-campaign` 建档即进 S2（不问用户） |
| S2 搜索采集 | 每批 5 家 × 10 字段 | ≤3K/批 | 逐词搜索；不粘贴搜索结果页；只记 10 字段 |
| S3 调研评估 | 每批 5 家 + `score` 输出 + `email_brief` | ≤2K/批 | 七类页面只抽证据 ≤6 条；原文即弃 |
| S4 联系人 | 每家 1–2 人 × 16 字段 | ≤1.5K/家 | 只查官网 + 领英；找不到就停 |
| S5 开发信 | 1 封草稿（≤100 词 + 2 备选标题 + 3 封跟进，默认无签名）+ 确认卡（确认点②） | ≤1K/封；确认卡 ≈1K/封（仅展示） | 只拿 `email_brief` + 主联系人 + 红线；确认卡从 CRM 取前 5 步字段，不重读页面 |
| S6 CRM | 仅变更行 | ≤0.5K | `crm_updated` 只列出变化字段 |
| S7 跟进/报价 | 回复事件 + 决定 | ≤1K | 回复原文只留要点 |
| S8 复盘回写 | 聚合漏斗 + 补丁 | ≤2K | `crm review` 聚合，不逐条复述 |

## 五、上下文纪律（写进总控，所有阶段适用）

1. 知识只检索不整读：只用 `yslg.py kb …`；禁止读取/粘贴 `acquisition_index.jsonl`(84 行)、`market_taxonomy.json`、`component_catalog.json`。
2. 网页原文不进对话：读页面只抽约定字段，原文即弃，不复述、不粘贴。
3. 批量处理：搜索/评估 5 家一批，每批一行进度，不逐家刷屏。
4. 交接物最小化：已建档的计划只用 `campaign_id` 引用；开发信只拿 `email_brief` + 主联系人。
5. CRM 是唯一事实来源：进度看 `crm today` / `crm review`，不靠对话记忆。
6. 工具输出是压缩 JSON（`sys.stdout` 强制 UTF-8、`separators=(",",":")`，无多余空白）；需要可读时加 `--pretty`，但不要把 pretty 输出反复贴在对话里。
7. 偏大的三次检索：`kb rules --set buyers`（5.3 KB，S3 分类时读一次）、`kb profile --section capabilities`（3.3 KB，S3 每家评估前读一次）、`kb profile --section guardrails`（1.6 KB，S5 每封前读一次）；其余检索都 ≤1.6 KB。能力档案全程不变，一次会话读一次即可复用。确认点②的 `crm review-card` 约 3.0 KB（≈1K token），只在逐封审核时生成一次，不回流后续阶段。

## 六、为什么不用向量检索 / Embedding

- 场景只有 84 条、词表固定，词面匹配（拉丁短语 + CJK bigram + 部分词重叠）已经够用，且结果确定、可解释（`matched` 字段说明命中了哪些词）。
- 无需 API key 与外部依赖：`yslg.py` 仅标准库，离线可跑，启动 <100 ms。
- 当类目增长到数千条或要做长文语义检索时，再把 `knowledge/` 迁到 SQLite FTS5 / Embedding 即可；数据契约不变（本设计已将其列为后续演进）。

## 七、按平台落地时的 token 注意点

| 平台 | 机制 | 用法建议 |
|---|---|---|
| WorkBuddy | 技能列表常驻 description；触发后加载 SKILL.md；技能正文内指向 references 才读 | 把 8 个技能目录整体复制到 `~/.workbuddy/skills/`；一次会话只激活总控 + 当前阶段所需技能 |
| DeepSeek Harness | Skill 目录发现 + 按需加载；Workflow 脚本可派生子 Agent | 每个阶段一个子 Agent，只把该阶段输入（上表交接物）传给它，输出按 schema 返回 |
| Hermes Agent | `skills_list` 只给 name/description；`skill_view` 才加载正文；`delegate_task` 子代理有独立上下文，`output_schema` 约束返回 | 总控只做调度；7 个子任务各自 `delegate_task`，`context` 里只放该阶段输入字段；子代理内部只调 `terminal` 跑 `yslg.py`，不把知识表读进上下文 |

## 八、预算超了怎么办（降级顺序）

1. 先压缩输出：`crm` 只回 `crm_updated` 变更行；`email_brief` 只回 6 字段。
2. 再减批次：评估/搜索从 5 家/批降到 3 家/批。
3. 再减参考：不读 L2 references，只按 `SKILL.md` 主流程 + 工具输出执行。
4. 最后仍然超：停在本阶段末，把交接物写入 `data/`，下一轮从 `crm today` 续跑。
