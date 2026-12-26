---
name: crm-keeper
description: 维护获客 CRM（jsonl 为唯一事实来源，xlsx 为导出视图）：按域名去重、写入线索/联系人/计划记录，驱动 14 状态状态机（只正向流转，转已放弃必填原因），生成今日跟进任务、周复盘漏斗与模板 Excel。当用户说「记到 CRM」「更新线索状态」「今天跟进谁」「这周数据怎么样」「去重」「导出表格」时使用。只通过 yslg.py crm 命令写入，不手改 jsonl/xlsx。
---

# CRM 与跟进（crm-keeper v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

让线索库成为唯一事实来源：任何 Agent、任何人接手都能从 `status` 继续。**写入只走 `tools/yslg.py crm ...`**，不手改文件；xlsx 只是视图。

## 输入

| 字段 | 来源 | 说明 |
|---|---|---|
| `candidates` / `evaluated_leads` | lead-search / lead-evaluator | 入库、更新评估字段 |
| `contacts` | contact-finder | 写入联系人并自动同步主联系人摘要 |
| `draft_email` / 发送确认 / 回复事件 | cold-email-writer / 用户 | 推进状态 |
| 历史域名清单 | `data/dedupe_domains.txt`（可选，一行一个） | 已开发域名，去重 |

## 存储（`$PACK/data/`，`YSLG_HOME` 可改）

| 文件 | 一行代表 | 主键 | 写入命令 |
|---|---|---|---|
| `leads.jsonl` | 一家公司（模板口径 48 列字段） | `lead_id`（`LEAD-YYYYMMDD-NNN`） | `crm add-lead` / `crm update-lead` / `crm status` |
| `contacts.jsonl` | 一个人（16 列） | `contact_id`（`LEAD-…-C1`） | `crm add-contact` |
| `activities.jsonl` | 一次动作 | `activity_id` | `crm status` 自动追加；发送/回复事件可由总控补充 |
| `campaigns.jsonl` | 一个获客计划 | `campaign_id` | `crm add-campaign`（强制校验 `keyword_matrix`，自动写 `matrix_self_check`） |
| `dedupe_domains.txt` | 历史已开发域名 | 域名 | 用户提供，只追加 |

字段口径见 `references/data_model.md`；模板列的映射见 `schemas/template_to_v3_mapping.json`。

## 写入命令（在 `$PACK` 下执行）

### 去重（入库前必跑）

```bash
python tools/yslg.py crm dedupe acmewheel.com
# {"domain":"acmewheel.com","status":"new"} | existing (带 lead_id) | historical
```
`existing` / `historical` → 不再建档；`historical` 确需建档才加 `--allow-historical`。

### 新增线索（lead-search 每批 5 家）

```bash
python tools/yslg.py crm add-lead batch.json
# {"saved":"lead","lead_id":"LEAD-20261220-001","domain":"acmewheel.com","status":"待筛选"}
```
必填：`campaign_id`、`company_name`、`country`、`source_channel`、`query_used`、`lead_source_url`、`evidence`；`domain` 或 `website` 至少一项。工具自动补 `lead_id`、`created_date`、`status=待筛选`、`dedup_status=唯一`、`owner`。

### 更新评估字段（lead-evaluator / 联系人阶段）

```bash
python tools/yslg.py crm update-lead LEAD-20261220-001 eval.json
```
- 只能改非保护字段；`lead_id`/`domain`/`status` 受保护（`status` 走 `crm status`）。
- 传完整对象会整体覆盖该 key：数组（`evidence`）要传合并后的完整列表。

### 写入联系人

```bash
python tools/yslg.py crm add-contact contact.json
```
- 自动生成 `contact_id`；首个联系人为 `is_primary=true`；同步线索的 `contact_name/contact_title/contact_email/contact_email_status`。
- 若线索为 `已评估-入围` 且 `outreach_eligible=true` → 自动推进到 `已挖联系人`，`next_action=发首封开发信`、`next_action_date=今天`。

### 状态流转（唯一合法入口）

```bash
python tools/yslg.py crm status LEAD-20261220-001 --to 已发送
python tools/yslg.py crm status LEAD-20261220-001 --to 跟进1
python tools/yslg.py crm status LEAD-20261220-001 --to 已回复 --next-action "整理需求，确认点③报价" --next-date 2026-12-22
python tools/yslg.py crm status LEAD-20261220-001 --to 已放弃 --reason 无回复
python tools/yslg.py crm status LEAD-20261220-001 --to 暂停 --reason "等客户新项目立项" --until 2027-03-01
```
- 只允许 `references/state_machine.md` 迁移表内的正向流转；非法流转工具返回 `illegal_transition`（**不要用 `--force` 绕过**，除非用户明确要求）。
- 转「已放弃」必填 `--reason`（`无回复/同行/无需求/明确拒绝/价格不匹配/无认证资质/联系不上/邮箱失效/其他`）；转「暂停」必填 `--reason`，可选 `--until`。
- 工具自动写 `activities.jsonl` 一条 `status_changed`，并按新状态设置 `next_action` 与 `next_action_date`（如 `已发送` → 自动 +3 天跟进1），可用 `--next-action` / `--next-date` 覆盖。
- `--date` 用于补录历史日期；`--operator` 记录操作者（默认 `agent`，用户操作填 `user`）。

## 今日任务（每天开工）

```bash
python tools/yslg.py crm today
# {"date":"...","count":n,"tasks":[{"lead_id","company","country","status","action","due","overdue","recipient"}]}
```
- 到期（`next_action_date <= 今天`）按状态给动作：`已评估-入围`→挖联系人；`已挖联系人`→发首封；`信待审核`→审核开发信并发送（确认点②）；`已发送`→发跟进1；`跟进1`→发跟进2；`跟进2`→发跟进3；`跟进3`→收尾（无回复则放弃）；`已回复`→推进报价（确认点③）；`报价中`→跟进报价结果。
- 已过 `due` 的任务仍会列出，`overdue:true`；其他有日期但无对应动作的过期线索显示「超期未跟进」；终态（已成交/已放弃）与 `暂停` 不出现。
- 输出每行一条：线索ID | 公司 | 国家 | 状态 | 今日动作 | 到期日 | 收件人；不展开线索详情。
- 跟进日：首封 +3 天 → 跟进1；跟进1 +4 天 → 跟进2（首封 +7 天）；跟进2 +7 天 → 跟进3（首封 +14 天）；跟进3 后无回复 → 已放弃-无回复。

## 周复盘

```bash
python tools/yslg.py crm review --campaign CAM-US-HUB-02
```
返回：`funnel`（candidates / qualified / contacted / sent / replied / quoted / won / excluded / lost）、`conversion_pct`（cand_to_qualified / qualified_to_contacted / contacted_to_sent / sent_to_replied）、`wasted_keywords`（≥3 条线索且 0 入围的 `query_used`，最多 10 个）、`overdue_a_leads`（A 档且下一动作已过期）、`keywords_total`。
- 回复率（`sent_to_replied`）<5% → 给发展信改进方向（主题/切入点/请求门槛）；5–10% → 继续优化；>10% → 可放大发送量。
- `wasted_keywords` → 交 taxonomy-curator 出 `deprecate_keyword` / `update_search_template` 补丁。

## 导出 Excel（按原模板，派生文件）

```bash
python tools/yslg.py crm export-xlsx "D:/CNC_Foreign_Trade/线索导出_20261220.xlsx" --campaign CAM-US-HUB-02
# {"exported":"...","leads":31,"contacts":28,"campaigns":1}
```
- 以 `D:/CNC_Foreign_Trade/【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx` 为模板（`--template` 可改），清空并重写 `线索库`、`联系人`、`战役` 三个数据表（第 3 行起）；`使用说明/字段字典/选项/漏斗看板` 保留。
- 依赖 `openpyxl`（`pip install openpyxl`，仅导出需要）。
- **只读不手改 xlsx**：任何修改走 jsonl 再重新导出。

## 输出（`crm_updated`，≤0.5K）

```json
{"crm_updated":[{"lead_id":"LEAD-20261220-001","change":"status","old":"已挖联系人","new":"信待审核"}],
 "todays_tasks":[{"lead_id":"LEAD-20261220-001","company":"Acme Wheel Works","action":"发首封","recipient":"john@acmewheel.com"}]}
```
只输出变更行；不重述整张表。

## 质量红线

- 不手改 `data/*.jsonl` 与 xlsx；一切写入经 `yslg.py crm`。
- 没有 `evidence` + `lead_source_url` 的线索不入库。
- 历史记录只改状态，不删除。
- 状态只正向；回退/跳级视为错误，除非用户明确指示并记录原因。
- 号重复/去重不一致 → 以 `crm dedupe` 与 `add-lead` 的报错为准，不覆盖已有档案。
- 复盘只报聚合数字与异常项，不逐条复述线索。

## 失败处理

| 情况 | 处理 |
|---|---|
| `duplicate_domain` | 读已存在 `lead_id`，改为 `crm update-lead` 合并新证据 |
| `historical_duplicate` | 默认不再开发；用户确认才 `--allow-historical` |
| `missing_required` | 缺字段回上游补齐（`evidence` 等不得留空），不塞占位值 |
| `keyword_matrix_invalid` | `crm add-campaign` 拒绝建档：按 `matrix_check.issues` 回 S1 改矩阵（未过 `lint matrix` 不得建档） |
| `campaign_matrix_not_checked` | `crm add-lead` 拒绝入库：该计划 `matrix_self_check` 为空，先 `crm add-campaign` 完成矩阵自检 |
| `illegal_transition` | 说明当前状态与允许目标，按迁移表走缺失的中间步（如 `信待审核 → 已发送` 需用户确认已发） |
| `lost_reason_required` / `pause_reason_required` | 向用户确认原因，从枚举取 |
| `openpyxl_missing` | `pip install openpyxl` 后重试导出 |
| 写入中断/文件被占用 | 报告失败的命令与线索ID，不重复追加；先 `crm dedupe` 检查是否已写入 |
| 用户说「继续上次」 | 跑 `crm today` + 读最近 `activities.jsonl` 尾部，说明从哪条线索哪个阶段继续 |
