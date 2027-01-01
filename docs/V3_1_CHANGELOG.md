# v3.1 变更说明（从分支 `v3.0` 到 `v3.1`）

> 原则：**严禁大改当前架构**。v3.1 没有引入数据库、没有改七阶段 S1–S8 骨架、没有新增 YAML 引擎、没有改 Excel 模板 78 字段；所有优化都落在现有 `skills / workflows / knowledge / schemas / tools/yslg.py` 内部，让规则从“写在文档里”变成“代码里真的能执行”。

## 一、git 分支模型

- `main`：保留初代 v1 版本不动。
- `v3.0`：原目录 同级目录 `../外贸获客Agent技能包_v3.0` 完整导入为基线 commit（包文件位于分支根目录）。原磁盘目录未修改。
- `v3.1`：从 `v3.0` 分支切出开发并提交优化。建议以后版本继续按 `v3.2`、`v3.3` 分支（或从对应基线拉功能分支合并回版本分支）演进，用 `git diff v3.0..v3.1` 审查。
- 运行数据说明：`data/*.jsonl` 在 `v3.0` 基线里按原样保留（未改写、未丢失历史线索），方便用户按自己节奏执行 `crm migrate --apply` 迁移；`v3.1` 仅新增了 `data/dedupe_domains.txt`（预置仓库历史 17 个已开发域名）。测试与文档验证均用临时隔离目录，不污染这些数据文件。

## 二、工具层 `tools/yslg.py`（纯标准库，约 2,300 行）

1. **存储可靠性**：跨进程文件锁（Windows `msvcrt` / POSIX `fcntl`）+ 同目录临时文件 `os.replace` 原子写；批量数组输入原子事务；`lead_id/contact_id/activity_id` 在锁内安全递增且全局唯一；同状态 `crm status` 幂等。
2. **内置 Schema 校验**：实现 JSON Schema 子集校验（type/required/enum/pattern/format/min/max/items 等），所有新增与修改记录写入前校验；`crm migrate` 安全迁移 v3.0 真实数据（dry-run 字节不变，apply 自动备份且全过才写）。
3. **确认点②工具凭据**：
   - `crm submit-review`（lint + 公司官网/概况 + 精确 `contact_id` + 可发邮箱 + 90 天核查 + suppression + 30 天同正文拦截 + 合法转 `信待审核` + 返回确认卡）；
   - `crm approve-email`（写 `email_approved` 凭据绑定 `draft_hash`）；
   - `crm status --to 已发送` 强校验哈希与批准凭据；
   - `crm review-card` 固定键返回并附 `readiness.ok/issues`。
4. **确认点③与评估原子写库**：`crm apply-evaluations`（内部严格算分+写回+流转一体）、`crm approve-hold`（高认证用户放行）、`crm decide-quote`（正数报价与 `quoted` 事件）。
5. **联系人维护与退信换线程**：`crm update-contact`、`crm reassign-contact`；同邮箱幂等合并、唯一主联系人切换；`crm log-reply` 区分 `positive/info/no_need/unsubscribe/reject/auto/bounce`；`suppression.jsonl` 禁发名单（`suppress/unsuppress/suppressions`）。
6. **状态与日期**：新线索默认今日评估任务；`needs_manual_review` 与 C 档 `nurture` 留待筛选但进今日复核队列；跟进日期按本轮 `thread_first_sent_date` +3/+7/+14 锚定（跟进3 后宽限 3 天）；暂停保存并恢复 `next_action`（恢复 `已发送` 不重跑新发门禁）；`log-reply` 在补录回复时做审计原因归位。
7. **累计漏斗与导出**：`crm review` 按曾到达里程碑统计并保证漏斗单调包含；`wasted_keywords` 剥离 `@p`；`overdue_a_details` 带官网；`export-xlsx` 清值不 `delete_rows`、映射 `segment_l3` 并派生 `achieved_count/replied_count`、`--campaign` 过滤三表、按模板下拉白名单映射并报告 `dropdown_warnings`。
8. **检索与词规则**：中文二字元包含匹配 + 拉丁特征词重叠（泛词 `equipment manufacturer` 单独重叠不给分）；`kb pack` 合并 S1 三次查询；`kb profile --section identity` 修复；`kb profile --section proofs` 与 `kb rules --compact` 省 token；`--pretty` 可放任意位置；所有未捕获异常统一输出 JSON 错误（不抛 Python traceback 给模型）。
9. **严格 lint**：关键词排除词真实存在、`negative` 字段与 query 一致、`expected_yield` 必填、拦 `"—"` 占位；邮件首封严格 ≤100 词、标题 ≤60/无 FREE/感叹号、跟进三封查词数与红线、花括号占位符、公差与 Ra 限定、多语言退出句识别。
10. **知识补丁原子管理**：`kb propose-patches`（校验+分配 ID 写 pending_review）、`kb approve-patches`（批准状态）、`kb apply-patches`（dry-run 预览 / `--apply` 自动备份+原子合并 knowledge+更新 applied）。

## 三、知识库与能力档案

- `acquisition_index.jsonl`：统一 **30 字段**（补齐 `l3_code`、`aliases_zh`、`identity_terms_en` 等）；清洗 `-shop/-store` 过宽否定词；把所有 legacy `base_query` 中的通用 `(integrator OR "module supplier" OR OEM ...)` 占位买家块替换为按场景买家推导的身份词块（84/84 `needs_rewrite=false`）；修复 `APP-PV-001` 泵维修零件错配真空件、`APP-PV-001-B` 光伏继承泵信号（两者现已完全分离）、`APP-HYD-003` 空信号；补齐 7 个 D 级高门槛场景的英文产品/信号/标题/地区词与真实 `base_query`（保留 `tier=D` 与暂不推荐门槛说明）；`APP-FLG-001` 非承压法兰 `cert_gate` 由 `ASME/PED` 更正为 `无强制认证` 并保留压力工况提示。
- `component_catalog.json`：修正泵维修、光伏结构件、CNC 主轴维修、直线导轨替换、自行车中轴花鼓、联轴器胀紧套、汽车排气连接、自动化转接安装件、管道法兰、输送线备件共 10 组明显错配/空缺的零件与形状。
- `company_profile.json`：用户 2026-12-26 确认信息入库（走刀式自动车床关闭冲突项，open_verifications 从 5 减为 4；30–40 人标 `user_confirmed` 仍默认内部参考；两个邮箱两个电话确认；`signature_presets` 增加 `liyonggui` 与 `lizhanzheng` 具体预设，去掉 `{sender_name}` 字面占位）；保留 advice 的 ±0.005 定位精度默认对外口径并写明政策备注。
- `search_rules.json`：新增 `matrix_classes` 区分执行组与拼词构件；默认平台排除改为 `-alibaba -made-in-china -1688 -aliexpress -dhgate`，`-amazon/-ebay` 列为可选追加。

## 四、Schema、技能与编排适配

- `schemas/`：四份 schema 内容更新至 v3.1（`contact.email_status` 补 `invalid` 与电话等可空字段；`lead_record.email_brief` 固定 6 字段含 `hook_source_url`；`demand_evidence` 对齐模板 4 值可空；`lost_reason` 对齐模板 7 值可空；`campaign` `origin` 补 `curated`、`expected_yield` 必填；`contact_id` 兼容历史 `CT-...` 格式）。新增 `template_fields_flat.json`（78 字段扁平导出，已核对真实 xlsx 零差异）。
- `skills/`：8 个 `SKILL.md` 全部精简并加 `agent_created: true`（文件总字节 -34.5%，L0 `description` 字节 -69.1%）；详细参数下沉到 `references/`（新增 `crm-keeper/references/commands.md`）；同步重写状态机、数据模型、评分规则、置信说明、邮件手册（示例实测 lint 零 warning）、补丁格式与检索/矩阵参考。修正 DTC Shopify 独立站不应排除的误杀规则。
- Hermes：`hermes/yongsheng-leadgen/` 按本机 Hermes 源码 API 重写（`tasks[]`、`subagent_id` 控制、后台异步语义、`web_extract char_limit`、`cronjob_manage`、PowerShell 绝对路径与 UTF-8 写文件规范、子代理不写 CRM）；`handoff_schemas.json` 与阶段职责完全对齐。
- 其他平台：WorkBuddy 适配修正为 `.workbuddy-ai/skills` 并给出原生 `WebSearch/WebFetch/Agent/automation_update` 用法；DeepSeek Harness 给出 `scripts/install.py` + 可运行 `workflows/harness_workflow.py`（已在测试中 mock 验证全流程与确认点安全默认）。
- 运维脚本与测试：`scripts/install.py`（安全备份/软链/路径改写）、`scripts/export_template_fields.py`（零依赖导出与模板 XML 核对）、`tests/test_v31.py`（21 个测试组全通过）。

## 五、尚未替用户做的外部变更（需用户确认后执行）

- 没有推送 git 到远端 `origin`（commit 均在本地）。
- 没有覆盖用户当前正在使用的 Hermes 技能链接（仍指向旧 v3.0 文件夹），也没有往用户 WorkBuddy 的 `~/.workbuddy-ai/skills` 写入技能；原 v3.0 文件夹与其 `data/` 完全未动。确认要切换线上技能时运行 README 第二节的两条 `scripts/install.py` 命令即可。

## 六、可移植性与稳健性增补（2026-12-27，仍为 v3.1，不改 S1–S8 骨架/确认点/Schema/模板字段）

1. **路径可移植**：8 个共享技能与 `hermes/yongsheng-leadgen/` 中所有本机绝对路径改为 `{{PACK_ROOT}}` 占位符（`install.py` 复制到各 Agent 时替换为真实包根并校验无残留）；`workflows/` 与文档改为包内相对路径；`yslg.py export-xlsx` 默认模板改为 `--template` → `<HOME>/templates/*.xlsx` → `<PACK>/templates/*.xlsx`（原模板副本已入包 `templates/`），不再写死 D 盘路径；`schemas/template_fields.json` 的 `source_workbook` 改为包内相对路径。
2. **共享技能去平台化**：删除 `lead-gen-orchestrator`/`lead-search`/`lead-evaluator`/`contact-finder` 等处的 WorkBuddy/Hermes 工具专名；新增 `workflows/capability_map.md`（`web_search / web_fetch / subagent / shell / write_file / read_file / skill_load / schedule` × 9 平台映射与边界）。
3. **统一安装器 `install.py`**（根目录；`scripts/install.py` 变为转发兼容入口）：目标 `workbuddy / workbuddy-legacy / hermes / claude / agents / zcode / kimicode / dsh / custom / prompt`，支持 `auto`（探测本机已有 Agent）、`all`、逗号分隔多目标、`--project-dir`、`--mode copy|link`（Windows 无权限自动回退 copy）、`--dry-run`、`--list-targets`、`--out`（prompt 单文件引导）；旧目录移入**技能发现目录之外**的备份目录（`<技能根父目录>/.leadgen_skill_backups/<技能根名>/<名>-<时间戳>/`，避免 Hermes 等把备份里的 SKILL.md 当成重复技能；旧式内置备份自动迁移，占用时退化为复制+改名为 SKILL.md.bak）；安装后校验 frontmatter 与占位符替换；`pack-manifest.json` 作为版本/技能/目标/分发规则的唯一元数据。
4. **分发与隐私**：新增 `scripts/build_dist.py`（`dist/ys-trade-agent-v3.1/` + `.zip`，排除 `data/`（保留 `data/README.md`）、`research/`、`tests/`、`.git`、`dist/`；校验无本机绝对路径、无业务数据）；`.gitattributes` 增加 `export-ignore`；可分发包约 0.9 MB（原仓库含 research/data 共 7 MB）。
5. **工具健壮/精准/高效**：
   - `yslg.py doctor`：Python/入口/知识库 6 文件/Schema 6 文件/9 技能 frontmatter/templates 模板/数据目录可写/文件锁/JSONL 可读/openpyxl 可用性一次自检（失败退出码 1）。
   - `crm submit-review --markdown`、`crm review-card --markdown`、`crm review-cards <id...> [--markdown]`：工具直接输出固定五段确认卡文本（公司→评估→联系人→邮件全文→3/7/14 跟进 + draft_hash + 固定确认句），消除 Agent 自行拼格式漏段/漂移。
   - `crm today --compact`：输出 `{count, overdue_count, by_action, by_status, tasks[]}`（去掉重复 `next_action` 长文本），88 条实测 33,875 → 23,819 B（-29.7%）。
   - `lint email` 支持一次传多个文件（单文件输出不变；多文件 `{ok,count,failed,results[]}`），配合批量 S5 草稿。
6. **文档与测试**：README 重写（包根相对命令 + 一键安装 + 分发）；`workflows/lead_generation.md` §七改为 capability_map/适配器索引；新增 `workflows/adapters/coding_agents.md`（Claude Code/Codex/ZCode/Kimi Code）；新增 `tests/test_portability.py`（13 项：静态可移植性、安装器多目标/项目级/Hermes 形状/prompt、dist 构建、doctor、新工具开关）；`test_v31.py` 模板核对改用包内模板。全套 34 项测试通过。
