---
name: lead-search
description: 按已自检建档的关键词矩阵执行 Google、展会名录、众筹平台、行业目录搜索，每批 5 家采集候选公司，只抽约定字段、丢弃网页原文；排除平台站与加工服务商，按域名查重后写入线索库。当用户说「开始搜索」「采集一批公司」「补搜」「线索不够，再找一些」或要把关键词变成公司名单时使用。无联网搜索能力时必须停下说明，不得凭记忆编造公司。
---

# 线索搜索采集（lead-search v3.0）

> **包路径 `$PACK`**：`D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0`（包移动后只改这一处）。在 `$PACK` 下执行 `python tools/yslg.py ...`；若本技能是安装到 `~/.workbuddy/skills/` 的副本，用绝对路径 `python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" ...`（工具自动以包目录为家，与当前目录无关）。

用最低上下文成本找到「可能买我们零件的公司」，每条都可溯源、可入库。**只做发现与初筛，不评分、不找联系人。**

## 输入

| 字段 | 来源 | 说明 |
|---|---|---|
| `keyword_matrix` | campaign-brief 自检建档（`matrix_self_check` 非空；未自检计划的线索会被 `crm add-lead` 拒绝） | 8–12 组 query + negative |
| `campaign_id`、`region_target`、`scenario_code` | campaign-brief | 入库用 |
| 场景 `channels` / `fairs` | `kb scenario CODE --short` | 决定去 Google / 展会名录 / 众筹 / 目录 |

## 步骤

### 第 0 步：能力预检
不能联网时立即停：
```
当前环境无法联网搜索。请把 Google 搜索结果、展会参展商名单或公司清单发我，我来整理、去重并进入评估。
```
不得凭记忆生成公司名或链接。

### 第 1 步：逐词搜索
- 每个词看前 3 页；第 1 页头部大厂只记名字不深挖；**第 2–4 页的中小公司是主力**。
- 结果被平台站淹没 → 追加 `-site:alibaba.com -site:made-in-china.com` 重搜一次（不改主 query）。
- 记录每个词的产出：命中几家、同行几家、零结果（供复盘关键词效率）。

### 第 2 步：每批 5 家，只抽 10 个字段（原文立即丢弃）

`company_name`、`domain`、`website`、`country`、`one_liner`（一句话业务）、`customer_type_guess`、`metal_part_signal`（有无非标金属件迹象，写具体物）、`query_used`（含 `@p2`）、`lead_source_url`、`batch_no`

每批结束一行进度：`【批次】2/6 已采集 10 家，去重后 9 家`。
不粘贴、不复述网页原文。

### 第 3 步：排除与查重
- **平台站**：域名含 alibaba / made-in-china / 1688 / amazon / aliexpress / ebay / shopify 店铺 → 跳过。
- **明显同行**：标题或简介明说主营 `CNC machining service / machine shop / precision machining supplier / contract machining` → 跳过，计入该词「同行数」。
- **疑似同行**（产品+加工并重）→ 保留，`notes` 标 `疑似同行-待核实`，交评估判定。
- **查重**（必做）：`python tools/yslg.py crm dedupe <domain>` → `new` 才继续；`existing`/`historical` 跳过。

### 第 4 步：写入线索库
```bash
python tools/yslg.py crm add-lead batch_01.json
```
每批一个 JSON 数组或多文件逐个；`add-lead` 要求字段：
`campaign_id`、`company_name`、`domain`、`country`、`source_channel`、`query_used`、`lead_source_url`、`evidence`（首见页一句话 + 链接，`source_type:"search_snippet"` 或 `"official_website"`，`confidence:"low"`）；可选 `website`、`region_state`、`main_business`(=one_liner)、`upstream_role`(=customer_type_guess)、`notes`(`metal_signal: ...`、`疑似同行-待核实`)、`batch_no`、`query_source_row`（如 `APP-HUB-002#identity`）、`demand_evidence:"待核实"`。
工具返回 `lead_id`、`status=待筛选`；重名域名会被拒。

### 第 5 步：数量控制
- 单轮每市场 ≤20 组查询，首批 ≤50 家。
- 候选 <10 家 → 追加变体词（换 identity/signal 词、换渠道），不降质凑数；连续 2 轮不足 → 回 campaign-brief 改矩阵。

## 输出（候选，交接给 lead-evaluator）

```json
{"lead_id":"LEAD-20261220-001","campaign_id":"CAM-DE-HUB-01","company_name":"Acme Wheel GmbH","domain":"acmewheel.de","website":"https://www.acmewheel.de","country":"Germany","one_liner":"Forged wheels and hub-centric spacers for tuning shops","customer_type_guess":"终端品牌方","metal_part_signal":"自述 spacer 产品线为铝 CNC 件","query_used":"(\"wheel spacer\" OR \"wheel adapter\") (brand OR manufacturer) sourcing Germany @p2","lead_source_url":"https://www.acmewheel.de/products","dedup_status":"唯一","batch_no":1,"status":"待筛选"}
```

## 质量红线

- 每条必须有 `lead_source_url`；没有链接的线索作废。
- 不编造公司名、域名、国家、业务描述；不整段粘贴网页。
- 同一轮内同一公司只出现一次；`crm dedupe` 未做不得入库。
- 头部大厂（员工规模远超我方承接）只记录不评估。
- 入库后不手改 `data/leads.jsonl`。

## 失败处理

| 情况 | 处理 |
|---|---|
| 无法联网 | 停止，请用户提供名单/搜索结果 |
| 某词全是同行 | 记 `wasted_candidate`（写进批次日志），复盘交 curator 标废弃 |
| 平台站占多数 | 加 `-site:` 重搜一次，仍不行换词 |
| 网站打不开 | 仍记域名与首见链接，交评估降级 |
| 候选不足 | 追加变体；2 轮不足回 campaign-brief |
