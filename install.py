#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install.py — 甬升机械外贸获客技能包统一安装器（v3.1，纯标准库）。

一种方式把「workflow + skills」装进不同 Agent：
  - 每个目标 = 一个 Agent 的技能目录（或子目录，如 Hermes 的 skills/leadgen）。
  - 复制技能目录后，把其中所有文本文件的 {{PACK_ROOT}} 替换为本包真实绝对路径并校验。
  - 旧副本先移入 <目标>/.leadgen_skill_backups/<名>-<时间戳>/ 备份，绝不硬删。
  - 目标清单/路径来自 pack-manifest.json；--target 支持逗号分隔多个、repeat、auto、all。

示例（在包根目录执行）：
  python install.py --list-targets
  python install.py --target auto --dry-run
  python install.py --target auto
  python install.py --target workbuddy,hermes,claude,agents,zcode,kimicode,dsh
  python install.py --target custom --dest D:/some/agent/skills
  python install.py --target prompt --out leadgen-bootstrap.md
  python install.py --target zcode --project-dir D:/my-project
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

PACK_DEFAULT = Path(__file__).resolve().parent
TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".txt", ".py", ".yaml", ".yml"}
PROMPT_TARGET = "prompt"
CUSTOM_TARGET = "custom"
SPECIAL_TARGETS = {"auto", "all", PROMPT_TARGET, CUSTOM_TARGET}

DEFAULT_MANIFEST = {
    "version": "3.1",
    "placeholder": "{{PACK_ROOT}}",
    "skills": {
        "shared": ["lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
                   "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator"],
        "hermes_orchestrator": "hermes/yongsheng-leadgen",
        "hermes_stage": ["campaign-brief", "lead-search", "lead-evaluator", "contact-finder",
                         "cold-email-writer", "crm-keeper", "taxonomy-curator"],
    },
    "targets": {
        "workbuddy": {"label": "WorkBuddy（新版目录）", "user": "~/.workbuddy-ai/skills",
                      "project": ".workbuddy-ai/skills", "detect": "~/.workbuddy-ai"},
        "workbuddy-legacy": {"label": "WorkBuddy（旧版目录 ~/.workbuddy/skills）",
                             "user": "~/.workbuddy/skills", "detect": "~/.workbuddy",
                             "detect_requires_skill": True, "hidden": True},
        "hermes": {"label": "Hermes Agent（leadgen 分类）", "user": "${HERMES_HOME}/skills/leadgen",
                   "detect": "${HERMES_HOME}", "bundle": "hermes"},
        "claude": {"label": "Claude Code", "user": "~/.claude/skills", "project": ".claude/skills",
                   "detect": "~/.claude"},
        "agents": {"label": "通用 Agent Skills 目录（Codex / Kimi Code / ZCode 共用）",
                   "user": "~/.agents/skills", "project": ".agents/skills", "detect": "~/.agents"},
        "zcode": {"label": "ZCode", "user": "~/.zcode/skills", "project": ".zcode/skills", "detect": "~/.zcode"},
        "kimicode": {"label": "Kimi Code", "user": "${KIMI_CODE_HOME}/skills",
                     "project": ".kimi-code/skills", "detect": "${KIMI_CODE_HOME}"},
        "dsh": {"label": "DeepSeek Harness", "user": "~/.dsh/skills", "detect": "~/.dsh"},
    },
}


def load_manifest(pack: Path) -> dict:
    p = pack / "pack-manifest.json"
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            raise SystemExit("invalid pack-manifest.json: %s" % e)
    return DEFAULT_MANIFEST


def resolve_hermes_home() -> Path:
    env = os.environ.get("HERMES_HOME")
    if env:
        return Path(env).expanduser()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        p = Path(os.environ["LOCALAPPDATA"]) / "hermes"
        if p.exists():
            return p
    return Path.home() / ".hermes"


def resolve_kimi_home() -> Path:
    env = os.environ.get("KIMI_CODE_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".kimi-code"


def expand_path(raw: str) -> Path:
    s = raw
    if "${HERMES_HOME}" in s:
        s = s.replace("${HERMES_HOME}", str(resolve_hermes_home()))
    if "${KIMI_CODE_HOME}" in s:
        s = s.replace("${KIMI_CODE_HOME}", str(resolve_kimi_home()))
    return Path(s).expanduser()


def is_detected(name: str, spec: dict, manifest: dict) -> bool:
    det = expand_path(spec.get("detect") or "")
    if not str(det) or not det.exists():
        return False
    if spec.get("detect_requires_skill"):
        root = expand_path(spec["user"])
        marker = manifest["skills"]["shared"][0] + "/SKILL.md"
        return (root / marker).is_file() or (root / "campaign-brief" / "SKILL.md").is_file()
    return True


def dest_root_for(name: str, spec: dict, args, manifest: dict) -> Path:
    if args.project_dir:
        rel = spec.get("project")
        if not rel:
            raise SystemExit("target %s does not support project-level install (no project dir in manifest)" % name)
        return Path(args.project_dir).expanduser().resolve() / rel
    if not spec.get("user"):
        raise SystemExit("target %s has no user dir in manifest" % name)
    return expand_path(spec["user"]).resolve()


def target_items(target: str, spec: dict, pack: Path, manifest: dict):
    skills = manifest["skills"]
    if target == "hermes" or spec.get("bundle") == "hermes":
        items = [(pack / manifest["skills"]["hermes_orchestrator"], "yongsheng-leadgen")]
        for n in skills["hermes_stage"]:
            items.append((pack / "skills" / n, n))
        return items
    return [(pack / "skills" / n, n) for n in skills["shared"]]


def backup_root_for(dst_root: Path) -> Path:
    """备份目录必须放在 Agent 技能发现根之外（避免 Hermes 等把备份里的 SKILL.md 当成重复技能）。"""
    base = dst_root.parent
    while base.name.lower() in ("skills", "skill", "leadgen", "agents") or base.parent.name.lower() == "skills":
        base = base.parent
    return base / ".leadgen_skill_backups" / dst_root.name


def migrate_old_backups(dst_root: Path, backup_root: Path, dry_run: bool):
    """把旧版安装在 <dst_root>/.leadgen_skill_backups 的内置备份移出技能目录。

    保留备份、避免 Agent 把备份里的 SKILL.md 当成重复技能；Windows 下若目录/文件被
    运行中的 Agent 进程占用，则退化为「复制到新位置 + 把旧备份内 SKILL.md 改名为 SKILL.md.bak」
    使其不再被技能发现器识别。
    """
    old = dst_root / ".leadgen_skill_backups"
    if not old.is_dir():
        return None
    ts = dt.datetime.now().strftime("%Y%m%d%H%M%S")
    target = backup_root / ("legacy-" + ts)
    if dry_run:
        return {"moved_from": str(old), "would_move_to": str(target)}
    backup_root.mkdir(parents=True, exist_ok=True)
    n = 1
    while target.exists():
        target = backup_root / ("legacy-%s-%d" % (ts, n))
        n += 1
    res = {"moved_from": str(old), "moved_to": str(target), "moved": [], "copied_and_disabled": [], "failed": []}
    try:
        os.rename(str(old), str(target))
        res["mode"] = "rename_dir"
        return res
    except OSError:
        res["mode"] = "per_child"
    target.mkdir(parents=True, exist_ok=True)
    for child in sorted(old.iterdir()):
        dest = target / child.name
        try:
            os.rename(str(child), str(dest))
            res["moved"].append(child.name)
            continue
        except OSError:
            pass
        try:
            if child.is_dir():
                shutil.copytree(child, dest)
            else:
                shutil.copy2(child, dest)
        except OSError:
            res["failed"].append(child.name)
        try:
            sm = child / "SKILL.md"
            if sm.exists():
                os.rename(str(sm), str(child / "SKILL.md.bak"))
                res["copied_and_disabled"].append(child.name)
        except OSError:
            res["failed"].append(child.name + ": neutralize")
    try:
        old.rmdir()
        res["old_removed"] = True
    except OSError:
        res["old_removed"] = False
    return res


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


def rewrite_pack_paths(skill_dir: Path, pack_posix: str, placeholder: str):
    for p in skill_dir.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        new = txt.replace(placeholder, pack_posix)
        if new != txt:
            p.write_text(new, encoding="utf-8", newline="\n")


def verify_skill(skill_dir: Path, placeholder: str):
    issues = []
    md = skill_dir / "SKILL.md"
    if not md.is_file():
        return ["missing SKILL.md"]
    txt = md.read_text(encoding="utf-8")
    if not txt.startswith("---"):
        issues.append("SKILL.md missing frontmatter")
    else:
        parts = txt.split("---", 2)
        fm = parts[1] if len(parts) >= 3 else ""
        if ("name: " + skill_dir.name) not in fm:
            issues.append("frontmatter name != dir name")
        if "description:" not in fm:
            issues.append("frontmatter missing description")
    for p in skill_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES:
            try:
                if placeholder in p.read_text(encoding="utf-8"):
                    issues.append("unreplaced placeholder in %s" % p.relative_to(skill_dir).as_posix())
            except UnicodeDecodeError:
                pass
    return issues


def install_one(src: Path, dst: Path, mode: str, backup_root: Path, pack_posix: str,
                placeholder: str, dry_run: bool):
    if dry_run:
        return {"source": str(src), "destination": str(dst), "mode": mode,
                "backup_of_old": "(dry-run 未移动)"}
    backup = move_to_backup(dst, backup_root)
    actual_mode = mode
    if mode == "link":
        try:
            os.symlink(str(src), str(dst), target_is_directory=True)
        except OSError:
            actual_mode = "copy_fallback"
            shutil.copytree(src, dst)
            rewrite_pack_paths(dst, pack_posix, placeholder)
    else:
        shutil.copytree(src, dst)
        rewrite_pack_paths(dst, pack_posix, placeholder)
    issues = verify_skill(dst, placeholder)
    return {"source": str(src), "destination": str(dst), "mode": actual_mode,
            "backup_of_old": backup, "verified": not issues, "verify_issues": issues}


def next_step_for(target: str, multi: bool) -> str:
    if target == "workbuddy" or target == "workbuddy-legacy":
        return "新开 WorkBuddy 会话/刷新技能列表，输入「我销售 X，想开发 Y 地区的 Z 客户」验证 lead-gen-orchestrator 触发"
    if target == "hermes":
        return "运行 hermes skills list 验证 leadgen 分类 8 个技能 enabled（7 阶段 + yongsheng-leadgen）"
    if target in ("claude", "agents", "zcode", "kimicode", "dsh"):
        return "重启/新开该 Agent 会话使技能索引刷新，运行 python \"<pack>/tools/yslg.py\" doctor 自检"
    return "在 Agent 中确认上述 skills 目录已纳入发现路径，并运行 python \"<pack>/tools/yslg.py\" doctor 自检"


def do_list_targets(pack: Path, manifest: dict):
    out = []
    for name, spec in manifest["targets"].items():
        if spec.get("hidden"):
            continue
        root = expand_path(spec.get("user") or "")
        cur = None
        sk = root / "lead-gen-orchestrator" / "SKILL.md"
        if spec.get("bundle") == "hermes":
            sk = root / "yongsheng-leadgen" / "SKILL.md"
        if sk.is_file():
            import re
            m = re.search(r'python "([^"]+)/tools/yslg\.py"', sk.read_text(encoding="utf-8", errors="ignore"))
            cur = m.group(1) if m else "（未替换占位符/未知）"
        out.append({"target": name, "label": spec.get("label", name),
                    "user_dir": str(root), "project_dir": spec.get("project") or "",
                    "detected": is_detected(name, spec, manifest),
                    "installed_pack": cur,
                    "has_our_skills": sk.is_file()})
    print(json.dumps({"pack": str(pack), "version": manifest.get("version"),
                      "python": manifest.get("python"), "targets": out}, ensure_ascii=False, indent=2))


def build_prompt(pack: Path, manifest: dict, placeholder: str) -> str:
    pack_posix = pack.as_posix()
    orch = (pack / "skills" / "lead-gen-orchestrator" / "SKILL.md").read_text(encoding="utf-8")
    orch = orch.replace(placeholder, pack_posix)
    return (
        "# 甬升机械外贸获客总控 · 单文件引导 Prompt\n\n"
        "> 适用：没有技能目录/不会自动加载 skills 的聊天 Agent（会读文件或有 shell 时最佳）。\n"
        "> 由 `install.py --target prompt` 生成。包根：`%s`；版本 v%s。\n\n"
        "## 使用方式（把下面整段作为系统/首条提示交给 Agent）\n\n"
        "你是甬升机械外贸获客总控。先按下列总控规则工作；需要阶段细节时再读取 `<包根>/skills/<阶段名>/SKILL.md`，"
        "平台工具能力对照见 `<包根>/workflows/capability_map.md`，主流程见 `<包根>/workflows/lead_generation.md`。"
        "运行 `python \"%s/tools/yslg.py\" doctor` 可自检环境。\n\n"
        "---\n\n%s\n" % (pack_posix, manifest.get("version"), pack_posix, orch)
    )


def main():
    ap = argparse.ArgumentParser(description="Unified installer for Yongsheng leadgen skills (v3.1)")
    ap.add_argument("--target", action="append", default=[],
                    help="目标：auto|all|workbuddy|workbuddy-legacy|hermes|claude|agents|zcode|kimicode|dsh|custom|prompt（可逗号分隔/重复）")
    ap.add_argument("--pack", default=str(PACK_DEFAULT), help="技能包根目录（含 skills/、hermes/、pack-manifest.json）")
    ap.add_argument("--dest", default="", help="custom 目标：技能根目录")
    ap.add_argument("--project-dir", default="", help="项目级安装：写到 <该目录>/<target 项目目录>")
    ap.add_argument("--legacy-workbuddy-dir", action="store_true", help="兼容旧参数：等价于 --target workbuddy-legacy")
    ap.add_argument("--out", default="leadgen-bootstrap.md", help="prompt 目标输出文件")
    ap.add_argument("--mode", choices=["copy", "link"], default="copy")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list-targets", action="store_true")
    args = ap.parse_args()

    pack = Path(args.pack).expanduser().resolve()
    if not (pack / "skills").is_dir():
        raise SystemExit("pack skills directory not found: %s" % pack)
    manifest = load_manifest(pack)
    placeholder = manifest.get("placeholder") or "{{PACK_ROOT}}"
    pack_posix = pack.as_posix()

    if args.list_targets:
        do_list_targets(pack, manifest)
        return

    raw = []
    for t in args.target:
        raw.extend([x.strip() for x in t.split(",") if x.strip()])
    if args.legacy_workbuddy_dir:
        raw.append("workbuddy-legacy")
    if not raw:
        raise SystemExit("需要 --target（例如 --target auto 或 --list-targets 查看全部目标）")

    known = set(manifest["targets"].keys()) | SPECIAL_TARGETS
    bad = [x for x in raw if x not in known]
    if bad:
        raise SystemExit("unknown target(s): %s; known: %s" % (", ".join(bad), ", ".join(sorted(known))))

    # prompt 目标：生成单文件引导提示
    if PROMPT_TARGET in raw:
        out = Path(args.out).expanduser().resolve()
        text = build_prompt(pack, manifest, placeholder)
        if args.dry_run:
            print(json.dumps({"target": "prompt", "dry_run": True, "out": str(out), "bytes": len(text.encode("utf-8"))}, ensure_ascii=False))
            return
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
        print(json.dumps({"target": "prompt", "written": str(out), "bytes": len(text.encode("utf-8")),
                          "pack": str(pack)}, ensure_ascii=False))
        return

    resolved = []
    if "auto" in raw:
        for name, spec in manifest["targets"].items():
            if is_detected(name, spec, manifest):
                resolved.append(name)
        if not resolved:
            print(json.dumps({"error": "no_targets_detected", "pack": str(pack),
                              "hint": "用 --list-targets 查看支持的目标，或显式 --target <name> / --target all"}, ensure_ascii=False))
            sys.exit(1)
    if "all" in raw:
        resolved.extend([n for n, sp in manifest["targets"].items() if not sp.get("hidden")])
    for x in raw:
        if x not in ("auto", "all"):
            resolved.append(x)
    # 去重保序
    seen = set()
    resolved = [x for x in resolved if not (x in seen or seen.add(x))]

    plans = []
    for name in resolved:
        if name == CUSTOM_TARGET:
            if not args.dest:
                raise SystemExit("--target custom requires --dest <skills_root>")
            items = [(pack / "skills" / n, n) for n in manifest["skills"]["shared"]]
            plans.append({"target": "custom", "dest_root": Path(args.dest).expanduser().resolve(), "items": items})
            continue
        spec = manifest["targets"][name]
        if args.project_dir and not spec.get("project"):
            raise SystemExit("target %s does not support --project-dir" % name)
        dst_root = dest_root_for(name, spec, args, manifest)
        plans.append({"target": name, "dest_root": dst_root,
                      "items": target_items(name, spec, pack, manifest)})

    for pl in plans:
        for src, _ in pl["items"]:
            if not src.is_dir():
                raise SystemExit("source skill directory missing: %s" % src)
        if not args.dry_run:
            pl["dest_root"].mkdir(parents=True, exist_ok=True)

    results = []
    total = 0
    any_bad = False
    for pl in plans:
        backup_root = backup_root_for(pl["dest_root"])
        moved = migrate_old_backups(pl["dest_root"], backup_root, args.dry_run)
        items_out = []
        for src, name in pl["items"]:
            r = install_one(src, pl["dest_root"] / name, args.mode, backup_root, pack_posix, placeholder, args.dry_run)
            items_out.append(r)
            if r.get("verified") is False:
                any_bad = True
        total += len(items_out)
        entry = {
            "target": pl["target"], "dest_root": str(pl["dest_root"]), "count": len(items_out),
            "items": items_out, "next_step": next_step_for(pl["target"], len(plans) > 1),
            "verified": all(i.get("verified", True) for i in items_out),
        }
        if moved:
            entry["legacy_backups_moved"] = moved
        results.append(entry)

    if len(results) == 1:
        r = results[0]
        out = {"target": r["target"], "pack": str(pack), "dest_root": r["dest_root"], "mode": args.mode,
               "dry_run": args.dry_run, "count": r["count"], "items": r["items"],
               "verified": r["verified"], "next_step": r["next_step"]}
    else:
        out = {"target": ",".join(resolved), "pack": str(pack), "mode": args.mode, "dry_run": args.dry_run,
               "resolved_targets": [r["target"] for r in results], "total_installed": total,
               "results": results, "verified": not any_bad}
    print(json.dumps(out, ensure_ascii=False))
    if any_bad:
        sys.exit(2)


if __name__ == "__main__":
    main()
