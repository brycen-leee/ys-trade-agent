# 痛点修复对照表（逐条对应 `gpt advices/optimized_advice.md`）

> 左侧为优化建议原文要点，右侧为 v3.0 的落地位置与验证方式。路径均在 `D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0\`。

## 一、架构：Skill + Workflow + Knowledge Assets + Data Contract

| # | 建议（原文） | v3.0 落地 | 位置 |
|---|---|---|---|
| 1.1 | 不要二选一：Skill 封装能力、Workflow 控制执行、Knowledge 存经验、Schema 规范交换 | 7 个技能 + 总控编排 + `knowledge/` + `schemas/` 四层分离；编排层有三种适配器（WorkBuddy / DeepSeek Harness / Hermes） | `skills/`、`knowledge/`、`schemas/`、`workflows/` |
| 1.2 | WorkBuddy 与 DeepSeek Harness 不能假定执行同一 Workflow，应共享数据协议与知识资产、各自适配执行层 | 技能正文、知识、schema 与平台无关；平台差异只写在 `workflows/adapters/*.md` | `workflows/adapters/` |
| 1.3 | **Skill 不能代替真正的工具和数据库**；搜索交浏览器、排重/写入交数据库或 API、评分规则在 Skill 但分数要结构化输出 | 新增确定性工具层 `tools/yslg.py`（纯标准库）：检索、评分、去重、状态机、今日任务、复盘、导出、lint 全部由脚本执行，技能只调用并采用其输出 | `tools/yslg.py`、各 `SKILL.md` 的「必跑工具」段 |
| 1.4 | 短期把系统改造成可复用 Skill 包，不急于自研 workflow 引擎 | 没有 YAML 引擎；`workflows/lead_generation.md` 是 Markdown 流程说明 + 阶段表 + 确认点，靠平台原生能力（WorkBuddy 技能/任务、Hermes delegate_task+cron）驱动 | `workflows/lead_generation.md` |

## 二、公司能力档案

| # | 建议 | v3.0 落地 | 位置 |
|---|---|---|---|
| 2.1 | 公司信息固定保存在档案，不要每次 Campaign 重输 | `company_profile.json` 为唯一事实来源；技能只通过 `kb profile --section …` 按需取用 | `knowledge/company_profile.json` |
| 2.2 | ±0.005 mm 是加工中心**定位精度**，不能写成所有零件保证公差，开发信要限定 + 按图评估 | `precision.qualifier`、`must_qualify` 条目；lint 规则 `tolerance_overclaim`；开发信示例改为 `positioning accuracy — final tolerance confirmed per drawing` | `company_profile.json`、`tools/yslg.py`、`skills/cold-email-writer/references/company_profile.md` |
| 2.3 | 30–40 员工、liyonggui 邮箱、另一电话是用户口述未核实 → 标为内部信息，对外默认用官网公开的 lizhanzheng@ysjxgs.cn / +86 134 8668 7513 | 每条事实带 `source` + `verified`；`team.total_employees.verified=false`（不写入开发信）；`signature_sender` 默认官网联系人 | `company_profile.json` 的 `team`、`contacts` |
| 2.4 | 宁波临港只能作介绍，具体距离待确认 | `location.port_proximity.verified=false`，`open_verifications` 列出；红线写明「不写具体距离/小时数」 | `company_profile.json` |
| 2.5 | 官网两处自动车床表述不一致（Six through-feed lathes vs Swiss-type） | 记录冲突；对外暂写 `6 Japanese automatic lathes`，列入 `open_verifications[0]` | `company_profile.json`、`company_profile.md` |
| 2.6 | 公司档案应包含认证等未披露项 | `open_verifications` 5 项（机型、认证、交期/MOQ、表面处理外协、港口距离）；lint 禁止出现任何认证缩写 | 同上 |

## 三、类目体系与知识模型

| # | 建议 | v3.0 落地 | 位置 |
|---|---|---|---|
| 3.1 | 不把信息塞进一棵大树；采用四维知识模型（A 市场分类 / B 零件目录 / C 能力匹配 / D 客户与采购） | `market_taxonomy.json`(A) + `component_catalog.json`(B) + `company_profile.json`(C) + `buyer_profiles.json`(D，含客户类型、采购角色、采购信号、同行信号、认证门槛) | `knowledge/` |
| 3.2 | 行业—零件是多对多，不要硬造一对一树 | 场景（L3）为扁平节点，按 `code` 挂 `l1`/`l2`；零件按场景 `by_scenario[code]` 多对多；缺失场景的零件用 CSV `part_shapes` 回退 | `knowledge/acquisition_index.jsonl`、`component_catalog.json` |
| 3.3 | 不再追求数千个预定义类目；改成动态知识检索，每次只读当前 Campaign 相关部分 | 84 个高价值场景（CSV 30 列规则）+ 23 L1/67 L2；`kb resolve` 关键词重叠检索只返回 1–3 条压缩单行 JSON；禁止整表读入写入总控纪律 | `tools/yslg.py` 的 `kb resolve`、`docs/TOKEN_DESIGN.md` |
| 3.4 | 补齐缺失的高价值获客规则场景（原 scenarios.jsonl 77 条，CSV 84 条） | 以 `类目库_场景总表.csv`（84 行）为底合并 v2 的 77 条，并补入 v2 缺失的 8 条（7 条用户新增：APP-BEAUTY-001、APP-HUB-002、APP-KNOB-001、APP-MIC-001、APP-CASE-001、APP-FLG-001、APP-HUB-001；1 条 legacy：APP-PV-001-B），最终 84 条且 `code` 唯一（origin=legacy 77 / user 7）；修复 CSV 读入的 `mojibake`/拆分错误 | `knowledge/acquisition_index.jsonl` |
| 3.5 | 每条规则要有可核查的字段：客户类型、职位词、搜索模板、排除词、触发场景、门槛、竞争度、卖点、市场 | 每行 29 列：`tier/origin/buyers/titles/product_terms/parts_zh/shapes/trigger/entry_barrier/cert_gate/competition/edge/risk/regions/langs/channels/fairs/signals/base_query/negatives/why/runs/status` | `acquisition_index.jsonl` |
| 3.6 | 长篇行业研究才用 Embedding；结构化过滤用 SQLite/FTS | 明确不做向量嵌入：词面匹配 + 确定性 JSON 检索（`resolve` 的拉丁短语 + CJK bigram 打分）；知识文件即 JSON/JSONL，可直接迁移 SQLite | `tools/yslg.py` 的 `_score_terms` |
| 3.7 | 主动获客索引表原有样例只有 5 条，需扩充 | 84 条，S 13 / A 38 / B 26 / D 7；`origin` 区分 `legacy`(77) 与 `user`(7) | `acquisition_index.jsonl` |

## 四、Workflow 七阶段

| # | 阶段与建议 | v3.0 落地 | 位置 |
|---|---|---|---|
| 4.1 | 用户只给产品、地区、客户类型；不要直接从产品词开搜，先分析产品背后有没有非标金属加工机会 | 总控三槽位（`product_sold/region_target/category_hint`）→ S1 先做 Part Opportunity Analysis（四问 + 产品→零件表 + 误判规则 + 禁止「有金属=有 CNC 需求」） | `skills/lead-gen-orchestrator`、`skills/campaign-brief/references/opportunity_analysis.md` |
| 4.2 | 五类关键词 + 否定词；否定词是加工服务词，不是 `-CNC` 这种会误杀自有 CNC 产品公司的词 | `keyword_matrix` 强制 `no/class/query/negative/source/customer_type`，类目仅 5 类 + negatives；`search_rules.json` 定义禁用阳性词与否定词；`lint terms` + `lint matrix` 校验 | `skills/campaign-brief/references/keyword_matrix.md`、`knowledge/search_rules.json`、`tools/yslg.py lint terms` |
| 4.3 | 不要机械排除所有有 CNC 设备的公司；判断主营是产品制造还是对外加工服务 | `lead-evaluator` 第 3 步三问（主营首屏/具名产品线/文案主语）+ `account_segment`；`competitor` 硬排除、`suspected` 不进 A/B 交人工 | `skills/lead-evaluator/references/competitor_filter.md`、`tools/yslg.py score` |
| 4.4 | Stage 4 要读七类页面（About/Products/Applications/Manufacturing/Supplier/Contact/Careers），不能只看标题 | 七页表 + `pages_checked`/`pages_unreachable`；原文不进对话、每家 ≤6 条 evidence；`source_type` 枚举 | `skills/lead-evaluator/SKILL.md` |
| 4.5 | 100 分五维评分（30/25/20/15/10）；A 80–100、B 65–79、C 50–64、D 0–49；确认同行硬排除；信息不足 ≠ 低分 | `score` 工具实现五维 + 分级 + `unknown → needs_manual_review`（不按 0 分、总分 null、A/B 降 C）+ 高认证门槛（ISO13485/IATF16949/AS9100/HAF601）最高 B；模板 tier S/A/B/C 映射；输出 `score_components/total_score/grade/decision/recommended_status/flags` | `tools/yslg.py`、`skills/lead-evaluator/references/scoring_rubric.md` |
| 4.6 | Contact Finder 必须有置信度等级：Published Official / Published Business Contact / Third-party Listed / Pattern Inferred / Unverified；不得编造；Pattern Inferred 不进自动发送 | 六状态（另加 `not_found`）+ `outreach_eligible` 规则：仅前三种为 true；`pattern_inferred`/`unverified` 强制 false；`crm add-contact` 据此自动推导；`checked_at` 90 天有效 | `skills/contact-finder/references/contact_confidence.md`、`tools/yslg.py` |
| 4.7 | 不要刚发现客户就写泛化开发信；先取真实产品、可能零件、采购/研发背景、可强调能力、有依据的切入点；生成后人工审批再入 CRM 建跟进任务 | S3 产出 `email_brief` 六字段 + `hook_source_url`；S5 只拿 `email_brief` + 主联系人 + `guardrails`；写前五问；`lint email` 强制；签名默认留空（用户邮箱客户端已设签名）；确认点 ② 由 `crm review-card` 生成确认卡（公司官网/概况 + S1–S4 依据 + 联系人 + 草稿）后逐封人工审核、用户手动发送；发送后才 `crm status --to 已发送` 自动排跟进 | `skills/cold-email-writer/SKILL.md`、`tools/yslg.py lint email / crm review-card`、`skills/crm-keeper/references/state_machine.md` |
| 4.8 | 人工审批与状态管理 | 两个人工确认点（开发信逐封、报价拍板）；关键词矩阵改为 Agent 自检（`lint matrix` + `crm add-campaign` 强制校验并写 `matrix_self_check`，`crm add-lead` 拒绝未自检计划），不打断用户；14 状态只正向流转；`crm today` 每日任务；`crm review` 周复盘 | `skills/lead-gen-orchestrator/SKILL.md`、`skills/crm-keeper/SKILL.md`、`tools/yslg.py` |

## 五、7 个 Skill 的责任边界

| # | 建议 | v3.0 落地 |
|---|---|---|
| 5.1 | `campaign_brief`：解析、机会分析、知识检索 | S1 只做这三件事；输出 `campaign_record` + `component_hypotheses` + `taxonomy_match` + `keyword_matrix`；写入 `crm add-campaign` |
| 5.2 | `lead_search`：关键词矩阵执行、搜索、发现、证据收集 | S2 按词逐条搜索、5 家一批、10 字段、去重/入库/排除只走 `crm dedupe` / `add-lead` / `lint terms` |
| 5.3 | `lead_evaluator`：同行识别、客户分类、匹配评分 | S3 以 `score` 输出为最终档位/决策，产出 `email_brief` |
| 5.4 | `contact_finder`：公开联系人、邮箱、WhatsApp、LinkedIn | S4 只查官网 + 领英，五级置信，自动同步主联系人 |
| 5.5 | `cold_email_writer`：个性化开发信、跟进 | S5 ≤100 词 + 2 备选标题 + +3/+7/+14 跟进，必过 lint；签名默认留空；确认点②用 `crm review-card` 出含官网/概况与前序依据的确认卡 |
| 5.6 | `crm_keeper`：排重、写入、状态、跟进任务 | S6/S7 所有写入走 `crm` 子命令，jsonl 为唯一事实来源，xlsx 仅导出 |
| 5.7 | `taxonomy_curator`：经验回写、类目更新、搜索策略优化；**独立，不每轮执行** | S8/月度才运行；补丁写 `data/patches.jsonl`，批准后才合并 knowledge，编码只增不改 |
| 5.8 | 推荐文件结构（README/skills/knowledge/schemas/workflows/crm） | 目录结构对齐：`README.md`、`skills/`、`knowledge/`、`schemas/`、`workflows/`、`data/`、`tools/`、`docs/` |

## 六、CRM 字段设计

| # | 建议 | v3.0 落地 | 位置 |
|---|---|---|---|
| 6.1 | 不把 54+18+16 列堆在一张宽表；拆 Company / Contacts / Activities | jsonl 五文件：`leads.jsonl`（公司，兼容模板 48 列 key）、`contacts.jsonl`、`activities.jsonl`、`campaigns.jsonl`、`dedupe_domains.txt` | `skills/crm-keeper/references/data_model.md` |
| 6.2 | 兼容用户既有 Excel 模板（48/16/14 列、字段字典、选项、漏斗看板） | `template_fields.json`（78 字段字典 + 17 枚举 + 漏斗指标 + 状态流）、`template_to_v3_mapping.json`（每列 direct/rename/derived/mapped）、`crm export-xlsx` 按模板第 2 行 key 回填并做中文枚举映射 | `schemas/`、`tools/yslg.py` |
| 6.3 | 需要 JSON Schema 资产包 | `schemas/` 四份 v3 schema（campaign_brief / lead_record / contact / activity），字段带 enum；工具内置轻量校验 | `schemas/*.v3.schema.json` |

## 七、实施优先级与验证

| # | 建议 | v3.0 落地 |
|---|---|---|
| 7.1 | P0 公司档案 + Campaign Brief + 类目精简 | 完成：`company_profile.json`、`campaign_brief.v3.schema.json`、84 条清洗后的 `acquisition_index.jsonl` |
| 7.2 | P1 关键词生成 + 搜索 + 公司识别 | 完成：`kb terms` 三变体（base/identity/signal）+ 排除词、`lint terms`、`lead-search` 技能 |
| 7.3 | P2 同行排除 + 评分 + 证据验证 | 完成：`score` + 同行三态 + evidence 强制 + `pages_checked` |
| 7.4 | P3 联系方式 + 开发信 | 完成：五级置信 + `lint email` + 确认点 ② |
| 7.5 | P4 CRM + 自动排重 + 状态管理 | 完成：`crm dedupe/add-*/status/today/review/export-xlsx` |
| 7.6 | P5 知识回写 + 多地区并行 + 自动调优 | 部分完成：`taxonomy-curator` 补丁格式、`patches.jsonl`、月度升版；多地区并行由 `kb terms --region` 与工作流并行批量支持（受平台并发限制，未内置调度） |
| 7.7 | 先拿三个差异大的品类测试（汽车改装件、工业液压件、消费电子金属外壳） | 知识库已含对应场景（APP-HUB-002、APP-FLG-001、APP-CASE-001 等）；未实际执行三场测试（需真实搜索） |

## 八、遗留与边界

1. **真实搜索需平台浏览器能力**：技能包只约束「怎么搜、怎么记、怎么判」，不内置爬虫；无网络时如实告知用户，不凭记忆造公司。
2. **邮件发送**：有意不做自动发送（避免伤域名与错发），确认点 ② 后由用户手动发。
3. **多地区并行/自动重试**：当前由各平台执行层（Hermes `delegate_task` 并发上限、WorkBuddy 任务）承担，未写成跨平台调度器。
4. **`taxonomy_curator` 的自动合并**：为防误改，合并步骤需用户批准；补丁格式与校验命令已就绪。
5. **`company_profile` 5 项待核实**：由用户向工厂确认后更新，不阻塞流程。
