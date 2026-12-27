# Token 与上下文效率设计（v3.1 · 含实测对比）

> 用户核心痛点：行业类目体系大，塞进上下文会迅速浪费 token 并稀释注意力。v3.1 **不改变四层知识与工具检索架构**，通过「精简常驻 L0/L1 + 合并 S1 检索往返 + 网页限长抽取 + 子代理只回交接物 + 总控串行写库」减少真实 token 消耗。

## 一、三层渐进披露（L0 / L1 / L2 / L3）

| 层 | 内容 | 何时进入模型上下文 | 成本控制手段 |
|---|---|---|---|
| **L0 常驻描述** | 8 个技能 frontmatter 的 `name + description` | 会话开始就在技能列表里常驻（**每轮都在**） | v3.1 把 8 条描述压到只保留触发场景与核心动作，不写工作流全文 |
| **L1 技能正文** | 各 `SKILL.md` | 技能被触发时加载一次 | 只留高频命令、准入规则、输出契约；详细示例/参数表移到 L2 references，消除 L1 与 references 之间重复段落 |
| **L2 参考文件** | `references/*.md` | 仅在 SKILL 正文明确指向且确需细节时 Read / `skill_view(file_path=...)` | 按需读一份；评分规则、补丁格式、命令全参等分文件，不全量塞进 SKILL |
| **L3 知识数据** | `knowledge/*.json(l)` | **从不整读文件**，只通过 `yslg.py kb ...` 返回裁剪字段 | 每次返回 1–3 个场景或单一 section；`--compact` / `--short` / `proofs` 小切片 |

## 二、本机实测字节对比（UTF-8 字节，Python 脚本实测）

### 1. L0 + L1 体积（v3.0 分支文件 vs v3.1 工作树）

| 指标 | v3.0 | v3.1 | 变化 |
|---|---:|---:|---:|
| 8 个 `description` 行总字节（常驻 L0） | **4,074 B** | **1,259 B** | **-69.1%** |
| 8 个完整 `SKILL.md` 文件总字节（含 frontmatter，触发后加载） | **72,109 B** | **48,706 B** | **-32.5%** |
| 单项示例：`lead-gen-orchestrator` | 12,773 B | 7,935 B | -37.9% |
| 单项示例：`cold-email-writer`（消除与 playbook 重复） | 11,873 B | 6,218 B | -47.6% |

`tests/test_v31.py` 中有回归断言：8 个 `SKILL.md` 总体积必须 `< v3.0 × 0.7`，防止后续维护又把 L1 塞回臃肿状态。细节参数表并未丢失——它们下沉到了 `skills/crm-keeper/references/commands.md`、`skills/taxonomy-curator/references/patch_format.md`、`email_playbook.md` 等 L2 文件，只有真正需要时才加载。

### 2. S1 检索往返与知识切片字节（同一关键词场景实测）

| 命令组合 | 工具调用次数 | 输出总字节 |
|---|---:|---:|
| v3.0：`kb resolve "wheel hub Germany"`（1,076 B）+ `kb scenario APP-HUB-002 --short`（944 B）+ `kb terms APP-HUB-002 --region Germany`（1,174 B） | 3 次 | **3,194 B** |
| v3.1：`kb pack "轮毂转接法兰 wheel brand" --region Germany` | **1 次** | **2,869 B** |

`kb pack` 把 JSON 字节减少 **10.2%**，更重要的是**工具往返/模型思考轮次减少 67%**（3 次 shell 调用 + 3 段工具回包开销 → 1 次）——每省一轮工具调用，实际省下的还不止这几百字节 JSON，而是下一轮 prompt 里重新携带的历史对话 token。

其他按需小切片实测输出字节（本机 Windows）：

| 命令 | 字节 | 使用场景 |
|---|---:|---|
| `kb rules --set search`（全量） vs `kb rules --set search --compact` | 4,397 → **2,161 B（-51%）** | S1 查词规则时优先用 `--compact` |
| `kb rules --set buyers`（全量） vs `--compact` | 5,325 → **4,220 B** | S3/S4 每子代理最多查一次 `--compact` |
| `kb profile --section proofs` | **1,018 B** | S3 写 `yongsheng_proof` / S5 写信（替代读 capabilities 3.3KB 或全档案） |
| `kb profile --section guardrails` | **1,812 B** | 需要核对绝对禁写清单时 |
| `kb profile --section identity` | **619 B**（v3.0 命令有 bug 返回的是目录列表） | 查公司身份 |
| `kb scenario APP-XXX --short` | ~1.1–1.5KB（已含 `parts`） | 已知场景码直接查，不用再单独读 catalog |
| `crm today --compact`（实测 88 条到期任务） | **23,819 B**（全量 33,875 B，**-29.7%**） | 每日清单先看 `by_action/by_status` 摘要 + 精简任务；详情再跑全量 |
| `crm review-card <id> --markdown` | **4,410 B**（JSON 5,083 B） | 确认点②直接展示固定五段卡原文，避免 Agent 自行拼格式漏段 |
| `yslg.py doctor` | **1,643 B** | 安装后/排障时一次自检（Python/知识库/Schema/技能/模板/数据锁） |

## 三、网页抽取是最大的 token 变量（v3.1 硬约束）

搜索与读官网往往一次吃掉几万 token，比 SKILL 本身大得多。v3.1 在 SKILL 与 Hermes 总控统一规定：

1. **搜索 API 优先于浏览器截图/全文**：平台工具名见 `workflows/capability_map.md`（如 WorkBuddy `WebSearch` `count=6–8`、Hermes `web_search(query, limit=8)`）。只有 JS 页面、强交互或验证码场景才上浏览器。
2. **正文抽取必须设长度上限**：
   - Hermes `web_extract` 源码默认 `char_limit=15000`（每页！传 5 个 URL 最多能回 7.5 万字符进上下文）。v3.1 所有 SKILL 与 Hermes 总控统一要求显式传 **`char_limit=2000~2500`**，`urls` 每批 ≤5 个。
   - WorkBuddy `WebFetch`：在 `prompt` 里明确「只提取字段 A/B/C 的事实要点与对应 URL，总字数 ≤250 字，禁止粘贴原文段落」。
3. **原文即弃**：子代理只把结论与 ≤6 条 `evidence`（`claim + source_url`）带回主会话；主会话不再复述网页正文，也不为写开发信重读官网——S5 只拿 `email_brief`（6 字段）+ 主联系人 + `proofs`（约 1KB）。

## 四、为什么子代理不写 CRM 反而省 token 且更可靠

v3.0 让 Hermes 子代理自己跑 `crm add-lead/update/status/add-contact`：
- 子代理要把工具命令回包、报错、重试（`illegal_transition`、`duplicate_domain`）放进子上下文反复处理；
- 返回给主会话的 `candidates` schema 甚至没要求带 `lead_id`，主会话又得额外查询补 ID；
- 并发写会丢数据或重复写，排障要花大量对话 token。

v3.1 改为：**子代理只返回一次干净的交接 JSON**（`evaluations` 甚至不用猜 `grade/decision`）；主会话每条命令批量传数组（一次 `add-lead` 传 5–15 家，一次 `apply-evaluations` 传 5 家，`submit-review` 一步替代 `lint`+`写文件`+`status`+`review-card` 四次调用），直接拿工具权威结果。这同时削减了工具往返次数、错误重试率和状态不一致排查开销。

## 五、阶段预算与降级顺序（沿用并微调）

| 阶段 | 输入精简原则 | 预算参考（子代理/单阶段新增上下文） |
|---|---|---|
| S1 | `kb pack` 一次 + `opportunity_analysis` 按需读一次 | ≤2.5K |
| S2 | 2–4 组词/子代理，≤5 家候选返回 | ≤3K/子代理返回 |
| S3 | 5 家/子代理，能力+proofs 只查一次，`char_limit≤2500` | ≤2K 交接返回（页面处理在子代理隔离上下文内完成） |
| S4 | A/B 档，每家 ≤2 人，`titles` 按场景查一次 | ≤1.5K/家 |
| S5 | `email_brief`+主联系人+`proofs`，不读网页 | ≤1K/封（确认卡仅展示给人看，不回灌后续阶段） |
| S6/S7/S8 | 只传变更状态与聚合 `crm review` 指标 | ≤0.5–2K |

超预算降级顺序：① 减每子代理候选数（5→3 家）与每子代理关键词数（4→2 组）→ ② 子代理不读 L2 references（已够锚点）→ ③ 批次边界落库停轮，下一轮用 `crm today` 从 CRM 恢复进度（CRM 是唯一事实来源，断点续跑不依赖对话记忆）。
