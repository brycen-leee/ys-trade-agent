# data/ —— 运行期数据（首次写入时自动创建）

> 由 `tools/yslg.py crm …` 维护；**不要手工编辑**。目录位置跟包走，可用环境变量 `YSLG_HOME` 指到别的包目录以隔离测试数据。

| 文件 | 写入命令 | 说明 |
|---|---|---|
| `leads.jsonl` | `crm add-lead` / `crm update-lead` / `crm status` | 公司线索，一行一个 JSON（字段见 `schemas/lead_record.v3.schema.json`） |
| `contacts.jsonl` | `crm add-contact` | 联系人；首个自动为 `is_primary=true` 并同步线索的主联系人 4 列 |
| `activities.jsonl` | `crm status` 自动追加（其他事件可由总控追加） | 状态变化流水 |
| `campaigns.jsonl` | `crm add-campaign` | 获客计划（含 `keyword_matrix`、`matrix_self_check`；矩阵未过自检不建档） |
| `dedupe_domains.txt` | 用户提供，一行一个域名 | 历史已开发域名；命中则 `crm dedupe` 返回 `historical` |
| `patches.jsonl` | `taxonomy-curator`（只追加） | 知识补丁；`status=pending_review → approved → applied` |
| `drafts/<lead_id>.json` | `cold-email-writer` / 用户确认前暂存 | 确认点②草稿；`crm review-card <lead_id>` 未传草稿路径时自动读取 |

## 迁移/初始化

- 全新开始：空目录即可，`data/` 会在第一次 `crm add-*` 时创建。
- 从历史已开发名单开始：把域名一行一个写入 `dedupe_domains.txt`。
- 导出给同事/给老板看：`python tools/yslg.py crm export-xlsx "D:/CNC_Foreign_Trade/线索导出_YYYYMMDD.xlsx"`（按模板生成）。
