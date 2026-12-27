#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_dist.py — 构建可分发包（纯标准库）。

产物：
  dist/ys-trade-agent-v<version>/      干净目录（可直接拷给别人 / 放 U 盘）
  dist/ys-trade-agent-v<version>.zip   同名压缩包

排除（来自 pack-manifest.json dist.exclude）：.git、dist、research、data、tests、缓存等；
保留 data/README.md 作为空数据目录说明。可分发包里的技能仍保留 {{PACK_ROOT}} 占位符，
由接收方在包根执行 `python install.py --target auto` 时替换为其本机绝对路径。

校验：
  - 不含包作者的绝对路径（D:/CNC_Foreign_Trade、C:/Users/... 等）；
  - 不含 data/*.jsonl 与 research/ 快照；
  - 8 个共享技能 + hermes 总控 + templates/*.xlsx + install.py + pack-manifest.json 齐备。
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".txt", ".py", ".yaml", ".yml", ".csv", ".toml"}
FORBIDDEN_SUBSTRINGS = ["D:/CNC_Foreign_Trade", "D:\\CNC_Foreign_Trade", "C:/Users/brycen", "C:\\Users\\brycen"]


def load_manifest(pack: Path) -> dict:
    return json.loads((pack / "pack-manifest.json").read_text(encoding="utf-8"))


def should_exclude(rel: Path, manifest: dict) -> bool:
    parts = rel.parts
    if not parts:
        return False
    cfg = manifest.get("dist", {})
    keep = set(cfg.get("keep", []))
    rel_posix = rel.as_posix()
    if rel_posix in keep:
        return False
    # any path segment in exclude (dir names or file globs)
    name = parts[-1]
    for ex in cfg.get("exclude", []):
        if rel_posix == ex or ex in parts:
            return True
        if ex.startswith("*") and name.endswith(ex[1:]):
            return True
    return False


def main():
    ap = argparse.ArgumentParser(description="Build distributable package (clean folder + zip)")
    ap.add_argument("--pack", default=str(PACK))
    ap.add_argument("--out", default="", help="输出目录（默认 <pack>/dist）")
    ap.add_argument("--no-zip", action="store_true")
    ap.add_argument("--clean", action="store_true", help="构建前清空同名旧 dist 目录/zip（仅限 dist 下）")
    args = ap.parse_args()

    pack = Path(args.pack).resolve()
    manifest = load_manifest(pack)
    ver = str(manifest.get("version", "0"))
    out_root = Path(args.out).resolve() if args.out else (pack / "dist")
    name = "ys-trade-agent-v%s" % ver
    dist_dir = out_root / name
    zip_path = out_root / (name + ".zip")

    def retire(path: Path):
        """旧构建就地改名为 dist/.old-<name>-<时间戳>（纯重命名，不批量删除文件）。"""
        if path.exists():
            old = path.parent / (".old-" + path.name + "-" + dt.datetime.now().strftime("%Y%m%d%H%M%S"))
            os.rename(str(path), str(old))
            return str(old)
        return None

    retired = []
    if dist_dir.exists():
        retired.append(retire(dist_dir))
    if args.clean and zip_path.exists():
        zip_path.unlink()
    dist_dir.mkdir(parents=True, exist_ok=True)

    copied, skipped = [], []
    for p in sorted(pack.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(pack)
        if should_exclude(rel, manifest):
            skipped.append(rel.as_posix())
            continue
        dst = dist_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        copied.append(rel.as_posix())

    # ------------------------------ checks
    issues = []
    for p in dist_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(dist_dir).as_posix()
        if p.suffix.lower() in TEXT_SUFFIXES:
            try:
                txt = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for bad in FORBIDDEN_SUBSTRINGS:
                if bad in txt:
                    issues.append("machine path %r in %s" % (bad, rel))
    for must in ["install.py", "pack-manifest.json", "tools/yslg.py", "workflows/lead_generation.md",
                 "workflows/capability_map.md", "hermes/yongsheng-leadgen/SKILL.md", "data/README.md"]:
        if not (dist_dir / must).is_file():
            issues.append("missing required file: " + must)
    for sk in manifest["skills"]["shared"]:
        if not (dist_dir / "skills" / sk / "SKILL.md").is_file():
            issues.append("missing skill: " + sk)
    tpls = list((dist_dir / "templates").glob("*.xlsx")) if (dist_dir / "templates").is_dir() else []
    if not tpls:
        issues.append("missing templates/*.xlsx")
    for bad in ["research", "data/leads.jsonl", "data/campaigns.jsonl", "data/contacts.jsonl", ".git"]:
        if (dist_dir / bad).exists():
            issues.append("excluded path leaked into dist: " + bad)

    zip_bytes = 0
    if not args.no_zip and not issues:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(dist_dir.rglob("*")):
                if p.is_file():
                    zf.write(p, (Path(name) / p.relative_to(dist_dir)).as_posix())
        zip_bytes = zip_path.stat().st_size

    total_bytes = sum(p.stat().st_size for p in dist_dir.rglob("*") if p.is_file())
    out = {
        "dist_dir": str(dist_dir), "zip": str(zip_path) if zip_bytes else "", "version": ver,
        "files": len(copied), "bytes": total_bytes, "zip_bytes": zip_bytes,
        "skipped_entries": len(skipped), "retired_old": [x for x in retired if x],
        "checks": {"ok": not issues, "issues": issues},
        "next": "把 dist 目录或 zip 拷到目标机器 → 在包根执行 `python install.py --target auto`（先 `--dry-run`）" if not issues else "",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if issues:
        sys.exit(1)


if __name__ == "__main__":
    main()
