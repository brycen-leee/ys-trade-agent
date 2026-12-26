# WorkBuddy 适配器

> 技能正文、知识、schema、工具全部平台无关；本页只写 WorkBuddy 上的安装与使用差异。

## 一、安装

把 8 个技能目录复制到用户级技能目录（或项目级 `<workspace>/.workbuddy/skills/`）：

```bash
# Git Bash / PowerShell 均可；示例为 Git Bash
mkdir -p ~/.workbuddy/skills
for s in lead-gen-orchestrator campaign-brief lead-search lead-evaluator contact-finder cold-email-writer crm-keeper taxonomy-curator; do
  rm -rf ~/.workbuddy/skills/$s
  cp -r "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/skills/$s" ~/.workbuddy/skills/$s
done
ls ~/.workbuddy/skills
```

- 技能正文里用相对路径 `tools/yslg.py` 表述「在 `$PACK` 下执行」；WorkBuddy 没有 `$PACK` 变量，实际调用用绝对路径（`yslg.py` 自动以自身父目录为 `HOME`，与当前目录无关）：
  ```bash
  python "D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/tools/yslg.py" kb resolve "wheel hub Germany"
  ```
- 如把包移到别处，只改上面这一个路径；`data/` 与 `knowledge/` 跟随包目录，不需要额外配置。
- 技能会在 WorkBuddy 的技能列表里按 `description` 自动触发；也可以显式点名（如「用 lead-gen-orchestrator 开始」）。

## 二、能力对应

| 阶段需要 | WorkBuddy 上的做法 |
|---|---|
| 运行 `yslg.py` | Bash 工具直接执行（Windows 下 `python` 需已安装并在 PATH；仅标准库） |
| 浏览器搜索（S2） | 内置浏览器 / 已装浏览器技能（如 `browseros-neo`、`ego-browser`）；只把约定 10 字段带回对话，原始页面不复述 |
| 官网/领英调研（S3/S4） | 同上，读七类页面 / 联系人页；原文即弃 |
| 定时（每日 `crm today`） | WorkBuddy 自动化任务：每日固定时间提示「跑 crm today 并按 D 路径处理」——发送仍由用户手动完成 |
| 周复盘 | 自动化任务：每周一次 `crm review`，输出漏斗 + 补丁建议 |

## 三、目录约定

| 路径 | 内容 |
|---|---|
| `D:/CNC_Foreign_Trade/外贸获客Agent技能包_v3.0/` | 技能包主体（`$PACK`） |
| `$PACK/data/` | 运行期产生的 jsonl、`patches.jsonl`、草稿；首次运行自动创建 |
| `~/.workbuddy/skills/<skill>/` | 安装后的技能副本；更新技能包后需重新复制 |
| `D:/CNC_Foreign_Trade/【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx` | `crm export-xlsx` 的默认模板 |

## 四、注意

1. 不要把 `knowledge/` 整份贴进对话；只走 `yslg.py kb …`。
2. 人工确认点 ② ③（开发信审核、报价拍板）必须真停：WorkBuddy 自动化任务跑跟进日时，也只能生成清单/草稿，不能替用户发信。关键词矩阵不算确认点：S1 跑 `lint matrix` + `crm add-campaign` 自检通过即可开搜。
3. 确认点 ② 必须先 `crm review-card <lead_id> data/drafts/<lead_id>.json` 出确认卡：公司官网/概况在前，附 S1–S4 依据、联系人、主题/正文/跟进；不得只贴正文。草稿正文默认留空签名（用户邮箱客户端签名）。
4. 导出 xlsx 需要 `openpyxl`（`pip install openpyxl`）；其余命令不需要任何第三方库。
