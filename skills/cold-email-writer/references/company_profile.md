# 甬升机械 · 对外表述速查（开发信用，v3.1）

> 唯一事实来源是 `knowledge/company_profile.json`；实时口径用 `$Y kb profile --section proofs`（`safe_proof_points`+`must_qualify`）与 `--section guardrails`（绝对禁写）。本页只是便于人快速核对。

## 一、官网核实 / 用户确认可写（注意限定）

| 项 | 英文写法与来源 |
|---|---|
| 公司 | `Ningbo Yongsheng Machinery Co., Ltd.`，`since 2004`（官网），宁波（Ningbo, Zhejiang） |
| 设备 | `35+ CNC lathes`、`8 CNC machining centers`（官网；两者为官网分列设备，不是包含关系）、`6 automatic lathes`（v3.1 用户已确认 6 台为走刀式自动车床，对外统一写 `6 automatic lathes`，**不写 Swiss-type**） |
| 加工中心精度 | `machining centers with ±0.005 mm positioning accuracy — final part tolerance confirmed per drawing` |
| 加工行程 | `workpieces up to 800 × 600 mm on machining centers` |
| 微小件与粗糙度 | `small turned parts from Ø1 mm, surface finish down to Ra 0.4 on small turned parts`（Ra 0.4 必须限定 small turned parts） |
| 材料 | `titanium alloy, stainless steel and aluminum alloy`（官网已核实；碳钢/黄铜虽用户提供但官网未列，默认不作为主要卖点写，除非该订单材质已确认） |
| 工艺 | CNC turning, milling, turn-mill, drilling, tapping, boring；**磨削与阳极氧化等表面处理为外协**（写 `qualified surface-finishing partners` 或干脆不写自有表面处理线） |
| 检测 | `100% dimensional and geometric tolerance inspection with CMM and projectors`（官网写全检范围）+ 入厂到成品追溯（`incoming raw-material inspection to finished-part inspection, with full traceability`） |
| 市场 | `exporting to Europe, America, Japan and South Korea`（官网） |
| 案例行业 | `handheld beauty device aluminum housings`、`custom flanges and wheel components`、`microphone housings`（`safe_proof_points` 案例行业口径，不点客户品牌名） |
| 技术团队 | `over 10 technical staff`（官网） |

## 二、只能限定写 / 默认不写（需要用户本轮明确授权才解锁）

| 信息 | 规则 |
|---|---|
| ±0.005 mm（用户背景写尺寸精度） | 按 `optimized_advice.md` 防夸大痛点，默认仍写设备定位精度 `positioning accuracy` + `final part tolerance confirmed per drawing`。只有用户对特定图纸/订单明确确认保证公差后才可按授权表述（仍需不误导）。 |
| 员工总数 30–40 人 | 用户两次确认（含 2026-12-26），但官网未披露。默认内部画像参考，开发信里默认**不写总人数**；用户明确要求写团队规模时可写 `a team of around 30–40 people with 10+ technical staff`。 |
| 具体打样/大货交期天数 | 内部估计 3–7 天**不是对外承诺**，首封默认不写天数。 |
| MOQ / 起订量数字 | 未最终核实前不写具体 MOQ 数字（内部参考区间 1–50 / 50–500 / 500–2000 用来判断匹配度，开发信写 `small batches` / `small-to-medium batches` 即可）。 |
| 宁波港口距离/时效 | 只说位于宁波（宁波临港地理便利作内部背景）；具体几小时/多少公里未经核实不写。 |

## 三、绝不写（`never_claim` / lint 硬拦）

- 任何未核实认证名：`ISO 9001 / ISO 13485 / IATF 16949 / AS9100 / NADCAP / ISO 14001 / HAF601`（**连否定句也拦**）。回应认证问题标准口径：`We follow an incoming-to-final inspection process with full traceability. If your qualification requires specific approvals, we can align with your supplier qualification process.` 并转用户人工回复。
- `world-leading / largest / top / world-class / leading manufacturer / 20+ years`（写 `since 2004`）。
- 保证所有零件 ±0.005 mm 公差、自有磨削/热处理/阳极氧化产线、大批量量产承诺、点名未授权客户品牌。

## 四、客户问到认证/交期/表面处理怎么回（交用户或人工确认后发送）

| 客户问题 | 建议回复口径（不含未核实认证名时可直接用前半段） |
|---|---|
| 有没有 ISO / IATF 等证书？ | 先给可核实流程：`We follow an incoming-to-final inspection process with CMM/projector checks and full material traceability. We'll confirm specific approval requirements for your project with our team.` 然后**必须转用户向工厂确认真实持证情况**，不自行编「有/没有」。 |
| 打样多久？ | `Sample timing depends on the drawing and surface finish. Send the file and we'll confirm a schedule together with the quotation.` |
| 能不能做大货？ | `Our core focus is custom small-to-medium batches; for higher volumes we review tooling and process fit case by case.` |
| 能做阳极氧化/表面处理吗？ | `We machine and inspect parts to your drawing, and coordinate finishing processes through qualified partners.`（外协伙伴细节待工厂确认） |

## 五、签名（默认留空，预设无占位符）

- 默认不在 `body` 写签名块（邮箱客户端自动追加）。
- 仅用户明确要求正文带签名时，用 `kb profile --section contacts` 的 `signature_presets`：
  - **`liyonggui`（与默认 CRM `owner` 一致，用户 2026-12-26 确认）**：
    ```
    Best regards,
    Li Yonggui
    Ningbo Yongsheng Machinery Co., Ltd.
    liyonggui@ysjxgs.cn | +86 182 6262 9995 | https://www.ysjxgs.cn/
    ```
  - **`lizhanzheng`（官网公开联系人）**：
    ```
    Best regards,
    Li Zhanzheng
    Ningbo Yongsheng Machinery Co., Ltd.
    lizhanzheng@ysjxgs.cn | +86 134 8668 7513 | https://www.ysjxgs.cn/
    ```
- 选择哪个预设必须和实际发件邮箱一致（或向用户说明代发关系）；首行 `Best regards,` 单独成行供 lint 切分不计词。

## 六、当前剩余待核实事项（v3.1 已从 5 项减为 4 项：走刀式已由用户确认关闭）

1. 是否持有任何体系认证（未确认前邮件一律不写认证名）；
2. 正式对外承诺的打样交期与 MOQ（确认后可更新 `company_profile.json` 并放开限定）；
3. 表面处理外协伙伴与具体可做工艺清单；
4. 宁波工厂到港口实际距离/时效（若要写港口时效卖点）。
