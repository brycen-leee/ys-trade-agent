# Claude Code / Codex / ZCode / Kimi Code 适配器（v3.1）

> 这四个 Agent 都支持 **Agent Skills** 规范（目录包 `<skill-name>/SKILL.md`，YAML frontmatter 含非空 `name` + `description`），本包 8 个共享技能可直接装入。技能正文与 `{{PACK_ROOT}}` 占位符替换由统一安装器完成，装完即可用；本文件只写各平台的目录、工具绑定与注意事项。主线流程仍以 `workflows/lead_generation.md` 为准。

## 一、一条命令安装（在包根目录执行）

```bash
python install.py --list-targets                 # 查看所有目标与解析后的路径
python install.py --target auto --dry-run        # 预演：只装到本机检测到的 Agent
python install.py --target auto                  # 装到本机检测到的全部 Agent
python install.py --target zcode,kimicode,agents # 指定多个（逗号分隔或重复 --target）
python install.py --target claude --project-dir D:/my-project   # 项目级（仅当前项目可见）
```

| 目标名 | 用户级目录 | 项目级目录 | 说明 |
|---|---|---|---|
| `claude` | `~/.claude/skills/` | `<project>/.claude/skills/` | Claude Code 官方技能目录 |
| `agents` | `~/.agents/skills/` | `<project>/.agents/skills/` | **通用 Agent Skills 目录**；Codex、Kimi Code、ZCode 都会读取 |
| `zcode` | `~/.zcode/skills/` | `<project>/.zcode/skills/` | ZCode 专属技能根（同时读 `~/.agents/skills`） |
| `kimicode` | `~/.kimi-code/skills/`（或 `$KIMI_CODE_HOME/skills`） | `<project>/.kimi-code/skills/` | Kimi Code 专属技能根（同时读 `~/.agents/skills`） |
| `dsh` | `~/.dsh/skills/` | — | DeepSeek Harness 技能目录（另见 `deepseek_harness.md`） |
| `workbuddy` / `hermes` | 见各自适配器 | `workbuddy` 支持 `--project-dir` | — |
| `custom` | `python install.py --target custom --dest <skills目录>` | — | 任意其他 Agent |
| `prompt` | `python install.py --target prompt --out <file>` | — | 生成单文件引导提示（无技能机制的聊天 Agent） |

> 只装一份也行：`--target agents` 会让 Codex / Kimi Code / ZCode 同时发现。若希望各 Agent 用各自专属目录（便于单独启用/禁用），用 `--target zcode,kimicode,agents`。
> 安装器对每个技能目录：旧副本移入**技能发现目录之外**的备份目录（如 `~/.zcode/.leadgen_skill_backups/skills/<名>-<时间戳>/`、`<HERMES_HOME>/.leadgen_skill_backups/leadgen/...`）→ 复制 → 把全部文本文件里的 `{{PACK_ROOT}}` 替换为真实包路径 → 校验 frontmatter 且无占位符残留。备份不放技能目录内，避免 Agent 把备份里的 `SKILL.md` 当成重复技能。安装后**新开会话**使技能索引刷新。

## 二、工具绑定

工具名以会话实际暴露为准（映射表见 `workflows/capability_map.md`）。通用约定：

- **运行工具**：`python "<包根>/tools/yslg.py" ...`；包根就是安装时写入的 `{{PACK_ROOT}}`。写完先跑 `python "<包根>/tools/yslg.py" doctor` 确认 `ok:true`。
- **子代理/任务**：有子代理能力时把阶段隔离给子代理（prompt 里给 `SKILL.md` 绝对路径 + 输入 JSON + 只回 JSON 的约束）；无子代理时主会话顺序执行，每阶段交接 JSON 落盘到 `<包根>/data/work/<campaign_id>/`。
- **写文件**：一律 UTF-8（JSON/草稿），不要用 shell 重定向写中文 JSON。
- **搜索/读取**：一次搜索 6–8 条；网页读取限长（≤5 URL、每页 ≤2500 字符或只抽字段 ≤250 字）。
- **技能加载**：支持自动索引的 Agent 会在新会话看到 8 个技能（`lead-gen-orchestrator` 为总入口）；不支持自动加载时，直接把 `<包根>/skills/<阶段>/SKILL.md` 的路径交给 Agent 读取即可。

## 三、各平台要点

### Claude Code
- 技能目录 `~/.claude/skills/`（项目级 `.claude/skills/`）；安装后新开会话触发 `lead-gen-orchestrator`。
- 有 `WebSearch` / `WebFetch` / `Bash` / `Write` / `Read` / `Task` 等工具时按 capability_map 对应使用；权限弹窗里允许运行 `python .../tools/yslg.py`。
- 定时清单可用系统计划任务或 Claude Code 的 hooks 实现（只读 `crm today --compact`）。

### Codex
- 目前读取 `~/.agents/skills/`（与 Kimi Code / ZCode 共用）；安装目标写 `agents`。
- 在仓库内使用时，可把 `<包根>/workflows/lead_generation.md` 作为项目说明附给 Codex；数据目录仍是包根 `data/`（`yslg.py` 自动定位）。

### ZCode
- 技能根 `~/.zcode/skills/`（项目级 `<workspace>/.zcode/skills/`）；同时会读 `~/.agents/skills/`。安装目标 `zcode`。
- 工具以会话内提供的搜索/网页/终端/子代理为准；权限允许时用终端跑 `yslg.py`。

### Kimi Code
- 技能根 `~/.kimi-code/skills/`（或 `$KIMI_CODE_HOME/skills`；项目级 `<project>/.kimi-code/skills/`）；同时会读 `~/.agents/skills/`。安装目标 `kimicode`。
- 每条技能必须有非空 `name` 与 `description`（本包已满足，安装器会校验）；工具以会话实际提供为准。

## 四、上线前自检（4 步）

```bash
python "<包根>/tools/yslg.py" doctor                 # 应 ok:true
python "<包根>/tools/yslg.py" crm review            # 只读查看当前漏斗
python install.py --target auto --dry-run            # 看会写哪些目录
```
1. 新开会话，输入「我销售定制轮毂转接法兰，想开发德国客户」应触发 `lead-gen-orchestrator`；
2. 技能里引用的 `{{PACK_ROOT}}` 已被替换为真实包路径（`rg "\{\{PACK_ROOT\}\}" <目标目录>` 应为空）；
3. 先小批量跑 S1→S2 一批（≤5 家）验证 `add-lead` 返回真实 `lead_id`；
4. 确认点② 用 `crm submit-review <id> --markdown` 输出五段卡并硬停。
