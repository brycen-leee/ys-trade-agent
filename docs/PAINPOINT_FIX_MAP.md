# 痛点对照与验证地图（v3.1 · 对应 `optimized_advice.md` 与 v3.0 实测缺陷）

> 验证方式：本文件所有「测试证据」均对应仓库 `tests/test_v31.py` 中的测试用例（标准库 `unittest`，隔离临时目录运行，不污染仓库 `data/` 与 `knowledge/`）或已在审查时实测复现的命令。所有 P0 修复均不是“写在提示词里请 Agent 遵守”，而是代码强制。

## 一、`optimized_advice.md` 核心痛点落实情况（架构未改）

| 原文痛点 / 建议 | v3.1 落实位置与机制 | 测试/验证证据 |
|---|---|---|
| 架构：Skill + Workflow + Knowledge Assets + JSON Schema 分离；不急于自研 workflow.yaml 引擎 | 保持 8 技能 + 平台编排 + 四维知识 + 4 份 schema + 标准库 `yslg.py`；未引入新 YAML 引擎或数据库 | 全目录结构保持 v3.0 原样（仅新增 scripts/tests/参考文档与 workflow runner） |
| 不能假定 WorkBuddy 与 DeepSeek Harness 直接执行同一 Workflow 文件；Hermes 用总编排器+子代理/skill | WorkBuddy 用 `lead-gen-orchestrator` + 平台 `Agent`；Hermes 用专用 `hermes/yongsheng-leadgen`；Harness 给共享 Skill 包 + 注入 `spawn_fn/confirm_fn` 的 `workflows/harness_workflow.py`（不再写未定义变量伪代码） | `test_installer_project_copy_and_hermes_temp`；`TestHarnessRunnerIntegration`（mock `spawn_fn` 与人工回调完整跑通） |
| 公司能力档案固定保存；±0.005 mm 定位精度不得当零件保证公差；用户口述信息标来源 | `company_profile.json` 唯一事实源；`verified` 与新增 `user_confirmed` 区分官网核实与用户确认；用户确认走刀式关闭机型冲突；`signature_presets` 无占位符；`lint` 拦公差与 Ra 越界 | `test_email_lint_strict_rules`、`test_kb_pack_profile_and_token_sizes`、`test_all_kb_variants_and_email_playbook_example_lint` |
| 四维知识模型（A 市场 / B 零件 / C 能力 / D 采购）；行业与零件多对多；动态检索不建几千类目 | 四维文件原样保留；场景 L3 挂 L1/L2，零件挂场景多对多；只检索不预建千级静态树；`new_draft` 先试用再由 curator 决定入库 | `test_index_30_fields_and_all_variants_lint_clean` |
| 类目/知识过大造成 token 浪费；按需检索 | `kb pack` 1 次替代 3 次往返；SKILL 瘦身、details 下沉 references、`--compact`/`--short`/`proofs` 小切片；网页 `char_limit` 强制 2000–2500 | L0 描述 -69.1%、L1 `SKILL.md` -34.5%（实测脚本与文档 `TOKEN_DESIGN.md`；测试断言总体积 <v3.0×0.7） |
| Stage1–2 零件机会分析：金属≠CNC；Stage3 五类关键词 + 否定词，不一刀切排除 `-CNC` | `opportunity_analysis.md` + `keyword_matrix.md` 区分拼词构件与执行组；去掉误杀品牌站的 `-shop/-store`；S1 `tier=D` 高门槛场景刹车 | `test_three_categories_s1_s2_s3_offline_chain`（汽车改装/工业液压/消费电子外壳三类）、`test_matrix_lint_strict` |
| Stage4 七类页面取证，不只看标题；主营卖产品还是加工同行判断 | S3 七页 `page` 枚举取证；`competitor` 三态字符串（同行硬排除、疑似留复核、自用 CNC 品牌厂正常评分） | `test_score_strict_input_and_holds`、`test_review_funnel_cumulative_and_10d_suppression_reply_branches`（同行低分不写 email_brief 也能评估入库） |
| 100 分五维评分；A/B/C/D；同行一票否决；信息不足 ≠ 低分 | `score` 严格类型/范围校验；unknown 总分 null、最高 C、留待筛选并进今日复核队列；高认证与疑似同行走工具 hold（批准后才放行） | `test_score_strict_input_and_holds`（`"abc"` 不再给出 B/qualify） |
| 联系人五级置信；推测邮箱不进自动流程；不得编造邮箱 WhatsApp | `email_status` 七枚举（补 `invalid`）；`outreach_eligible` 由工具强制计算（忽略外部 true）；同邮箱幂等合并、唯一主联系人；90 天有效强制检查 | `test_contacts_eligibility_primary_idempotent_and_90d`、`test_crm_today_never_outputs_ineligible_recipient_for_legacy_row` |
| 开发信先取真实产品/零件/背景/能力/切入点；生成后人工审批再入 CRM 建跟进 | 6 字段 `email_brief` 齐全才准入 A/B；`submit-review`→五段确认卡硬停→`approve-email`→用户手动发→`status --to 已发送`（哈希+凭据校验）；跟进日期按本轮首封锚定 | `test_full_review_approval_send_hash_flow_and_pause_resume`（含批准前拦截、改稿哈希失效、暂停恢复不重发、超期漂移修复） |
| CRM 不堆宽表：Company/Contacts/Activities；排重、状态、模板兼容；xlsx 只是视图 | JSONL 分文件 + `suppression.jsonl`；文件锁+原子写+Schema；`activity_id` 唯一递增；导出去掉破坏性 `delete_rows`、补 `segment_l3` 与派生计数并核对下拉选项 | `test_migrate_real_data_dry_run_untouched_and_apply_clean`、`test_template_fields_export_and_verify`（78 字段与真实模板零差异） |
| `taxonomy_curator` 独立不每轮执行，经验回写需批准 | 工具三命令管理 `pending_review → approved → applied` 状态；未批准不合 knowledge；合并自动备份+全局不变量检查+防重复应用 | `test_patches_propose_approve_apply_isolated_knowledge` |
| 实施优先级 7.7：先拿汽车改装件、工业液压件、消费电子外壳三类差异大品类测试 | 三类场景 `kb pack` 中文检索均精准命中目标 L3（`APP-HUB-002`/`APP-HYD-002`/`APP-CASE-001`），并做离线 S1→S2→S3 工具链冒烟 | `test_three_categories_s1_s2_s3_offline_chain`（用 `.invalid` 保留测试域名，**不冒充已做真实网页 Campaign**；真实搜索 Campaign 仍需平台联网执行） |

## 二、v3.0 实测审查出的工程缺陷 → v3.1 修复对照（本轮新增）

| v3.0 实测问题（审查时已在临时环境复现） | v3.1 修复机制 | 对应回归测试 |
|---|---|---|
| `campaign_id` 不存在时 `add-lead` 跳过 `matrix_self_check`；调用方可自带 `status="已成交"` 和任意 `lead_id` | `add-lead` 强制 `campaign_id` 存在且已自检；拒绝自带 `lead_id` 或非 `待筛选` 初始状态；始终锁内分配 ID | `test_add_lead_gates_and_atomic_batch` |
| `add-contact` 传 `pattern_inferred + outreach_eligible:true` 可写入可发；`today` 把推测邮箱放进 `recipient`；`信待审核` 里有无邮箱线索 | 无条件按 `email_status` 与合法邮箱重算；`today` 只给可发邮箱填 `recipient` 并输出 `send_ready`；`submit-review` 硬拦不可发邮箱 | `test_contacts_eligibility_primary_idempotent_and_90d`、`test_crm_today_never_outputs_ineligible_recipient_for_legacy_row` |
| `status` 可直接推到 `已发送`（无草稿/lint/审批检查）；`review-card` 不拦截坏卡且删掉缺失字段；显式 `contact_id` 不存在时悄悄回退到别的联系人 | `submit-review`/`approve-email`/`status` 三段门禁 + `draft_hash` 绑定；`review-card` 永远给 `readiness` 且不剪关键字段；指定 `contact_id` 不存在直接报错不换人 | `test_full_review_approval_send_hash_flow_and_pause_resume` |
| Hermes 子代理并发跑 `add-lead/update-lead/status` 且无文件锁，`read-modify-write` 覆盖互相丢数据 | ① 所有写操作加跨进程文件锁+原子替换；② 架构上改为**子代理不写 CRM、主会话串行批量写**；③ `add-lead`/`add-contact` 支持数组原子事务与幂等 | `test_concurrent_writes_no_lost_rows_or_duplicate_ids`（12 进程并发加线索 + 16 进程并发写活动零丢失、ID 全唯一） |
| `activity_id` 同日同 lead 必重复（真实库已有两组重复）；`activities.jsonl` 被建议用 Python 手追加 | `ACT-YYYYMMDD-NNNN` 锁内递增唯一分配；所有活动统一入口；`log-event` 修复了“分配 ID 前校验 Schema 必失败”的问题并自动分配 ID | `test_concurrent_writes_no_lost_rows_or_duplicate_ids` |
| 真实 `leads/contacts.jsonl` 大量违反 schema（66/34 处错误），且 `yslg.py` 根本不加载 schema | 内置零依赖 JSON Schema 子集校验器接入所有写入；提供 `crm migrate`（dry-run 字节不动，apply 全过后才写+自动备份） | `test_migrate_real_data_dry_run_untouched_and_apply_clean`（真实 v3.0 数据迁移后 4 表 0 schema 错误） |
| 邮件 lint 放行 101–105 词、`{FirstName}`、部分公差表述；不查 followups；`FREE`/`!` 标题与缺退出句可过 | 严格 100 词；花括号/方括号占位符拦截；公差/Ra 规则强化；3 封跟进查词数与全部红线；标题长度/FREE/感叹号全查；首封退出句改硬错误；示例全过零 warning | `test_email_lint_strict_rules`、`test_all_kb_variants_and_email_playbook_example_lint` |
| `score` 非整数 `"abc"` 静默跳过后算总分给 `qualify`；`competitor_flag` 与 `competitor` 接口不一致 | 非法子分/越界直接退出码 2（`invalid_score_input`）；统一三态 `competitor` 输入 | `test_score_strict_input_and_holds` |
| `contactability=unknown` → 待筛选，但 S4 只跑 A/B，永远补不了；`needs_manual_review` 没有 `next_action_date` 在 `today` 消失；C 档 `已评估-入围` 又催挖联系人；高认证压 B 后直接进 S4 | S3 读 Contact 页直接给 `contactability` 数值；所有待筛选复核与 C 档都设今日到期 `next_action` 进 `today`；C 档留待筛选培育；高认证保持 hold 直到 `approve-hold` | `test_score_strict_input_and_holds`、`test_runner_full_campaign_with_approved_only_and_manual_send_after` |
| `kb resolve` 中文二字词零命中（`轮毂/法兰/光伏`），bigram 逻辑因长度过滤未生效；`APP-PV-001` 泵维修零件错配真空腔体、`APP-PV-001-B` 光伏带泵信号、7 个 D 场景全 `"—"`、零件目录另有多处错配；`kb profile --section identity` 失效 | 中文二字元包含匹配 + 拉丁特征词（非泛词尾词）重叠；场景 30 字段统一补齐；清洗全部信号/零件/base_query 买家块并逐一通过 lint；修 `identity` 分支 | `test_index_30_fields_and_all_variants_lint_clean`、`test_chinese_and_cross_domain_retrieval` |
| `_matrix_check` 不检查 `negative` 是否拼进 `query`（且 `_neg_tokens` 对字符串按字符遍历失效）、缺 `expected_yield` 可过、`hub-centric` 连字符被误当排除词 | 修复 `_neg_tokens` 字符串处理、`-` 前必须空白/行首、`negative` 原子项必须在 query 中、`expected_yield` 必填 ≥5、拦 `("—")` | `test_matrix_lint_strict` |
| 漏斗按当前状态快照统计，回复后谈崩放弃的客户从 sent/replied 消失；`contacted` 把“已挖联系人”当已触达；废弃词被 `@p1/@p2` 拆散 | 按活动历史+里程碑计算曾到达集合（强制单调包含），`replied` 只计正面询价/资料类人工回复（不含退订婉拒/自动/退信），单列 `lost_after_reply`；废弃词剥离页码 | `test_review_funnel_cumulative_and_10d_suppression_reply_branches` |
| 客户回 `"no"` 退订也进报价确认流；退信/换主联系人/改 `invalid` 无工具支持；`--date` 补录与 90 天有效期冲突；`暂停` 恢复重排日期或重跑发送门禁 | `log-reply` 六类分流 + `suppression.jsonl` + `update-contact` + `reassign-contact`；90 天按真实今天算；暂停保存并恢复 `next_action`（恢复 `已发送` 不重跑首封门禁） | `test_review_funnel_cumulative_and_10d_suppression_reply_branches`、`test_full_review_approval_send_hash_flow_and_pause_resume` |
| WorkBuddy 装错到 `.workbuddy/skills`；Hermes `delegate_task` 顶层 `group` 无效、`cron` 工具名错（实为 `cronjob_manage`）、PowerShell `>` 中文 JSON 编码坑、跨 terminal 变量不保留 | 安装脚本默认 `.workbuddy-ai/skills`；Hermes 按本机源码写 `tasks[]`、后台异步、`subagent_id`、`cronjob_manage`；统一要求绝对路径与 UTF-8 `write_file` | `test_installer_project_copy_and_hermes_temp`；临时 `HERMES_HOME` 下实测 `hermes skills list` 8 个技能 enabled |
| DeepSeek Harness 伪代码未落盘 brief 就 lint、`lead_id` 未定义、注释暂停代码直跑 `已发送` | 提供可运行的 `workflows/harness_workflow.py`（注入 `spawn_fn`/`confirm_fn`）；无确认回调时默认 `abort` 绝不代批代发；runner 对并发子代理重复候选去重后再送 S3 | `test_runner_confirm_safety_no_confirm_fn_never_sends_and_quote_gate`、`test_runner_full_campaign_with_approved_only_and_manual_send_after` |
