# 获客主流程（Workflow v3.1 · 平台无关说明）

> 本文件定义 S1–S8 阶段顺序、交接物、串行写库边界、确认点与异常路径；不是引擎配置。执行细节在各 `SKILL.md`，确定性规则在 `tools/yslg.py`。
> 路径约定：本文在包根目录（`$PACK`）阅读，命令示例中的 `python tools/yslg.py` 均在包根执行；技能文件里的 `{{PACK_ROOT}}` 由 `install.py` 安装时替换为实际包根绝对路径；`YSLG_HOME` 仅用于测试隔离数据/知识根目录。

## 一、流程图（子代理不碰 CRM 写，总控串行写）

```
用户指令：我销售 {product_sold}，想开发 {region_target} 的 {category_hint?} 客户
   │
   ▼
[S1 campaign-brief] 四问机会分析 → kb pack（1次调用拿场景+parts+词变体） → 8–12 组矩阵
   │                                    lint terms / lint matrix 自检
   │  ├─ 机会①②低 → 「不建议开发」+替代切入件，不建计划（停）
   │  ├─ 场景 tier=D（高准入暂不推荐）→ 说明门槛与替代场景，等用户明确继续（停）
   │  └─ 通过 → 总控 crm add-campaign（写 matrix_self_check、status=进行中）→ 不问用户直接进 S2
   ▼
[S2 lead-search] 子代理用搜索能力取证（web_search；平台工具名见 capability_map，网页限长抽取）
   │             返回 lead_search_return（≤5家/子代理，无 lead_id，不写库）
   │  总控串行：合并 → crm add-lead（数组批量，原子事务；过滤重复/历史/suppression）→ 回填 lead_id
   ▼
[S3 lead-evaluator] 子代理七类页面取证 → 同行三态 → 五维子分 → email_brief(6字段)
   │                返回 evaluations 数组（不写库、不猜 grade）
   │  总控串行：crm apply-evaluations（算分+写回+状态流转+活动，原子事务）
   │     ├─ exclude / low_priority → 已评估-剔除
   │     ├─ prioritize / qualify  → 已评估-入围（A/B 池）
   │     ├─ needs_manual_review   → 待筛选（hold：unknown/疑似同行/高认证未批）→ 今日复核队列可见
   │     └─ nurture（C 档）       → 待筛选（人工培育复核，不自动进 S4）
   │  人工处理 hold（不打断其他批次）：高认证经用户拍板 crm approve-hold cert_gate；疑似同行核实后重评
   ▼
[S4 contact-finder] 仅对已评估-入围（A/B）找 ≤2 名公开联系人
   │  总控串行：crm add-contact（数组批量、幂等合并、强制 outreach_eligible、唯一主联系人）
   │     → 有可发主联系人自动推进「已挖联系人」；找不到的留「已评估-入围」记 notes
   ▼
[S5 cold-email-writer] 只拿 email_brief + 可发主联系人 + proofs/guardrails → lint email ok
   │  总控串行：写 data/drafts/<lead_id>.json → crm submit-review（校验+转「信待审核」+出确认卡）
   ▼
⛔ 确认点②（硬停）：五段确认卡逐封展示 → 固定确认句，结束本轮
   │   用户逐封批准 → 总控 crm approve-email（绑定 draft_hash 凭据）
   │   用户手动发送 → 总控 crm status <id> --to 已发送（校验哈希+批准凭据+收件人可发）→ 排 +3 天跟进
   ▼
[S6/S7 crm-keeper] 每日 crm today → 用户确认发出跟进 → crm status --to 跟进1/2/3
   │   收到回复/退信 → 先 crm log-reply 分流：
   │      positive / info → 已回复（停序列）→ ⛔确认点③报价拍板：crm decide-quote → 报价中
   │      no_need         → 已放弃（其他）
   │      unsubscribe/reject → 已放弃（明确拒绝）+ 自动加入邮箱 suppression
   │      bounce          → 原邮箱 invalid + 切备选联系人开新线程（或生成补挖任务）
   │      auto            → 只记自动回复活动，不打乱跟进节奏
   ▼
[S8 复盘与回写] crm review（累计曾到达漏斗）→ 按需 taxonomy-curator
                 → kb propose-patches →（用户批准）kb approve-patches → kb apply-patches --apply（备份+原子合并）
```

## 二、阶段契约（v3.1 明确区分「子代理返回」与「CRM 落库后交接物」）

| 阶段 | 输入 | 子代理返回（Hermes `handoff_schemas` 对应键） | 总控串行写命令 | 落库后/下一棒交接物 | 上下文预算 |
|---|---|---|---|---|---|
| S1 | 三槽位 | `campaign_brief_return`（4 字段） | `lint matrix` → `crm add-campaign` | `campaign_id`（引用计划）+ `keyword_matrix` | ≤2.5K |
| S2 | 已自检计划 + 分配 2–4 组词 | `lead_search_return`（`candidates` ≤5，无 `lead_id`） | `crm dedupe`（可选预查）→ `crm add-lead`（数组） | 带 `lead_id` 的 `candidates`（每条含 `main_business`） | ≤3K/批 |
| S3 | ≤5 家候选 + 场景 parts/titles/cert_gate | `evaluations`（`dims/competitor/email_brief` 等，无 `grade`） | `crm apply-evaluations`（单/数组） | 工具返回 `results[]`（含最终 `grade/tier/total_score/decision/status`） | ≤2K/批 |
| S4 | `status=已评估-入围` 的 A/B 线索 | `contacts`（不含 `outreach_eligible`） | `crm add-contact`（数组） | 工具返回的 eligible 主联系人（必要时 `update-contact` 切主） | ≤1.5K/家 |
| S5 | `email_brief`（6 字段）+ 可发主联系人 | `draft_email` + `lint.ok=true` | 写规范草稿 → `crm submit-review --markdown` | 五段确认卡文本（含 `draft_hash`；JSON 同字段含 `company/scenario/evaluation/contact/draft/lint/readiness`） | ≤1K/封 |
| ②→S6 | 用户批准与手动发送确认 | — | `crm approve-email` → `crm status --to 已发送` | `crm status` 变更摘要（含下一跟进日期） | ≤0.5K |
| S7 | 回复内容 / 报价要素 | 用户在主会话确认 | `crm log-reply` / `crm decide-quote` | 最新 `status` 与 `next_action` | ≤1K |
| S8 | `crm review` 与聚合词统计 | `taxonomy_patch`（proposal，无需 `patch_id/status`） | `kb propose-patches` → `approve-patches` → `apply-patches --apply` | `review_report`、补丁 ID 与合并摘要 | ≤2K |

## 三、确认门与 hold（统一口径，不互相打架）

| 类型 | 触发条件 | 工具如何强制 | 用户动作 |
|---|---|---|---|
| **S1 自检门（自动）** | 机会四问①②不低且非 `tier=D` 场景 | `lint matrix` ok 才能 `add-campaign`；`matrix_self_check` 非空计划才能 `add-lead`，且 `campaign_id` 必须真实存在 | 无需操作（汇报一行即可） |
| **机会否决 / D 级高门槛场景（方向刹车）** | 四问①或②为低；或命中场景 `tier="D"` | 技能不产出矩阵/不建档（如用户坚持，工具层允许 D 场景在机会分析通过后建档） | 看门槛说明与替代场景；明确要求继续才开搜 |
| **评分 hold（不打断搜索）** | `needs_manual_review`（unknown/疑似同行/高认证未批）或 C 档 `nurture` | 留在 `待筛选`，写今天到期的具体复核任务，`crm today` 必列出；`crm status` 拒绝从 `待筛选` 直跳 `已发送` | 补证重评 / 高认证 `approve-hold` / C 档人工决定开发 |
| **人工确认点②（开发信审核）** | S5 草稿完成后 | `submit-review` 拦 `lint` 失败、无官网概况、联系人 `contact_id` 不符、邮箱不可发/超 90 天/suppression/30 天同正文；`status --to 已发送` 拦缺批准凭据或哈希变化 | 逐封确认（或提修改）→ 批准后 Agent 记 `approve-email` → 用户手动发送 |
| **人工确认点③（报价拍板）** | 正向询价/资料回复后 | `log-reply` 停原序列转 `已回复`；无金额不能直接转 `报价中`（`quote_decision_required`）；`decide-quote` 要求正数报价金额并记 `quoted` | 用户定价格/账期/MOQ/交期并确认发出报价 |

## 四、五条执行路径

| 路径 | 触发指令 | 执行链 |
|---|---|---|
| A 完整获客 | 「我卖 X，开发 Y 地区的 Z」 | S1 自检 → S2 → S3 → S4(A/B) → S5 → ② → S6；客户回复后分流进 ③ |
| B 增量补搜 | 「已有计划再补 20 家 / 换这组词搜」 | 读已有 campaign（确认 `matrix_self_check`）→ S2 → S3 合并入同 `campaign_id`；若修改矩阵本身则重跑 S1 lint + 同 ID `add-campaign` |
| C 评估/复核补跑 | 「把待筛选和待复核的处理一下」 | 先跑 `crm today` 或本地筛选 `status=待筛选`：未评估的跑 S3；`needs_manual_review` 带官网列给用户或补证重评；C 档只列给用户决定，不自动挖联系人 |
| D 跟进日 | 「今天跟进谁」/ 每日定时 | `crm today --compact` → 按 `status` 与 `send_ready` 排表（发信类先看 `send_ready`）→ 用户确认后写/审对应跟进 → 用户手动发 → `crm status` 推进；客户回复随时先 `log-reply` |
| E 周复盘 | 「这周数据怎么样」 | `crm review [--campaign]` → 漏斗/回复率/废弃词/超期 A 档（带官网）→ 按需 `taxonomy-curator` 提案（不自动合并） |

## 五、异常路径（对应工具错误码）

| 情况 / 工具错误码 | 处理办法 |
|---|---|
| 缺 `product_sold` / `region_target` | 一次问全，不猜 |
| `kb resolve` / `kb pack` 无命中 | 换英文具体产品词再试 `kb pack`；仍无则走 `new_draft`（挂最近 L2/L1、标 `origin="new_draft"`、notes 注明待 curator 评审） |
| `keyword_matrix_invalid` / `lint matrix` 非 0 | 按返回 `issues`（含 `no` 组号与具体码，如 `negative_field_not_in_query`、`expected_yield_missing_or_invalid`、`placeholder_term_in_query`）改对应组，重跑至 `ok:true` 才建档 |
| `campaign_not_found` / `campaign_matrix_not_checked` | `add-lead` 拒绝。先跑 `crm add-campaign` 自检建档拿到真实计划，禁止手写假计划号绕过 |
| `schema_validation_failed` / `missing_required` | 整批原子回滚未写入；按 `issues` 或 `fields` 修 JSON 后整批重跑（无半截脏数据） |
| `invalid_score_input` | 子分给整数（0..满分）或 `"unknown"`，`competitor` 给 `not_competitor/suspected/competitor` 三态字符串，修正后重跑 `apply-evaluations` |
| `email_brief_incomplete_for_ab` | 候选原评分达 A/B 但缺 `email_brief` 6 字段：补真实 `hook_source_url` 与 6 字段，或把无证据维度标 `unknown` 先留人工复核，不编造 |
| `review_gate_blocked` / `send_gate_blocked` | 看返回 `readiness/issues`：改稿重跑 `submit-review`；邮箱不可发/超 90 天用 `update-contact` 复核或 `add-contact` 备选；缺批准跑 `approve-email`；改稿后哈希不匹配必须重新审核批准 |
| 官网打不开 / 页面 403 | 记录 `pages_unreachable`，用 LinkedIn/目录/展会公开页补充证据；相关维度查不到写 `unknown`（进复核队列，不硬判 0 分也不编造） |
| `needs_manual_review` 积压 | 在 `crm today` 里显示为「人工复核/补证」或「C档人工复核」。带公司名+官网+原因一次性给用户看，不用反复打断，攒一批集中问 |
| 找不到联系人 | 留 `已评估-入围`，`update-lead` 记 `notes`（未找到公开联系人），不放弃、不编造推测邮箱进发送 |
| 退信 / 拒绝 / 退订 | 立即 `crm log-reply --type bounce` 或 `unsubscribe`；禁止只记 notes 继续发后续序列 |
| 没有搜索/浏览器能力 | S2 停止，请用户提供搜索结果/展会名单，绝不凭记忆造公司 |
| 旧版数据报错 `schema_validation_failed` | 先 `crm migrate` 预检，确认 `ready_to_apply:true` 后 `crm migrate --apply`（自动备份） |

## 六、每日 / 每周 / 每月节奏（均需用户同意后创建定时任务）

- **每日**（只读清单）：`crm today --compact` → 输出 D 路径清单（公司+官网+动作+`send_ready`）。定时任务绝不发邮件、不自动推进 `已发送`、不自动提交报价。
- **每周**：`crm review` → 漏斗（曾到达口径）、`sent_to_replied`、`wasted_keywords`、`overdue_a_details` → 建议下周场景与补证动作；补丁只走提案给用户批准。
- **每月**：`taxonomy-curator` 审批合并当月 `approved` 补丁（工具自动备份 knowledge），跑 `kb pack`/`kb scenario --short`/`kb terms` 轻量回归，并提交 git 版本分支。

## 七、平台适配入口

本流程平台无关：共享技能只声明「需要什么能力」，工具名统一查 `workflows/capability_map.md`；各平台适配文件只写工具签名、安装命令与本平台特有的坑。统一安装器 `install.py`（在包根目录运行）负责把技能（含工作流总控）装进各 Agent 并替换 `{{PACK_ROOT}}`：

| 平台 | 适配文件 | `--target` |
|---|---|---|
| WorkBuddy | `workflows/adapters/workbuddy.md` | `workbuddy`（旧目录 `workbuddy-legacy`） |
| Hermes Agent | `workflows/adapters/hermes.md` + `hermes/yongsheng-leadgen/` | `hermes` |
| Claude Code | `workflows/adapters/coding_agents.md` | `claude` |
| Codex / 通用 Agent Skills | `workflows/adapters/coding_agents.md` | `agents`（`~/.agents/skills`） |
| ZCode | `workflows/adapters/coding_agents.md` | `zcode` |
| Kimi Code | `workflows/adapters/coding_agents.md` | `kimicode` |
| DeepSeek Harness | `workflows/adapters/deepseek_harness.md` + `workflows/harness_workflow.py` | `dsh`（技能）、`workflows/harness_workflow.py`（编排） |
| 其他 Agent / 纯聊天 | `--target custom --dest <目录>`；或 `--target prompt --out <文件>` 生成单文件引导提示 | `custom` / `prompt` |
