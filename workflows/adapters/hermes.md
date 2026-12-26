# Hermes Agent 适配器

> Hermes Agent（NousResearch）在 `C:\Users\brycen\AppData\Local\hermes`（`HERMES_HOME`）。本页说明如何用它的技能、子代理委派与定时能力驱动本流程；专用总控技能在 `hermes/yongsheng-leadgen/SKILL.md`。

## 一、安装

```powershell
$env:HERMES_HOME = "C:\Users\brycen\AppData\Local\hermes"
# 统一装到 leadgen 分类下（Hermes 用 <category>/<skill>/SKILL.md 推导 category 与名称）
$dst = "$env:HERMES_HOME\skills\leadgen"
New-Item -ItemType Directory -Force -Path $dst | Out-Null
# 1) 总控技能（Hermes 专用主编排器）
Copy-Item -Recurse -Force "D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0\hermes\yongsheng-leadgen" "$dst\yongsheng-leadgen"
# 2) 7 个阶段技能（子代理用 skills_list / skill_view 打开）
foreach ($s in "campaign-brief","lead-search","lead-evaluator","contact-finder","cold-email-writer","crm-keeper","taxonomy-curator") {
  if (Test-Path "$dst\$s") { Remove-Item -Recurse -Force "$dst\$s" }
  Copy-Item -Recurse -Force "D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0\skills\$s" "$dst\$s"
}
# 3) 验证
hermes skills list
```

> 已在本机验证：`hermes skills list` 显示 `campaign-brief / cold-email-writer / contact-finder / crm-keeper / lead-evaluator / lead-search / taxonomy-curator / yongsheng-leadgen` 共 8 个，Category=`leadgen`，Source=`local`，Status=`enabled`。

- 技能目录内可自由放 `SKILL.md` 与 `references/`（`references/`、`scripts/`、`templates/`、`assets/` 是支持目录，不会被当作技能）；Hermes 以 `SKILL.md` 的 YAML `name` + `description` 作为技能索引（渐进披露：`skills_list` 只看描述，`skill_view` 才读正文）。
- `yslg.py` 不依赖当前目录：任何子代理用 `terminal` 执行绝对路径即可：
  ```
  python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" kb scenario APP-HUB-002 --short
  ```

## 二、总控 + 子代理分工

| 阶段 | 执行者 | 方式 |
|---|---|---|
| 解析指令、确认点、汇报 | 总控（`yongsheng-leadgen` 主会话） | 直接回复用户；确认点②③处结束本轮；S1 矩阵自检后不问用户直接派 S2 |
| S1 campaign-brief | 子代理 A | `delegate_task(action="spawn", goal=…, context=…, output_schema=…)`；返回后总控 `lint matrix` + `crm add-campaign` 建档 |
| S2 lead-search | 子代理 B（每批 5 家，可并发多个地区） | 同上；受 `max_concurrent_children`（默认 10）限制 |
| S3 lead-evaluator | 子代理 C | 输入只放 5 家 `candidates`；`output_schema` 限定返回字段 |
| S4 contact-finder | 子代理 D | 每家 ≤2 人；返回 `contacts` |
| S5 cold-email-writer | 子代理 E | 输入只有 `email_brief` + 主联系人；返回 `draft_email`（body 默认无签名）；总控存 `data/drafts/<lead_id>.json` 后跑 `crm review-card` 出确认卡 |
| S6/S7/S8 | 总控直接执行 `terminal` | CRM 写入短、确定性高，不必派子代理 |

关键约束：

- **`MAX_DEPTH=1`（默认）**：子代理不能再派子代理。每个子代理必须自己完成本阶段（用 `terminal` 调 `yslg.py` + 平台浏览器/搜索工具），不能把活再委派下去。需要更深可设 `delegation.max_spawn_depth`，但本流程不需要。
- **`output_schema`**：给每个 `delegate_task` 一个 JSON Schema（可直接用 `schemas/lead_record.v3.schema.json`、`contact.v3.schema.json` 的子集），让子代理只返回交接物字段，避免把网页原文带回来。
- **`context` 自包含**：子代理看不到主对话历史，`context` 必须写明：`$PACK` 绝对路径、本阶段技能名、输入 JSON（如 5 家 `candidates`）、输出字段、必须执行的命令（如 `score`、`lint email`）、禁止事项（不读整份 knowledge、不代发邮件）。
- **`group` / `steer`**：同一 Campaign 的子任务放同一 `group`，便于汇总与中途 `steer`/`stop`。

## 三、定时（每日跟进 / 周复盘）

用 Hermes 的 `cron` 工具创建两条任务（由用户确认后创建）：

| 任务 | 建议时间 | 提示词（自包含） |
|---|---|---|
| 每日跟进清单 | 工作日 09:00（用户本地时区） | 「对 `D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0` 运行 `python tools/yslg.py crm today`，按 `yongsheng-leadgen` 技能的 D 路径输出跟进清单：线索ID、公司、动作、收件人；不要发送任何邮件，等待用户逐条确认。」 |
| 周复盘 | 周五 17:00 | 「运行 `python tools/yslg.py crm review`，按 E 路径输出漏斗、转化率、wasted_keywords、overdue_a_leads 与下周建议；补丁只追加到 `data/patches.jsonl`，不要改 `knowledge/`。」 |

## 四、Hermes 上的技能文件布局

```
$HERMES_HOME/skills/leadgen/        # Hermes 以第一层子目录为 category
├── yongsheng-leadgen/            # 总控（主编排器，Hermes 专用）
│   ├── SKILL.md                  # delegate_task / terminal / cron 用法、阶段表、交接契约
│   └── references/
│       ├── stage_prompts.md      # 每个阶段子代理的 goal/context/output_schema 模板
│       └── handoff_schemas.json  # 各阶段返回字段的轻量 schema
├── campaign-brief/               # 与 WorkBuddy 共用同一份技能正文（已单独注册）
├── lead-search/
├── lead-evaluator/
├── contact-finder/
├── cold-email-writer/
├── crm-keeper/
└── taxonomy-curator/
```

## 五、注意

1. 除总控外，不需要把 `knowledge/`、`schemas/`、`tools/` 复制到 `$HERMES_HOME`；它们留在 `$PACK`，子代理 `terminal` 调用即可。
2. 子代理返回必须在 `output_schema` 约束下；总控检查必填字段后再写 CRM，缺字段就打回或由总控补执行并注明。
3. 发送邮件、报价决定永远停在用户确认点；确认点②用 `crm review-card` 的确认卡（含公司官网/概况）展示；`cron` 任务也只能产出清单与草稿。
4. `hermes` 命令在 PowerShell 中用绝对路径或已加入 PATH 的 shim；本仓库测试用 `C:\Users\brycen\AppData\Local\hermes` 作为 `HERMES_HOME`。
