# DeepSeek Harness 适配器（v3.1）

> 按用户要求与 `optimized_advice.md` 原则：**在 DeepSeek Harness 这类外部 Agent 环境提供优化的 Skill 技能包 + 数据契约 + 确定性工具**；Workflow 不假定与 WorkBuddy 共用同一引擎文件，而是共享技能正文、知识、Schema 与 `yslg.py`，执行层各自适配。
> 本机未安装 DeepSeek Harness，所以 v3.1 **不再写一段充满未定义变量（如直接 `brief`、`lead_id`、隐式同步顺序执行 `crm status`）的不可跑伪代码**，而是提供：
> 1. 可安装到 Harness Skill 目录的完整技能包（通过 `scripts/install.py`）；
> 2. 一个**真实可运行、已在测试里用 mock 子代理回调端到端验证过的编排模块 `workflows/harness_workflow.py`**，Harness 侧只需把自己的子 Agent 调用与人工确认 UI 适配成两个回调函数传进去。

## 一、安装技能包到 Harness

```bash
# 把 8 个共享技能（含 lead-gen-orchestrator）复制到 Harness 的技能目录（自动备份同名目录）
python "D:/CNC_Foreign_Trade/ys-trade-agent/scripts/install.py" \
  --target custom \
  --dest "<HARNESS_SKILLS_DIR>" \
  --pack "D:/CNC_Foreign_Trade/ys-trade-agent" \
  --mode copy
```

- 目标目录即 Harness 配置的 skills 发现目录，安装后结构为 `<HARNESS_SKILLS_DIR>/lead-gen-orchestrator/SKILL.md` 等 8 个目录（不含 `hermes/yongsheng-leadgen`）。
- 脚本会把复制后的 `SKILL.md` 里的工具默认路径改成 `--pack` 的实际绝对路径，因此 Harness 里加载 `lead-gen-orchestrator` 后调 `tools/yslg.py` 会指向正确位置，数据与知识也在该包目录下。
- 若希望数据目录与代码目录分离（例如多实例测试隔离），在 Harness 进程环境设置 `YSLG_HOME` 指向目标数据/知识目录即可（`YSLG_HOME` 下无 `knowledge/` 时工具自动回退读取脚本所在包的知识库，有 `schemas/` 时优先读取该目录 schemas）。

## 二、Workflow 接入：用 `workflows/harness_workflow.py`

文件位置：`<PACK>/workflows/harness_workflow.py`（纯标准库）。核心类 `LeadGenWorkflow` 负责：
- 所有 `yslg.py` 调用通过 `subprocess.run` 传 JSON（UTF-8），并按业务需要把临时 JSON 写到 `data/work/<campaign_id>/`；
- 串行执行所有 CRM 写命令，检查返回码与错误 JSON（出错抛 `ToolCommandError` 并带工具返回的错误详情，不盲目继续下一步）；
- S1 自检建档 → S2 搜索批量入库并回填 `lead_id` → S3 分批评审并 `apply-evaluations` → S4 仅对 `已评估-入围` 找联系人 → S5 写信并 `submit-review`；
- **确认点②、③硬停**由注入的 `confirm_fn(gate_name, payload)` 控制：回调返回明确的人工结果状态前，函数绝不推进到下一步，绝不会出现「注释写着 await_human 但代码直接跑 `crm status --to 已发送`」的问题。

### 两个回调函数约定（Harness 集成时实现）

1. `spawn_fn(skill_name: str, context: str, output_schema: dict) -> dict`
   - 作用：启动一个名为 `skill_name` 的子 Agent（传入自包含 `context` 字符串与该技能应返回的 JSON Schema），等待子 Agent 完成后把其结构化 JSON 结果返回为 Python `dict`。
   - `output_schema` 对象由 runner 直接从 `<PACK>/hermes/yongsheng-leadgen/references/handoff_schemas.json` 加载并传入（与 Hermes 共用同一份交接契约，无需维护两套字段）。
   - 在 DeepSeek Harness 中，把这里替换为你 Harness SDK 的 workflow 子 Agent 调用（伪函数示意，按 Harness 实际 SDK 命名）：
     ```python
     import json, pathlib

     def harness_spawn(skill_name, context, output_schema):
         # 伪代码：换成 Harness 实际的子 Agent / task 执行 API
         result = harness.tasks.run(
             prompt=context,
             skills=[skill_name],
             output_schema=output_schema,
             # 如需在 Harness 侧限制预算可在此设；返回后必须已是 JSON dict 或 JSON 字符串
         )
         return json.loads(result) if isinstance(result, str) else result
     ```
   - 子代理 context 中由 `LeadGenWorkflow` 自动写好「先读 `<PACK>/skills/<skill_name>/SKILL.md`、只返回 JSON、禁止直接写 CRM」指令。

2. `confirm_fn(gate_name: str, payload: dict) -> str`
   - `gate_name="②_email_review"`（`payload` 为 `crm submit-review` 返回的五段确认卡）：
     - 用户确认文案**且已经在邮箱客户端手动发出** → 返回 `"approved_and_sent"`；
     - 用户确认了文案但还没发/想稍后手动发 → 返回 `"approved_only"`（runner 执行 `approve-email` 后干净停在等待手动发送状态，绝不擅自标 `已发送`）；
     - 用户要求修改 → 返回 `"changes_requested"`（runner 原样返回当前状态与草稿，留给下一轮改稿重审）；
     - 用户放弃本条 → 返回 `"abort"`（不推进状态）。
   - `gate_name="③_quote_decision"`（`payload` 包含 `lead_id` 与调用方传入的候选报价草稿）：
     - 用户明确给出最终报价金额等要素 → 返回 `"approved"`（runner 再执行 `crm decide-quote` 落库并转 `报价中`）；
     - 未拍板 → 返回 `"hold"`（保持 `已回复`）。

### 调用示例（在 Harness 的 Python Workflow 环境中）
```python
import sys
sys.path.insert(0, "D:/CNC_Foreign_Trade/ys-trade-agent/workflows")
from harness_workflow import LeadGenWorkflow

wf = LeadGenWorkflow(
    pack_dir="D:/CNC_Foreign_Trade/ys-trade-agent",
    spawn_fn=harness_spawn,
    confirm_fn=harness_confirm,  # 由 Harness 人工审批节点（如 interrupt/await_human）实现
)

summary = wf.run_full_campaign(
    product_sold="定制轮毂转接法兰",
    region_target="Germany",
    category_hint="wheel brand",
    max_s2_batches=1,          # 先小批量跑 1 批（≤5 家候选）验证闭环，确认无误再放大
)
print(summary)
```

`run_full_campaign` 返回包含 `campaign_id`、各阶段入库数、`evaluated` 工具结果、走到确认点②的结果列表（每条含公司名、官网、`outcome`：`sent / approved_waiting_manual_send / changes_requested / aborted`）的紧凑汇总，不会把网页原文灌进主上下文。

### 本地自检（无需 Harness）
```bash
python "D:/CNC_Foreign_Trade/ys-trade-agent/workflows/harness_workflow.py" --check-env --pack "D:/CNC_Foreign_Trade/ys-trade-agent"
```
`--check-env` 只跑只读的 `kb profile --section summary` 与 `crm review`，确认包路径、Python 与 `yslg.py` 可用。全流程逻辑的正确性在仓库 `tests/` 中通过 mock `spawn_fn` 与模拟人工回调覆盖测试。

## 三、与 WorkBuddy / Hermes 的边界

| 维度 | WorkBuddy | Hermes Agent | DeepSeek Harness |
|---|---|---|---|
| 触发技能 | `lead-gen-orchestrator`（8 个共享技能之一） | `yongsheng-leadgen`（Hermes 专用总控 + 7 阶段技能） | `lead-gen-orchestrator`（8 个共享技能之一） |
| 子代理执行 | 平台 `Agent` 工具（只返回 JSON） | `delegate_task(tasks=[...])`（只返回 JSON） | Harness 子 Agent API（注入 `spawn_fn`） |
| CRM 写入 | 总控串行跑 `yslg.py crm` | 总控串行跑 `yslg.py crm` | `LeadGenWorkflow` 串行跑 `yslg.py crm` |
| 确认点②③ | 对话硬停 + `submit-review/approve-email/decide-quote` 工具凭据 | 同左 | `confirm_fn` 人工节点 + 同一套工具凭据 |
| 每日提醒 | `automation_update`（只读清单） | `cronjob_manage`（只读清单） | Harness 原生定时器调 `crm today`（只读清单） |
