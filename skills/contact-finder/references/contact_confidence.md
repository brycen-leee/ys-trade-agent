# 联系方式置信等级（五级）

> 原则：宁可少一条，不可错一条。邮箱和电话不能靠猜。`email_status` 的值与 `schemas/contact.v3.schema.json` 一致。

## 一、五级定义

| `email_status` | 定义 | 证据要求 | `outreach_eligible` |
|---|---|---|---|
| `published_official` | 官网公开的个人邮箱（如 john@company.com） | 官网页面链接 | true |
| `published_business_contact` | 官网公开的商务联系人（姓名+职位+邮箱，或部门邮箱如 sourcing@） | 官网 Contact/Team 页 | true |
| `third_party_listed` | 第三方公开信息（展会名录、Europages、领英公开字段） | 第三方链接 + 来源说明 | true（注明来源） |
| `pattern_inferred` | 按邮箱格式推测（first@ / first.last@ / flast@） | 推测依据（必须有域名 + 人名） | **false** |
| `unverified` | 找到但无法核实 | 无/失败记录 | **false** |
| `not_found` | 查过但没找到 | — | false |

> 导出到 xlsx 模板时映射：前三者 → `已验证`；`pattern_inferred` / `unverified` → `未验证`；退信/失效 → `失效`（或 `退信`）。

## 二、来源查找顺序

1. 官网 Contact / About / Team / Press / Imprint 页（德企 Impressum 常列法人）。
2. 领英公司页与个人主页（免费账号可见姓名与职位，记录 URL）。
3. 展会参展商名录、行业目录（常带具名联系人）。
4. 邮箱格式推测（仅作候选，必须标 `pattern_inferred`）。
5. 邮箱验证工具（有条件时验证 MX/有效性）→ 结果写进 `checked_at`。

## 三、邮箱格式推测规则

只在已知「域名 + 人名」时用，列出候选并标 `pattern_inferred`：

```
first@domain.com      first.last@domain.com      flast@domain.com      first_last@domain.com
```

- 先确认域名有 MX 记录；无 MX 直接放弃该域名所有格式。
- 推测结果**不得**写为已验证，**不得**进自动发送清单（`crm add-contact` 对 `pattern_inferred` 自动置 `outreach_eligible=false`）。

## 四、角色与邮箱类型匹配

| 角色 | 优先邮箱 | 备注 |
|---|---|---|
| Founder / CEO | 个人邮箱 | 小公司最有效 |
| 供应链 / 采购负责人 | 个人邮箱或职位邮箱（sourcing@） | 职位邮箱可作回复入口 |
| 产品 / 工程负责人 | 个人邮箱 | 硬件初创常见 |
| 通用联系 | info@ / sales@ | 兜底，邮件末尾加「请转采购/工程负责人」 |

## 五、复验与失效

- 记录 `checked_at`；邮箱置信按 **90 天**有效，超期复验。
- 退信、失效 → `email_status` 改 `invalid`（xlsx 写 `退信`/`失效`），不再发送，并换该线索的下一个联系人。
- 电话/WhatsApp 用 E.164（带国家码）；无验证号码不作首选渠道。
- 合规：只使用公开商务联系方式；不购买/不抓取私人号码；开发信带退出句（见 cold-email-writer）。
