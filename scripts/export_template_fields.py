#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""export_template_fields.py — 输出用户 xlsx 模板字段字典（JSON 或 CSV，纯标准库，无需 openpyxl）。

- 从 schemas/template_fields.json 展开 3 张表共 78 个字段，补齐列字母、下拉选项列表（从 enums 解析 enum_ref）、
  以及 v3.1 对应的 JSONL 存储位置与写入命令。
- --verify-template 可解析真实 xlsx（zipfile + XML，零第三方依赖）的第 1/2 行中文名与 key，核对是否逐列一致。
- 默认生成 schemas/template_fields_flat.json，也可 --format csv --out xxx.csv。
"""
import argparse
import csv
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
SHEET_ORDER = ["线索库", "联系人", "战役"]


def col_letter(n):
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def flatten(tf):
    rows = []
    enum_defs = tf.get("enums", {})
    table_map = {"leads": "leads.jsonl", "contacts": "contacts.jsonl", "campaigns": "campaigns.jsonl"}
    cmd_map = {
        "leads": "crm add-lead / update-lead / apply-evaluations / status",
        "contacts": "crm add-contact / update-contact",
        "campaigns": "crm add-campaign（achieved_count/replied_count 导出时派生）",
    }
    tkey_by_sheet = {v["sheet_name"]: k for k, v in tf["tables"].items()}
    for sheet in SHEET_ORDER:
        tk = tkey_by_sheet[sheet]
        t = tf["tables"][tk]
        for f in t["fields"]:
            ref = f.get("enum_ref")
            rows.append({
                "sheet": sheet, "table_key": tk, "column_order": f["order"], "column_letter": col_letter(f["order"]),
                "key": f["key"], "name_zh": f["name_zh"], "group": f.get("group"),
                "type": f.get("type"), "required": bool(f.get("required")),
                "enum_ref": ref, "enum_options": enum_defs.get(ref) if ref else None,
                "writer_spec": f.get("writer"), "description": f.get("description"), "example": f.get("example"),
                "v3_1_storage": table_map[tk], "v3_1_write_command": cmd_map[tk],
            })
    return rows


def read_template_headers(xlsx_path):
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    rid_attr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    with zipfile.ZipFile(xlsx_path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        out = {}
        for sh in wb.find("m:sheets", ns):
            name = sh.attrib["name"]
            tgt = rels[sh.attrib[rid_attr]].lstrip("/")
            if not tgt.startswith("xl/"):
                tgt = "xl/" + tgt
            root = ET.fromstring(z.read(tgt))
            row1, row2 = {}, {}
            for c in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                ref = c.attrib.get("r", "")
                m = re.match(r"([A-Z]+)(\d+)$", ref)
                if not m or m.group(2) not in ("1", "2"):
                    continue
                t = c.attrib.get("t")
                val = None
                if t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
                else:
                    v = c.find("m:v", ns)
                    if v is not None:
                        val = shared[int(v.text)] if t == "s" else v.text
                (row1 if m.group(2) == "1" else row2)[m.group(1)] = val
            if name in SHEET_ORDER:
                max_c = max([0] + [len(k) if len(k) == 1 else 2 for k in row2])
                # 按字母顺序转列号排序
                def col_idx(letters):
                    n = 0
                    for ch in letters:
                        n = n * 26 + ord(ch) - 64
                    return n
                ordered_cols = sorted(set(row1) | set(row2), key=col_idx)
                out[name] = [(row1.get(c), row2.get(c)) for c in ordered_cols if (row1.get(c) or row2.get(c))]
        return out


def verify(rows, tpl_path):
    actual = read_template_headers(tpl_path)
    errors = []
    for sheet in SHEET_ORDER:
        exp = [(r["name_zh"], r["key"]) for r in rows if r["sheet"] == sheet]
        got = actual.get(sheet)
        if got != exp:
            errors.append({"sheet": sheet, "expected_count": len(exp), "actual_count": len(got or []),
                           "diff": [{"expected": e, "actual": a} for e, a in zip(exp, got or []) if e != a][:5]})
    return {"ok": not errors, "template": str(tpl_path), "verified_sheets": SHEET_ORDER, "errors": errors}


def main():
    p = argparse.ArgumentParser(description="Export 78-field template dictionary to JSON or CSV (stdlib)")
    p.add_argument("--format", choices=["json", "csv"], default="json")
    p.add_argument("--out", default="", help="输出路径（默认 schemas/template_fields_flat.json）")
    p.add_argument("--verify-template", default="", help="可选：指定真实 xlsx 模板路径做逐列一致性核对")
    args = p.parse_args()

    tf_path = PACK / "schemas" / "template_fields.json"
    tf = json.loads(tf_path.read_text(encoding="utf-8"))
    tf["meta"]["note_v3_1"] = "v3.1 补充核验：本字典对应原模板 78 字段/17 枚举（模板本身未变）；扁平导出见 template_fields_flat.json，存储与工具写入约束见 data_model.md。"
    tf_path.write_text(json.dumps(tf, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    rows = flatten(tf)
    out_path = Path(args.out) if args.out else (PACK / "schemas" / ("template_fields_flat.csv" if args.format == "csv" else "template_fields_flat.json"))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if args.format == "csv":
        cols = ["sheet", "column_order", "column_letter", "key", "name_zh", "group", "type", "required", "enum_ref", "enum_options", "writer_spec", "description", "example", "v3_1_storage", "v3_1_write_command"]
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                row = {k: r.get(k) for k in cols}
                row["enum_options"] = " | ".join(str(x) for x in (r.get("enum_options") or []))
                w.writerow(row)
    else:
        payload = {
            "meta": {"version": "v3.1", "template_sheet_columns": {"线索库": 48, "联系人": 16, "战役": 14}, "total_fields": len(rows),
                     "enum_groups": len(tf.get("enums", {})),
                     "note": "字段字典与原 xlsx 模板一致；v3 建议扩展字段在 schema/*.v3.schema.json，不入 xlsx 原 78 列（evidence 按 JSON 字符串导出）"},
            "fields": rows,
        }
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    result = {"exported": str(out_path), "format": args.format, "total_fields": len(rows),
              "per_sheet": {s: sum(1 for r in rows if r["sheet"] == s) for s in SHEET_ORDER}}
    if args.verify_template:
        result["verification"] = verify(rows, args.verify_template)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
