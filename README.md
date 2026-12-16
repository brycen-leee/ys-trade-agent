# ysjx-leadgen

甬升机械（Ningbo Yongsheng Machinery）非标精密零件海外客户开发的 skill 集合。

## 装在哪

每个 skill 目录单独拷到对应产品的 skills 根目录，不要多套一层（多数产品不递归扫描，套多了会静默跳过）。

| 产品 | 项目级 | 用户级 |
|---|---|---|
| DeepSeek Harness | `.dsh/skills/<name>/` 或 `.agents/skills/<name>/` | `~/.dsh/skills/<name>/` |
| WorkBuddy | `.workbuddy/skills/<name>/` | `~/.workbuddy/skills/<name>/` |
| 其他兼容 Agent Skills 的产品 | `.agents/skills/<name>/` | `~/.agents/skills/<name>/` |

装完 skills 根目录应该长这样：

```
skills/
├── leadgen-router/SKILL.md
├── part-fit/SKILL.md
├── buyer-search/SKILL.md
├── lead-qualify/SKILL.md
├── contact-mining/SKILL.md
├── cold-email/SKILL.md
└── crm-log/SKILL.md
```

frontmatter 只写 `name` 和 `description`（Agent Skills 开放标准的最小可移植集），其余字段按客户端版本补。`knowledge/` 和 `workflow.example.yaml` 不放进 skills 目录，留在本仓库。

## 怎么跑

一句话指令：

> 我销售非标定制零件，想开发德国的 wheel hub 客户

`leadgen-router` 会按阶段推进，每阶段产物写进当前工作区的 `runs/<YYYY-MM-DD>_<品类>_<地区>/`：

| 阶段 | skill | 产物 |
|---|---|---|
| a 品类判定 | part-fit | `01-fit.md` |
| b 找候选 | buyer-search | `02-candidates.csv` |
| c 打分 | lead-qualify | `03-scored.csv` |
| d 找联系人 | contact-mining | `04-contacts.csv` |
| e 写开发信 | cold-email | `05-emails/` |
| f 落 CRM | crm-log | `06-crm.jsonl` |

阶段之间只传文件，不传对话上下文。邮件只写不发送。

## 两个设计决定

### 1. 主体用 skill，不用 workflow.yaml

开发客户的每一步都要看上一搜到了什么再决定下一步（换检索词、换渠道、判同行、判规模），参数写不死。workflow.yaml 适合参数固定的流水线，不适合需要判断的检索。

分工：

- **skill 管怎么做**：判断标准、步骤顺序、输出格式。
- **workflow.yaml 管什么时候跑、跑几轮、结果放哪、跑完通知谁**：只做外层编排，见 `workflow.example.yaml`。

省 token 靠三件事：

1. 七个 skill 各自独立，只有 router 在第一轮加载；阶段之间靠文件传递。
2. 每阶段只读上一阶段产物，不重读原始网页。
3. 长内容（检索词表、评分表、邮件模板、CRM 字段）放 `references/`，用到才读。

### 2. 不建完整品类树

按阿里国际站的分类逐条枚举，做到几千条也用不上：决定"能不能做、值不值得开发"的不是行业分类，而是加工形态、材料、精度、批量这四个维度。

所以只存三层：

- **行业层**（`knowledge/verticals.md`，约 20 行）：入口，给典型件和渠道。
- **零件层**（不落盘）：任务里现搜现判，用加工形态归类。
- **验证层**（`knowledge/verified-parts.md`）：只有产出过 A/B 级线索的品类才写一行。

找指定品类的客户，优先走"需求证据"而不是"分类标签"：

1. **海关提单**：谁在从中国进口这类零件。行为证据，最准，还能看到采购频次和供应商数量。
2. **展会展商名录**：官网 Exhibitor Directory 直接按展品类别筛。
3. **协会/商会会员名录**：行业 + association + 国家 → member directory。

这三条都能直接给出公司名单，不需要先建分类树。

## 目录

```
ysjx-leadgen/
├── README.md
├── workflow.example.yaml            # 外层编排骨架示意
├── knowledge/
│   ├── company-facts.md             # 官网核实事实 + 待确认项
│   ├── capability.md                # 能力边界与不可声称清单
│   ├── verticals.md                 # 行业层入口表
│   └── verified-parts.md            # 已验证零件品类累积表
└── skills/
    ├── leadgen-router/SKILL.md
    ├── part-fit/SKILL.md
    ├── buyer-search/
    │   ├── SKILL.md
    │   └── references/
    │       ├── keywords-and-channels.md
    │       └── peer-exclusion.md
    ├── lead-qualify/
    │   ├── SKILL.md
    │   └── references/scoring.md
    ├── contact-mining/SKILL.md
    ├── cold-email/
    │   ├── SKILL.md
    │   └── references/
    │       ├── templates.md
    │       └── compliance.md
    └── crm-log/
        ├── SKILL.md
        └── references/
            ├── crm-fields.md
            └── crm.schema.json
```
