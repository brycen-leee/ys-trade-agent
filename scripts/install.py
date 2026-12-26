#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install.py — 安全安装/更新甬升获客技能到 WorkBuddy、Hermes 或自定义技能目录（v3.1，纯标准库）。

特性：
  - WorkBuddy 默认装到当前正确的 ~/.workbuddy-ai/skills/（可选 --project-dir 装到项目 .workbuddy-ai/skills/）。
  - Hermes 装到 <HERMES_HOME>/skills/leadgen/：7 个阶段技能 + Hermes 专用总控 yongsheng-leadgen（不装通用 orchestrator 避免双总控抢触发）。
  - copy 模式覆盖前先把旧目录/旧符号链接移到带时间戳的备份目录，不用 rm -rf；link 模式创建目录符号链接。
  - 安装后自动把 SKILL.md / references/stage_prompts.md 中的默认包路径替换为 --pack 实际绝对路径。
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

PACK_DEFAULT = Path(__file__).resolve().parent.parent
OLD_DEFAULT_STR = "D:/CNC_Foreign_Trade/ys-trade-agent"
SHARED_SKILLS = [
    "lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
    "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator",
]
HERMES_STAGE_SKILLS = [
    "campaign-brief", "lead-search", "lead-evaluator", "contact-finder",
    "cold-email-writer", "crm-keeper", "taxonomy-curator",
]


def resolve_hermes_home():
    env = os.environ.get("HERMES_HOME")
    if env:
        return Path(env).expanduser()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        p = Path(os.environ["LOCALAPPDATA"]) / "hermes"
        if p.exists():
            return p
    return Path.home() / ".hermes"


def move_to_backup(dst: Path, backup_root: Path):
    if not (dst.exists() or dst.is_symlink()):
        return None
    backup_root.mkdir(parents=True, exist_ok=True)
    target = backup_root / (dst.name + "-" + dt.datetime.now().strftime("%Y%m%d%H%M%S"))
    n = 1
    while target.exists() or target.is_symlink():
        target = backup_root / (dst.name + "-%d" % n)
        n += 1
    os.rename(str(dst), str(target))  # 对符号链接只移动链接本身，不动链接目标
    return str(target)


def rewrite_pack_paths(skill_dir: Path, pack_str: str):
    for rel in ("SKILL.md", "references/stage_prompts.md"):
        p = skill_dir / rel
        if p.exists():
            txt = p.read_text(encoding="utf-8")
            new = txt.replace(OLD_DEFAULT_STR, pack_str)
            if new != txt:
                p.write_text(new, encoding="utf-8", newline="\n")


def install_one(src: Path, dst: Path, mode: str, backup_root: Path, pack_str: str, dry_run: bool):
    if dry_run:
        return {"source": str(src), "destination": str(dst), "mode": mode, "backup_of_old": "（dry-run 未移动）"}
    backup = move_to_backup(dst, backup_root)
    if mode == "link":
        os.symlink(str(src), str(dst), target_is_directory=True)
    else:
        shutil.copytree(src, dst)
        rewrite_pack_paths(dst, pack_str)
    return {"source": str(src), "destination": str(dst), "mode": mode, "backup_of_old": backup}


def main():
    p = argparse.ArgumentParser(description="Install Yongsheng leadgen skills safely (v3.1)")
    p.add_argument("--target", required=True, choices=["workbuddy", "hermes", "custom"])
    p.add_argument("--pack", default=str(PACK_DEFAULT), help="技能包根目录（含 skills/、hermes/）")
    p.add_argument("--dest", default="", help="custom 模式的目标 skills 根目录")
    p.add_argument("--project-dir", default="", help="仅 workbuddy：装到该项目 .workbuddy-ai/skills/ 下")
    p.add_argument("--legacy-workbuddy-dir", action="store_true", help="显式装到旧 ~/.workbuddy/skills（一般不建议）")
    p.add_argument("--mode", choices=["copy", "link"], default="copy")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    pack = Path(args.pack).expanduser().resolve()
    if not (pack / "skills").is_dir():
        raise SystemExit("pack skills directory not found: %s" % pack)

    items = []
    if args.target == "workbuddy":
        if args.project_dir:
            dst_root = Path(args.project_dir).expanduser().resolve() / ".workbuddy-ai" / "skills"
        elif args.legacy_workbuddy_dir:
            dst_root = Path.home() / ".workbuddy" / "skills"
        else:
            dst_root = Path.home() / ".workbuddy-ai" / "skills"
        backup_root = dst_root / ".leadgen_skill_backups"
        for name in SHARED_SKILLS:
            items.append((pack / "skills" / name, dst_root / name))
    elif args.target == "hermes":
        hh = resolve_hermes_home()
        dst_root = hh / "skills" / "leadgen"
        backup_root = dst_root / ".leadgen_skill_backups"
        items.append((pack / "hermes" / "yongsheng-leadgen", dst_root / "yongsheng-leadgen"))
        for name in HERMES_STAGE_SKILLS:
            items.append((pack / "skills" / name, dst_root / name))
    else:
        if not args.dest:
            raise SystemExit("--target custom requires --dest <skills_root>")
        dst_root = Path(args.dest).expanduser().resolve()
        backup_root = dst_root / ".leadgen_skill_backups"
        for name in SHARED_SKILLS:
            items.append((pack / "skills" / name, dst_root / name))

    for src, _ in items:
        if not src.is_dir():
            raise SystemExit("source skill directory missing: %s" % src)
    if not args.dry_run:
        dst_root.mkdir(parents=True, exist_ok=True)

    pack_posix = pack.as_posix()
    results = [install_one(src, dst, args.mode, backup_root, pack_posix, args.dry_run) for src, dst in items]
    out = {"target": args.target, "pack": str(pack), "dest_root": str(dst_root), "mode": args.mode,
           "dry_run": args.dry_run, "count": len(results), "items": results,
           "next_step": "重启/新开会话使技能索引刷新" if args.target == "workbuddy" else ("运行 hermes skills list 验证 leadgen 分类 8 个技能 enabled" if args.target == "hermes" else "在 Harness 配置中确认上述 skills 目录已纳入发现路径")}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
