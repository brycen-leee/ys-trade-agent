# 甬升机械 · 对外表述速查（开发信用）

> 唯一事实来源是 `knowledge/company_profile.json`；本页只是写信用速查。实时校验用 `python tools/yslg.py kb profile --section guardrails`。

## 一、可放心写（官网可核实，verified=true）

| 项 | 英文写法 |
|---|---|
| 公司 | Ningbo Yongsheng Machinery Co., Ltd.，Since 2004，Ningbo, Zhejiang, China |
| 设备 | 35+ CNC lathes · 8 CNC machining centers · 6 Japanese automatic lathes |
| 加工中心精度 | machining centers with **±0.005 mm positioning accuracy** — final part tolerance confirmed per drawing |
| 加工范围 | workpieces up to 800 × 600 mm on machining centers |
| 微小件 | small turned parts from **Ø1 mm**, surface finish **down to Ra 0.4** |
| 材料 | titanium alloy · stainless steel · aluminum alloy |
| 工艺 | CNC turning, milling, turn-mill, drilling, tapping, boring（磨削/阳极氧化等表面处理为外协） |
| 检测 | 100% dimensional & geometric tolerance inspection；CMM + projectors；incoming material inspection → finished-part inspection, full traceability |
| 定位 | customized small-to-medium batch precision parts（打样 / 小批 / 中批） |
| 市场 | exporting to Europe, America, Japan, South Korea |
| 案例（写行业） | handheld beauty device aluminum housings；custom flanges & wheel components；microphone housings |
| 工程团队 | over 10 technical staff（官网） |

## 二、只能限定写（must_qualify）

| 想说的 | 必须带的限定 |
|---|---|
| ±0.005 mm | `positioning accuracy` + `final part tolerance confirmed per drawing` |
| Ra 0.4 | `on small turned parts`（自动车床段落） |
| 6 台自动车 | `6 Japanese automatic lathes`（不写 Swiss-type / through-feed，机型待工厂确认） |
| 10+ 技术员 | `over 10 technical staff, per our company profile` |

## 三、绝不写（never_claim）

- 任何未核实认证：ISO 9001 / ISO 13485 / IATF 16949 / AS9100 / NADCAP / ISO 14001（连否定句也不要写进开发信 —— lint 会报 `unverified_certification_claim`）
- `leading` / `world-class` / `top` / `largest` / `20+ years`（写 `since 2004`）
- 保证 ±0.005 mm 零件公差
- 自有磨削、阳极氧化、热处理产线
- 大批量量产能力
- 具体交期天数 / MOQ 数字（除非用户本轮确认；内部估计 3–7 天仅作参考）
- 点名客户品牌
- 员工总数 30–40（用户口述，官网未披露，内部参考）
- 宁波到港口的具体距离/时效

## 四、对方问认证/交期时怎么回

| 对方问 | 回复口径 |
|---|---|
| 有 ISO 9001 / IATF 16949 吗？ | 不声称持有；写「We follow an incoming-to-final inspection process with full traceability. If your qualification requires specific approvals, we can align with your supplier qualification process.」并转人工确认 |
| 打样多久？ | 「Sample timing depends on the drawing; send the file and we'll confirm schedule with the quote.」（不写具体天数，除非用户确认） |
| 能做大货吗？ | 「We focus on custom small-to-medium batches; volumes above that we review case by case.」 |
| 能做表面处理吗？ | 「Surface finishing is handled with qualified partners; we machine and inspect the parts to drawing.」 |

## 五、签名（默认留空）

- **默认不在 `body` 写签名块**：用户已在邮箱客户端设置统一签名（姓名/公司/联系方式自动追加）。草稿写到最后一句退出句即止。
- 仅当用户明确要求「把签名写进正文」时，才追加以下块（`signature_sender`；`{sender_name}` → Li Zhanzheng）：
```
Best regards,
Li Zhanzheng
Ningbo Yongsheng Machinery Co., Ltd.
lizhanzheng@ysjxgs.cn | +86 134 8668 7513 | https://www.ysjxgs.cn/
```
- 写入时签名首行必须是 `Best regards,`（`lint email` 从该行切分，签名块不计入 100 词）；默认留空时 `lint email` 按全文计词（无需签名字段）。
- 如需用 Li Yonggui（liyonggui@ysjxgs.cn / +86 182 6262 9995）发件或签名：仅当用户本轮确认。

## 六、待核实事项（open_verifications）

1. 6 台自动车床是走刀式还是走心式（Swiss-type）
2. 是否持有任何体系认证
3. 打样交期与最小起订量
4. 表面处理外协伙伴与可做工艺
5. 工厂到港口的实际距离/时效

→ 涉及以上事项，写「待核实」或走用户确认，不自行补全；确认后更新 `knowledge/company_profile.json`。
