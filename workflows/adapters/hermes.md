# Hermes Agent 适配器（v3.1）

> 本机 Hermes 为 Windows 版（已验证进程来自 `NousResearchInc.HermesAgent`，`HERMES_HOME = C:\Users\brycen\AppData\Local\hermes`，内置 Python 3.14）。Hermes 专用主编排器在 `hermes/yongsheng-leadgen/`，阶段技能共用 `skills/` 下 7 个阶段技能。
> **架构保持不变**：Hermes 里就是「1 个总编排器 Agent（`yongsheng-leadgen`）+ 阶段子代理（`campaign-brief` / `lead-search` / `lead-evaluator` / `contact-finder` / `cold-email-writer` 按需 spawn，另有 `crm-keeper` 规则参考与按需 `taxonomy-curator` 子代理）」。区别只是 **v3.1 规定子代理不直接写 CRM**，CRM 写库与状态流转由总控串行执行，换取并发安全与精确 ID 回流。

## 一、安装到 Hermes（v3.1 路径修正与备份）

Hermes 当前已安装的 `leadgen` 技能在本机是**指向旧目录 `D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0\...` 的符号链接**（v3.1 不直接改旧 v3.0 文件夹）。要切到 Git 管理的 V3.1，用安装脚本重新安装（默认 copy 模式，稳定不受 git 分支切换影响）：

```powershell
# 在 PowerShell 或 Git Bash 运行均可（脚本自动找 HERMES_HOME；本机为 AppData/Local/hermes）
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target hermes --pack "D:/CNC_Foreign_Trade/ys-trade-agent" --mode copy

# 验证 Hermes 是否识别 8 个技能（7 阶段技能 + yongsheng-leadgen，Category=leadgen）
hermes skills list
```

- Hermes 安装目标目录：`<HERMES_HOME>\skills\leadgen\`：
  - `yongsheng-leadgen`（Hermes 专用总控，来自 `hermes/yongsheng-leadgen/`）
  - `campaign-brief`、`lead-search`、`lead-evaluator`、`contact-finder`、`cold-email-writer`、`crm-keeper`、`taxonomy-curator`（7 个阶段技能）
  - **不安装** `lead-gen-orchestrator` 到 Hermes，避免它与 `yongsheng-leadgen` 重复触发总控职责。
- `--mode copy`（推荐正式跑业务）：复制真实目录，更新 git 分支不影响正在跑的战役；旧目录自动移到备份目录再复制。
- `--mode link`（推荐测试某个分支/调试）：在目标位置创建目录符号链接直接指向包内对应技能目录（本机已验证支持符号链接）。注意切 git 分支会同时改变链接指向，正式跑战役时切分支要谨慎。
- 安装脚本会把 `SKILL.md` 和 `hermes/yongsheng-leadgen/references/stage_prompts.md` 中的默认工具路径替换为 `--pack` 的实际路径。
- 技能加载由 Hermes `skill_view(name="<技能名>")` 完成，不依赖写死的 `~/.hermes` 路径。

## 二、本机源码核实过的 Hermes 工具签名（不要再凭记忆写参数）

| 工具 | 正确调用要点 | 易错点（v3.0 曾写错） |
|---|---|---|
| `delegate_task` | 派生用 `{"tasks":[{"goal":"...","context":"...","output_schema":{...}}]}`（`action` 默认 `spawn`）；控制用 `action="steer"/"stop"` + **`subagent_id`**（steer 加 `message`）；追加用 `action="continue"` + `subagent_id` + `message` | v3.0 示例把 `group` 放顶层：当前 handler 不从顶层读 `group`，`group` 只在 `tasks[]` 里且属于结果交付分桶；`steer/stop` 也不按 `group` 控制。`group` 仅在 `independent_completions` 开启时暴露，v3.1 默认不用 |
| 异步与并发 | 顶层委派默认**后台异步**运行；完成后结果在后续完成消息中返回，或用 `delegate_task(action="list")` 查看运行中状态。并发数服从工具 schema 里的 `max_concurrent_children`，单批派 2–5 个；`MAX_DEPTH=1` 子代理不能再派子代理 | 旧文档按「调用 spawn 立即同步拿到子代理 JSON」叙述，导致总控误用返回句柄当结果 |
| `skill_view` | 参数 `name`（必填），读参考文件加 `file_path`（如 `"references/scoring_rubric.md"`）；`skills_list` 看可用技能 | 子代理 context 里写 `skill_view('xxx')` 这种 Python 伪调用只是文字提示，工具参数应传 `{"name":"xxx"}` |
| `terminal` | Windows 下为 PowerShell 语义；每条命令直接写全 `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" ...` | 跨 `terminal` 调用 `$PACK` 变量不保留 |
| `write_file` | `write_file(path="...", content="...")` 写 UTF-8 JSON 到 `data/work/` | 用 PowerShell `>` 重定向中文 JSON 会变成 UTF-16，Python `read_text(utf-8)` 报错 |
| `web_search` | `web_search(query="...", limit=8)`（支持 `site:`、引号、`-term`） | 默认 limit 5 可显式设 6–8 |
| `web_extract` | `web_extract(urls=["u1","u2",...最多5个], char_limit=2500)`；`char_limit` 是每页返回给模型的字符预算，超出部分截断存盘 | **默认 `char_limit=15000`**！不设置时 5 页正文能吃掉上万 token，v3.1 强制设 2000–3000 |
| `cronjob_manage` | 工具名是 **`cronjob_manage`**（不是 `cron`）：`action="create"`、`schedule`（如 `"weekdays at 9am"`、`"every friday at 5pm"` 或 `"0 9 * * *"`）、`prompt`（自包含）。模型发起 create/update 时 Hermes **内置等待用户审批** | 定时任务在新会话自主运行、**不能向用户提问**（最终回复作为交付）；且该工具属于 `cronjob` toolset，需在 Hermes 启用才可调用 |

## 三、子代理工具集与权限边界

Hermes 子代理默认继承父会话的工具集（内置代码注释：`subagents inherit the parent's toolsets`）：
- 父会话需开启 `terminal`、`skills`、`file` 工具集（读写临时 JSON），S2/S3/S4 需要 `web`（`web_search`/`web_extract`）或浏览器工具集；S8 需要 `file`/`terminal`。
- 子代理即使继承了 `terminal`，v3.1 技能也明确禁止其运行任何 `crm` 写命令——它们只跑只读 `kb`、`score`、`lint`（`score`/`lint` 可以读 stdin 或读它们自己 `write_file` 的临时 JSON），然后把交接 JSON 作为最终答案返回。
- Hermes `output_schema` 约束子代理最终 JSON：父会话会把 `handoff_schemas.json` 里的完整对象放进 `tasks[i].output_schema`（不要传文件名或 `"handoff_schemas.xxx"` 字符串）。Hermes 对不合规返回有一次有界修正重试，返回结果带 `schema_valid` 字段；失败时总控检查 `schema_valid` 与必填字段再决定是否重派。

## 四、定时任务示例（用户确认后，由总控调 `cronjob_manage`）

- **每日跟进清单**：
  ```json
  {
    "action": "create",
    "schedule": "weekdays at 9am",
    "prompt": "用 terminal 运行 python \"D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py\" crm today（只读命令），输出今日到期任务表（公司、官网、状态、动作、收件人、send_ready），并汇总 needs_manual_review 复核项（公司名+官网+原因）。禁止发送邮件、禁止修改 CRM 状态、禁止生成完整开发信序列；最终回复把清单交付给用户，提示用户在交互会话逐条确认。"
  }
  ```
- **周复盘**：
  `schedule: "every friday at 5pm"`，`prompt` 要求只读运行 `crm review` 并汇报漏斗、转化率、废弃词和带官网的 A 档超期明细，不改 knowledge、不发邮件。

## 五、首次启用前检查清单

1. `git -C "D:/CNC_Foreign_Trade/ys-trade-agent" branch --show-current` 确认为 `v3.1`（或你目标版本分支），工作区没有未保存冲突。
2. 跑安装脚本（见第一节）→ `hermes skills list` 确认 8 个 `leadgen` 技能 `Status=enabled`。
3. 对旧 `data/` 先跑 `python ".../tools/yslg.py" crm migrate` 预检 → `--apply`。
4. 检查 Hermes 设置里已启用 `web_search`/`web_extract`（或浏览器工具）和 `terminal`、`file`；若要每日定时再启用 `cronjob`。
5. 用一句话试跑 S1（如「我销售定制轮毂转接法兰，想开发德国客户，先跑到 S2 给我看第一批结果」）验证 `yongsheng-leadgen` 触发、矩阵自检通过并真实入库到 **Git 仓库目录下的 `data/leads.jsonl`**（而不是旧 v3.0 文件夹的 `data/`）。
