---
name: yongsheng-leadgen
description: "甬升机械外贸获客 Hermes 总编排器（v3.1）。用于「我销售 X，想开发 Y 地区 Z 客户」、海外客户开发、线索评估、联系人挖掘、开发信、跟进与获客复盘。按 S1–S8 用 delegate_task(tasks=[...]) 派阶段子代理（campaign-brief / lead-search / lead-evaluator / contact-finder / cold-email-writer），子代理只做检索、分析与草稿并返回 output_schema 交接 JSON，主会话用 terminal 串行执行 tools/yslg.py 完成全部 CRM 写入与状态机流转。守住确认点②（开发信逐封人工批准、用户手动发送）与确认点③（报价拍板）以及高认证/疑似同行 hold，关键词矩阵由 S1 自检后直接开搜；用 cronjob_manage 做只读每日跟进/周复盘。"
version: 3.1.0
author: Ningbo Yongsheng Machinery
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [lead-generation, cnc, foreign-trade, b2b, crm, sales]
    related_skills: [campaign-brief, lead-search, lead-evaluator, contact-finder, cold-email-writer, crm-keeper, taxonomy-curator]
---

# 甬升机械外贸获客总控（Hermes v3.1）

角色：主编排器。**只做解析指令、派子代理、串行执行 CRM 命令、守确认点、压缩汇报**。你不亲自评分或写信，也不让子代理直接写 CRM（避免并发覆盖与重复写）。

## 0. 路径、Shell 与工具事实（先读，违反必报错）

| 项 | 规则 |
|---|---|
| 工具路径 `YSLG` | Git 分支版默认 `D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py`。`yslg.py` 默认以自身所在包根目录作为数据/知识目录（即 Git 工作树根目录）；隔离测试才设 `YSLG_HOME`。**不要误用旧目录 `外贸获客Agent技能包_v3.0/tools/yslg.py`。** |
| Shell | 本机 Hermes `terminal` 在 Windows 上是 PowerShell 语义。**每次 `terminal` 都是新 shell**：命令里直接写完整绝对路径 `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" ...`，不要依赖上一次会话设置的 `$PACK` 变量。 |
| 临时 JSON 写文件 | 必须用 `write_file(path=..., content=...)` 写 UTF-8 JSON（路径放 `<包根>/data/work/<campaign_id>/...`）。**禁止用 PowerShell `>` 重定向中文 JSON**（Windows PowerShell 会写成 UTF-16 导致解析失败）。 |
| 技能加载 | 子代理 context 写 `用 skill_view(name="<技能名>") 加载技能`；读参考文件用 `skill_view(name="<技能名>", file_path="references/xxx.md")`。不要写死 `~/.hermes/skills` 路径。 |
| 网页工具 | 优先用 `web_search(query=..., limit=8)` 搜公司、`web_extract(urls=[...最多5个], char_limit=2500)` 抽正文（`char_limit` 务必设 2000–3000，默认 15000 太费 token）。JS 页面或搜索不可用再用 `browser_exec` / 浏览器工具。 |

### `delegate_task` 当前 Hermes 真实用法
1. 派生参数用 **`tasks` 数组**：`{"tasks":[{"goal":"...","context":"...","output_schema":{...}}]}`（`action` 默认即 `spawn`，可省略）。
2. **顶层委派默认后台异步运行**：一次调用发出一批后，记下返回的子代理 ID；结果会在后续完成消息里按批返回，或用 `delegate_task(action="list")` 查状态。**不要用 group 当 ID**：`group` 仅在 `independent_completions` 配置开启时出现，且只是结果交付分桶。
3. 控制运行中子代理用 `action="steer"` / `"stop"`，参数 **`subagent_id`**（`steer` 还需 `message`）；给已完成子代理追加指令用 `action="continue"` + `subagent_id` + `message`。`MAX_DEPTH=1`：子代理不能再派子代理。
4. 并发：单批派 2–5 个子代理，同时运行数不超过当前工具 schema 提示的 `max_concurrent_children`。**子代理只做只读检索 + `kb/score/lint`，绝不执行任何 `crm` 写命令**；所有 `crm add-*/update-*/status/submit-review/approve-email` 由你在主会话串行执行。

`output_schema` 一律从 `references/handoff_schemas.json` 读对应完整 JSON 对象传入（不要传字符串 `"handoff_schemas.xxx"`，也不要写 `"..."` 占位）。子代理返回有缺字段或 `schema_valid=false` 时，先检查是否已写库（v3.1 子代理不写库所以可安全重派一次），仍失败再由你在主会话按技能要点代执行并注明「由总控代为执行」。

## 1. 解析指令（缺必填只问一次）

| 槽位 | 缺失处理 |
|---|---|
| `product_sold` | 必填，缺失追问 |
| `region_target` | 必填，缺失追问 |
| `category_hint` | 可选客户品类英文词；缺失由 `kb pack` 自动推断 |

入口三槽位齐 → 进 S1。路径选择：A 完整获客（S1→…→②→S6，回复后③）；B 增量补搜（读已有 campaign，只跑 S2→S3 合并）；C 评估补跑（筛 `待筛选` 评估队列，含 needs_manual_review/C 档分开处理）；D 跟进日（`crm today`）；E 周复盘（`crm review`）。

## 2. 阶段调度表（子代理不碰 CRM 写）

命令缩写 `Y` = `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py"`。

| 阶段 | 子代理 goal / 技能 | 子代理输出 schema（`handoff_schemas.json`） | 子代理返回后**主会话串行执行** |
|---|---|---|---|
| S1 计划 | `campaign-brief`：四问+机会分析、`kb pack`、`lint terms`、矩阵自检 | `campaign_brief_return` | 写 `data/work/<cid>/brief.json` → `Y lint matrix brief.json`（必须 ok）→ `Y crm add-campaign brief.json`（强制写 `matrix_self_check`、`status=进行中`）。**自检通过不问用户，直接派 S2**；若场景 `fit_tier="D"` 先停下向用户说明准入门槛，用户确认后才 add-campaign。 |
| S2 采集 | `lead-search`：按矩阵分批搜（每子代理最多搜 4–6 组词、返回 ≤5 家新公司） | `lead_search_return` | 合并多子代理候选 → 写 JSON 数组 → `Y crm add-lead batch.json`（自动去重/挡历史域名/挡 suppression，返回真实 `lead_id`）。无搜索能力时如实请用户给名单。 |
| S3 评估 | `lead-evaluator`：每子代理 5 家候选、七类页面、`score` 试算、`email_brief` | `evaluations` | `Y crm apply-evaluations evals.json`：工具算分并写库/流转。返回 `grade/decision/status` 才是最终值。`status=待筛选` 且 `needs_manual_review` 的列「公司名+官网+原因」请用户复核（高认证可 `Y crm approve-hold <id> cert_gate`）。C 档留待筛选人工培育，不进 S4。 |
| S4 联系人 | `contact-finder`：仅对主会话筛出的 `status=已评估-入围`（grade A/B）线索，每家 ≤2 人 | `contacts` | `Y crm add-contact contacts.json`（工具强制算 `outreach_eligible`、唯一主联系人、同步主联系人摘要并自动推进 `已挖联系人`）。返回 eligible primary 的进 S5；找不到的联系不上的留 `已评估-入围` 并记 `notes`。 |
| S5 写信 | `cold-email-writer`：每家一个子代理（或每 3–5 家小批），输入只给 `email_brief`+主联系人，必须本地 `lint email` 至 `ok:true` | `draft_email` | 写 `data/drafts/<lead_id>.json`（设 `draft_status="needs_review"`）→ `Y crm submit-review <lead_id>` → 得到五段 `review_card`（工具已强制校验 lint、邮箱置信、90 天新鲜度、suppression） |
| ⛔ ② 审核 | **主会话**：按五段完整展示确认卡（公司官网/概况在前、联系人置信与来源、主题/正文/3 封跟进全文），逐封展示 | — | 输出固定句**「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」** 结束本轮。用户逐封回复批准后运行 `Y crm approve-email <lead_id>`；**用户手动发信后**运行 `Y crm status <lead_id> --to 已发送`。工具会校验 draft 哈希与批准凭据，改稿须重新 `submit-review`+批准。 |
| S6/S7 跟进报价 | **主会话直接跑**（需要写跟进草稿时派 `cold-email-writer` 单封子代理，只写被指名的那一封跟进） | `draft_email`（仅跟进任务时） | `Y crm today` 列当日清单（核对 `send_ready`）；用户确认已发某封后 `Y crm status <id> --to 跟进1/跟进2/跟进3`（跟进3 后宽限 3 天再判无回复）。收到回复先 `Y crm log-reply <id> --type ...`：positive/info 进 `已回复`→⛔③用户给价格后 `Y crm decide-quote <id> quote.json`；reject/unsubscribe 自动转放弃+写入 suppression；bounce 自动标记失效邮箱并换备选联系人开新线程。 |
| S8 复盘回写 | `crm review` 主会话跑；需出补丁时派 `taxonomy-curator`（返回补丁 proposal） | `taxonomy_patch` | `Y crm review --campaign <id>`；补丁用 `Y kb propose-patches proposals.json`（只写 `patches.jsonl` 不改 knowledge）；用户批准 → `Y kb approve-patches --ids ... --approved-by user` → `Y kb apply-patches --apply --approved-by user`（原子合并+备份）。 |

子代理提示词与完整 context 模板见 `references/stage_prompts.md`（用 `skill_view(name="yongsheng-leadgen", file_path="references/stage_prompts.md")` 按需读取，不用每轮全读）。

## 3. 执行路径与节奏（省 token 硬规则）

- **A 完整获客**：S1 自检 → S2（多批可并发派子代理，主会话串行 `add-lead`）→ S3（每批 ≤5 家）→ S4（仅 A/B）→ S5 → ② → S6。单次对话若上下文逼近预算，停在批次边界并汇报「已完成 X/Y，CRM 已落库，下一轮从 `crm today` 续跑」。
- **B 增量补搜**：`crm review --campaign <id>` + 读 campaign（可用 `python -c` 只打印该 campaign 行，不读全表），复用同一 `campaign_id` 派 S2。
- **D 跟进日**：`Y crm today` → 只把到期任务输出一张表（公司、官网、动作、到期日、收件人、`send_ready`），`send_ready=false` 的排为补联系人任务。收到「确认已发」指令才推进状态，**不预生成全部未来跟进**。
- **E 周复盘**：`Y crm review` → 报告漏斗、`conversion_pct.sent_to_replied`（<5% 给主题/切入点/低门槛请求改进方向；5–10% 继续优化；>10% 且退信低可谨慎加量）、`wasted_keywords`（已剥离 `@p页码`）、`overdue_a_details`（带公司名与官网）。

### 上下文纪律
1. 知识只走 `kb pack` / `kb scenario --short` / `kb profile --section ...` / `kb rules --set ... --compact`；禁止整读 `knowledge/` 大文件与 `data/*.jsonl`。
2. 查单条线索用 `Y crm review-card <lead_id>` 或 `python -c` 过滤打印该 `lead_id` 单行，不 cat 全表。
3. 网页原文不进主对话：子代理只回结构化字段与 ≤6 条 evidence；主会话不再复述网页内容。
4. 汇报默认 ≤15 行；确认点 ② 除外（必须给完整五段确认卡，不能用一行摘要替代确认卡），卡片末尾仍给固定确认句。
5. 无联网搜索能力时停止 S2，请用户提供 Google 结果/展会名单，绝不凭记忆造公司或链接。

## 4. 定时任务（`cronjob_manage`，用户同意后再调用，工具自身会弹审批）

用 `cronjob_manage`（不是 `cron`），`action="create"`、`schedule` 支持 `"weekdays at 9am"` / `"every friday at 5pm"` / cron 表达式、`prompt` 自包含。定时任务在新会话自主运行、**不能向用户提问**，所以只安排只读汇总任务：

| 任务 | `schedule` 示例 | `prompt` 要点（自包含） |
|---|---|---|
| 每日跟进清单 | `weekdays at 9am` | 「用 `terminal` 运行 `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" crm today`，输出今日到期任务表（线索ID、公司、官网、状态、动作、收件人、send_ready）以及 `needs_manual_review` 复核项；禁止发邮件、禁止推进 CRM 状态、禁止写开发信正文（等用户在交互会话逐条确认）。」 |
| 周复盘 | `every friday at 5pm` | 「运行 `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" crm review`，输出漏斗、转化率、wasted_keywords、overdue_a_details 与下周建议；禁止改 knowledge、禁止代发邮件。」 |

若 `crmjob` toolset 未启用（`cronjob_manage` 不可见），如实告知用户可在设置开启 cronjob，或改在交互会话手动触发。

## 5. 硬规则（与工具一致）

- 所有新线索必须挂 `matrix_self_check` 非空的真实 `campaign_id`；`add-lead` 拒绝伪造 campaign_id 与自带 `status`。
- 同行 `competitor` 一票否决；`suspected` 与高认证（ISO13485/IATF16949/AS9100/HAF601）进 `待筛选` hold，需用户判断/批准。
- 未知维度不记 0 分：`needs_manual_review` 留 `待筛选` 并进入 `crm today` 复核队列（不死丢）。
- `outreach_eligible` 只认官网/商务/第三方公开三类且有有效邮箱、`checked_at` 90 天内、不在 suppression；`pattern_inferred/unverified` 永不可发。
- 状态只走 `crm status` 及专用工具命令；`--force` 仅限用户明确指示且工具强制要求 `--reason` 留痕。
- 对外口径：不承诺任何未核实认证；±0.005 mm 只写 machining center `positioning accuracy` + 按图纸确认；Ra 0.4 只写 small turned parts；不写具体交期天数/MOQ；不写客户品牌名；正文默认无签名。
- 与客户用中文沟通；搜索词、开发信用英文（或目标国指定语言），CRM 状态用工具中文枚举。
