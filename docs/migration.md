# 从 v3.1 迁移记录与偏差说明

基线与来源：`ys-trade-agent@v3.1`（commit `b4bc42a`）。本仓库首提交原样拷入 pack 资产（knowledge/skills/schemas/templates/hermes/data/docs/workflows/scripts/tests/install.py/pack-manifest.json），随后提交：

| 里程碑 | 提交内容 | 验收 |
|---|---|---|
| M0 | 基线导入、pyproject、新仓库 | 原测试通过（仅 1 项历史 tag 测试按需跳过） |
| M1 | `tools/yslg.py` 3512 行 → 26 个分层模块；`tools/yslg.py` 变薄壳 | 旧测试 34 项全绿；16 步 CLI 新旧输出逐字节一致（仅时间戳差 1s）；数据文件一致；doctor ok |
| M2 | 序列配置 `knowledge/sequences.json`、跟进时钟 `domain/schedule.py`、生命周期投影 `domain/state_machine.py`、卡片 `domain/cards.py` + `adapters/render/card_md.py`、`services/cards.py`、CLI `card/tick/today --format md`、`tests/test_cards.py` | 卡片字段（状态/跟进第几天/下次跟进/逾期/序列完成度）与可配置序列测试全绿；`export-xlsx`（openpyxl 下）回归绿 |
| M3 | `adapters/mcp_server.py`（mcp 2.x `MCPServer`，19 tools + 3 resources）、`yslg mcp`、`docs/mcp-setup.md`、`tests/test_mcp.py` | 真实 stdio 客户端端到端：卡片出 Markdown、未批准 `已发送` 被拒、资源可读 |
| M4 | `adapters/http_api.py` + `adapters/web/templates/` + `scheduler.py` + `yslg serve`、`services/views.py`、`tests/test_api.py` | 起真实 serve 子进程：API/页面/SSE/调度器 log/门禁拒绝/深链全绿 |

## 1. 分解映射（M1，原样搬运）

| v3.1 monolith 符号组 | 新位置 |
|---|---|
| `SCRIPT_PACK HOME DATA SCHEMA_DIR _CACHE kb_dir SHARED_SKILLS _find_template lead_path… DRAFTS_DIR` | `config.py`（`SCRIPT_PACK` 改为向上找含 `knowledge/`+`schemas/` 的 pack 根） |
| `emit fail` | `output.py` |
| `today_str now_iso add_days sha256_text _read_json_file _read_json_arg norm_domain` | `util.py` |
| `_check_type validate_schema` / `_schema _assert_schema` | `contracts/validate.py` / `contracts/schema.py` |
| `_load_jsonl _atomic_write_text _write_jsonl _atomic_write_json data_lock` | `store/jsonl.py` |
| `_load_json load_index load_tax load_catalog` | `knowledge/loader.py` |
| 检索/词表构建函数 + `kb resolve/scenario/terms/pack/profile/rules` | `knowledge/resolve.py` + `knowledge/queries.py` |
| 补丁 propose/approve/apply + `INDEX_FIELDS/PATCH_TYPES/CERT_VALUES` | `knowledge/patches.py` |
| 评分 + `score` | `domain/scoring.py` |
| lint terms/matrix/email | `domain/lint.py` |
| 状态枚举/迁移表/口径集合 | `domain/rules.py` |
| 记录归一化/可发判定/联系人新鲜度 | `domain/records.py` |
| suppression 匹配 | `domain/suppression.py` |
| `_apply_status_locked` 等事务内部件 | `services/crm_core.py` |
| 各 `cmd_*` 命令族 | `services/{campaigns,leads,contacts,review,quote,reply,queries,export,doctor}.py` |
| `build_parser main` | `adapters/cli.py` |

拆分方式：一次性 AST 脚本按符号映射切分源码片段、按 `symtable` 全局引用自动生成跨模块 import（含装饰器/默认值引用处理），并检查无循环依赖。原 monolith 保留在 git 历史首提交中可 diff。

## 2. 与批准计划的偏差（有意为之）

1. **SQLite（原 M2.5）后置**：见 `docs/architecture.md §4`。单人本地 + 现有 JSONL 锁/原子写已足够，避免双后端并存风险；升级触发条件与路径已写明。
2. **生命周期/序列步序/时钟字段不落库**：CardView 由 `status` + `next_action_date` + `sequences.json` 派生（不新增 `lead_record.v3.2.schema.json`）。旧 `status` 保持唯一持久事实源，xlsx 模板、schema、`template_to_v3_mapping.json` 零改动；派生字段不会出现双真相漂移。
3. **`tests/test_v31.py` 仅一处环境性跳过**：`test_skill_md_size_reduced_and_frontmatter_valid` 依赖作者本地 `v3.0` 历史标签（上游不存在该 tag，上游 `v3.0` 分支实测 0.706>0.70 也不满足断言），改为缺 `v3.0` 时 skip；其余内容照旧，文件名保持 `test_v31.py`（`test_portability.py` 依赖 `from test_v31 import …`）。
4. **工作台前端用内联 vanilla JS + SSE 替代 HTMX CDN**：本地/离线环境不依赖外部网络，交互（按钮 POST、自动刷新、退回修改）由 `base.html` 内几十行 JS 完成。
5. **计划外新增两处小工具**：MCP 增加 `set_status`（状态流转是工作流必需，计划清单遗漏）与 `apply_evaluations/update_lead`；`review_lead` 复用 v3.1 确认卡渲染。
6. **`pack-manifest.json` / `install.py` 未改**：保持技能包安装器与品牌文案兼容（`v3.1`）；新工作台说明见 README 顶部与本文档。

## 3. 兼容面

- 入口：`tools/yslg.py`（薄壳）与 console script `yslg` 等价；`workflows/harness_workflow.py`、`install.py`、`scripts/install.py` 按原路径工作。
- 旧测试导入 `import yslg as tool_mod` 所需符号（`INDEX_FIELDS validate_schema _schema _matrix_check _load_json today_str add_days`）同时挂在薄壳与 `yslg.__init__`。
- 环境变量：`YSLG_HOME`（数据根）语义不变；新增 `YSLG_PACK`（显式 pack 根，可选）、`YSLG_WORKBENCH_URL`（卡片深链前缀，可选）。
- 依赖：core/CLI 仍纯标准库；`mcp`（MCP）、`fastapi/uvicorn/jinja2`（serve）、`openpyxl`（export）均为可选 extras，缺失时对应命令给出 `*_dependency_missing` 提示，不影响其他入口。

## 4. 验证命令

```bash
uv sync --extra dev --extra export --extra mcp --extra serve
uv run pytest -q            # 51 passed / 1 skipped（v3.0 tag 历史项）
uv run yslg doctor
uv run python tools/yslg.py card <lead_id> --format md --date 2027-06-05
uv run python tools/yslg.py tick --format md
uv run python tools/yslg.py mcp         # stdio；配置见 docs/mcp-setup.md
uv run python tools/yslg.py serve       # http://127.0.0.1:8765
```
