# 获客主流程（Workflow · 平台无关版）

> 这是**流程说明**，不是引擎配置。执行细节在各 Skill；本文件定义阶段顺序、输入输出、确认点与异常路径。
> 所有命令在技能包根目录（`$PACK`，可用环境变量 `YSLG_HOME` 指定）下执行：`python tools/yslg.py …`。

## 一、流程图

```
用户：我卖 {product_sold}，想开发 {region_target} 的 {category_hint?}
   │
   ▼
[S1 campaign-brief] ── kb resolve / kb scenario / kb terms / lint terms / lint matrix ──► 关键词矩阵 + campaign_record
   │
   ▼
 ✅ S1 自检门（不打断用户）：lint matrix ok → crm add-campaign（自动写 matrix_self_check、status=进行中）
   │
   ▼
[S2 lead-search] ── 每组词搜索 → 5 家一批 → crm dedupe → crm add-lead ──► candidates（待筛选）
   │
   ▼
[S3 lead-evaluator] ── 七类页面取证 → 同行三态 → 五维子分 → score → update-lead / status ──► evaluated_leads
   │        └─ 确认同行 → 已评估-剔除；unknown → needs_manual_review（留在待筛选）
   ▼
[S4 contact-finder] ── 官网+领英 → 五级置信 → crm add-contact（自动推进 已挖联系人）──► contacts
   │
   ▼
[S5 cold-email-writer] ── email_brief + 主联系人 + guardrails → lint email → 草稿（needs_review；签名默认留空）
   │
   ▼
 ⛔ 确认点 ②：crm review-card 确认卡（官网/概况 + S1–S4 依据 + 联系人 + 草稿）→ 逐封人工审核 → 用户手动发送 → crm status --to 已发送
   │
   ▼
[S6/S7 crm-keeper] ── crm today → 用户确认发出跟进 → crm status 推进 ──► 已回复 → 报价中 → 已成交
   │                                                    │
   │                                                    └─ ⛔ 确认点 ③：报价拍板（价格/账期/MOQ）
   ▼
[S8 复盘] crm review → taxonomy-curator 补丁（月度经批准合并 knowledge）
```

## 二、阶段契约

| 阶段 | 技能 | 输入 | 输出（唯一交接物） | 写入命令 | 预算 |
|---|---|---|---|---|---|
| S1 | campaign-brief | 三槽位指令 | `campaign_record` + `component_hypotheses` + `taxonomy_match` + `keyword_matrix` | `lint matrix` ok → `crm add-campaign`（拒绝未过矩阵；自动写 `matrix_self_check`、`status=进行中`） | ≤2.5K |
| S2 | lead-search | S1 自检建档的 `keyword_matrix`（`matrix_self_check` 非空） | `candidates`（每条 10 字段） | `crm dedupe` → `crm add-lead` | ≤3K/批(5家) |
| S3 | lead-evaluator | `candidates` 每批 5 家 | `evaluated_leads`（`score_components`、`grade`、`decision`、`email_brief`） | `score` → `crm update-lead` → `crm status` | ≤2K/批 |
| S4 | contact-finder | A/B 档线索 | `contacts`（五级置信 + `outreach_eligible`） | `crm add-contact` | ≤1.5K/家 |
| S5 | cold-email-writer | `email_brief` + 主联系人 | `draft_email`（subject、alt_subjects×2、body（默认无签名）、followups +3/+7/+14）+ `review_card` | `lint email` → 暂存 `data/drafts/<lead_id>.json` → `crm review-card`（确认点②展示） | ≤1K/封（确认卡另 ≈3KB 仅展示） |
| S6 | crm-keeper | 草稿 + 用户审核/发送确认 | `crm_updated` | `crm status … --to 信待审核/已发送/…` | ≤0.5K |
| S7 | crm-keeper + 用户 | 回复事件 | `reply_handled`、`quote_decision` | `crm status … --to 已回复/报价中/已成交`；`crm update-lead` 写报价金额 | ≤1K |
| S8 | crm-keeper、taxonomy-curator | 本轮漏斗 | `review_report`、`taxonomy_patch` | `crm review`；补丁追加 `data/patches.jsonl` | ≤2K |

## 三、确认点：一个自检门 + 两个人工硬停

**S1 自检门（不打断用户，Agent 自行把关）**：关键词矩阵 8–12 组 → `lint matrix brief.json` 必须 `ok:true` → `crm add-campaign brief.json` 内置同一套校验，不过直接拒绝；通过自动写 `matrix_self_check` 时间戳与 `status=进行中` → 直接进 S2。`matrix_self_check` 为空的计划，`crm add-lead` 拒绝入库线索。汇报只用一行说明自检已通过，无需用户回复；用户主动要求看词时再展示矩阵。

**人工确认点（硬停，不可跳过）**：

| 确认点 | 位置 | 前置条件（不满足不得继续） | 输出固定句 |
|---|---|---|---|
| ② 开发信审核 | S5 → S6 之间 | 每封 `lint email` 返回 `ok:true`；`outreach_eligible=true`；已用 `crm review-card` 生成确认卡并展示**公司官网/概况 + S1–S4 依据 + 联系人 + 主题/正文/跟进**；`body` 默认无签名；用户逐封确认；**由用户手动发送** | 「请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。」 |
| ③ 报价拍板 | S7 客户回复后 | 价格/账期/MOQ/交期由用户决定，Agent 不报价 | 同上 |

## 四、五条执行路径

| 路径 | 触发 | 走哪些阶段 |
|---|---|---|
| A 完整获客计划 | 新指令「我卖 X，开发 Y 地区」 | S1（矩阵自检建档）→ S2 → S3 → S4 → S5 → ② → S6 |
| B 增量搜索 | 已有计划，换新词补线索 | 读已有 campaign → S2 → S3 → 合并，不新建计划号 |
| C 评估补跑 | 筛 `status=待筛选` 的线索 | S3 → S4（→ S5） |
| D 跟进日 | 「今天跟进谁」/ 定时触发 | `crm today` → 用户逐条确认 → S5 写跟进 → 用户发 → `crm status` |
| E 周复盘 | 「这周数据怎么样」 | `crm review` → （可选）`taxonomy-curator` 补丁 |

## 五、异常路径

| 情况 | 处理 |
|---|---|
| 用户指令缺产品/地区 | S1 必须追问；缺 `category_hint` 用 `kb resolve` 推断 |
| `kb resolve` 无命中 | 用 `kb rules --set search` 的通用关键词类生成，并在 `campaign_record.notes` 标「框架未覆盖，待 taxonomy-curator 评审」 |
| 矩阵未过 `lint matrix` / `keyword_matrix_invalid` | S1 按 `issues` 改写后重跑；不建档、不搜索 |
| 某组词同行占比高 / 零结果 | S2 记录该词无效 → S8 写 `update_search_template` / `deprecate_keyword` 补丁 |
| 线索信息不足（unknown） | `score` 返回 `needs_manual_review` → 留 `待筛选`，不硬打分、不推进 |
| 官网打不开 | 用领英/目录评估，`pages_unreachable` 记录，`evidence` 注明信息源有限 |
| 确认卡缺官网或公司概况 | 回 S2/S3 补 `website` / `main_business` 后再出卡；不得只贴邮件正文或只给 `lead_id` |
| 找不到联系人 | 线索留 `已评估-入围`，`notes` 记「未找到联系人」，转人工；不放弃线索 |
| 邮箱 `pattern_inferred`/`unverified` | 只出草稿 `blocked_email_unverified`，不进发送清单 |
| 跟进 3 封无回复 | `crm status --to 已放弃 --reason 无回复` |
| 客户回复 | 立即停序列，S7 走确认点 ③ |
| 没有搜索/浏览器能力 | 如实说明，请用户提供搜索结果或名单；不凭记忆生成公司 |

## 六、每日/每周节奏（可选定时任务）

- 每日：`crm today` → 生成 D 路径清单（发首封 / 发跟进1–3 / 超期提醒）。发送动作始终由用户完成。
- 每周：`crm review --campaign <ID>` → 漏斗、转化率、`wasted_keywords`、`overdue_a_leads` → 建议下周主攻场景/发送量/补证清单。
- 每月：`taxonomy-curator` 月度升版（用户批准补丁后合并 knowledge，版本号如 `v3.0 → v3.1`）。

## 七、平台适配

| 平台 | 适配器 | 要点 |
|---|---|---|
| WorkBuddy | `workflows/adapters/workbuddy.md` | 技能装到 `~/.workbuddy/skills/`；原生技能触发 + 自动化任务做每日/每周节奏 |
| Hermes Agent | `workflows/adapters/hermes.md` | 总控技能 `hermes/yongsheng-leadgen/`；`delegate_task` 做阶段子代理；`cron` 做每日跟进 |
| DeepSeek Harness | `workflows/adapters/deepseek_harness.md` | Workflow 编排脚本按阶段起子 Agent，共享交接 JSON 与同一 `tools/yslg.py` |
