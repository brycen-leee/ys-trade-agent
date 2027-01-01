# 开发信写法与常见错误（v3.2）

> 目标：让对方觉得「这家工厂研究过我们的产品」，而不是又收到一封群发加工广告。下面「合格示例」与三封跟进示例均在 v3.2 实测通过 `yslg.py lint email`（`ok:true` 且无 warning）。
> v3.2 变更：① 首封先判邮箱类型，分标准 / 通用邮箱两套骨架，通用邮箱（info@ / support@ / sales@ 等）在退出句前加 1 句转达请求；② 低门槛请求句（免费 DFM）**暂不启用**，句子保留在 §七 备查。

## 一、首封骨架（正文 ≤100 词；先判邮箱类型，再选骨架）

邮箱类型判定表见 `SKILL.md` §2。两套骨架只差一句：通用邮箱在退出句前多一句转达请求。

### 标准骨架（具名采购岗 / purchasing@ 等采购职能邮箱）
```
Hi {真实FirstName},            ← 采购职能邮箱写 Hi Purchasing team,

{对方具体产品/系列 + 一个具体观察}                          ← 1 句，来自 email_brief.hook / their_product
{我方对应能力 + 一个可核实指标（带限定）}                    ← 1 句，来自 safe_proof_points + must_qualify
{同类行业或工艺细节，写行业不点客户品牌}                      ← 1 句
If this isn't relevant, just reply "no" and I won't follow up.
```

### 通用邮箱骨架（info@ / contact@ / support@ / sales@ 等非采购通用邮箱）
```
Hi Team,                      ← 具名非采购岗仍写 Hi {真实FirstName},

{对方具体产品/系列 + 一个具体观察}
{我方对应能力 + 一个可核实指标（带限定）}
{同类行业或工艺细节，写行业不点客户品牌}
If purchasing is handled by someone else, could you forward this to them?
If this isn't relevant, just reply "no" and I won't follow up.
```
转达句备选（同义，二选一）：`Not the right contact? Could you pass this along to whoever handles purchasing?`

注意上面骨架里的花括号只是给你看的模板说明，**真正发出的草稿里绝不能出现任何花括号占位符**（lint 会报 `unfilled_placeholder`）。**v3.2 首封不含低门槛请求句**（免费 DFM 暂不提供，见 §七）。

### 合格示例 A：标准骨架（具名采购联系人，实测 66 词，`lint email` 零 warning）
```json
{
  "subject": "CNC hub spacers for your T6 forged line",
  "alt_subjects": ["Spacers & adapters for the T6 line", "Small-batch spacers for Acme Wheel"],
  "body": "Hi John,\n\nSaw the T6 forged line on your site — multi-fitment wheels usually need several spacer sizes in small batches.\nWe run machining centers with ±0.005 mm positioning accuracy — final part tolerance is confirmed per drawing — and inspect every part on CMM.\nWe already machine custom flanges and wheel components for aftermarket applications.\nIf this isn't relevant, just reply \"no\" and I won't follow up.",
  "followups": [
    {"day": 3, "body": "Quick add: we also run 6 automatic lathes for small precision parts with full CMM inspection. Useful if you need matching bushings or sleeves. Not relevant? Reply \"no\"."},
    {"day": 7, "body": "Are you currently sourcing hub spacers or adapters for the T6 line? Not interested? Reply \"no\"."},
    {"day": 14, "body": "I'll close the loop here — happy to help whenever you need a second source for small-batch spacers. Not interested? Reply \"no\"."}
  ]
}
```

### 合格示例 B：通用邮箱骨架（info@ / support@，实测 79 词，`lint email` 零 warning）
```json
{
  "subject": "CNC hub spacers for your T6 forged line",
  "alt_subjects": ["Spacers & adapters for the T6 line", "Small-batch spacers for Acme Wheel"],
  "body": "Hi Team,\n\nSaw the T6 forged line on your site — multi-fitment wheels usually need several spacer sizes in small batches.\nWe run machining centers with ±0.005 mm positioning accuracy — final part tolerance is confirmed per drawing — and inspect every part on CMM.\nWe already machine custom flanges and wheel components for aftermarket applications.\nIf purchasing is handled by someone else, could you forward this to them?\nIf this isn't relevant, just reply \"no\" and I won't follow up.",
  "followups": [
    {"day": 3, "body": "Quick add: we also run 6 automatic lathes for small precision parts with full CMM inspection. Useful if you need matching bushings or sleeves. Not relevant? Reply \"no\"."},
    {"day": 7, "body": "Are you the right contact for hub spacers? If not, could you point me to purchasing? Not interested? Reply \"no\"."},
    {"day": 14, "body": "I'll close the loop here — happy to help whenever you need a second source for small-batch spacers. Not interested? Reply \"no\"."}
  ]
}
```

说明：
- 上例能力句写 `8` 台还是 `35+` 台按事实选（`safe_proof_points` 有 `35+ CNC lathes + 8 CNC machining centers + 6 Japanese automatic lathes`，v3.1 用户已确认 6 台为走刀式，开发信英文写 `automatic lathes` 或组合句里的 `6 automatic lathes` 最稳妥，不写 Swiss-type）。
- 原骨架里若写 `8 CNC machining centers` 也完全合规（`safe_proof_points` 单列有 8 台加工中心）。
- 示例 B 的 D7 用「找对人」问法（`Are you the right contact...`），不重复转达句；示例 A 的 D7 直接问是否寻源。
- 通用邮箱版 79 词距 100 词上限还有余量，但仍不要加回免费 DFM 句。

## 二、标题公式（≤60 字符）

好标题 = `{对方产品/零件} + {具体点}`，首字母大写、不全大写、不含 `FREE`、不含 `!`。

| 好标题 | 差标题（lint 或规则会拦） |
|---|---|
| `CNC hub spacers for your T6 forged line` | `Precision CNC Machining Services`（群发服务广告感） |
| `Spacers & adapters for the T6 line` | `HIGH QUALITY CNC PARTS`（全大写/套话） |
| `Aluminum mic housings — small batches` | `FREE QUOTE!!!`（FREE + 感叹号触发垃圾过滤且 spam lint） |

## 三、切入点（hook）怎么写得不像 AI 套话

公式：**对方具体事实 → 可能带来的零件/生产需求 → 我方对应能力**（≤2 句，事实有 `hook_source_url`）。

| 场景 | 可用开场（示例，按实际公司改） |
|---|---|
| 多规格产品线 | `Saw the T6 forged line on your site — multi-fitment wheels usually need several spacer sizes in small batches.` |
| 在招采购/NPI | `Noticed you're hiring for sourcing roles as the product line expands — could be a good moment to test a second machining source.` |
| 官网新系列/众筹交付 | `Congrats on the new compact beauty device launch — aluminum housing fitment usually needs tight machining control on early runs.` |
| 高认证门槛客户 | 不在信里提认证缩写，也不承诺持有认证：`we can align with your supplier qualification process`（并提前确认这家客户是否已获用户放行） |

禁止的空泛开场：
- `We are a professional CNC machining company with 20 years of experience.`（工厂自夸且 `20 years` 表述易踩 never_claim）
- `We provide high quality products at competitive prices.`（触发 `high quality`）
- `We are a leading manufacturer of CNC parts.`（触发 `leading manufacturer`）

## 四、跟进序列规则（day 3 / 7 / 14）

1. **每封只加一个新信息点**（D3 补工艺/设备细节；D7 直接问是否寻源某零件，通用邮箱可改「找对人」问法；D14 礼貌收尾留门）。
2. **词数硬上限**：D3 ≤50、D7 ≤40、D14 ≤40（工具逐封计数，超过报 `followup_too_long`）。
3. **红线与首封一致**：跟进的正文同样过认证、±0.005 mm 公差、Ra 0.4、套话、占位符、HTML 检查；同样**不得写免费 DFM 承诺**（`free DFM` / `send a drawing` / `DFM note`）。不要因为在正文末尾加 `— ISO certified` 而翻车。
4. **退出句**：每封建议带简短退出句（上面示例 `Not relevant? Reply "no".` 或 `Not interested? Reply "no".`）。不带退出句只产生 `severity="warn"`（不阻断 `ok`），但为了提高送达合规建议清零 warning。
5. **节奏与收尾**：首封 → +3 天发跟进1 → +7 天发跟进2 → +14 天发跟进3 → 跟进3 发出后再等 3 天宽限期，仍无回复由总控跑 `crm status <id> --to 已放弃 --reason 无回复`（不再第 14 天发完当天就判死）。
6. **转达句不重复**：通用邮箱的转达请求只在首封出现 1 次；D7 最多用「找对人」问法轻提一次（`If not, could you point me to purchasing?`），D3 / D14 不写。

## 五、常见错误 → 工具拦截码 → 正确改法

| 错误写法 | 工具 issue 码 | 正确改法 |
|---|---|---|
| 102–105 词正文（旧版能混过） | `body_too_long`（v3.1 上限严格 100） | 删掉重复形容词，压到 ≤95 词 |
| 留 `Hi {FirstName}` 忘了替换 | `unfilled_placeholder` | 填真实名字；采购团队邮箱写 `Hi Purchasing team,`，通用邮箱写 `Hi Team,` |
| 给 info@ / support@ / sales@ 写了标准骨架，漏转达句 | 无工具码（确认卡人工核对） | 通用邮箱骨架：退出句前加 `If purchasing is handled by someone else, could you forward this to them?` |
| 给具名采购或 purchasing@ 写了转达句 | 语义错误（对方就是采购） | 采购角色邮箱不写转达句 |
| `Please forward this email to your purchasing manager.` | 祈使句像群发广告，且假设对方有该职位 | 用条件句：`If purchasing is handled by someone else, could you forward this to them?` |
| 正文或跟进写 `free DFM review` / `Send a drawing and I'll return a DFM note` | 当前不提供免费 DFM（v3.2 暂不启用） | 删除该句，见 §七 |
| `holding ±0.005 mm` / `guaranteed ±0.005 mm` / `±0.005 mm tolerance` 无定位精度说明 | `tolerance_overclaim` | 只写 `positioning accuracy` + `final part tolerance ... per drawing` |
| `Ra 0.4 finish for all parts` | `roughness_overclaim` | 写 `surface finish down to Ra 0.4 on small turned parts` 或干脆不提 Ra |
| 正文或跟进里提 `ISO 9001`（哪怕说没有） | `unverified_certification_claim` | 删认证词，改说检验流程与配合资格审核 |
| 跟进第 7 封写到 65 词 | `followup_too_long` | 压到 ≤40 词，一句话问寻源即可 |
| `subject` 写 `FREE CNC quote!` 或超 60 字符 | `subject_spam_trigger` / `subject_too_long` | 用「零件+具体点」短标题 |
| 没写首封退出句 | `no_opt_out_line`（v3.1 硬错误，非 warn） | 补 `If this isn't relevant, just reply "no" and I won't follow up.` |

## 六、发送与合规边界（确认点②人工执行）

1. `submit-review` 出确认卡 → 用户逐封确认（正文与收件人完全一致）→ `approve-email` 记批准凭据 → **用户在邮箱客户端手动发送** → `crm status --to 已发送`。
2. 签名默认由邮箱客户端统一追加，不要在正文末尾重复粘贴一遍签名造成「双签名」。若用户明确让你写进正文，只用 `signature_presets` 真实预设并提醒核对发件邮箱。
3. 同一收件人 30 天内不发相同正文（工具硬拦）；同一家公司同时只推进一个活跃开发线程（ playbook 建议同一域名同时最多 1 封在途首封，换联系人开新线程须用户知情）。
4. 对方回 `"no"` 或表达拒绝/退订 → 立即用 `crm log-reply --type unsubscribe` 处理（自动停序列+加入 suppression），**不要走报价确认点**，也不要换个人重新发同样的信给退订人。退信（bounce）→ `crm log-reply --type bounce`。
5. 新发送域名控制量：纯手动发送下也建议先从少量精准邮件起步（如每天 ≤10 封精写首封，按对方工作日上午发送），先观察退信率与回复质量，不靠群发堆量。
6. 通用邮箱（info@ 等）把信转给采购后，若由新邮箱/新联系人回信，按总控 `crm reassign-contact` 或 `log-reply` 处理，**不得同时给同一家公司再发第二封首封**。

## 七、暂不启用：低门槛请求句（保留备查，当前不得写入正文）

> 状态（2026-12-30 用户确认）：工厂目前**不提供免费 DFM / 免费图纸反馈服务**，低门槛请求句暂不启用。以下句子只作未来恢复时的备选，**v3.2 任何首封与跟进都不得写入**；lint 不拦截，靠本页规则与确认卡人工核对。

未来启用时：把其中一句放回「同行业经验」之后（通用邮箱放在转达句之前），并重新核对 ≤100 词。
- 免费 DFM 版：`If you send a drawing, I'll come back with a free DFM review for small-batch runs.`
- 按图报价版（不含免费承诺）：`If you have a drawing, I can confirm machinability and pricing for small-batch runs.`
