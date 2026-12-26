# DeepSeek Harness 适配器

> DeepSeek Harness 具备 Skill 目录发现/按需加载 + Workflow 编排脚本（可启动子 Agent）。本页给出与本包对接的最小结构：**共享同一份 `skills/`、`knowledge/`、`schemas/`、`tools/yslg.py`，只在执行层写一个 Workflow 脚本串阶段。**

## 一、安装

```bash
# 把 8 个技能目录放进 Harness 的 Skill 发现目录（按 Harness 版本配置的 skills 路径）
cp -r "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/skills/"* <harness_skills_dir>/
# 知识/工具保持在包目录；用环境变量或绝对路径定位
export YSLG_HOME="D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0"
```

## 二、Workflow 脚本骨架（伪代码，按 Harness 的 workflow API 命名替换）

```python
PACK = "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0"
YSLG = f"{PACK}/tools/yslg.py"

def run(cmd):                      # 子 Agent 内用 bash 执行，返回压缩 JSON
    return bash(f'python "{YSLG}" {cmd}')

# ---- S1：一个子 Agent，只拿三槽位，返回 campaign_record + keyword_matrix
s1 = spawn(agent="campaign-brief",
           input={"product_sold": P, "region_target": R, "category_hint": H},
           schema="schemas/campaign_brief.v3.schema.json",
           budget_tokens=2500)
# S1 自检门（无人工停顿）：矩阵不过 lint matrix 不建档、不搜索
assert json.loads(run("lint matrix brief.json"))["ok"]
run("crm add-campaign brief.json")          # 内置校验，自动写 matrix_self_check、status=进行中

# ---- S2：每批 5 家；可按地区/关键词并行多个子 Agent
for batch in chunks(run_keywords(s1["keyword_matrix"]), 5):
    s2 = spawn(agent="lead-search", input={"keywords": batch, "region": R},
               schema="lead_list", budget_tokens=3000)
    # 子 Agent 内已执行 crm dedupe / crm add-lead

# ---- S3：5 家一批评估；结果以 score 工具输出为准
for batch in chunks(open_leads(status="待筛选"), 5):
    s3 = spawn(agent="lead-evaluator", input={"leads": batch},
               schema="eval_list", budget_tokens=2000)

# ---- S4：仅 A/B 档
s4 = spawn(agent="contact-finder", input={"leads": grade_ab()},
           schema="schemas/contact.v3.schema.json", budget_tokens=1500)

# ---- S5：只传 email_brief + 主联系人；返回前必须 lint email ok；body 默认无签名块
s5 = spawn(agent="cold-email-writer",
           input={"email_brief": brief, "contact": primary_contact},
           budget_tokens=1000)
assert s5["lint"]["ok"]
card = json.loads(run(f'crm review-card {lead_id} draft.json'))   # 确认卡：官网/概况+S1–S4依据+联系人+草稿
assert card["company"].get("website") and card["company"].get("overview")

# ---- ⛔ 确认点②：向用户展示 card（五段式）→ 用户逐封审核并手动发送
# ---- S6：状态推进由总控（确定性步骤）执行
run(f'crm status {lead_id} --to 已发送')
```

## 三、硬约束在脚本层固化

| 约束 | 写在哪 |
|---|---|
| 矩阵未过 `lint matrix` 不得搜索 | Workflow 在 S1 后 `assert lint matrix brief.json .ok`；`crm add-campaign` 拒绝未过矩阵，`crm add-lead` 拒绝 `matrix_self_check` 为空的计划 |
| 子 Agent 只返回 schema 字段 | `spawn(..., schema=…)`；禁止把浏览器原文放进返回值 |
| 打分/档位以 `score` 为准 | 子 Agent 返回里带 `score` 命令原始输出；总控不二次换算 |
| 发信/报价需人工 | Workflow 在这两处 `pause/await_human`，不存在自动发送分支 |
| 确认点②必须展示公司信息 | 先跑 `crm review-card <lead_id> draft.json`，断言 `company.website`/`company.overview` 非空并把 `company/scenario/evaluation/contact/draft` 给用户，禁止只贴正文 |
| 签名默认留空 | S5 约束 `body` 不写签名块（用户邮箱客户端已设签名）；`lint email` 按正文计词 |
| 每日跟进 | Workflow 触发器：只跑 `crm today` + 生成草稿，不推进 `已发送` |

## 四、与 WorkBuddy / Hermes 的差异

| 维度 | WorkBuddy | Hermes Agent | DeepSeek Harness |
|---|---|---|---|
| 技能安装 | `~/.workbuddy/skills/` | `$HERMES_HOME/skills/` | Harness skills 目录 |
| 流程控制 | 总控技能 + 自动化 | 总控技能 + `delegate_task` + `cron` | Workflow 编排脚本 |
| 状态与数据 | 同一份 `data/*.jsonl` 与 `tools/yslg.py` | 同左 | 同左 |
| 可迁移资产 | `skills/` + `knowledge/` + `schemas/` + `tools/` | 同左 | 同左 |

> 不要假定三个平台能直接执行同一个 workflow 文件；共享技能正文、知识、schema、工具，执行层各自适配。
