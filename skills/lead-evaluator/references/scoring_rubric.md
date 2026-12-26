# 评分标准（100 分五维模型 · v3.1）

> 分数与决策只认 `yslg.py score` / `crm apply-evaluations`。维度子分给 **整数或字符串 `"unknown"`**；工具严格拒绝非整数（如 `"abc"`）、布尔值或超上下限数值（退出码 2，`invalid_score_input`），绝不按残缺小分硬给档位。

## 一、五维锚点

### 1. `manufacturing_demand` — 非标零件需求匹配（30 分）
| 分值 | 锚点 |
|---|---|
| 24–30 | 核心部件是非标精密金属件、按图/车型/规格定制，材质与结构落在 CNC 车/铣范围（法兰盘、轴套、壳体、转接件等） |
| 16–23 | 含明确金属结构/功能件，但定制程度、材质或加工工艺细节部分待确认 |
| 8–15 | 金属件以标准目录件、简单五金件为主 |
| 0–7 | 基本无金属定制件需求，或确认以塑料注塑/纯钣金/压铸为主且非我方目标件 |
| `unknown` | 产品页打不开且目录/领英/搜索摘要也无法判断主营产品 |

### 2. `outsourcing_likelihood` — 外部采购可能性（25 分）
| 分值 | 锚点 |
|---|---|
| 20–25 | 明确外购信号：官网供应商招募/采购门户、在招 Sourcing/Supply Chain/NPI、无自有机加工厂（品牌方/贸易型品牌商）、众筹新品进入量产寻源 |
| 13–19 | 间接信号：多产品线/多 SKU 频繁上新、多车型/多孔距定制、有代工迹象但未明示外购零件 |
| 6–12 | 有自有 CNC 车间（自用设备 ≠ 不外购），但品类跨度大、产能或特种工艺可能不足 |
| 0–5 | 明确自建全流程封闭产线且垂直整合度极高、无外购迹象 |
| `unknown` | 制造页、招聘页、供应商页与 About 均无有效信息 |

### 3. `process_capability_fit` — 甬升能力匹配（20 分）
对照 `kb profile --section capabilities`（能力事实）与 `capability_match.md`：
| 分值 | 锚点 |
|---|---|
| 16–20 | 铝/不锈钢/钛等车铣件，常规零件公差 ±0.01 mm 级配合、工件在 800×600 mm 内、打样到小中批，全部落在能力内（具体零件公差按图评估） |
| 11–15 | 大部分匹配，个别条件需外协/评估（阳极氧化/表面处理外协、磨削外协、接近 800×600 上限、薄壁变形风险） |
| 5–10 | 批量偏大（>2000 件/批）或公差/特种工艺要求需工程确认 |
| 0–4 | 明显不匹配（大批量冲压/压铸/注塑件、超重超大件） |
| `unknown` | 对方零件材质/尺寸/工艺需求尚未明确 |

### 4. `scale_and_repeatability` — 规模与复购潜力（15 分）
| 分值 | 锚点 |
|---|---|
| 12–15 | 多产品线、持续上新、复购明确；员工规模约 10–200 人（适配我方中小批定位） |
| 8–11 | 产品线较集中但生产稳定、客户存续时间长 |
| 4–7 | 项目型偶发需求；或规模 <10 人极小微（除非采购意图很具体） |
| 0–3 | 个人工作室；或规模 >200 人且准入严、对中小厂不友好 |
| `unknown` | About/LinkedIn/目录均查不到规模线索且无法用产品广度合理判断 |

### 5. `contactability` — 可触达性（10 分，S3 在 Contact 页取证后直接打分）
v3.1 起 **S3 本来就要读 Contact 页**，所以默认给数值分而不是留 `unknown`（消除旧版「因 contactability unknown 卡待筛选，但 S4 只跑 A/B 所以永远补不了」的死锁）：
| 分值 | 锚点 |
|---|---|
| 8–10 | Contact/Impressum 页有具名负责人/创始人/采购邮箱，或明确对应职位 LinkedIn 个人主页可触达 |
| 5–7 | 只有公开通用邮箱（`info@/sales@` 等），或只能找到公司 LinkedIn 主页面 |
| 2–4 | 仅有网站联系表单（无公开邮箱地址） |
| 0–1 | 官网无 Contact/表单，领英与目录也无任何公开联系入口 |
| `unknown` | Contact 页 403/打不开，且公司官网其他页面、领英、公开目录均未提供任何联系线索（此时留人工复核） |

## 二、档位、决策与状态映射（`score` 输出）

基础分档（无 `unknown` 且无 hold/排除时）：
| 条件 | `grade` | `tier`（模板列） | `decision` | `recommended_status`（v3.1） |
|---|---|---|---|---|
| total ≥ 85 | A | S | prioritize | `已评估-入围` |
| total 80–84 | A | A | prioritize | `已评估-入围` |
| total 65–79 | B | B | qualify | `已评估-入围` |
| total 50–64 | C | C | **nurture** | **`待筛选`**（人工复核/培育，不自动进 S4） |
| total < 50 | D | C | low_priority | `已评估-剔除` |

覆盖规则（优先级从高到低）：
1. **硬排除**（`competitor="competitor"`，或输入 `no_metal_need:true` / `no_verifiable_product:true`）：`grade=D, tier=C, decision=exclude, status=已评估-剔除`，同行一票否决优先于分数。
2. **任一维度 `unknown`**：给 `total_score=null`、`partial_score=true`（`known_subtotal` 保留已知小计供参考，但不是总分）、`grade` 最高压到 C（known subtotal 已达 A/B 段时压成 C，不装作完整 A/B）、`tier="C"`、`decision="needs_manual_review"`、`recommended_status="待筛选"`，自动设置今天到期的人工复核任务进入 `crm today`。
3. **疑似同行 `competitor="suspected"`**：在 unknown 规则之后覆盖——`decision="needs_manual_review"`、`status="待筛选"`，若 grade 为 A/B 压成 C，并标 `holds:["suspected_competitor"]`。需用户确认主营（卖产品还是卖加工）后重跑 `apply-evaluations` 更新 `competitor`。
4. **高认证门槛 hold**：`cert_gate ∈ {ISO13485, IATF16949, AS9100, HAF601}` 且不在 `user_approved_holds` 中 → 标 `flags:["cert_gate_high:..."]` 与 `holds:["cert_gate"]`，`decision="needs_manual_review"`、`status="待筛选"`（原因写明需用户批准，不会误放行给 S4）。
   - 用户明确拍板可投入后：总控跑 `crm approve-hold <lead_id> cert_gate` → 重新算分，此时若基础分达 A（≥80）压档到 `grade=B, tier=B`，`decision` 最多为 `qualify`（不进 `prioritize`），满足其他条件后转 `已评估-入围`。
   - `ISO9001`、`ASME/PED` 属于中门槛/条件性门槛（在 `entry_barrier` 按场景判断，非压力容器法兰不默认挂 ASME/PED），不触发高认证 hold，在 `notes` 提醒即可。

## 三、提交接口纪律

- **S3 推荐一条命令写库**：`crm apply-evaluations`（批量原子事务）内部调用 `_compute_score`，把 `score_components / total_score / fit_score / grade / tier / decision / iso_requirement / competitor_state / competitor_flag` 一次写全并做合法状态流转——**不要手工拼 `score` 返回值再分别 `update-lead` + `status`**（v3.0 那种三步法容易漏 `fit_score`、写错 `competitor_flag` 或在状态已变时报 `illegal_transition`）。
- `apply-evaluations` 正常用于当前状态为 `待筛选`（或对仍在 `已评估-入围` 的同档刷新）的线索；若线索已进入 `已挖联系人/已发送` 后才要重评，先人工确认状态意图，不要强行覆盖。
- `tier` 模板兼容口径说明：模板原 `tier` 列文字定义与 v3 五维映射存在历史差异，v3/v3.1 统一按上表 `S/A/B/C` 写入 `tier`（`S=grade A 且总分≥85`），评分优先级以 `grade` 与 `decision` 为准。

## 四、`email_brief` 六字段结构（`apply-evaluations` 对 A/B 强制非空）

`email_brief` 是一个对象（`null` 或完整对象；当 `decision` 为 `prioritize/qualify` 时必须是完整对象且六个字符串都非空）：

```json
{
  "their_product": "对方具名产品线，如 T6 forged multi-fitment wheels",
  "part_hypothesis": "推导的外购零件机会，如 6061-T6 hub-centric spacers in multiple fitments",
  "buying_context": "已取证背景，如 product page lists 6 fitments and Careers lists Sourcing Manager",
  "yongsheng_proof": "safe_proof_points 中取并带限定，如 machining centers with ±0.005 mm positioning accuracy — final part tolerance confirmed per drawing",
  "hook": "事实→需求→能力衔接句，如 multi-fitment wheels usually need small batches of several spacer sizes",
  "hook_source_url": "https://example.com/products/t6-line"
}
```

`hook_source_url` 必须是真实取证到的页面链接，不能填公司首页硬凑。`yongsheng_proof` 遵守红线：不写任何认证名，不把 ±0.005 mm 写成零件保证公差。
