# 甬升机械 · 外贸获客 Agent 技能包 v3.1（Git 演进版）

> 面向**非标精密 CNC 零件**外贸获客的「Skill + Workflow + Knowledge Assets + Data Contract + 确定性工具层」包。
> 本仓库 `ys-trade-agent` 按分支管理演进版本：**不改动原有架构**，v3.1 专注修复执行可行性、并发安全、门禁强制、检索精度与 token 效率。
> 架构原则来源：`D:\CNC_Foreign_Trade\gpt advices\optimized_advice.md`。

## 〇、Git 分支导航

| 分支 | 内容 | 说明 |
|---|---|---|
| `main` | 2026-12-14 的初代 workflow / YAML / `03_skills` 版本 | 原样保留未动 |
| `v3.0` | `D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0` 原封不动的基线导入（commit `8f6985c`） | 包内容平铺在分支根目录，便于直接 diff |
| `v3.1` | 从 `v3.0` 拉出的优化版（当前分支） | `git diff v3.0..v3.1` 可审查全部改动 |

查看对比：
```bash
git -C "D:/CNC_Foreign_Trade/ys-trade-agent" diff --stat v3.0..v3.1
```
**注意**：本仓库工作树在 `v3.1` 分支时，`data/` 就是该分支的数据目录；原目录 `D:\CNC_Foreign_Trade\外贸获客Agent技能包_v3.0` 保持不动。不同分支切换会改变工作树 `data/` 内容，正式跑业务时建议选定一个版本分支稳定运行，并用 `YSLG_HOME` 在测试时隔离数据。

## 一、30 秒上手（工具层）

以下命令只需 Python 标准库（Python 3.9+），在任意当前目录执行均可：

```bash
PACK="D:/CNC_Foreign_Trade/ys-trade-agent"

# S1：一条命令拿场景+零件+词变体（替代 v3.0 的 resolve/scenario/terms 三次往返）
python "$PACK/tools/yslg.py" kb pack "轮毂转接法兰 wheel brand" --region "Germany"
python "$PACK/tools/yslg.py" kb scenario APP-HUB-002 --short
python "$PACK/tools/yslg.py" kb profile --section proofs

# 关键词与开发信 lint（--pretty 可放任意位置）
python "$PACK/tools/yslg.py" lint terms --query '"wheel spacer" (brand OR OEM) Germany -alibaba -"machine shop"'
python "$PACK/tools/yslg.py" lint matrix brief.json --pretty

# CRM（写操作必须走 yslg.py；文件锁 + 原子替换 + Schema 校验）
python "$PACK/tools/yslg.py" crm dedupe acmewheel.com
python "$PACK/tools/yslg.py" crm today
python "$PACK/tools/yslg.py" crm review --pretty

# 若数据来自 v3.0 旧格式：先只读预检，确认 ready_to_apply 后应用（自动备份）
python "$PACK/tools/yslg.py" crm migrate
python "$PACK/tools/yslg.py" crm migrate --apply

# 导出 Excel（仅导出需 openpyxl）
python "$PACK/tools/yslg.py" crm export-xlsx "D:/CNC_Foreign_Trade/线索导出_20261226.xlsx"
```

## 二、安装技能到各平台（用脚本安全安装，自动备份旧副本）

v3.1 统一入口脚本：`scripts/install.py`（纯标准库，不用 `rm -rf`，旧目录自动移入时间戳备份目录，并自动把技能正文里的默认工具路径替换为 `--pack` 的实际路径）。

### WorkBuddy（用户级技能目录已修正为 `.workbuddy-ai`）
```bash
# 先预演（不写盘）
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target workbuddy --dry-run
# 正式安装 8 个共享技能到 C:/Users/brycen/.workbuddy-ai/skills/（装完需新开会话/刷新技能）
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target workbuddy --pack "D:/CNC_Foreign_Trade/ys-trade-agent" --mode copy
```
- v3.0 安装到的 `~/.workbuddy/skills/` 在当前 WorkBuddy 会话中未被加载；v3.1 默认装 `~/.workbuddy-ai/skills/`（或加 `--project-dir` 装到项目 `.workbuddy-ai/skills`）。详见 `workflows/adapters/workbuddy.md`。

### Hermes Agent（1 个总编排器 + 阶段技能子代理）
Hermes 里就是「总编排器 + 其它 subagent/skill」形态：
- 主编排器 Agent：`yongsheng-leadgen`（来自 `hermes/yongsheng-leadgen/`，用 `delegate_task` 派阶段子代理，用 `terminal` 串行执行 CRM，用 `cronjob_manage` 做只读定时清单）；
- 7 个阶段 Skill：`campaign-brief` / `lead-search` / `lead-evaluator` / `contact-finder` / `cold-email-writer` / `crm-keeper` / `taxonomy-curator`。

```bash
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target hermes --pack "D:/CNC_Foreign_Trade/ys-trade-agent" --mode copy
hermes skills list   # 应看到 8 个 Category=leadgen、Status=enabled
```
**提醒**：本机 Hermes 当前原有 `leadgen` 目录是指向旧文件夹 `外贸获客Agent技能包_v3.0` 的符号链接，v3.1 审查与开发过程**没有改动你的线上 Hermes 安装和旧 v3.0 数据**。等你确认要切换时执行上面的命令即可（旧符号链接会自动备份，不会删目标文件）。`--mode link` 可在测试期直接软链到本仓库分支。详见 `workflows/adapters/hermes.md`。

### DeepSeek Harness / 其他 Agent（优化 Skill 包 + 可运行编排参考）
```bash
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" --target custom --dest "<HARNESS_SKILLS_DIR>" --pack "D:/CNC_Foreign_Trade/ys-trade-agent" --mode copy
```
Harness 编排接入用 `workflows/harness_workflow.py`（真实可运行、已用 mock 子代理与模拟人工回调测试）：平台只需提供 `spawn_fn`（子 Agent 调用）与 `confirm_fn`（人工审批节点）两个回调。详见 `workflows/adapters/deepseek_harness.md`。

## 三、目录结构与架构（严格不变）

```
ys-trade-agent/                       分支根目录 = 技能包根目录 $PACK
├── README.md                         本文件
├── skills/                           8 个精简 SKILL（总控 + 7 阶段，按需读 references）
├── tools/yslg.py                     确定性工具层（kb / score / crm / lint，仅标准库）
├── knowledge/                        四维知识库 + 检索/排除规则（只经 kb 检索）
│   ├── market_taxonomy.json          维度 A：23 L1 → 67 L2 → 84 L3 场景码
│   ├── acquisition_index.jsonl       84 个场景 × 统一 30 字段获客规则（v3.1 已清洗污染与占位）
│   ├── component_catalog.json        维度 B：场景 → 非标零件族 / 形状
│   ├── company_profile.json          维度 C：能力、限定红线、签名预设、4 项待核实
│   ├── buyer_profiles.json           维度 D：客户类型、角色、采购/同行信号、认证门槛
│   └── search_rules.json             拼词构件 vs 执行组区分、否定词、禁用词、来源
├── schemas/                          4 份 v3 schema（内容 v3.1）+ 模板字段字典与映射
│   ├── campaign_brief.v3.schema.json / lead_record.v3.schema.json
│   ├── contact.v3.schema.json / activity.v3.schema.json
│   ├── template_fields.json          原 Excel 模板 78 字段 / 17 枚举 / 漏斗 / 状态流（模板未改）
│   ├── template_fields_flat.json     v3.1 新增：78 字段扁平导出（带列字母、下拉选项与写入命令）
│   └── template_to_v3_mapping.json   48/16/14 列 → v3 字段映射
├── workflows/                        lead_generation.md + 3 个适配器 + 可运行 harness_workflow.py
├── hermes/yongsheng-leadgen/         Hermes 专用总编排器 + stage_prompts + handoff_schemas.json
├── scripts/                          install.py（安全安装）/ export_template_fields.py（字段导出核对）
├── tests/test_v31.py                 标准库回归测试（20+ 测试组，含并发/门禁/mock 全流程/三类冒烟）
├── docs/                             SKILL_MAP / TOKEN_DESIGN / PAINPOINT_FIX_MAP / V3_1_CHANGELOG
├── data/                             CRM JSONL 与草稿（不手改）；预置 17 个历史去重域名
└── research/                         v3.0 基线保存的历史网页取证快照（仅存档，非运行依赖）
```

## 四、工作流与确认点（一句话版）

完整链路：`我销售 X，想开发 Y 地区 Z 客户` → **S1** 零件机会四问 + 8–12 组关键词自检建档 → **S2** 搜索采集（每子代理 ≤5 家，总控串行 `add-lead`）→ **S3** 七页取证 + 同行三态 + 五维评分（`apply-evaluations`）→ **S4** 仅 A/B 档挖公开联系人（五级置信）→ **S5** ≤100 词开发信与 +3/+7/+14 跟进 → ⛔ **确认点②** 五段确认卡逐封审核、用户批准、用户手动发送 → **S6/S7** `crm today` 跟进与 ⛔ **确认点③** 报价拍板 → **S8** 累计漏斗复盘与按需知识补丁。

- **两个硬停确认点**：② 开发信（工具强制 lint、邮箱可发、90 天核查、draft 哈希与 `email_approved` 凭据匹配）、③ 报价（正数报价金额与用户拍板 `quoted` 活动记录）。
- **自动门**：S1 矩阵自检（`lint matrix` + `add-campaign` 写 `matrix_self_check`），通过直接开搜；机会低或 `tier=D` 高门槛场景先停下说明。
- **子代理不碰 CRM 写**：消除 v3.0 在 Hermes 并发子代理下 `read-modify-write` 覆盖丢数据与 ID 竞态。

## 五、公司能力档案口径（v3.1 更新）

依据用户 2026-12-26 确认背景 + `optimized_advice.md` 防夸大要求（详见 `knowledge/company_profile.json`）：
- 公司：宁波甬升机械（Ningbo Yongsheng Machinery Co., Ltd.），2004 年成立，官网 `ysjxgs.cn`；主营非标精密零件定制加工。
- 设备：`35+` CNC 车床、`8` 台 CNC 加工中心（与车床分列，非包含关系）、`6` 台自动车床——用户本轮已确认为**走刀式自动车床**，原官网机型表述冲突关闭（对外统一写 `6 automatic lathes`，不写 Swiss-type）；加工中心最大工件 800×600 mm；微小件从 Ø1 mm 起。
- 精度与质控：±0.005 mm 对外默认仍按 advice 写**加工中心定位精度**并注明零件公差按图纸确认（用户背景虽写尺寸精度，此默认保护已记录在档案，特定图纸订单经用户明确确认才可改口径）；Ra 0.4 限小件车削；全部零件尺寸与形位公差全检（CMM/投影仪），入厂到成品全流程质控。
- 团队与联系：技术人员 10+（官网）；总人数 30–40 用户已确认（官网未披露，默认内部参考，写进信需用户本轮授权）；两个公开/确认发件预设：`liyonggui@ysjxgs.cn / +86 182 6262 9995`（与默认 `owner=liyonggui` 一致）与官网 `lizhanzheng@ysjxgs.cn / +86 134 8668 7513`。开发信默认不写签名块，由邮箱客户端追加；正文写签名时使用无占位符 `signature_presets`。
- 剩余 4 项待核实（`open_verifications`）：是否持有体系认证、对外承诺打样交期/MOQ、表面处理外协细节、到港实际距离/时效。**任何未核实认证名连否定句都不写进开发信。**

## 六、模板字段交付物（用户要求第 4 点）

原模板 `D:\CNC_Foreign_Trade\【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx` 本身未修改，字段已用零依赖脚本逐列核验一致（48 + 16 + 14 = **78 字段**、**17 组枚举**）：
- `schemas/template_fields.json`：原字段字典（中文名、key、顺序、类型、必填、填写方、说明、示例、枚举引用）。
- `schemas/template_fields_flat.json`：v3.1 扁平清单（额外含列字母、`enum_options` 具体选项数组、v3.1 存储文件与对应 `crm` 写入命令），可直接导入 JSON 系统。
- 生成 JSON 或 CSV 并核对真实模板：
  ```bash
  python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/export_template_fields.py" --format json --verify-template "D:/CNC_Foreign_Trade/【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx"
  python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/export_template_fields.py" --format csv --out "D:/CNC_Foreign_Trade/模板字段78列.csv"
  ```

## 七、运行测试

纯标准库 `unittest`，所有写入测试都在临时目录运行，**不碰仓库真实 `data/` 与 `knowledge/`**：
```bash
cd "D:/CNC_Foreign_Trade/ys-trade-agent"
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## 八、已知边界（如实说明）

- **不内置爬虫、不自动发信**：真实搜索/网页浏览依赖宿主平台的 `WebSearch/WebFetch`（WorkBuddy）、`web_search/web_extract` 或浏览器工具（Hermes）等；手动发送后用户确认才推进状态。无搜索能力时停止采集并请用户提供名单。
- 本版数据仍存 JSONL（沿用架构，不迁数据库）；通过文件锁、原子替换与总控串行写支持单机多进程/多子代理协作。大规模团队并发仍建议后续再评估数据库 API。
- `openpyxl` 当前机器默认 Python 未预装（只影响 `export-xlsx`，安装 `pip install openpyxl` 即可）；其余命令和 `crm migrate`、字段核对、测试零第三方依赖。
- v3.1 不自动合并知识补丁：`taxonomy-curator` 只提案，必须用户批准后由 `kb apply-patches --apply` 合并并自动备份。
