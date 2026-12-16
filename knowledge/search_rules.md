# 搜索规则

## 1. CARD 阶段：五问判非标

任何品类开搜前先答这五问。任一问答 `unknown` 就先去查，不许带 unknown 开搜。

| 问 | 判据 |
|---|---|
| metal_parts | 产品里有没有金属结构件或外观件。全塑料、全玻璃、纯电子件 → no |
| custom_vs_standard | 这些件能不能查到型号。能查到型号（螺栓、轴承、导轨、气缸、密封圈）→ standard；按客户图纸做 → custom；介于两者 → semi |
| batch_size | prototype / small / medium / large。维修替换件多是小批量单件，终端产品多是中批 |
| own_machining | 客户自己有没有机加车间。full = 我们只能接它做不了的件；none = 整包外购，最理想 |
| certification | 强制认证门槛。有 ISO9001 / IATF16949 / AS9100 / HAF601 / 船级社这类硬门槛且我们没有 → verdict 只能是 go_with_caveat 或 no_go |

**verdict 规则**

- `go`：非标定制 + 无硬认证门槛
- `go_with_caveat`：能做，但认证由客户承担，或客户自有部分机加
- `no_go`：产品是标准件、核心工艺我们没有（铸造 / 锻造 / 磨削 / 齿轮）、或硬认证过不去。输出理由后停止，不开搜

## 2. 词的五类

搜索词必须落在下面五类里。**不许直接搜机加服务词**——搜 machining / machine shop / CNC parts / custom machining / supplier 只会搜到同行。

| 类 | 作用 | 例 |
|---|---|---|
| 终端产品词 | 找卖这个成品的人 | `"forged wheel" brand`、`microcurrent wand brand` |
| 客户身份词 | 确认它是品牌方不是代工厂 | `brand`、`company`、`founder`、`about us` |
| 地区词 | 限定市场 | `Germany`、`United States`、`Bavaria` |
| 本地语言词 | 非英语市场必须用当地词 | `Felgenhersteller Deutschland`、`Distanzscheiben Hersteller` |
| 名录词 | 一次拿一批同行下游 | `site:sema.org exhibitor wheel`、`Automechanika exhibitor list` |

零件词（`wheel hub`、`center cap`、`hub-centric ring`）只用来反查谁在卖成品，不单独作为主查询。

## 3. 禁止与排除

**禁止出现在 query 里**：`machining`、`machine shop`、`CNC parts`、`custom machining`、`supplier`

**默认排除词**（每个 query 都带）：

```
-alibaba -made-in-china -1688 -globalsources -amazon -aliexpress
```

**不许加** `-ISO -IATF -certification`。加了会把提到自己有 ISO9001 的制造商一起筛掉，而那正是我们的目标客户。

## 4. 证据规范

每条候选必须留下：

| 字段 | 要求 |
|---|---|
| source_url | 事实来自哪个页面，必须是具体页面不是首页 |
| evidence | 原文摘录或明确描述，不写"官网有"这种空话 |
| 需求证据 | 默认写"潜在匹配"。只有官网或招标明确出现采购表述（sourcing / supplier / OEM / looking for manufacturer）才升级为"明确需求" |

查不到就写"待核实"或留空，不许推断成事实。

## 5. 同行判定

| 对方是什么 | 判定 | 处理 |
|---|---|---|
| 对外提供机加服务（job shop、contract manufacturer、precision machining） | 同行 | 排除，不进 CONTACTS，单独列清单交用户判断 |
| 终端产品公司，自己有 CNC 车间 | 不是同行 | 保留，只卖它做不了的件 |
| 终端产品公司，没有机加 | 最佳客户 | 保留 |
| 纯贸易商 / 分销商，只卖标准件 | 不是同行但价值低 | 保留但降档 |
| 平台卖家（Amazon / 阿里系店铺） | 排除 | 排除 |

判定依据看官网的 services / capabilities / about 页面，不看公司名。

## 6. 区域打法

目标市场两套并行，用户指令里写了哪个地区就按哪套打；没写就问，不要替用户选。

| 区域组 | 搜索语言 | 主渠道 | 客户最在意 |
|---|---|---|---|
| 美国、英国、法国、澳大利亚 | English、Français | Google、品牌官网、众筹平台（Kickstarter / Indiegogo）、LinkedIn | 精度与外观一致性、小批量快交、供应链替代（去单一来源） |
| 东南亚、印度、东欧、土耳其 | English、本地语言 | Google、企业目录、B2B 平台、展会名录 | 价格、交期、认证门槛低、MOQ 灵活 |

两套都不在评分里加分或减分。地区只决定语言、渠道和开发信切入点，不决定线索分档。

## 7. 预算

单场战役：关键词 ≤ 30 条、候选 ≤ 50 家、联系人挖掘 ≤ 20 家、补搜 ≤ 1 轮。超限停下来报告，不许降低标准凑数。
