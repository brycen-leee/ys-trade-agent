# 甬升机械 · 外贸获客 Agent 技能包 v3.1

> **v3.2.0.dev0（工作台化改造）**：`tools/yslg.py` 已拆为 `src/yslg` 分层包（domain/services/adapters，CLI 兼容），新增
> 线索卡片与跟进时钟（`yslg card` / `yslg tick` / `crm today --format md`）、MCP stdio server（`yslg mcp`，zcode / Kimi Code /
> DeepSeek Harness，见 `docs/mcp-setup.md`）与本地工作台（`yslg serve`，FastAPI + 页面 + SSE + 调度器）。
> 架构见 `docs/architecture.md`，从 v3.1 的迁移与偏差见 `docs/migration.md`。以下原文为 v3.1 技能包说明，仍然有效。

> 面向**非标精密 CNC 零件**外贸获客的「Skill + Workflow + Knowledge Assets + Data Contract + 确定性工具层」包。
> 本仓库 `ys-trade-agent` 按分支管理演进：`v3.1` 在 `v3.0` 基线上强化执行可行性、并发安全、门禁强制、检索精度与 token 效率；本轮继续优化 **可移植性（任意 Agent 一键安装）** 与 **每步健壮性**（不改 S1–S8 骨架、确认点、Schema 与模板字段）。架构原则来源：`optimized_advice.md`（外部建议文档）。
>
> 约定：下文命令都在**包根目录**（本仓库根，记作 `$PACK`）执行；`python` 指 Python 3.9+。技能文件里的 `{{PACK_ROOT}}` 占位符由 `install.py` 安装时替换为真实包根绝对路径。

## 〇、Git 分支导航

| 分支 | 内容 | 说明 |
|---|---|---|
| `main` | 初代 workflow / YAML / `03_skills` 版本 | 原样保留未动 |
| `v3.0` | `外贸获客Agent技能包_v3.0` 基线导入（commit `8f6985c`） | 包内容平铺在分支根目录，便于直接 diff |
| `v3.1` | 从 `v3.0` 拉出的优化版（当前分支） | `git diff v3.0..v3.1` 审查全部改动 |

**注意**：工作树在 `v3.1` 分支时，`data/` 就是业务数据目录；切分支会改变 `data/` 内容。正式跑业务固定一个版本分支，测试用环境变量 `YSLG_HOME` 隔离数据。

## 一、30 秒上手（工具层）

```bash
# 自检（Python/知识库/Schema/技能/模板/数据锁）→ 应输出 "ok":true
python tools/yslg.py doctor

# S1：一条命令拿场景+零件+词变体
python tools/yslg.py kb pack "轮毂转接法兰 wheel brand" --region "Germany"
python tools/yslg.py kb profile --section proofs

# 关键词 / 矩阵 / 开发信 lint（--pretty 可放任意位置；email 可一次传多个文件）
python tools/yslg.py lint terms --query '"wheel spacer" (brand OR OEM) Germany -alibaba -"machine shop"'
python tools/yslg.py lint matrix brief.json
python tools/yslg.py lint email data/drafts/LEAD-1.json data/drafts/LEAD-2.json

# CRM 只读：每日任务（--compact 省 token）、复盘、单家确认卡（--markdown 五段卡文本）
python tools/yslg.py crm today --compact
python tools/yslg.py crm review
python tools/yslg.py crm review-card <lead_id> --markdown

# CRM 写操作必须走 yslg.py（文件锁 + 原子替换 + 内置 Schema 校验）
python tools/yslg.py crm submit-review <lead_id> --markdown   # 确认点②：校验 + 出五段卡 + 转 信待审核
python tools/yslg.py crm approve-email <lead_id>              # 用户批准后
python tools/yslg.py crm status <lead_id> --to 已发送          # 用户手动发送后

# 旧 v3.0 数据迁移（先只读预检，再应用并自动备份）
python tools/yslg.py crm migrate && python tools/yslg.py crm migrate --apply

# 导出 Excel（仅此步需 openpyxl；模板默认取包内 templates/*.xlsx，可 --template 覆盖）
python tools/yslg.py crm export-xlsx 线索导出.xlsx --campaign CAM-XX-01
```

## 二、一条命令装进任意 Agent（统一安装器 `install.py`）

`install.py`（纯标准库）把 **workflow（总控技能 `lead-gen-orchestrator` + 7 个阶段技能）** 装进各 Agent 的技能目录：自动备份旧副本 → 复制 → 把技能内 `{{PACK_ROOT}}` 替换为真实包路径 → 校验 frontmatter 与无占位符残留。目标清单与路径来自 `pack-manifest.json`。

```bash
python install.py --list-targets            # 查看支持的目标、解析后的路径、是否检测到、当前已装包版本
python install.py --target auto --dry-run   # 预演：只装到本机检测到的 Agent
python install.py --target auto             # 一键装到本机全部已检测到的 Agent
python install.py --target zcode,kimicode   # 指定多个（逗号分隔或重复 --target）
python install.py --target auto --project-dir D:/my-project   # 项目级安装（仅该项目可见）
python install.py --target custom --dest "<任意 skills 目录>"
python install.py --target prompt --out leadgen-bootstrap.md  # 无技能机制的聊天 Agent：生成单文件引导提示
```

| `--target` | 用户级目录 | 项目级目录 | 说明 |
|---|---|---|---|
| `workbuddy` | `~/.workbuddy-ai/skills/` | `<project>/.workbuddy-ai/skills/` | WorkBuddy 新版目录 |
| `workbuddy-legacy` | `~/.workbuddy/skills/` | — | 旧版 WorkBuddy；`auto` 仅在旧目录已有本技能时同步更新 |
| `hermes` | `<HERMES_HOME>/skills/leadgen/` | — | 装 `yongsheng-leadgen` 总控 + 7 阶段技能（不装通用 orchestrator，避免双总控抢触发） |
| `claude` | `~/.claude/skills/` | `<project>/.claude/skills/` | Claude Code |
| `agents` | `~/.agents/skills/` | `<project>/.agents/skills/` | **通用 Agent Skills 目录**：Codex、Kimi Code、ZCode 均读取 |
| `zcode` | `~/.zcode/skills/` | `<project>/.zcode/skills/` | ZCode 专属根（同时也读 `~/.agents/skills`） |
| `kimicode` | `~/.kimi-code/skills/`（或 `$KIMI_CODE_HOME/skills`） | `<project>/.kimi-code/skills/` | Kimi Code 专属根（同时也读 `~/.agents/skills`） |
| `dsh` | `~/.dsh/skills/` | — | DeepSeek Harness 技能目录 |
| `custom` / `prompt` | `--dest <目录>` / `--out <文件>` | — | 其他 Agent / 纯聊天 Agent |

- `--mode copy`（默认，稳定）或 `--mode link`（软链，调试用；Windows 无权限时自动回退 copy）；`--dry-run` 不写盘。
- 安装后**新开会话/重启 Agent** 使技能索引刷新；可先 `python tools/yslg.py doctor` 自检。
- 平台工具名统一查 `workflows/capability_map.md`（共享技能不写死任何平台工具）；平台细节见 `workflows/adapters/`：
  WorkBuddy · Hermes · Claude Code/Codex/ZCode/Kimi Code（`coding_agents.md`）· DeepSeek Harness。
- 兼容旧入口：`python scripts/install.py ...` 仍可用（转发到根目录 `install.py`）。

### 分发（不带业务数据的最小包）

```bash
# 在源仓库（git 工作树）执行；分发包内不需要也不包含 build_dist.py
python scripts/build_dist.py --clean   # → dist/ys-trade-agent-v3.1/ + .zip（不含 data/、research/、tests/、.git）
```
可分发包内保留 `{{PACK_ROOT}}` 占位符（安装时替换）；校验无本机绝对路径、不含 `data/*.jsonl` 与历史网页快照。拷到目标机器后在包根执行 `python install.py --target auto` 即可。

## 三、目录结构

```
ys-trade-agent/                       仓库根 = 技能包根目录（$PACK）
├── README.md                         本文件
├── install.py                        统一安装器（一种方式装入任意 Agent）
├── pack-manifest.json                包元数据：版本、技能清单、安装目标、分发排除规则
├── templates/                        原 Excel 模板副本（export-xlsx 默认模板）
├── skills/                           8 个精简 SKILL（总控 + 7 阶段，按需读 references；含 {{PACK_ROOT}}）
├── tools/yslg.py                     确定性工具层（kb / score / crm / lint / doctor，仅标准库）
├── knowledge/                        四维知识库 + 检索/排除规则（只经 kb 检索）
│   ├── market_taxonomy.json          维度 A：23 L1 → 67 L2 → 84 L3 场景码
│   ├── acquisition_index.jsonl       84 个场景 × 统一 30 字段获客规则
│   ├── component_catalog.json        维度 B：场景 → 非标零件族 / 形状
│   ├── company_profile.json          维度 C：能力、限定红线、签名预设、4 项待核实
│   ├── buyer_profiles.json           维度 D：客户类型、角色、采购/同行信号、认证门槛
│   └── search_rules.json             拼词构件 vs 执行组、否定词、禁用词、来源
├── schemas/                          4 份 v3 schema + 模板字段字典 / 扁平导出 / 映射
├── workflows/                        lead_generation.md（唯一流程事实源）+ capability_map.md
│   ├── adapters/                     workbuddy / hermes / coding_agents / deepseek_harness
│   └── harness_workflow.py           可运行编排参考（DeepSeek Harness 等注入 spawn_fn/confirm_fn）
├── hermes/yongsheng-leadgen/         Hermes 专用总编排器 + stage_prompts + handoff_schemas.json
├── scripts/                          install.py（旧入口转发）/ export_template_fields.py；build_dist.py（仅源仓库，构建分发）
├── tests/                            标准库回归测试（并发/门禁/全流程/可移植性/安装器）
├── docs/                             SKILL_MAP / TOKEN_DESIGN / PAINPOINT_FIX_MAP / V3_1_CHANGELOG
├── data/                             CRM JSONL 与草稿（不手改，不进分发）；预置历史去重域名
└── research/                         v3.0 基线历史网页取证快照（仅存档，不进分发）
```

## 四、工作流与确认点（一句话版）

完整链路见 `workflows/lead_generation.md`：`我销售 X，想开发 Y 地区 Z 客户` → **S1** 零件机会四问 + 8–12 组关键词自检建档 → **S2** 搜索采集（子代理每批 ≤5 家，总控串行 `add-lead`）→ **S3** 七页取证 + 同行三态 + 五维评分（`apply-evaluations`）→ **S4** 仅 A/B 档挖公开联系人 → **S5** ≤100 词开发信与 +3/+7/+14 跟进 → ⛔ **确认点②** 五段确认卡逐封审核、用户批准、用户手动发送 → **S6/S7** `crm today --compact` 跟进与 ⛔ **确认点③** 报价拍板 → **S8** 累计漏斗复盘与按需知识补丁。

- **两个人工硬停**：② 开发信（`submit-review --markdown` 出卡 → `approve-email` 凭据绑定 draft 哈希 → 用户手动发送后 `status --to 已发送`）、③ 报价（`decide-quote` 需正数金额）。
- **S1 自动门**：`lint matrix` + `add-campaign` 写 `matrix_self_check` 后直接开搜；机会低或 `tier=D` 高门槛场景先停下说明。
- **子代理不碰 CRM 写**：消除并发 `read-modify-write` 覆盖与 ID 竞态。
- **能力而非工具名**：共享技能只声明需要 `web_search / web_fetch / subagent / shell / write_file`，工具名查 `workflows/capability_map.md`。

## 五、公司能力档案口径

详见 `knowledge/company_profile.json`（`kb profile --section proofs / guardrails`）：
- 宁波甬升机械（Ningbo Yongsheng Machinery Co., Ltd.），2004 年成立，官网 `ysjxgs.cn`；主营非标精密零件定制加工。
- 设备：`35+` CNC 车床、`8` 台 CNC 加工中心、`6` 台走刀式自动车床（对外写 `6 automatic lathes`）；加工中心最大工件 800×600 mm；微小件从 Ø1 mm 起。
- 精度与质控：±0.005 mm 对外按**加工中心定位精度**表述并注明零件公差按图纸确认；Ra 0.4 限小件车削；全检（CMM/投影仪）。
- 联系：两个发件预设 `liyonggui@ysjxgs.cn / +86 182 6262 9995`、`lizhanzheng@ysjxgs.cn / +86 134 8668 7513`；开发信默认不写签名块（邮箱客户端追加），用户明确要求正文签名时用 `signature_presets`。
- 4 项待核实：体系认证、打样交期/MOQ、表面处理外协、到港距离/时效；**未核实认证名连否定句都不写进开发信**。

## 六、模板字段交付物

`templates/Template-Concise_NingboYongshengMechinery_lead_generation.xlsx` 为原模板副本（未改结构），字段由零依赖脚本逐列核验一致（48 + 16 + 14 = **78 字段**、**17 组枚举**）：
- `schemas/template_fields.json`：字段字典（中文名、key、顺序、类型、必填、填写方、说明、示例、枚举引用）。
- `schemas/template_fields_flat.json`：扁平清单（列字母、`enum_options`、v3.1 存储位置与写入命令）。
- 导出与核对：
  ```bash
  python scripts/export_template_fields.py --format json --verify-template templates/Template-Concise_NingboYongshengMechinery_lead_generation.xlsx
  python scripts/export_template_fields.py --format csv --out 模板字段78列.csv
  ```

## 七、运行测试

纯标准库 `unittest`，写入测试都在临时目录运行，**不碰真实 `data/` 与 `knowledge/`**：
```bash
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## 八、已知边界（如实说明）

- **不内置爬虫、不自动发信**：搜索/网页依赖宿主 Agent 的搜索与网页工具（见 `capability_map.md`）；手动发送后用户确认才推进状态。无搜索能力时停止采集并请用户提供名单。
- 数据仍存 JSONL（不迁数据库）；文件锁 + 原子替换 + 总控串行写支持单机多进程/多子代理协作。
- `export-xlsx` 需 `openpyxl`（`pip install openpyxl`）；其余命令、迁移、字段核对、测试零第三方依赖。
- 知识补丁不自动合并：`taxonomy-curator` 只提案，用户批准后 `kb apply-patches --apply` 合并并自动备份。
- 技能里的 `{{PACK_ROOT}}` 未替换 = 未用 `install.py` 安装；直接复制技能目录使用前请走安装器或手动替换为包路径。
