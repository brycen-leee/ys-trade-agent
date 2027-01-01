---
name: crm-keeper
description: CRM写入、状态机、回复分流、报价拍板与复盘导出（v3.1）。只走yslg.py crm命令，禁手改JSONL与xlsx。
agent_created: true
---

# CRM 与跟进复盘（crm-keeper v3.1）

> 包根 `{{PACK_ROOT}}`（install.py 安装时替换为真实绝对路径）；`$Y` = `python "{{PACK_ROOT}}/tools/yslg.py"`。`{{PACK_ROOT}}/data/` 下 JSONL 是唯一事实来源（文件锁 + 原子替换 + 内置 Schema 校验）。**禁止手工编辑 JSONL 或用 Python 脚本直写追加 JSONL**，禁止手改 xlsx。完整参数表按需 Read `references/commands.md`，状态迁移表按需读 `references/state_machine.md`。

## 1. 接管旧数据与历史域名（先跑这两步）
- **v3.0 旧数据迁移**：`$Y crm migrate`（只读预检，字节级不改文件）→ `ready_to_apply:true` 后 `$Y crm migrate --apply`（自动备份到 `data/backups/pre-v3.1-*/`，迁移后全部记录过 Schema 才原子写入；若失败会拒绝写入并列出残余错误）。单条旧记录经 `update/status` 也会自动规范化常见别名与格式。
- **历史域名去重**：本分支已预置 `data/dedupe_domains.txt`（历史 17 个域名）。新增历史名单用 `$Y crm import-historical <csv或txt>`（CSV 读 `domain` 列，txt 一行一个域名）。

## 2. 日常高频命令速查（详细参数见 `references/commands.md`）

| 用途 | 命令与硬约束 |
|---|---|
| 查重 | `$Y crm dedupe <域名/网址>` → `new / existing / historical / suppressed` |
| 计划建档 | `$Y crm add-campaign brief.json`（强制 `lint matrix`，自动写新 `matrix_self_check` 与 `status="进行中"`） |
| 线索入库 | `$Y crm add-lead <对象或数组.json>`（原子事务；**禁传 `lead_id`**，初始 `status` 只能 `待筛选`；`campaign_id` 必须真实已自检） |
| 改非保护字段 | `$Y crm update-lead <id> patch.json`（保护 `lead_id/domain/status/created_date`） |
| S3 评估入库 | `$Y crm apply-evaluations <对象或数组>`（算分+写回+流转原子完成；A/B 要 6 字段 `email_brief`；`needs_manual_review` 与 C 档 `nurture` 留 `待筛选` 并进今日复核队列） |
| 高认证放行 | 用户拍板后 `$Y crm approve-hold <id> cert_gate`（压最高 B） |
| 联系人写/改 | `$Y crm add-contact <对象或数组>`（幂等合并同邮箱、强制 `outreach_eligible`、唯一主联系人、A/B 主联系人可发自动进 `已挖联系人`）；`$Y crm update-contact <contact_id> patch.json`（改 `invalid`/邮箱/刷新 `checked_at`/`{"is_primary":true}` 切主） |
| 通用状态 | `$Y crm status <id> --to <状态> [--date YYYY-MM-DD] [--reason ...] [--until ...] [--amount 金额]`（同状态幂等；`--force` 必须配 `--reason`） |
| 补充事件 | `$Y crm log-event event.json`（自动分配唯一 `activity_id` 并校验 Schema） |

## 3. 确认点②③专用命令（少出错，优先用）

- **② 开发信审核**：草稿写好调 `$Y crm submit-review <id> --markdown`（可带草稿路径，默认读 `data/drafts/<id>.json`；原子校验并转 `信待审核`，直接输出规范五段确认卡文本含 `draft_hash`；批量查看用 `$Y crm review-cards <id1> <id2> --markdown`，需要 JSON 时去掉 `--markdown`）→ 原样展示给用户并停轮 → 用户批准文案后 `$Y crm approve-email <id>` → **用户手动发送后** `$Y crm status <id> --to 已发送`（工具核对草稿哈希+批准凭据+收件人可发；已处 `信待审核` 改稿重跑 `submit-review` 刷新即可）。
- **换联系人新线程**：`$Y crm reassign-contact <id> [--contact-id CID] --reason "原因"` → 切主联系人并回到 `已挖联系人` 开新线程（写 `new_thread:true` 流水，累计漏斗保留曾发送/回复里程碑）。
- **③ 报价拍板**：客户正向回复进 `已回复` 后，用户给报价要素写 `quote.json`（含正数 `quote_amount_usd` 及 `payment_terms` 等）→ `$Y crm decide-quote <id> quote.json`（记 `quoted` 活动并从 `已回复` 转 `报价中`；`--record-only` 只记不转）。无金额直接转 `报价中` 会被拒绝。
- **状态推进节点**：`已发送 → 跟进1/2/3` 仅在用户确认已发出后推进；跟进日期锚定本轮首封 `thread_first_sent_date` 的 +3/+7/+14，跟进3 后宽限 3 天再 `已放弃 --reason 无回复`。`暂停` 需 `--reason`、可选 `--until`，到期在 `today` 出现；恢复默认还原暂停前的下一动作与日期（且不会把恢复当新发邮件再跑一遍首封门禁）。

## 4. 回复与禁发（`crm log-reply`，收到消息第一步就调）

`$Y crm log-reply <id> --type <类型> [--summary "要点"] [--contact-id CID] [--date ...]`：
- `positive` / `info`（正面询价 / 索要资料）→ 写 `reply_type` 与 `reply_date`，停序列进 `已回复`（若用户忘了先把状态推进到已发送，工具自动带审计原因归位），随后走确认点③。
- `no_need`（暂无需求）→ `已放弃`（`其他`），不永久封邮箱。
- `unsubscribe` / `reject` / `negative`（拒绝/退订）→ `已放弃`（`明确拒绝`）+ **自动封该邮箱地址进 suppression**（不加 `--suppress-domain` 就不误伤同公司其他人）。拒绝/退订回复不计入漏斗销售询盘 `replied` 分子。
- `bounce`（退信）→ 原邮箱改 `invalid` 并加 suppression，自动切备选可发联系人为新主联系人并开 `已挖联系人` 新线程（无备选生成补挖联系人 `task_override`）。
- `auto`（自动回复）→ 只记 `replied` 活动（`auto_reply:true`），不改状态、不排乱日期。

禁发名单：`$Y crm suppress <值> [--reason ...] [--kind email|domain]`、`unsuppress <值>`、`suppressions [--all]`。`dedupe / add-lead / submit-review / approve-email / 已发送` 均强制检查 suppression。

## 5. 今日任务与漏斗（`today` / `review`）

- **`$Y crm today [--date ...] [--compact]`**：`--compact` 返回分组摘要（`by_action`/`by_status`/`overdue_count`）与精简任务（去掉重复的 `next_action` 长文本，队列大时显著省 token），排查细节再用完整模式。列出所有 `next_action_date <= 今天` 的非终态项（含新未评估 `待筛选`、`needs_manual_review` 复核、C 档培育复核、挖联系人、写信、审核、跟进、报价跟进）及 `pause_until` 到期的暂停项。每条带 `company, website, status, action, next_action, due, overdue, recipient, send_ready`。**`send_ready=false` 绝不把不可发邮箱塞进 `recipient`**（留空并把动作改为先补验证/切联系人）。
- **状态 `已放弃` 原因**：只收 7 个模板一致值 `邮箱失效 / 无回复 / 明确拒绝 / 无认证资质 / 价格不匹配 / 同行 / 其他`。
- **`$Y crm review [--campaign ID]`**：累计曾到达口径——曾成交/报价/有效回复/曾发首封/曾有联系人/曾入围分别统计（后来转 `已放弃` 的客户仍保留在 `sent` 与 `replied` 中并单列 `lost_after_reply`），保证回复率 `conversion_pct.sent_to_replied` 不会因客户流失而虚高或归零。`contacted` 兼容等于 `sent`，`contact_found` 为找到可用联系人数。`wasted_keywords` 已剥离 `@p页码` 聚合；`overdue_a_details` 带公司名与官网。

## 6. 导出 Excel（派生视图）

`$Y crm export-xlsx <输出.xlsx> [--campaign ID] [--template 模板.xlsx]`（需 `openpyxl`；默认使用包内 `templates/*.xlsx`，`--template` 可覆盖）。
- v3.1 用清值而非 `delete_rows` 保留模板数据验证与漏斗看板公式；按映射回填 `战役` 的 `segment_l3` 与自动计算的 `achieved_count/replied_count`；`--campaign` 同时过滤三表；中文枚举对齐模板下拉，未映射值留空并计入返回 `dropdown_warnings`。修改永远回 CRM 再重导。

## 红线
- 一切写库走 `yslg.py`；复盘汇报只给聚合与异常明细（带官网），不整表复述 `leads.jsonl`。
