# 能力 → 工具映射（平台无关执行绑定）

> 共享技能的正文只声明**需要什么能力**（`web_search` / `web_fetch` / `subagent` / `shell` / `write_file` / `schedule`），不写任何平台专有工具名。执行时按本表把能力映射到当前会话**实际可用**的工具；不同版本/配置的 Agent 工具名可能略有差异，以会话暴露的工具为准。平台安装与特有坑见 `workflows/adapters/`。

## 一、映射表

| 能力 | 必须做到什么 | WorkBuddy | Hermes Agent | Claude Code | Codex | ZCode | Kimi Code | DeepSeek Harness | 通用兜底 |
|---|---|---|---|---|---|---|---|---|---|
| `web_search` | 关键词搜索，返回标题+URL+摘要，一次 6–8 条 | `WebSearch`（`count=6–8`） | `web_search(query, limit=8)` | `WebSearch` | 内置 web search（若启用） | 会话搜索工具 | 会话搜索工具 | 由 Harness 注入 | 宿主搜索工具；无则停 S2 |
| `web_fetch` | 抓取/抽取指定网页正文，限长 | `WebFetch`（prompt 限定只提字段 ≤250 字） | `web_extract(urls≤5, char_limit=2500)` | `WebFetch` | 宿主抓取工具 | 会话网页工具 | 会话网页工具 | 由 Harness 注入 | 单页 ≤2500 字符或只抽字段 |
| `subagent` | 隔离上下文的子任务，只回 JSON | `Agent(subagent_type="general-purpose")` | `delegate_task(tasks=[{goal,context,output_schema}])` | `Task` | 若启用子代理 | 会话子代理工具 | 会话子代理工具 | Harness 子 Agent（`spawn_fn`） | 无子代理则主会话顺序读 SKILL.md |
| `shell` | 执行 `python tools/yslg.py ...` | `Bash` | `terminal` | `Bash` | shell 工具 | 终端工具 | 终端工具 | 由 Harness 注入 | 任意 shell |
| `write_file` | 写 UTF-8 JSON/草稿（**禁用 shell 重定向中文**） | `Write` | `write_file(path, content)` | `Write` | 写文件工具 | 写文件工具 | 写文件工具 | 由 Harness 注入 | 任意 UTF-8 写文件 |
| `read_file` | 按需读 SKILL.md / references | `Read` | `skill_view` / 文件读 | `Read` | 读文件工具 | 读文件工具 | 读文件工具 | 由 Harness 注入 | 读文件 |
| `skill_load` | 发现并加载 8 个技能 | 自动技能索引 | `skills_list` / `skill_view` | 自动技能索引 | 自动技能索引 | 自动技能索引 | 自动技能索引 | 按 Harness 配置 | 直接读 `<包根>/skills/<名>/SKILL.md` |
| `schedule` | 只读定时清单（可选） | `automation_update` | `cronjob_manage` | 系统计划任务/钩子 | 宿主定时 | 宿主定时 | 宿主定时 | Harness 定时器 | 用户手动触发 |

## 二、平台边界（硬约束）

1. **CRM 写只由主会话/runner 串行执行**：无论哪个平台，子代理只做检索、取证、分析、草稿，不执行 `crm add-* / update-* / apply-evaluations / status / submit-review / approve-email / decide-quote`。
2. **两个人工硬停不因平台改变**：确认点②（`submit-review --markdown` 五段卡逐封展示 → 用户批准 → 用户手动发送 → `crm status --to 已发送`）与确认点③（`decide-quote` 需用户给出正数金额）。
3. **没有网页搜索能力**：S2 立即停止，请用户给名单；绝不凭记忆造公司/域名/链接。
4. **没有子代理能力**：主会话按 S1→S8 顺序执行，每阶段结束把交接 JSON 落盘再继续，防止上下文污染。
5. **没有 shell 能力**（纯聊天 Agent）：用 `python install.py --target prompt --out <file>` 生成单文件引导提示，或请用户在具备 shell 的 Agent 里运行。

## 三、上下文/抽取上限（跨平台统一）

- 搜索结果一次 6–8 条；一轮搜索 ≤20 组词；子代理每批 ≤5 家候选。
- 网页抽取：每次 ≤5 URL，每页 ≤2500 字符（`WebFetch` 类工具用 prompt 限定只提字段 ≤250 字）。
- 知识只用 `kb pack / kb scenario --short / kb profile --section ... / kb rules --compact`，禁止整读 `knowledge/` 与 `data/*.jsonl`。
- 进度用 `crm today --compact`；单家详情用 `crm review-card <id> --markdown`。
