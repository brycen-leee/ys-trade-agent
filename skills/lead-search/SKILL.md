---
name: lead-search
description: 线索搜索采集（v3.1）。按已自检关键词矩阵搜索产品公司、排除平台店与加工同行、提取证据并去重入库。
agent_created: true
---

# 线索搜索采集（lead-search v3.1）

> `$Y` = `python "D:/CNC_Foreign_Trade/ys-trade-agent/tools/yslg.py"`。只做发现与初筛，不评分、不挖邮箱。

## 0. 执行模式（先分清）
- **子代理模式**：只返回 `{"candidates":[...], "query_stats":[...], "notes":"..."}` JSON（**不给 `lead_id/status`、绝不跑 CRM 写命令**），由总控写库。
- **直接模式**：你自己串行执行第 4 步 `crm add-lead` 入库并回填 `lead_id`。

## 1. 搜索与省 token
1. 先确认有搜索/联网工具（WorkBuddy `WebSearch`、Hermes `web_search`、或浏览器搜索）。无联网能力立即停止并回复：
   `当前环境无法联网搜索。请把 Google 搜索结果、展会参展商名单或公司清单发我，我来整理、去重并进入评估。`
2. **搜索 API 优先**：`WebSearch` 设 `count=6–8` 或 `web_search(query=..., limit=8)`；只有 JS/点击详情才用浏览器。正文核验限长：Hermes `web_extract(urls=[...≤5], char_limit=2000)`；`WebFetch` prompt 限定「只抽主营产品/金属件/规模要点 ≤200 字，不贴原文」。
3. **页码如实写**：用 API `limit` 时无真实 Google 页码，不要伪装 `@p2`；写原 `query` 或 `@top8`（只有真实分页才写 `@p2`）。复盘聚合会自动剥离 `@p数字`。
4. 每子代理领 2–4 组矩阵 `query` 原文（排除词已在 query 内）；单市场一轮 ≤20 组查询，首批 ≤50 家去重后新公司。候选不足换 `identity` 词/相邻客户类型，连续 2 轮 <10 家回 S1 调词或换地区，不降质凑数。

## 2. 初筛排除规则
- **排除 B2B 平台/商品页**：Alibaba、Made-in-China、1688、AliExpress、DHgate 店铺/商品页、Amazon/eBay 商品详情页；黄页目录只作跳板，查到公司官网后 `website/domain` 用**公司自身域名**。
- **保留 Shopify/独立站品牌**：用 Shopify 建站的自有品牌 DTC 官网**是目标客户**（旧版「含 shopify 跳过」已废止），不要把独立品牌站当平台店排掉。
- **明显同行跳过**：标题/首屏主营 `CNC machining service / machine shop / contract machining / precision machining supplier` → 跳过计入同行数。有自用 CNC 但主营卖产品的保留。
- **疑似同行保留**：产品+加工并重 → 保留，`competitor_hint="suspected"`（枚举 `none/suspected/competitor`），交 S3 判定。
- **超大厂**：明显大型跨国集团（规模远超中小批承接）只记名不深挖，优先中小品牌/OEM。

## 3. 候选 12 字段与 `source_channel` 映射
每家输出：`company_name, domain(小写去www/协议), website, country, one_liner(一句话主营产品), customer_type_guess, metal_part_signal(具体金属件线索), query_used, lead_source_url, source_channel, evidence`（1–2 条，每项含 `claim, source_url, source_type` 取 `search_snippet` 或 `official_website`）；可选 `country_iso2, batch_no(整数), query_source_row, notes`。

`source_channel` **必须用中文枚举**（矩阵 `source` → 入库值）：
`Google`→`Google搜索`（地图用 `Google Maps`）、`展会名录`→`展会名录`、`众筹平台`→`众筹平台`、`LinkedIn`→`LinkedIn`、`海关数据`→`海关数据`、`App Store`→`App Store`；行业目录按平台取 `Europages/Kompass/ThomasNet` 或 `行业目录`。

## 4. 总控/直接模式入库
把返回的候选数组转为 `add-lead` 输入（单对象或数组，支持一批原子写入）：
- 补 `campaign_id`（必须已 `add-campaign` 自检的真实计划；伪造 `campaign_id` 工具拒收）、`main_business = one_liner`（确认卡概况必需）。
- 合并线索备注：`notes` 写入 `metal_part_signal` 与 `疑似同行-待核实`；有具体金属件事实可写 `demand_evidence:"潜在匹配"`（只能写 `已核实事实/强采购信号/采购信号/潜在匹配` 四值之一，不写 `"待核实"` 或句子）。
- 入库命令：`$Y crm add-lead batch.json`（或经 stdin 传数组）。返回 `{count, items:[{lead_id,domain,...}], skipped:[{domain,reason}]}`；`skipped` 里的 `duplicate_domain / historical_duplicate / domain_suppressed` 属正常去重，不重试硬塞。整批 Schema 校验失败则整批未写入，修正后重跑即可。
- 用 `items` 把 `lead_id` 回填到候选交 S3；每批一行汇报新增数、跳过数与主要跳过原因。

## 红线
- 无 `lead_source_url` 或 `evidence` 不入库；不凭记忆编造公司名、域名、国家或业务；不手改 `data/leads.jsonl`。
