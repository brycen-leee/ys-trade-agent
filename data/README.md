# `data/` — CRM 运行数据目录（v3.1）

> **唯一事实来源是这里的 JSONL 文件；xlsx 只是导出视图。所有写入必须经 `tools/yslg.py` 的 `crm` / `kb *-patches` 命令**——工具会在进程间获取文件锁（`data/.crm.lock`）并用同目录临时文件原子替换，同时做内置 JSON Schema 校验。不要手工编辑或用脚本直接追加任何 `.jsonl`。

| 文件/目录 | 维护命令 | 说明 |
|---|---|---|
| `leads.jsonl` | `crm add-lead` / `update-lead` / `apply-evaluations` / `status` 及专用状态命令 | 公司线索，一行一家；`lead_id` 由工具生成 |
| `contacts.jsonl` | `crm add-contact` / `update-contact`（`log-reply` 退信也会更新） | 联系人；每个 `lead_id` 最多一个 `is_primary=true` |
| `activities.jsonl` | 状态/审核/回复/报价命令自动写；补充事件用 `crm log-event` | `activity_id` 在锁内按日递增唯一分配，永不手改 |
| `campaigns.jsonl` | `crm add-campaign` | 获客计划（含 `keyword_matrix`、`matrix_self_check`） |
| `suppression.jsonl` | `crm suppress` / `unsuppress` / `log-reply`（拒绝退订与退信自动写） | 禁发名单（`active=false` 为软取消历史保留）；个人退订默认只封邮箱地址，域名禁发覆盖子域名 |
| `dedupe_domains.txt` | `crm import-historical`（或用户提供） | 一行一个历史已开发域名。**本分支已预置 17 个历史域名**（来自仓库 `main:06_assets/dedup_domains.csv`） |
| `drafts/<lead_id>.json` | Agent 写初稿后由 `crm submit-review` 校验入库（工具原子保存） | 每家公司当前活跃线程的一份待审核草稿；`crm submit-review <lead_id>` 不传草稿参数时读它 |
| `patches.jsonl` | `kb propose-patches` / `approve-patches` / `apply-patches` | 知识补丁（不直接手改）；用户批准并 `--apply` 后才会改 `knowledge/` |
| `backups/`（gitignored） | `crm migrate --apply`、`kb apply-patches --apply` 自动生成 | 迁移/合并前的原文件备份，可按时间戳回滚 |
| `work/`（gitignored） | 总控 Agent 存放阶段临时 JSON（如 `brief.json`、子代理批次文件） | 可随时清理的临时目录；长期事实都在上面正式文件里 |

## 初始化与迁移

- **全新环境**：空 `data/` 即可，工具首次写入自动建目录。若要使用历史已开发域名去重，跑 `crm import-historical` 导入。
- **从 v3.0 数据升级**：先 `$Y crm migrate` 只读预检（输出 `ready_to_apply` 与残余 schema 错误），确认后 `$Y crm migrate --apply`（自动备份原文件；有任何残余 schema 错误拒绝写入）。
- **多分支隔离**：Git 分支切换会改变仓库工作树 `data/` 文件内容。并行跑多个分支测试时设置环境变量 `YSLG_HOME` 指向临时目录（`YSLG_HOME` 下没有 `knowledge/` 时会自动读取脚本所在包的知识库）。
