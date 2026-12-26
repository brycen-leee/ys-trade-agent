# WorkBuddy 适配器（v3.1）

> WorkBuddy 使用本包共享的 8 个 `skills/`、同一 `knowledge/`、`schemas/` 与 `tools/yslg.py`（`$PACK` 在 Git 分支版下为 `D:/CNC_Foreign_Trade/ys-trade-agent`）。Hermes 专用的 `hermes/yongsheng-leadgen` 不装到 WorkBuddy，避免两个总控描述重叠抢触发。

## 一、当前正确的技能安装目录（v3.1 已修正）

- **用户级目录**：`C:/Users/brycen/.workbuddy-ai/skills/<skill-name>/SKILL.md`（当前 WorkBuddy 版本使用 `.workbuddy-ai`，`~/.workbuddy-ai/skills`）。
- **项目级目录**：`<工作区>/.workbuddy-ai/skills/<skill-name>/SKILL.md`。
- **旧目录提醒**：v3.0 文档安装到的 `~/.workbuddy/skills/` 在本机当前 WorkBuddy 会话中**没有被加载**（审查时该目录虽有 8 个技能，但会话技能列表里一个都没有）。v3.1 默认安装到 `.workbuddy-ai/skills`。

### 用安装脚本安装（推荐，自动备份旧副本、按包路径改写工具路径）
```bash
# Git Bash 或 PowerShell 均可；脚本纯标准库，不用 rm -rf
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target workbuddy --pack "D:/CNC_Foreign_Trade/ys-trade-agent" --mode copy
# 先预演看会装到哪里（不写盘）：
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target workbuddy --dry-run
```
- 脚本默认安装 8 个技能到 `~/.workbuddy-ai/skills/`；已有同名目录先移到 `<dest>/.workbuddy_skill_backups/<时间戳>/` 备份再复制，绝不硬删。
- 复制后把每个 `SKILL.md` 中的默认包路径替换为 `--pack` 传入的真实路径，所以包移动后只需重装一次即可指到新路径。
- **安装后需新开 WorkBuddy 会话或刷新技能列表**，然后在会话里输入「我销售定制轮毂转接法兰，想开发德国客户」验证 `lead-gen-orchestrator` 出现在技能列表中。
- 若你希望只在某个项目目录用，也可加 `--project-dir "D:/path/to/project"` 装到该项目的 `.workbuddy-ai/skills`。

## 二、WorkBuddy 原生工具映射

| 阶段 | 工具用法（v3.1 优化） |
|---|---|
| 运行 `yslg.py` | 主会话用 `Bash` 执行 `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" ...`（脚本自动以自身包根目录为 `$PACK`，与当前工作目录无关） |
| 写 JSON 输入文件 | 用 `Write` 工具写 UTF-8 `.json`（Windows 下**禁止 PowerShell `>` 重定向中文 JSON**） |
| S2 搜索 | 优先 `WebSearch`（`count` 设 6–8，搜索串直接用矩阵 `query`）；需要点官网核验时 `WebFetch`；只有 JS 动态加载/被反爬时才用已装浏览器技能（如 `agent-browser` / `playwright-cli`） |
| S3/S4 取证 | `WebFetch` prompt 明确限定输出格式与长度，例如「只列出：主营产品系列、材质/加工线索、员工规模、Contact 页公开邮箱与姓名职位、Careers 采购岗位，每条带 URL；总字数 ≤250 字，不要贴原文」 |
| 阶段上下文隔离 | 总控用 `Agent` 工具（`subagent_type="general-purpose"`）并行 2–3 个子代理：每个子代理 prompt 里给 **Read 绝对路径** `D:/CNC_Foreign_Trade/ys-trade-agent/skills/<阶段>/SKILL.md`（即使技能还没装进 `.workbuddy-ai` 也能跑），并声明「只返回指定 JSON、绝不跑 `crm` 写命令、不贴网页原文」 |
| CRM 串行写 | 所有 `crm add-* / apply-evaluations / update-* / status / submit-review / approve-email` 由主会话串行 `Bash` 调用（子代理绝不写） |
| 每日/每周只读提醒 | 用 WorkBuddy 原生 `automation_update` 创建自动化（见下） |

## 三、自动化任务（只读提醒，需用户同意创建）

WorkBuddy 自动化是定时起一段 prompt 执行任务，因此 prompt 必须自包含写清工具绝对路径、禁止发信和禁止改状态：

- **工作日早上跟进清单**（用户说「帮我建每天早上提醒」后调用 `automation_update`，`mode="create"`，`scheduleType="recurring"`，`rrule="FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;BYHOUR=9;BYMINUTE=0"`）：
  - prompt 示例：`运行 python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" crm today（只读），按 D 路径输出一张今日任务表：公司、官网、当前状态、今日动作、到期日、是否超期、收件人、send_ready。send_ready=false 的行标注需先补验证/换联系人。禁止发送邮件、禁止写或修改 CRM 状态、禁止自动 approve-email，结尾提示用户在交互会话中逐条确认处理。`
- **周五下午复盘**（`rrule="FREQ=WEEKLY;BYDAY=FR;BYHOUR=17;BYMINUTE=0"`）：
  - prompt 示例：`运行 python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py" crm review（只读），输出漏斗、sent_to_replied 转化率、wasted_keywords、overdue_a_details（带公司名和官网）与下周 3 条建议。禁止自动合并知识库补丁、禁止发邮件。`

## 四、WorkBuddy 使用注意

1. 工作区目录可能是用户当前对话的临时工作区（例如 `C:/Users/.../WorkBuddy AI/...`），所以**写文件、找 `yslg.py` 都必须用绝对路径**，不要假设 cwd 就是技能包目录。
2. `python` 在本机 Git Bash 中可用（Python 3.13）。若某 shell 中 `python` 不在 PATH，可让 Agent 用 `py -3` 或 WorkBuddy 自带 Python 路径执行；`yslg.py` 本身只用标准库。导出 xlsx 另需 `openpyxl`。
3. 若 `data/` 仍是 v3.0 旧格式，第一次运行 `crm review`/`today` 是只读的不会坏数据，但要正常写入/流转旧线索，先跑 `crm migrate` 预检再 `crm migrate --apply`。
4. 两个人工硬停不变：确认点②必须展示五段确认卡、用户手动发送；确认点③价格由用户拍板。自动任务只能生成清单和复盘建议。
