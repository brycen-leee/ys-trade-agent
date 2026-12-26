# 客户类型与同行判定

> 核心问题不是「这家公司多大」，而是「**它生产的产品是否需要外购非标精密金属零件**」。
> 客户类型与角色定义以 `knowledge/buyer_profiles.json` 为准（`python tools/yslg.py kb rules --set buyers`），本文件是判定操作手册。

## 一、客户类型优先级（→ `account_segment` / 模板 `upstream_role`）

| 客户类型（模板值） | segment | 优先级 | 判断要点 |
|---|---|---|---|
| 终端品牌方 / OEM/ODM工厂 / 产品开发公司 / 模块集成商 | direct_buyer | 高 | 自有产品、按图采购零部件；决策链短 |
| Tier1供应商 / Tier2供应商 / 合同制造商 | potential_buyer | 高，需查准入 | 有零件需求，但可能有 IATF/ISO 准入与审厂 |
| 分销商/贸易商 | channel_partner | 中 | 通常只转售成品；**有自有品牌或私标计划**才优先 |
| 纯机加工厂 | competitor | 排除 | 主营对外提供加工服务 |
| 其他 | unknown | 待核实 | 信息不够不下结论 |

## 二、同行判定三步

1. **看主营**：首屏与 About 把什么放最前——卖产品还是卖加工能力？
2. **看产品页**：有没有具名产品系列？只有 Capabilities / Services / Industries 没有产品的，多半是加工服务商。
3. **看客户表述**：文案写 `we machine parts for…` / `send your drawing` 还是 `our wheels are used in…` / `our products…`？前者是服务商。

结论三选一（v3.1 统一在 `competitor` 字段传三态字符串给 `score` / `apply-evaluations`，工具自动派生 `competitor_state` 与 `competitor_flag`）：
- `competitor`：主营对外加工服务 → `competitor_reason` 写官网页面事实与链接；工具强制 `decision=exclude`（硬排除，`已评估-剔除`），不进联系人挖掘。
- `not_competitor`：有自用设备但主营卖产品 → `competitor="not_competitor"`，正常评分（`competitor_flag=false`）。
- `suspected`：产品与加工并重、主次不清 → `competitor="suspected"`（`competitor_flag=true`），工具给 `needs_manual_review` 留在 `待筛选` 复核清单，不进 A/B 档。

## 三、容易误判的情况

| 情况 | 错误做法 | 正确做法 |
|---|---|---|
| 品牌厂官网有 CNC 设备照片/车间页 | 当同行排除 | 看主营；自用设备 ≠ 不外购其他零件 |
| 公司名含 machining / precision | 直接排除 | 看产品页；有些产品公司名字带 machining |
| 分销商有自有品牌 | 当渠道放弃 | 有自有品牌按品牌方（direct_buyer）处理 |
| 集团既有产品又有代工 | 一刀切 | 按接触的部门/产品线判，记录双面属性，`suspected` |
| 加工商也卖标准件 | 当客户 | 主营仍是加工服务 → 同行 |
| 有自己在招的机械工程师 | 认为不外购 | 招工程师常意味着**要外购+自己做集成**，是外购信号 |

## 四、输出要求

- 每家必须有 `account_segment` 与 `upstream_role`，不得留空。
- 判同行时 `competitor_reason` 必须引用官网原文或页面结构事实。
- 疑似同行交用户；用户不在线时按 `needs_manual_review` 保留，不擅自删除。
