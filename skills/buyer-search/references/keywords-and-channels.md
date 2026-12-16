# 检索词与渠道

## 关键词矩阵

四轴相乘，每轮只用 2–3 个轴，不要一次全铺开。

| 轴 | 作用 | 示例（以轮毂为例） |
|---|---|---|
| 零件词 | 定位品类 | wheel hub, hub flange, hub bearing unit, wheel hub assembly |
| 角色词 | 找采购方而不是同行 | manufacturer, OEM, brand, distributor, importer, engineering |
| 地区词 | 限定市场 | Germany, NRW, DACH, `site:.de` |
| 证据词 | 找需求痕迹 | import, customs, bill of lading, exhibitor, member directory |

组合示例：

- `wheel hub manufacturer Germany`
- `site:.de "wheel hub" "our products"`
- `Automechanika exhibitor wheel hub`
- `wheel hub association Germany member directory`
- 海关数据里搜货描 `wheel hub`，再按地区筛

排除词，加在搜索式里：

`-machining -CNC -"machine shop" -"custom parts" -"precision parts" -china -alibaba`

## 渠道表

| 渠道 | 覆盖 | 费用 | 能拿到 | 备注 |
|---|---|---|---|---|
| ImportYeti | 美国海运进口 | 免费 | 进口商名、供应商、HS、频次、货描 | 找"已经在买"的公司，优先级最高 |
| Volza / Panjiva / ImportGenius | 多国 | 部分免费 | 同上，范围更广 | 欧洲、中东覆盖差 |
| Zauba | 印度进口 | 免费 | 进口商、货描 | 印度首选 |
| 展会展商名录 | 全球 | 免费 | 公司名、官网、展品类别、邮箱 | 官网 Exhibitor Directory 直接筛展品类别 |
| 协会会员名录 | 按国按行业 | 免费 | 公司名、官网 | 搜 `<行业> association <国家> member directory` |
| 商会名录 | 按国 | 免费 | 公司名 | AHK/IHK、BCC 等，实体经营，杂牌少 |
| Europages / Kompass | 欧洲 | 部分免费 | 公司名、官网、规模 | 欧洲通用 |
| ThomasNet | 美国 | 免费 | 公司名、官网、规模 | 美国工业品 |
| Google Maps | 全球 | 免费 | 本地制造商、地址、电话 | 拉美、东南亚、中东尤其有效 |
| LinkedIn 公司搜索 | 全球 | 部分免费 | 公司名、规模、员工 | 找人和规模判断 |
| B2B 平台买家侧 | 全球 | 免费浏览 | 采购需求 | 供应商侧是同行，只看买家侧 |

## 地区 → 首选渠道

| 地区 | 首选 | 备选 |
|---|---|---|
| 美国 | ImportYeti、ThomasNet、州制造业名录 | LinkedIn |
| 德国/奥地利/瑞士 | 协会会员名录、Europages、AHK/IHK | 展商名录 |
| 英国 | UK Trade Info、Companies House、BCC | 展商名录 |
| 意大利/西班牙/法国 | Europages、展商名录、商会 | Google Maps |
| 印度 | Zauba、IndiaMART | Google Maps |
| 拉美 | Google Maps、行业协会 | 海关数据 |
| 中东 | Google Maps、Yellow Pages、TradeAtlas | 展商名录 |
| 日韩 | JETRO、KOTRA、展商名录 | 海关数据 |
| 东南亚 | Google Maps、Facebook | 展商名录 |

## HS 编码参考

非标机加工件常落在"其他零件"兜底码里，货描字段的关键词比编码更准。用之前先核目标国的 8 位或 10 位编码，6 位只是通用基准。

| 编码（6 位） | 品名 | 适用 |
|---|---|---|
| 8487.90 | 本章未列名机械零件 | 非标件兜底 |
| 7326.90 | 钢铁制品 | 钢、不锈钢机加工件 |
| 7616.99 | 铝制品 | 铝机加工件 |
| 8708.70 / 8708.99 | 车轮及其零件 / 车辆零件 | 轮毂、法兰 |
| 8518.90 | 麦克风、扬声器零件 | 麦克风壳体 |
| 8466.93 | 机床零件 | 机床配套件 |

## 展会参考

按品类选展，展商名录在官网 Exhibitor Directory。

| 品类方向 | 展会 |
|---|---|
| 汽车与两轮 | Automechanika、IAA Mobility、EICMA |
| 通用机械与工业 | Hannover Messe、EMO |
| 自动化与电气 | SPS Nuremberg、Electronica |
| 医疗 | MEDICA、Arab Health |
| 消费电子与个护 | CES、IFA |
| 泵阀流体 | ACHEMA、Valve World |
| 农机 | Agritechnica |
| 健身与户外 | FIBO、IWA |
