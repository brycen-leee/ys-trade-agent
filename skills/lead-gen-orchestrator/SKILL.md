---
name: lead-gen-orchestrator
description: 外贸B2B获客总编排（甬升v3.1）。触发：「我销售X，想开发Y地区Z客户」、获客计划、线索评估、开发信审核、CRM跟进与复盘。
agent_created: true
---

# 外贸获客总控（lead-gen-orchestrator v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。工具自动以自身所在包根目录为数据/知识根目录；`YSLG_HOME` 仅用于测试隔离。临时 JSON 用 Write 工具写 UTF-8（**禁止 PowerShell `>` 重定向中文 JSON**，会变 UTF-16）。

## 1. 核心分工（防并发覆盖与字段漂移）
- **所有 CRM 写命令只由你（主会话总控）串行执行**。子代理/子技能只做搜索、取证、分析、写草稿及只读 `kb / score / lint`，禁止运行任何 `crm add-* / update-* / status / submit-review / approve-*`。
- 子代理只返回结构化交接 JSON；工具返回的 `lead_id / grade / decision / status / outreach_eligible` 是唯一真相。
- **平台工具名一律查 `{{PACK_ROOT}}/workflows/capability_map.md`**（本技能不绑定任何平台）。有子代理能力时把阶段隔离给子代理（每批 2–3 个并行），子任务提示必须自包含：
  ① 先读绝对路径 `{{PACK_ROOT}}/skills/<阶段名>/SKILL.md`（未安装到技能目录也能读）；
  ② 给出包根 `{{PACK_ROOT}}` + 输入 JSON（S2 给 2–4 组词，S3 给 ≤5 家候选，S5 只给 `email_brief`+主联系人）；
  ③ 要求「只返回指定 JSON、不写 CRM、不贴网页原文」。
  无子代理能力的主会话按顺序读对应 SKILL.md 执行；Hermes 用专用总控 `yongsheng-leadgen`（不装本技能）。
- 若路径仍含字面 `{{PACK_ROOT}}`（未经 install.py 安装），直接告知用户重装或提供包根路径。

## 2. 阶段与总控串行写命令

| 阶段 | 阶段产出（子代理返回） | 总控串行命令 |
|---|---|---|
| S1 `campaign-brief` | `{campaign_record, component_hypotheses, taxonomy_match, keyword_matrix}` | 写 `data/work/<cid>/brief.json` → `$Y lint matrix`（ok）→ `$Y crm add-campaign <file>`（自检通过不问用户直接进 S2） |
| S2 `lead-search` | 候选数组（**无 `lead_id`**） | 合并候选补 `campaign_id`、`main_business=one_liner` → `$Y crm add-lead <数组.json>`（批量原子写，用返回 `items` 回填 `lead_id`） |
| S3 `lead-evaluator` | `evaluations` 数组（`dims/competitor/email_brief`，无 `grade`） | `$Y crm apply-evaluations <file>`（算分+写回+状态流转一体，以返回 `results` 为准） |
| S4 `contact-finder` | `contacts` 数组（不含 `outreach_eligible`） | `$Y crm add-contact <数组.json>`（只喂 `status=已评估-入围` 的 A/B 线索；自动算可发、设主联系人并推进 `已挖联系人`） |
| S5 `cold-email-writer` | `draft_email`（已过 `lint email`） | 写 `data/drafts/<lead_id>.json`（加 `draft_status:"needs_review"`）→ `$Y crm submit-review <lead_id> --markdown`（返回规范五段确认卡原文） |
| ②→S6 | 用户审核结果 | 用户批准文案 → `$Y crm approve-email <id>`；**用户手动发后** → `$Y crm status <id> --to 已发送` |
| S6/S7 `crm-keeper` | 回复内容 / 报价要素 | `$Y crm today --compact`、`$Y crm log-reply <id> --type ...`、`$Y crm decide-quote <id> quote.json`、`$Y crm status` |
| S8 复盘 | `review` + 补丁提案 | `$Y crm review`；补丁走 `$Y kb propose-patches` → 用户批准后 `kb approve-patches` → `kb apply-patches --apply`（见 `taxonomy-curator`） |

## 3. 门槛、确认点与路径

- **仅两个人工硬停**：② 开发信逐封审核（用户批准 + 用户手动发送）、③ 报价拍板（价格/账期/MOQ/交期由用户定）。
- **S1 自动开搜条件**：机会四问 1/2 不低 **且** 场景 `tier != "D"` → `lint matrix` + `add-campaign` 后直接搜（汇报一行即可）。前两问为低 → 输出不建议开发理由，不建档。`tier="D"`（高认证暂不推荐）→ 说明门槛与售后/非安全级替代场景，用户明确坚持才继续。
- **S3 后的 hold（不打断搜索）**：`needs_manual_review`（维度 unknown / `suspected` / 高认证未批）和 C 档 `nurture` 自动留 `待筛选` 并设今日复核任务，会出现在 `crm today`。向用户汇报复核项**必须带公司名+官网+原因**，不得只给 `lead_id`：
  - 高认证用户拍板投入 → `$Y crm approve-hold <id> cert_gate`（压最高 B 放行）；疑似同行核实主营后重跑 `apply-evaluations` 改 `competitor`；缺证据补证后重评。
  - C 档不自动挖联系人（除非用户点名开发）。
- **邮箱准入**：`pattern_inferred/unverified/not_found/invalid` 不可发。`today` 中 `send_ready=false` 的任务先补验证或换联系人。

**五条路径**：
- **A 完整**：S1→S2→S3→S4→S5→②→S6（回复后 `log-reply` 分流进 ③）。
- **B 补搜**：沿用已有 `campaign_id`（确认 `matrix_self_check` 非空）跑 S2→S3。
- **C 补跑/续跑**：先跑 `$Y crm today --compact` 看分组摘要，按状态与 `send_ready` 处理到期项。
- **D 跟进日**：`$Y crm today --compact` 出清单 → 只生成用户点名的跟进草稿 → 用户确认已发才 `crm status --to 跟进1/2/3`（+3/+7/+14 按本轮首封日锚定；跟进3 后再宽限 3 天才判无回复放弃）。
- **E 周复盘**：`$Y crm review [--campaign ID]`（漏斗为曾到达累计口径）；回复率 `sent_to_replied`<5% 给标题/切入点/请求改进方向，5–10% 继续优化，>10% 且低退信再扩量。补丁只提案给用户批准。

**收到回复/退信立即 `crm log-reply`**：`positive`/`info` 进 `已回复` 停序列；`no_need` 放弃（其他）；`unsubscribe`/`reject` 放弃（明确拒绝）并自动封该邮箱 suppression；`bounce` 标记失效并自动切备选联系人开新线程（无备选生成补挖任务）；`auto` 只记日志不打乱跟进。换联系人重开发用 `$Y crm reassign-contact <id> --reason ...`。

## 4. 确认点②五段展示（必须完整，末尾硬停）

用 `$Y crm submit-review <id> --markdown` 返回的五段卡原文展示（批量重看用 `$Y crm review-cards <id1> <id2> --markdown`；不要自己拼格式），**不得只贴正文或只给 ID**：
1. **公司**：名称、**官网**、国家、**概况**、客户类型、来源渠道/搜索词/首见链接、`scenario.code`；
2. **评估**：档位/分数、`their_product`、`part_hypothesis`、`buying_context`、零件机会、`hook`+链接、≤3 条证据链接；
3. **联系人**：姓名、职位、邮箱、`confidence`（「第三方公开」需注明非官网直证）、`checked_at`、来源链接、电话/LinkedIn（如有）；
4. **邮件**：语言、主标题+2 备选、**`body` 全文**（默认无签名，客户端自动追加）、词数与 `lint.ok`；
5. **跟进**：Day 3 / 7 / 14 正文全文。

末尾固定句并**结束本轮**（不代批、不代发、不预写下一步）：
「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」
改稿后必须重跑 `submit-review` 再批准（草稿哈希变了旧批准自动失效）。

## 5. Token 纪律
- 知识只用 `kb pack`（S1 一次拿全）、`kb scenario --short`、`kb profile --section proofs`、`kb rules --set ... --compact`；禁止整读 `knowledge/` 大文件与 `data/*.jsonl`。
- 搜索条数限 6–8；网页抽取限长（每页 ≤2500 字符，或 prompt 限定只提字段 ≤250 字；工具名见 capability_map）。查进度用 `crm today --compact / crm review`，查单家用 `crm review-card <id> --markdown`。
- 汇报默认 ≤15 行（②确认卡除外）：`【阶段】…｜【计划】…｜【结果】…｜【问题】…｜【下一步】…｜【需要你】…`。
