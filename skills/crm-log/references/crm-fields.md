# CRM 字段

六类记录，用 `record_type` 区分。外贸跟单需要的报价、订单、发货、收款字段在 quote 和 order 里。

## company 公司

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 company |
| record_id | 公司 ID | string | 是 | 如 C-20261216-001 |
| name_legal | 法定名称 | string | 是 | |
| name_trade | 常用名 | string | 否 | |
| country | 国家 | string | 是 | |
| city | 城市 | string | 否 | |
| address | 地址 | string | 否 | |
| website | 官网 | string | 否 | |
| industry | 行业 | string | 是 | 对应 `knowledge/verticals.md` |
| company_type | 公司类型 | enum | 是 | 品牌商 / OEM / 经销商 / 工程承包 / 同行 / 未知 |
| employee_band | 人数区间 | enum | 否 | 1-5 / 6-20 / 21-100 / 100+ |
| revenue_band | 营收区间 | string | 否 | |
| founded_year | 成立年份 | integer | 否 | |
| import_evidence | 进口证据 | string | 否 | 提单摘要：品类、频次、供应商数 |
| source_channel | 来源渠道 | string | 是 | 海关提单 / 展商名录 / 协会 / 黄页 / 地图 / LinkedIn |
| source_url | 来源链接 | string | 是 | |
| peer_flag | 是否同行 | boolean | 是 | |
| notes | 备注 | string | 否 | |
| created_at | 建档日期 | date | 是 | |
| updated_at | 更新日期 | date | 是 | |

## contact 联系人

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 contact |
| record_id | 联系人 ID | string | 是 | |
| company_id | 公司 ID | string | 是 | |
| full_name | 姓名 | string | 是 | |
| title | 职位 | string | 是 | |
| department | 部门 | string | 否 | 采购 / 供应链 / 工程 / 管理层 |
| seniority | 层级 | string | 否 | |
| email | 邮箱 | string | 否 | 找不到写 null |
| email_source | 邮箱来源 | enum | 否 | 官网 / 推断 / 第三方库 |
| email_verified | 邮箱已验证 | boolean | 是 | |
| is_generic | 通用邮箱 | boolean | 是 | info@、sales@ 之类 |
| phone | 电话 | string | 否 | |
| whatsapp | WhatsApp | string | 否 | 只记公开号码 |
| linkedin_url | LinkedIn | string | 否 | |
| language | 沟通语言 | string | 否 | |
| timezone | 时区 | string | 否 | |
| is_decision_maker | 是否决策人 | boolean | 是 | |
| opt_out | 已退订 | boolean | 是 | 默认 false |
| notes | 备注 | string | 否 | |

## lead 线索

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 lead |
| record_id | 线索 ID | string | 是 | |
| company_id | 公司 ID | string | 是 | |
| primary_contact_id | 主联系人 ID | string | 否 | |
| part_category | 品类 | string | 是 | 对应 `knowledge/verified-parts.md` |
| part_name_en | 零件英文名 | string | 是 | |
| machining_form | 加工形态 | string | 否 | 回转体 / 盘类 / 壳体 / 轴类 / 板类 / 薄壁 / 异形 |
| material | 材料 | string | 否 | |
| tolerance | 公差要求 | string | 否 | |
| surface_finish | 表面要求 | string | 否 | |
| batch_size | 批量 | string | 否 | |
| annual_volume_est | 年用量估计 | string | 否 | |
| target_price | 目标价 | number | 否 | |
| currency | 币种 | string | 否 | |
| incoterm | 贸易条款 | string | 否 | FOB / CIF / DDP 等 |
| fit_verdict | 品类判定 | enum | 是 | 开发 / 降级 / 放弃 |
| score_total | 总分 | integer | 是 | |
| score_breakdown | 分项得分 | string | 是 | `采购证据=3;零件匹配=3;...` |
| grade | 档位 | enum | 是 | A / B / C |
| stage | 阶段 | enum | 是 | 新线索 / 已联系 / 已回复 / 已报价 / 样品中 / 试单 / 成交 / 失败 / 搁置 |
| owner | 负责人 | string | 是 | |
| next_action | 下一步 | string | 否 | |
| next_action_date | 下一步日期 | date | 否 | |
| lost_reason | 失败原因 | string | 否 | |
| blocker | 卡点 | string | 否 | |
| created_at | 建档日期 | date | 是 | |
| updated_at | 更新日期 | date | 是 | |

## activity 跟进记录

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 activity |
| record_id | 记录 ID | string | 是 | |
| lead_id | 线索 ID | string | 是 | |
| activity_date | 日期 | date | 是 | |
| channel | 渠道 | enum | 是 | email / whatsapp / linkedin / phone / meeting |
| direction | 方向 | enum | 是 | out / in |
| subject | 主题 | string | 否 | |
| summary | 摘要 | string | 是 | |
| result | 结果 | string | 否 | |
| next_step | 下一步 | string | 否 | |
| status | 状态 | enum | 是 | draft / sent / replied |
| attachments | 附件 | array | 否 | 相对路径 |

## quote 报价

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 quote |
| record_id | 报价 ID | string | 是 | |
| lead_id | 线索 ID | string | 是 | |
| quote_date | 报价日期 | date | 是 | |
| part_name | 零件名 | string | 是 | |
| drawing_rev | 图纸版本 | string | 否 | |
| material | 材料 | string | 是 | |
| qty | 数量 | integer | 是 | |
| unit_price | 单价 | number | 是 | |
| currency | 币种 | string | 是 | |
| incoterm | 贸易条款 | string | 是 | |
| lead_time_days | 交期天数 | integer | 否 | |
| validity_date | 有效期至 | date | 否 | |
| moq | 起订量 | integer | 否 | |
| tooling_cost | 模具或工装费 | number | 否 | |
| status | 状态 | enum | 是 | 草稿 / 已发 / 已回 / 失效 |
| notes | 备注 | string | 否 | |

## order 订单

| 键 | 中文 | 类型 | 必填 | 说明 |
|---|---|---|---|---|
| record_type | 记录类型 | string | 是 | 固定 order |
| record_id | 订单 ID | string | 是 | |
| lead_id | 线索 ID | string | 是 | |
| quote_id | 报价 ID | string | 否 | |
| po_number | 客户订单号 | string | 是 | |
| order_date | 下单日期 | date | 是 | |
| amount | 金额 | number | 是 | |
| currency | 币种 | string | 是 | |
| payment_terms | 付款方式 | string | 是 | T/T、L/C 等 |
| incoterm | 贸易条款 | string | 是 | |
| production_status | 生产状态 | enum | 是 | 待排产 / 生产中 / 检验中 / 待发货 / 已发货 |
| inspection_status | 检验状态 | string | 否 | |
| ship_date | 发货日期 | date | 否 | |
| tracking_no | 运单号 | string | 否 | |
| invoice_no | 发票号 | string | 否 | |
| payment_status | 收款状态 | enum | 是 | 未收 / 部分 / 已收 |
| paid_amount | 已收金额 | number | 否 | |
| balance | 尾款 | number | 否 | |
| notes | 备注 | string | 否 | |
