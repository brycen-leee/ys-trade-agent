#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""yslg.py — 甬升机械获客工作台确定性工具层（v3.1，仅 Python 标准库，Python 3.9+）。

架构保持：Knowledge(JSON/JSONL) + Schema + Tool(yslg.py) + JSONL CRM；xlsx 仅导出视图。
v3.1 强化：
  - JSONL 跨进程文件锁 + 临时文件原子替换；支持数组批量写入与批次原子事务。
  - 写入前内置 JSON Schema 子集校验（无需第三方 jsonschema 包）。
  - 确认点②（开发信逐封审核）与③（报价拍板）在工具层校验草稿 lint、邮箱置信/90 天有效期、
    确认卡哈希与 email_approved 凭据；确认卡缺项在 readiness 中显式报告。
  - 子代理只做检索/分析/草稿，CRM 写操作由总控串行执行；重试具备幂等与去重保护。
  - 回复分流（正面/资料/暂无需求/婉拒退订/退信/自动回复）、邮箱 suppression、退信换联系人新线程。
  - 漏斗按曾到达里程碑（含活动历史）统计，避免已放弃客户从历史转化中消失。

运行：python tools/yslg.py ...（HOME 取 YSLG_HOME，否则脚本所在包根目录；--pretty 可放在任意位置）。
自检：python tools/yslg.py doctor（检查 Python、知识库、Schema、技能、模板、数据目录与锁）。
"""
import argparse
import contextlib
import csv
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import time
import uuid
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

SCRIPT_PACK = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("YSLG_HOME") or SCRIPT_PACK).resolve()
DATA = HOME / "data"
SCHEMA_DIR = (HOME / "schemas") if (HOME / "schemas").is_dir() else (SCRIPT_PACK / "schemas")
_CACHE = {}


def kb_dir():
    d = HOME / "knowledge"
    return d if d.is_dir() else (SCRIPT_PACK / "knowledge")


SHARED_SKILLS = ["lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
                 "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator"]


def _find_template(arg=""):
    """模板解析顺序：--template 显式路径 → <HOME>/templates/*.xlsx → <PACK>/templates/*.xlsx。"""
    if arg:
        p = Path(arg)
        return p if p.is_file() else None
    for base in (HOME, SCRIPT_PACK):
        tdir = base / "templates"
        if tdir.is_dir():
            cands = sorted(tdir.glob("*.xlsx"))
            if cands:
                return cands[0]
    return None


def emit(obj, pretty=False):
    if pretty:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def fail(obj, code=2):
    emit(obj)
    raise SystemExit(code)


def today_str():
    return dt.date.today().isoformat()


def now_iso():
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def add_days(base, n):
    if isinstance(base, str):
        base = dt.date.fromisoformat(base[:10])
    return (base + dt.timedelta(days=n)).isoformat()


def sha256_text(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def _read_json_file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load_json(name):
    key = ("json", str(kb_dir()), name)
    if key not in _CACHE:
        _CACHE[key] = _read_json_file(kb_dir() / name)
    return _CACHE[key]


def _load_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                fail({"error": "corrupt_jsonl", "file": str(path), "line": lineno, "detail": str(e)})
    return out


def _atomic_write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / (path.name + ".tmp-" + uuid.uuid4().hex[:8])
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(str(tmp), str(path))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _write_jsonl(path, rows):
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    _atomic_write_text(path, text)


def _atomic_write_json(path, obj):
    _atomic_write_text(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


@contextlib.contextmanager
def data_lock(timeout=20.0):
    """跨进程排他锁（Windows msvcrt / POSIX fcntl），保护所有 read-modify-write 事务。"""
    DATA.mkdir(parents=True, exist_ok=True)
    lock_path = DATA / ".crm.lock"
    f = open(lock_path, "a+b")
    try:
        f.seek(0)
        deadline = time.time() + timeout
        if os.name == "nt":
            import msvcrt
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if time.time() > deadline:
                        fail({"error": "crm_lock_timeout", "timeout_sec": timeout})
                    time.sleep(0.05)
        else:
            import fcntl
            while True:
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.time() > deadline:
                        fail({"error": "crm_lock_timeout", "timeout_sec": timeout})
                    time.sleep(0.05)
        yield
    finally:
        try:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        f.close()


def _read_json_arg(path):
    raw = sys.stdin.read() if (not path or path == "-") else Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        fail({"error": "invalid_json_input", "detail": str(e)})


# =====================================================================  lightweight JSON Schema validator (stdlib)
def _check_type(inst, t):
    if t == "object":
        return isinstance(inst, dict)
    if t == "array":
        return isinstance(inst, list)
    if t == "string":
        return isinstance(inst, str)
    if t == "integer":
        return isinstance(inst, int) and not isinstance(inst, bool)
    if t == "number":
        return isinstance(inst, (int, float)) and not isinstance(inst, bool)
    if t == "boolean":
        return isinstance(inst, bool)
    if t == "null":
        return inst is None
    return True


def validate_schema(inst, sch, path="$"):
    errs = []
    if "type" in sch:
        ts = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_check_type(inst, t) for t in ts):
            return ["%s: type expected %s, got %s" % (path, "/".join(ts), type(inst).__name__)]
    if "enum" in sch and inst is not None and inst not in sch["enum"]:
        errs.append("%s: not in enum (%r)" % (path, inst if len(str(inst)) < 40 else str(inst)[:37] + "..."))
    if "const" in sch and inst != sch["const"]:
        errs.append("%s: expected const %r" % (path, sch["const"]))
    if isinstance(inst, str):
        if "pattern" in sch and not re.search(sch["pattern"], inst):
            errs.append("%s: pattern mismatch %r" % (path, inst[:60]))
        if "minLength" in sch and len(inst) < sch["minLength"]:
            errs.append("%s: minLength %s" % (path, sch["minLength"]))
        if "maxLength" in sch and len(inst) > sch["maxLength"]:
            errs.append("%s: maxLength %s" % (path, sch["maxLength"]))
        fmt = sch.get("format")
        if fmt == "date":
            try:
                dt.date.fromisoformat(inst)
            except Exception:
                errs.append("%s: invalid date %r" % (path, inst))
        elif fmt == "date-time":
            try:
                dt.datetime.fromisoformat(inst)
            except Exception:
                errs.append("%s: invalid date-time %r" % (path, inst))
    if isinstance(inst, (int, float)) and not isinstance(inst, bool):
        if "minimum" in sch and inst < sch["minimum"]:
            errs.append("%s: below minimum %s" % (path, sch["minimum"]))
        if "maximum" in sch and inst > sch["maximum"]:
            errs.append("%s: above maximum %s" % (path, sch["maximum"]))
    if isinstance(inst, list):
        if "minItems" in sch and len(inst) < sch["minItems"]:
            errs.append("%s: minItems %s" % (path, sch["minItems"]))
        if "maxItems" in sch and len(inst) > sch["maxItems"]:
            errs.append("%s: maxItems %s" % (path, sch["maxItems"]))
        if "items" in sch:
            for i, x in enumerate(inst):
                errs.extend(validate_schema(x, sch["items"], "%s[%d]" % (path, i)))
    if isinstance(inst, dict):
        for r in sch.get("required", []):
            if r not in inst:
                errs.append("%s: missing required '%s'" % (path, r))
        for k, sub in sch.get("properties", {}).items():
            if k in inst:
                errs.extend(validate_schema(inst[k], sub, "%s.%s" % (path, k)))
        if sch.get("additionalProperties") is False:
            allowed = set(sch.get("properties", {}))
            for k in sorted(set(inst) - allowed):
                errs.append("%s: additional property '%s' not allowed" % (path, k))
    return errs


def _schema(name):
    key = ("schema", name)
    if key not in _CACHE:
        _CACHE[key] = _read_json_file(SCHEMA_DIR / name)
    return _CACHE[key]


def _assert_schema(inst, schema_name, label):
    errs = validate_schema(inst, _schema(schema_name))
    if errs:
        fail({"error": "schema_validation_failed", "record": label, "schema": schema_name,
              "issues": errs[:20], "total_issues": len(errs)})


# =====================================================================  knowledge access & retrieval
def load_index():
    key = ("idx", str(kb_dir()))
    if key not in _CACHE:
        _CACHE[key] = _load_jsonl(kb_dir() / "acquisition_index.jsonl")
    return _CACHE[key]


def load_tax():
    return _load_json("market_taxonomy.json")


def load_catalog():
    return _load_json("component_catalog.json")


PLACEHOLDER_SIGNALS = {"", "—", "-", "--", "n/a", "na", "none", "null", "待核实", "无"}
GENERIC_LATIN_WORDS = {"equipment", "manufacturer", "manufacturing", "parts", "part", "component", "components",
                       "industrial", "system", "systems", "machine", "machines", "machinery", "supply", "supplier",
                       "suppliers", "brand", "brands", "custom", "product", "products"}


def _clean_list(vals, limit=None):
    out = []
    for v in vals or []:
        s = str(v or "").strip()
        if not s or s.lower() in PLACEHOLDER_SIGNALS or (len(s) <= 2 and not re.search(r"[a-zA-Z\u4e00-\u9fff]{2}", s)):
            continue
        if s not in out:
            out.append(s)
        if limit and len(out) >= limit:
            break
    return out


def _cjk_shingles(text):
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", (text or "").lower()):
        if len(run) == 2:
            out.add(run)
        elif len(run) >= 3:
            out.update(run[i:i + 2] for i in range(len(run) - 1))
    return out


def _tokens(text):
    text = (text or "").lower()
    latin = re.findall(r"[a-z0-9][a-z0-9\-]+", text)
    cjk_runs = re.findall(r"[\u4e00-\u9fff]+", text)
    cjk = []
    for run in cjk_runs:
        cjk.append(run)
        if len(run) > 2:
            cjk += [run[i:i + 2] for i in range(len(run) - 1)]
    return [t for t in latin + cjk if len(t) >= 2]


def _score_terms(terms, text_lower, toks):
    """拉丁短语/词重叠 + 中文子串与二字元包含度。返回 (score, hit_terms)。"""
    s, hit = 0.0, []
    q_sh = _cjk_shingles(text_lower)
    for item in terms or []:
        weight = 1.0
        if isinstance(item, (tuple, list)):
            t, weight = item[0], item[1]
        else:
            t = item
        tl = str(t or "").lower().strip()
        if len(tl) < 2:
            continue
        matched = False
        if tl in text_lower:
            s += weight * 3.0 * (1.0 + min(len(tl), 24) / 24.0)
            matched = True
        else:
            parts = [p for p in re.split(r"[^a-z0-9\u4e00-\u9fff]+", tl) if len(p) >= 3 and re.search(r"[a-z0-9]", p)]
            if parts:
                overlap = [p for p in parts if p in toks]
                specific_overlap = [w for w in overlap if w not in GENERIC_LATIN_WORDS]
                if overlap and specific_overlap and (len(overlap) >= 2 or len(overlap) / len(parts) >= 0.5):
                    s += weight * (2.0 * len(overlap) / len(parts) + 0.5 * len(overlap))
                    matched = True
            if not matched and re.search(r"[\u4e00-\u9fff]", tl):
                t_sh = _cjk_shingles(tl)
                if q_sh and t_sh:
                    inter = len(q_sh & t_sh)
                    ratio = inter / float(min(len(q_sh), len(t_sh)))
                    if inter >= 1 and ratio >= 0.5:
                        s += weight * 2.2 * ratio
                        matched = True
        if matched:
            hit.append(t)
    return s, hit


def _scenario_terms(r, l1_map, l2_map, cat):
    l1 = l1_map.get(r.get("l1"), {})
    l2 = l2_map.get(r.get("l2"), {})
    parts = (cat.get("by_scenario", {}).get(r["code"], {}).get("parts") or [])[:8]
    terms = [(t, 1.35) for t in r.get("product_terms", [])]
    terms += [(t, 1.3) for t in r.get("aliases_zh", [])]
    terms.append((r.get("name", ""), 1.4))
    terms += [(t, 0.95) for t in (r.get("parts_zh") or [])[:8]]
    terms += [(t, 0.85) for t in parts[:6]]
    terms += [(t, 0.7) for t in _clean_list(r.get("signals"), 6)]
    terms += [(t, 0.65) for t in r.get("buyers", [])[:5]]
    for t in [l2.get("zh", ""), l2.get("en", "")] + l2.get("aliases", [])[:4]:
        if t:
            terms.append((t, 0.8))
    for t in [l1.get("zh", ""), l1.get("en", "")] + l1.get("aliases", [])[:4]:
        if t:
            terms.append((t, 0.55))
    return terms


def _resolve_data(text, top=3):
    top = max(1, min(int(top or 3), 5))
    ql = (text or "").lower().strip()
    toks = set(_tokens(ql))
    tax, idx, cat = load_tax(), load_index(), load_catalog()
    l1_map = {x["id"]: x for x in tax.get("l1", [])}
    l2_map = {x["id"]: x for x in tax.get("l2", [])}

    node_scores = []
    for n in tax.get("l2", []):
        terms = [(n.get("zh", ""), 1.3), (n.get("en", ""), 1.2)] + [(a, 1.0) for a in n.get("aliases", [])]
        s, hit = _score_terms(terms, ql, toks)
        if s > 0:
            node_scores.append((s, n, hit))
    node_scores.sort(key=lambda x: (-x[0], x[1]["id"]))

    scen_scores = []
    for r in idx:
        s, hit = _score_terms(_scenario_terms(r, l1_map, l2_map, cat), ql, toks)
        if r.get("code", "").lower() in ql:
            s += 12.0
        for ns, n, _ in node_scores[:3]:
            if n.get("id") == r.get("l2") and r.get("code") in n.get("scenarios", []):
                s += min(ns, 8.0) * 0.45
        if s > 0:
            scen_scores.append((s, r, hit))
    tier_rank = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4}
    scen_scores.sort(key=lambda x: (-x[0], tier_rank.get(x[1].get("tier"), 5), x[1]["code"]))

    cats = cat.get("by_scenario", {})
    results = []
    for s, r, hit in scen_scores[:top]:
        l2 = l2_map.get(r["l2"], {})
        parts = cats.get(r["code"], {}).get("parts") or r.get("parts_zh") or []
        results.append({
            "code": r["code"], "name": r["name"], "l1": r["l1"], "l2": r["l2"],
            "l2_en": l2.get("en"), "tier": r["tier"], "origin": r.get("origin"),
            "score": round(s, 1), "matched": list(dict.fromkeys(hit))[:5], "parts": parts[:5],
        })
    l2_out = [{"id": n["id"], "zh": n["zh"], "en": n["en"], "l1": n["l1"],
               "top_tier": n.get("top_tier"), "scenarios": n.get("scenarios", [])[:6]}
              for _, n, _ in node_scores[:top]]
    l1_hit = {}
    for s, r, _ in scen_scores[:top]:
        l1_hit[r["l1"]] = l1_hit.get(r["l1"], 0) + s
    l1_out = [{"id": k, "zh": l1_map.get(k, {}).get("zh"), "en": l1_map.get(k, {}).get("en")}
              for k, _ in sorted(l1_hit.items(), key=lambda x: -x[1])[:2]]
    out = {"query": text, "scenarios": results, "l2_candidates": l2_out, "l1": l1_out}
    if not results and not l2_out:
        out["hint"] = "知识库未命中：可换英文/更具体品类词重试，或按 campaign-brief 新建 L3 草稿（origin=new_draft），禁止自造占用编码。"
    return out


def cmd_kb_resolve(args):
    emit(_resolve_data(args.text, args.top), args.pretty)


def _scenario_short(r):
    cat = load_catalog().get("by_scenario", {}).get(r["code"], {})
    parts = cat.get("parts") or r.get("parts_zh") or []
    return {
        "code": r["code"], "name": r["name"], "tier": r["tier"], "origin": r.get("origin"),
        "l1": r["l1"], "l2": r["l2"], "cert_gate": r.get("cert_gate"),
        "buyers": (r.get("buyers") or [])[:5], "titles": (r.get("titles") or [])[:8],
        "product_terms": (r.get("product_terms") or [])[:6], "parts": parts[:6],
        "shapes": (r.get("shapes") or cat.get("shapes") or [])[:4],
        "signals": _clean_list(r.get("signals"), 4),
        "base_query": r.get("base_query"), "negatives": r.get("negatives") or [],
        "regions": (r.get("regions") or [])[:4], "langs": (r.get("langs") or [])[:4],
        "channels": (r.get("channels") or [])[:5], "fairs": (r.get("fairs") or [])[:4],
    }


def _find_scenario(code):
    cu = (code or "").strip().upper()
    return next((r for r in load_index() if r.get("code", "").upper() == cu), None)


def cmd_kb_scenario(args):
    r = _find_scenario(args.code)
    if not r:
        fail({"error": "scenario_not_found", "code": args.code}, 2)
    emit(_scenario_short(r) if args.short else r, args.pretty)


def _neg_join(negs):
    seen, out = set(), []
    for n in negs or []:
        n = str(n).strip()
        if not n or n in ("-shop", "-store"):
            continue
        if n in seen:
            continue
        seen.add(n)
        out.append(n)
    return " ".join(out)


def _neg_tokens(negs):
    txt = negs if isinstance(negs, str) else " ".join(str(x) for x in (negs or []) if str(x).strip() not in ("-shop", "-store"))
    return [m.strip() for m in re.findall(r'(?:^|\s)-\s*(?:"[^"]*"|[^\s"]+)', txt) if m.strip()]


def _region_suffix(region):
    r = (region or "").strip().strip('"')
    if not r:
        return ""
    return r if " " not in r and not re.search(r"[\u4e00-\u9fff]", r) else '"%s"' % r


def _ensure_query_negatives(query, negs):
    q = (query or "").strip()
    extra = [t for t in _neg_tokens(negs) if t.lower() not in q.lower()]
    return (q + (" " + " ".join(extra) if extra else "")).strip()


def _identity_block(r):
    terms = _clean_list(r.get("identity_terms_en"), 4)
    if terms:
        return "(" + " OR ".join(t if " " not in t and not t.startswith('"') else '"%s"' % t.strip('"') for t in terms) + ")"
    return '(brand OR manufacturer OR OEM OR "product development")'


def _build_terms(r, region="", n=3):
    rules = _load_json("search_rules.json")
    negs = r.get("negatives") or (rules["negative_defaults"]["platforms"] + rules["negative_defaults"]["service_terms"])
    neg = _neg_join(negs)
    rs = _region_suffix(region)
    pt = _clean_list(r.get("product_terms"), 4)
    sig = _clean_list(r.get("signals"), 4)

    def qq(*groups):
        pos = " ".join(g for g in groups if g).strip()
        return (pos + " " + neg + (" " + rs if rs else "")).strip()

    prod_or = " OR ".join('"%s"' % p for p in pt[:3]) if pt else ""
    variants = []
    bq = r.get("base_query")
    if bq:
        b = _ensure_query_negatives(bq, negs)
        if rs and rs.strip('"').lower() not in b.lower():
            b = (b + " " + rs).strip()
        still_generic = ("integrator" in bq.lower() and "module supplier" in bq.lower()) or '"—"' in bq
        variants.append({"type": "base", "query": b, "needs_rewrite": bool(still_generic)})
    if prod_or:
        variants.append({"type": "identity", "query": qq("(%s)" % prod_or, _identity_block(r),
                                                           '(sourcing OR "private label" OR supplier OR "new product")'),
                         "needs_rewrite": False})
    if sig and len(pt) >= 2:
        prod2 = " OR ".join('"%s"' % p for p in pt[:2])
        sig_or = " OR ".join('"%s"' % x for x in sig[:3])
        variants.append({"type": "signal", "query": qq("(%s)" % prod2, "(%s)" % sig_or,
                                                       '(sourcing OR "second source" OR procurement)'),
                         "needs_rewrite": False})
    out = {
        "code": r["code"], "name": r["name"], "region": region or None,
        "negative": neg, "variants": variants[:max(1, min(int(n or 3), 5))],
        "buyers_zh": (r.get("buyers") or [])[:6], "titles": (r.get("titles") or [])[:8],
        "channels": (r.get("channels") or [])[:5], "fairs": (r.get("fairs") or [])[:4],
        "tier": r["tier"], "cert_gate": r.get("cert_gate"), "origin": r.get("origin"),
    }
    if r.get("origin") == "legacy":
        out["note"] = "v3.1 已将 legacy base 的通用 integrator 占位买家块替换为场景化买家词；若单组 needs_rewrite=true 仍需按 buyers 改写。"
    return out


def cmd_kb_terms(args):
    r = _find_scenario(args.code)
    if not r:
        fail({"error": "scenario_not_found", "code": args.code}, 2)
    emit(_build_terms(r, args.region, args.n), args.pretty)


def cmd_kb_pack(args):
    """单次返回 S1 定位+场景+关键词变体，替代 resolve/scenario/terms 三次往返。"""
    txt = (args.text or "").strip()
    r = _find_scenario(txt) if txt.upper().startswith("APP-") else None
    if r:
        chosen = [{"code": r["code"], "name": r["name"], "tier": r["tier"], "origin": r.get("origin"), "matched": [txt]}]
    else:
        res = _resolve_data(txt, args.top)
        chosen = [{"code": x["code"], "name": x["name"], "tier": x["tier"], "origin": x["origin"], "matched": x["matched"]}
                  for x in res.get("scenarios", [])]
        r = _find_scenario(chosen[0]["code"]) if chosen else None
    out = {"query": txt, "region": args.region or None, "matches": chosen}
    if r:
        out["scenario"] = _scenario_short(r)
        out["terms"] = _build_terms(r, args.region, 3)
        cat = load_catalog().get("by_scenario", {}).get(r["code"], {})
        out["component_hint"] = {"parts": (cat.get("parts") or [])[:6], "shapes": (cat.get("shapes") or [])[:4]}
    else:
        out["hint"] = "未命中现有场景；按 opportunity_analysis 四问与 new_draft 规则处理。"
    emit(out, args.pretty)


def cmd_kb_profile(args):
    p = _load_json("company_profile.json")
    sec = args.section
    if sec == "all":
        emit(p, args.pretty)
    elif sec == "summary":
        emit({
            "identity": {"name_en": p["identity"]["name_en"], "name_zh": p["identity"]["name_zh"],
                         "website": p["identity"]["website"], "founded_year": p["identity"]["founded_year"],
                         "location": p["identity"]["location"]},
            "equipment": [e["value"] + " " + e["item"] for e in p["capabilities"]["equipment"]],
            "precision": [e["value"] for e in p["capabilities"]["precision"]],
            "markets": p["markets_served"]["value"],
            "contacts": p["contacts"]["official_for_outbound"],
            "note": "按需用 --section identity/capabilities/guardrails/contacts/opens/proofs",
        }, args.pretty)
    elif sec == "guardrails":
        emit(p["claim_guardrails"], args.pretty)
    elif sec == "capabilities":
        emit({"capabilities": p["capabilities"]}, args.pretty)
    elif sec == "contacts":
        emit(p["contacts"], args.pretty)
    elif sec == "opens":
        emit(p["open_verifications"], args.pretty)
    elif sec == "identity":
        emit({"identity": p["identity"]}, args.pretty)
    elif sec == "proofs":
        emit({"safe_proof_points": p["claim_guardrails"].get("safe_proof_points", []),
              "must_qualify": p["claim_guardrails"].get("must_qualify", [])}, args.pretty)
    elif sec in p.get("capabilities", {}):
        emit({sec: p["capabilities"][sec]}, args.pretty)
    else:
        emit({"sections": ["summary", "identity", "capabilities", "equipment", "precision", "materials", "processes",
                           "batch_profile", "lead_time", "inspection", "guardrails", "contacts", "proofs", "opens", "all"]})


def cmd_kb_rules(args):
    rules = _load_json("search_rules.json" if args.set == "search" else "buyer_profiles.json")
    if args.compact:
        keys = (("keyword_classes", "matrix_classes", "negative_defaults", "banned_positive_terms")
                if args.set == "search" else
                ("account_segments", "template_role_to_segment", "buying_roles", "competitor_signals", "cert_gates"))
        rules = {k: rules[k] for k in keys if k in rules}
    emit(rules, args.pretty)


# =====================================================================  scoring (deterministic, strict input)
DIMS = [("manufacturing_demand", 30), ("outsourcing_likelihood", 25), ("process_capability_fit", 20),
        ("scale_and_repeatability", 15), ("contactability", 10)]
HIGH_CERT = {"ISO13485", "IATF16949", "AS9100", "HAF601"}
MED_CERT = {"ISO9001", "ASME/PED"}
COMPETITOR_STATES = ("not_competitor", "suspected", "competitor")


def _band(total):
    return "A" if total >= 80 else "B" if total >= 65 else "C" if total >= 50 else "D"


def _tier(total, grade):
    if grade == "A":
        return "S" if total >= 85 else "A"
    if grade == "B":
        return "B"
    return "C"


def _compute_score(d):
    dims = d.get("dims") or d.get("score_components") or {}
    if not isinstance(dims, dict):
        fail({"error": "dims_must_be_object"})
    errs, unknown, subs = [], [], {}
    total = 0
    for k, mx in DIMS:
        v = dims.get(k)
        if v is None or (isinstance(v, str) and v.strip().lower() in ("", "unknown", "na", "n/a")):
            unknown.append(k)
            subs[k] = "unknown"
            continue
        if isinstance(v, bool):
            errs.append("%s must be int 0..%d or 'unknown', got bool" % (k, mx))
            continue
        if isinstance(v, str):
            try:
                if not re.fullmatch(r"\d+", v.strip()):
                    raise ValueError("non integer")
                iv = int(v.strip())
            except Exception:
                errs.append("%s not int/unknown: %r" % (k, v))
                continue
        elif isinstance(v, int):
            iv = v
        else:
            errs.append("%s not int/unknown: %r" % (k, v))
            continue
        if iv < 0 or iv > mx:
            errs.append("%s out of range 0..%d: %d" % (k, mx, iv))
        else:
            subs[k] = iv
            total += iv
    comp = str(d.get("competitor") or d.get("competitor_state") or "not_competitor").strip().lower()
    if comp in ("false", "none"):
        comp = "not_competitor"
    if comp not in COMPETITOR_STATES:
        errs.append("competitor must be one of %s, got %r" % ("/".join(COMPETITOR_STATES), comp))
    if errs:
        fail({"error": "invalid_score_input", "issues": errs}, 2)

    cert = str(d.get("cert_gate") or d.get("iso_requirement") or "待核实").strip()
    approved_holds = set(d.get("user_approved_holds") or [])
    flags, reasons = [], []
    excluded = (comp == "competitor") or bool(d.get("no_metal_need")) or bool(d.get("no_verifiable_product"))
    if comp == "competitor":
        reasons.append("确认同行：主营业务为对外加工服务，硬性排除")
    if d.get("no_metal_need"):
        reasons.append("确认无非标金属件需求，硬性排除")
    if d.get("no_verifiable_product"):
        reasons.append("无可靠经营主体/相关产品，硬性排除")

    provisional = bool(unknown)
    if excluded:
        grade, tier, decision = "D", "C", "exclude"
    elif unknown:
        band = _band(total)
        grade = "C" if band in ("A", "B") else band
        tier = _tier(total, grade)
        decision = "needs_manual_review"
        reasons.append("证据不足维度(unknown)：%s；未知不等于低分，留待筛选人工补证/复核" % ",".join(unknown))
    else:
        grade = _band(total)
        tier = _tier(total, grade)
        decision = {"A": "prioritize", "B": "qualify", "C": "nurture", "D": "low_priority"}[grade]
        reasons.append({"A": "五维齐全且 >=80：优先开发", "B": "五维齐全 65–79：正常开发",
                        "C": "五维齐全 50–64：C档人工复核/培育（暂缓自动挖联系人）", "D": "五维齐全 <50：低优先级"}[grade])

    cert_hold = (not excluded and cert in HIGH_CERT and "cert_gate" not in approved_holds)
    comp_hold = (not excluded and comp == "suspected")
    if not excluded and cert in HIGH_CERT:
        flags.append("cert_gate_high:" + cert)
        if cert_hold:
            reasons.append("认证门槛 %s 属高门槛：最高 B，需用户批准 cert_gate hold 后方可开发" % cert)
            decision = "needs_manual_review"
        else:
            flags.append("cert_gate_user_approved")
            if grade == "A":
                grade, tier = "B", "B"
            if decision == "prioritize":
                decision = "qualify"
            reasons.append("高认证门槛 %s 已获用户明确批准，档位压至最高 B" % cert)
    if comp_hold:
        flags.append("suspected_competitor")
        reasons.append("疑似同行：不进 A/B 档，需人工确认主营是卖产品还是卖加工服务")
        decision = "needs_manual_review"
        if grade in ("A", "B"):
            grade, tier = "C", "C"

    rec_status = {"exclude": "已评估-剔除", "low_priority": "已评估-剔除",
                  "needs_manual_review": "待筛选", "nurture": "待筛选"}.get(decision, "已评估-入围")
    return {
        "lead_id": d.get("lead_id"), "score_components": subs, "partial_score": provisional,
        "total_score": None if unknown else total, "known_subtotal": total if unknown else None,
        "grade": grade, "tier": tier, "decision": decision, "recommended_status": rec_status,
        "excluded": excluded, "unknown_dimensions": unknown, "cert_gate": cert, "flags": flags,
        "reasons": reasons, "holds": (["cert_gate"] if cert_hold else []) + (["suspected_competitor"] if comp_hold else []),
        "competitor_state": comp,
    }


def cmd_score(args):
    raw = Path(args.input).read_text(encoding="utf-8") if args.input and args.input != "-" else sys.stdin.read()
    try:
        d = json.loads(raw)
    except json.JSONDecodeError as e:
        fail({"error": "invalid_json_input", "detail": str(e)})
    emit(_compute_score(d), args.pretty)


# =====================================================================  lint (terms / matrix / email)
MATRIX_REQUIRED = ["no", "class", "query", "negative", "source", "customer_type", "expected_yield"]
MATRIX_CLASSES = ["base", "identity", "signal", "scene", "channel"]
MATRIX_SOURCES = ["Google", "展会名录", "众筹平台", "行业目录", "LinkedIn", "App Store", "海关数据"]
GENERIC_CT = {"manufacturer", "manufacturers", "supplier", "suppliers", "company", "factory", "vendor", "brand"}


def _strip_negatives(q):
    return re.sub(r'(?:^|\s)-\s*(?:"[^"]*"|[^\s"]+)', " ", q or "")


def _banned_hits(query, rules):
    pos = _strip_negatives(query).lower()
    hits = []
    for b in rules.get("banned_positive_terms", []):
        bl = b.lower()
        pat = r"(?<![a-z0-9])" + re.escape(bl) + r"(?![a-z0-9])" if re.search(r"[a-z]", bl) else re.escape(bl)
        if re.search(pat, pos):
            hits.append(b)
    return hits


def _lint_one_query(q, rules):
    issues = []
    if not isinstance(q, str) or not q.strip():
        return [{"issue": "empty_query"}]
    for b in _banned_hits(q, rules):
        issues.append({"issue": "banned_positive_term", "term": b})
    pos_txt = _strip_negatives(q)
    if re.search(r'["\'(]\s*[—–]\s*["\')]', q) or "—" in pos_txt:
        issues.append({"issue": "placeholder_term_in_query", "hint": "关键词中出现 '—' 占位符，不能作为搜索词"})
    negs = re.findall(r'(?:^|\s)-\s*(?:"[^"]+"|[A-Za-z0-9][^\s"]*)', q)
    if not negs:
        issues.append({"issue": "no_negative_terms", "hint": "query 本身必须包含 -alibaba / -\"machine shop\" 等排除项"})
    return issues


def _matrix_check(matrix, rules):
    if isinstance(matrix, dict):
        matrix = matrix.get("keyword_matrix")
    if not isinstance(matrix, list):
        return {"ok": False, "count": 0, "classes": {}, "customer_types": 0, "issues": [{"issue": "matrix_not_array"}]}
    issues, seen_q, ctypes, classes, seen_no = [], set(), set(), {}, set()
    n = len(matrix)
    if n < 8 or n > 12:
        issues.append({"issue": "group_count_out_of_range", "count": n, "allowed": "8-12"})
    for i, g in enumerate(matrix, 1):
        if not isinstance(g, dict):
            issues.append({"no": i, "issue": "group_not_object"})
            continue
        miss = [k for k in MATRIX_REQUIRED if g.get(k) in (None, "")]
        if miss:
            issues.append({"no": i, "issue": "missing_fields", "fields": miss})
        no = g.get("no")
        if no in seen_no:
            issues.append({"no": i, "issue": "duplicate_no", "value": no})
        seen_no.add(no)
        cls = g.get("class") or ""
        if cls:
            classes[cls] = classes.get(cls, 0) + 1
            if cls not in MATRIX_CLASSES:
                issues.append({"no": i, "issue": "invalid_class", "value": cls})
        src = g.get("source") or ""
        if src and src not in MATRIX_SOURCES:
            issues.append({"no": i, "issue": "invalid_source", "value": src})
        q = (g.get("query") or "").strip() if isinstance(g.get("query"), str) else ""
        if q:
            key = re.sub(r"\s+", " ", q.lower())
            if key in seen_q:
                issues.append({"no": i, "issue": "duplicate_query"})
            seen_q.add(key)
            for iss in _lint_one_query(q, rules):
                d = dict(iss)
                d["no"] = i
                issues.append(d)
            neg_field = str(g.get("negative") or "").strip()
            if neg_field:
                missing_neg = [t for t in _neg_tokens(neg_field) if t.lower() not in q.lower()]
                if missing_neg:
                    issues.append({"no": i, "issue": "negative_field_not_in_query", "missing": missing_neg[:5],
                                   "hint": "negative 字段中的排除词必须实际拼进 query"})
        ct = str(g.get("customer_type") or "").strip()
        if ct:
            base = re.split(r"[（(/]", ct)[0].strip().lower()
            if base in GENERIC_CT:
                issues.append({"no": i, "issue": "customer_type_too_generic", "value": ct})
            elif base:
                ctypes.add(base)
        y = str(g.get("expected_yield") or "").strip()
        m = re.search(r"\d+", y)
        if not y or not m:
            issues.append({"no": i, "issue": "expected_yield_missing_or_invalid", "value": y})
        elif int(m.group()) < 5:
            issues.append({"no": i, "issue": "expected_yield_too_low", "value": y})
    if n and len(ctypes) < 3:
        issues.append({"issue": "too_few_customer_types", "distinct": len(ctypes), "min": 3})
    if classes.get("base", 0) + classes.get("identity", 0) == 0:
        issues.append({"issue": "missing_base_or_identity"})
    return {"ok": not issues, "count": n, "classes": classes, "customer_types": len(ctypes), "issues": issues[:40]}


def cmd_lint_matrix(args):
    d = _read_json_arg(args.input)
    matrix = d.get("keyword_matrix") if isinstance(d, dict) else d
    out = _matrix_check(matrix, _load_json("search_rules.json"))
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)


def cmd_lint_terms(args):
    rules = _load_json("search_rules.json")
    queries = list(args.query or [])
    if args.file:
        queries += [x.strip() for x in Path(args.file).read_text(encoding="utf-8").splitlines() if x.strip()]
    issues = []
    for i, q in enumerate(queries, 1):
        for iss in _lint_one_query(q, rules):
            d = {"index": i, "query": q[:140]}
            d.update(iss)
            issues.append(d)
    emit({"ok": not issues, "checked": len(queries), "issues": issues}, args.pretty)
    if issues:
        sys.exit(1)


CERT_RE = re.compile(r"\b(iso\s*9001|iso\s*13485|iatf\s*16949|as\s*9100|as9100|nadcap|ndcap|iso\s*14001|haf\s*601)\b", re.I)
PLACEHOLDER_RE = re.compile(r"\{\{[^{}]+\}\}|\{[A-Za-z_][A-Za-z0-9_]*\}|\[(?:name|first|last|company|sender_name|first_name)\]", re.I)


def _word_count(text):
    if re.search(r"[\u4e00-\u9fff]", text or ""):
        cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
        other = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", text))
        return cjk + other
    return len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", text or "", re.UNICODE))


def _opt_out_ok(text):
    low = (text or "").lower()
    pats = [r"unsubscribe", r"opt[- ]out", r"not interested", r"isn'?t relevant", r"is not relevant", r"reply\s+[\"']?no",
            r"nicht relevant", r"kein interesse", r"abbestellen", r"pas intéressé", r"désabonner",
            r"no le interesa", r"no está interesado", r"cancelar suscripción", r"غير مهتم", r"إلغاء"]
    return any(re.search(p, low) for p in pats)


def _body_redline_issues(text, scope):
    issues, low = [], (text or "").lower()
    for p in ["dear sir", "dear madam", "to whom it may concern", "leading manufacturer", "world-class",
              "world class", "high quality", "best price", "precision cnc machining services", "best cnc manufacturer"]:
        if p in low:
            issues.append({"issue": "banned_phrase", "phrase": p, "scope": scope})
    for t in sorted(set(m.group(0).strip().lower() for m in CERT_RE.finditer(text or ""))):
        issues.append({"issue": "unverified_certification_claim", "term": t, "scope": scope})
    if "0.005" in low:
        over_pat = re.search(r"(guarantee[ds]?|holding)\s+(?:to\s+|within\s+)?±?\s*0\.005|±\s*0\.005\s*mm[^.\n]{0,25}(guarantee|guaranteed)", low)
        if over_pat or "positioning accuracy" not in low:
            issues.append({"issue": "tolerance_overclaim", "scope": scope})
    if re.search(r"ra\s*0\.4", low) and not ("small" in low and "turn" in low):
        issues.append({"issue": "roughness_overclaim", "scope": scope})
    if PLACEHOLDER_RE.search(text or ""):
        issues.append({"issue": "unfilled_placeholder", "scope": scope})
    if "<" in (text or "") and re.search(r"<[a-z/][^>]*>", text or "", re.I):
        issues.append({"issue": "html_in_body", "scope": scope})
    return issues


def _email_lint(d):
    if not isinstance(d, dict):
        return {"ok": False, "word_count": 0, "issues": [{"issue": "draft_must_be_object"}]}
    body = d.get("body") or ""
    subject = d.get("subject") or ""
    alt = d.get("alt_subjects") or []
    m = re.search(r"(?im)^\s*(best regards|kind regards|regards|sincerely)\s*[,.]?\s*$", body)
    main = body[:m.start()] if m else body
    words = _word_count(main)
    issues = []
    if words > 100:
        issues.append({"issue": "body_too_long", "words": words, "limit": 100})
    if not isinstance(subject, str) or not subject.strip():
        issues.append({"issue": "missing_subject"})
    else:
        if len(subject) > 60:
            issues.append({"issue": "subject_too_long", "length": len(subject), "limit": 60})
        if re.search(r"\bfree\b", subject, re.I) or "!" in subject:
            issues.append({"issue": "subject_spam_trigger"})
        if subject.isupper() and len(subject) > 6:
            issues.append({"issue": "subject_all_caps"})
    clean_alt = [a for a in alt if isinstance(a, str) and a.strip()]
    if len(clean_alt) < 2:
        issues.append({"issue": "need_2_alt_subjects", "found": len(clean_alt)})
    for a in clean_alt[:2]:
        if len(a) > 60:
            issues.append({"issue": "alt_subject_too_long", "value": a[:40]})
        if re.search(r"\bfree\b", a, re.I) or "!" in a or (a.isupper() and len(a) > 6):
            issues.append({"issue": "alt_subject_spam_trigger", "value": a[:40]})
    issues.extend(_body_redline_issues(subject + "\n" + " ".join(clean_alt) + "\n" + main, "main"))
    if not _opt_out_ok(main):
        issues.append({"issue": "no_opt_out_line",
                       "hint": "末尾加一句 'If this isn't relevant, just reply \"no\" and I won't follow up.'"})

    fups = d.get("followups")
    limits = {3: 50, 7: 40, 14: 40}
    if not isinstance(fups, list) or len(fups) != 3:
        issues.append({"issue": "need_3_followups", "found": len(fups) if isinstance(fups, list) else 0})
    else:
        days = [f.get("day") for f in fups if isinstance(f, dict)]
        if sorted(days) != [3, 7, 14]:
            issues.append({"issue": "followup_days_must_be_3_7_14", "found": days})
        for f in fups:
            if not isinstance(f, dict):
                continue
            day, fb = f.get("day"), (f.get("body") or "")
            if not fb.strip():
                issues.append({"issue": "empty_followup", "day": day})
                continue
            wc = _word_count(fb)
            lim = limits.get(day, 50)
            if wc > lim:
                issues.append({"issue": "followup_too_long", "day": day, "words": wc, "limit": lim})
            issues.extend(_body_redline_issues(fb, "followup_%s" % day))
            if not _opt_out_ok(fb):
                issues.append({"issue": "followup_no_opt_out_line", "severity": "warn", "day": day,
                               "hint": "建议加简短退出句，如 Not relevant? Reply \"no\"."})
    hard = [i for i in issues if i.get("severity") != "warn"]
    return {"ok": not hard, "word_count": words, "issues": issues}


def cmd_lint_email(args):
    inputs = getattr(args, "input", None) or ["-"]
    if len(inputs) == 1:
        out = _email_lint(_read_json_arg(inputs[0]))
        emit(out, args.pretty)
        if not out["ok"]:
            sys.exit(1)
        return
    results = []
    for inp in inputs:
        r = _email_lint(_read_json_arg(inp))
        results.append({"file": inp, "ok": r["ok"], "word_count": r["word_count"], "issues": r["issues"]})
    out = {"ok": all(r["ok"] for r in results), "count": len(results),
           "failed": sum(1 for r in results if not r["ok"]), "results": results}
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)


# =====================================================================  CRM constants & helpers
STATUS_ORDER = ["待筛选", "已评估-入围", "已评估-剔除", "已挖联系人", "信待审核", "已发送",
                "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交", "已放弃", "暂停"]
FLOW = ["待筛选", "已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"]
# 非终态活跃状态均可因外部原因进入暂停；退信/换联系人重发使用 reassign-contact（显式新线程迁移并留痕）。
TRANSITIONS = {
    "待筛选": ["已评估-入围", "已评估-剔除", "暂停", "已放弃"],
    "已评估-入围": ["已挖联系人", "暂停", "已放弃"],
    "已评估-剔除": ["已放弃"],
    "已挖联系人": ["信待审核", "暂停", "已放弃"],
    "信待审核": ["已发送", "已挖联系人", "暂停", "已放弃"],
    "已发送": ["跟进1", "已回复", "暂停", "已放弃"],
    "跟进1": ["跟进2", "已回复", "暂停", "已放弃"],
    "跟进2": ["跟进3", "已回复", "暂停", "已放弃"],
    "跟进3": ["已回复", "暂停", "已放弃"],
    "已回复": ["报价中", "暂停", "已放弃"],
    "报价中": ["已成交", "暂停", "已放弃"],
    "暂停": [],  # dynamic: paused_from or 已放弃
    "已成交": [], "已放弃": [],
}
TERMINAL = {"已成交", "已放弃"}
# 与 Excel 模板 opt_lost 7 项严格一致，避免导出触发下拉数据验证错误。
LOST_REASONS = ["邮箱失效", "无回复", "明确拒绝", "无认证资质", "价格不匹配", "同行", "其他"]
DEMAND_EVIDENCE = ["已核实事实", "强采购信号", "采购信号", "潜在匹配"]
ELIGIBLE_EMAIL = ("published_official", "published_business_contact", "third_party_listed")
EMAIL_STATUSES = ELIGIBLE_EMAIL + ("pattern_inferred", "unverified", "not_found", "invalid")
EMAIL_CONF_ZH = {"published_official": "官网公开", "published_business_contact": "商务公开",
                 "third_party_listed": "第三方公开", "pattern_inferred": "推测未验证",
                 "unverified": "未验证", "not_found": "未找到", "invalid": "失效"}
OWNERS = ["liyonggui", "lizhanzheng"]
SOURCE_CHANNELS = ["Google搜索", "Google Maps", "Europages", "ThomasNet", "Kompass", "展会名录", "众筹平台",
                   "海关数据", "LinkedIn", "B2B平台", "行业目录", "转介绍", "App Store"]
SOURCE_ALIAS = {"google": "Google搜索", "google search": "Google搜索", "google_search": "Google搜索",
                "Google": "Google搜索", "google maps": "Google Maps", "linkedin": "LinkedIn",
                "trade_show": "展会名录", "exhibition": "展会名录", "crowdfunding": "众筹平台",
                "directory": "行业目录", "customs": "海关数据", "app_store": "App Store", "linkedin_search": "LinkedIn", "trade_fair_directory": "展会名录"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EVIDENCE_TYPES = ["official_website", "official_doc", "careers_page", "supplier_page", "crowdfunding",
                  "trade_show", "directory", "linkedin", "news", "app_store", "search_snippet", "other"]
EVIDENCE_PAGES = ["about", "products", "applications", "manufacturing", "supplier", "contact", "careers", "other"]


def lead_path():
    return DATA / "leads.jsonl"


def contact_path():
    return DATA / "contacts.jsonl"


def activity_path():
    return DATA / "activities.jsonl"


def campaign_path():
    return DATA / "campaigns.jsonl"


def suppression_path():
    return DATA / "suppression.jsonl"


def dedupe_path():
    return DATA / "dedupe_domains.txt"


def _all_leads():
    return _load_jsonl(lead_path())


def _all_contacts():
    return _load_jsonl(contact_path())


def _all_camps():
    return _load_jsonl(campaign_path())


def _all_acts():
    return _load_jsonl(activity_path())


def norm_domain(d):
    d = (d or "").strip().lower()
    d = re.sub(r"^mailto:", "", d)
    if "@" in d and "://" not in d:
        d = d.split("@", 1)[1]
    d = re.sub(r"^https?://", "", d)
    d = d.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
    if d.startswith("www."):
        d = d[4:]
    return d.rstrip(".")


def _active_suppressions(rows=None):
    rows = _load_jsonl(suppression_path()) if rows is None else rows
    return [r for r in rows if r.get("active", True)]


def _domain_suppressed(dom, sup):
    dom = norm_domain(dom)
    return any(r.get("type") == "domain" and (dom == r.get("value") or dom.endswith("." + r.get("value", ""))) for r in sup)


def _email_suppressed(email, sup):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return False
    dom = email.split("@", 1)[1]
    return any((r.get("type") == "email" and email == str(r.get("value", "")).lower()) or
               (r.get("type") == "domain" and dom == r.get("value")) for r in sup)


def _draft_hash(draft):
    return hashlib.sha256(json.dumps(draft, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:20]


def _historical_domains():
    p = dedupe_path()
    if not p.exists():
        return set()
    out = set()
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if "," in s and s.lower().startswith("domain,"):
            continue
        if "," in s:
            s = s.split(",", 1)[0]
        d = norm_domain(s)
        if d:
            out.add(d)
    return out


def _next_lead_id(existing, date_str):
    prefix = "LEAD-%s-" % date_str.replace("-", "")[:8]
    n = 0
    for r in existing:
        lid = str(r.get("lead_id", ""))
        if lid.startswith(prefix):
            try:
                n = max(n, int(lid.rsplit("-", 1)[1]))
            except Exception:
                pass
    return "%s%03d" % (prefix, n + 1)


def _next_contact_id(existing_for_lead, lead_id):
    n = 0
    for c in existing_for_lead:
        m = re.search(r"-C(\d+)$", str(c.get("contact_id", "")))
        if m:
            n = max(n, int(m.group(1)))
    return "%s-C%d" % (lead_id, n + 1)


def _append_activities_locked(new_items, date_hint=""):
    if not new_items:
        return []
    existing = _all_acts()
    max_seq = {}
    for a in existing:
        aid = str(a.get("activity_id", ""))
        m = re.fullmatch(r"ACT-(\d{8})-(\d+)", aid)
        if m:
            max_seq[m.group(1)] = max(max_seq.get(m.group(1), 0), int(m.group(2)))
    used = {a.get("activity_id") for a in existing}
    for a in new_items:
        ds = str(a.get("activity_date") or date_hint or today_str())[:10].replace("-", "")
        if len(ds) != 8 or not ds.isdigit():
            ds = today_str().replace("-", "")
            a["activity_date"] = today_str()
        n = max_seq.get(ds, 0) + 1
        aid = "ACT-%s-%04d" % (ds, n)
        while aid in used:
            n += 1
            aid = "ACT-%s-%04d" % (ds, n)
        max_seq[ds] = n
        a["activity_id"] = aid
        used.add(aid)
    for a in new_items:
        _assert_schema(a, "activity.v3.schema.json", a.get("lead_id"))
    _write_jsonl(activity_path(), existing + new_items)
    return new_items


def _act(lead, atype, summary, date_str, payload=None, operator="agent", related_id=None):
    a = {"lead_id": lead.get("lead_id"), "campaign_id": lead.get("campaign_id"),
         "activity_type": atype, "activity_date": date_str, "summary": summary, "operator": operator}
    if related_id:
        a["related_id"] = related_id
    if payload is not None:
        a["payload"] = payload
    return a


def _norm_source_channel(v):
    if v in SOURCE_CHANNELS:
        return v
    return SOURCE_ALIAS.get(v, SOURCE_ALIAS.get(str(v or "").lower(), v))


def _normalize_lead_record(rec):
    r = dict(rec)
    r["source_channel"] = _norm_source_channel(r.get("source_channel"))
    bn = r.get("batch_no")
    if bn is not None and (isinstance(bn, bool) or not isinstance(bn, int)):
        if isinstance(bn, str) and bn.strip().isdigit():
            r["batch_no"] = int(bn.strip())
        else:
            r["batch_label"] = str(bn)
            r.pop("batch_no", None)
    for dk in ("created_date", "last_updated"):
        val = str(r.get(dk) or today_str())[:10]
        try:
            dt.date.fromisoformat(val)
            r[dk] = val
        except Exception:
            r[dk] = today_str()
    nd = r.get("next_action_date")
    if not nd:
        r.pop("next_action_date", None)
    else:
        nd_s = str(nd)[:10]
        try:
            dt.date.fromisoformat(nd_s)
            r["next_action_date"] = nd_s
        except Exception:
            r.pop("next_action_date", None)
    if r.get("owner") not in OWNERS:
        r["owner"] = "liyonggui"
    de = r.get("demand_evidence")
    if de is not None and de not in DEMAND_EVIDENCE:
        txt = str(de).strip()
        if txt and not r.get("custom_part_demand_evidence"):
            r["custom_part_demand_evidence"] = txt
        r.pop("demand_evidence", None)
    iso = r.get("iso_requirement")
    cert9 = ("ISO13485", "IATF16949", "AS9100", "HAF601", "ASME/PED", "ISO9001", "无强制认证", "其他认证", "待核实")
    if isinstance(iso, str) and iso.strip():
        matched_c = next((c for c in cert9 if iso.strip().startswith(c)), None)
        if matched_c:
            canon = "其他" if matched_c == "其他认证" else matched_c
            if canon != iso.strip() and not r.get("iso_requirement_note"):
                r["iso_requirement_note"] = iso.strip()
            r["iso_requirement"] = canon
        else:
            r["iso_requirement_note"] = iso.strip()
            r["iso_requirement"] = "待核实"
    elif iso is not None:
        r.pop("iso_requirement", None)
    lr = r.get("lost_reason")
    if lr and lr not in LOST_REASONS:
        legacy_map = {"无需求": "其他", "联系不上": "其他", "价格不合": "价格不匹配"}
        r["lost_reason_detail"] = str(lr)
        r["lost_reason"] = legacy_map.get(lr, "其他")
    ev = []
    for e in r.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        item = dict(e)
        if not item.get("source_url"):
            continue
        item.setdefault("claim", "来源记录")
        if item.get("source_type") not in EVIDENCE_TYPES:
            item["source_type"] = "other"
        if item.get("confidence") not in ("high", "medium", "low"):
            item.pop("confidence", None)
        if "page" in item and item["page"] not in EVIDENCE_PAGES:
            item["raw_page"] = item["page"]
            item["page"] = "other"
        ev.append(item)
    r["evidence"] = ev
    if isinstance(r.get("country_iso2"), str):
        if len(r["country_iso2"]) == 2:
            r["country_iso2"] = r["country_iso2"].upper()
        else:
            r.pop("country_iso2", None)
    return r


def _normalize_contact_record(c):
    r = dict(c)
    st = r.get("email_status")
    if st not in EMAIL_STATUSES:
        st = "unverified"
        r["email_status"] = st
    if not r.get("full_name"):
        r["full_name"] = (r.get("job_title") or "团队/部门") if r.get("job_title") else "团队/部门"
    if not r.get("email") or not str(r.get("email")).strip():
        r.pop("outreach_eligible", None)
        r["outreach_eligible"] = False
    else:
        r["email"] = str(r["email"]).strip().lower()
        r["outreach_eligible"] = bool(st in ELIGIBLE_EMAIL)
    ca = str(r.get("checked_at") or today_str())[:10]
    try:
        dt.date.fromisoformat(ca)
    except Exception:
        ca = today_str()
    r["checked_at"] = ca
    r["is_primary"] = bool(r.get("is_primary"))
    return r


def _is_contact_fresh(c, date_str=None):
    """邮箱核查年龄按真实当前日期计算（允许 --date 补录历史业务日期）。"""
    try:
        d = dt.date.fromisoformat(str(c.get("checked_at") or "")[:10])
        return -1 <= (dt.date.today() - d).days <= 90
    except Exception:
        return False


def _contact_eligible_now(c, date_str, sup):
    return bool(c and c.get("outreach_eligible") and c.get("email_status") in ELIGIBLE_EMAIL and
                c.get("email") and EMAIL_RE.match(str(c.get("email"))) and
                _is_contact_fresh(c, date_str) and not _email_suppressed(c.get("email"), sup))


def _lead_primary(contacts, lead_id):
    cs = [c for c in contacts if c.get("lead_id") == lead_id]
    return next((c for c in cs if c.get("is_primary")), None) or (cs[0] if cs else None)


def _sync_lead_contact(lead, primary):
    if primary:
        lead["contact_name"] = primary.get("full_name")
        lead["contact_title"] = primary.get("job_title")
        lead["contact_email"] = primary.get("email")
        lead["contact_email_status"] = primary.get("email_status")
        lead["contact_source_url"] = primary.get("contact_source_url")


def _next_dates(status, today, lead=None):
    lead = lead or {}
    if status == "待筛选":
        dec = lead.get("decision")
        if dec == "needs_manual_review":
            holds = lead.get("holds") or (["cert_gate"] if lead.get("cert_gate") in HIGH_CERT and "cert_gate" not in (lead.get("user_approved_holds") or []) else [])
            if "cert_gate" in holds:
                return ("确认点前置：确认高认证门槛是否投入（approve-hold cert_gate）", today)
            if "suspected_competitor" in (lead.get("holds") or []) or lead.get("competitor_state") == "suspected":
                return ("人工判定是否同行（主营卖产品还是卖加工）后重评", today)
            return ("人工复核/补证待筛选线索（含维度依据，带官网）", today)
        if dec == "nurture":
            return ("C档人工复核/培育（确认后再进 S4）", today)
        return ("S3 调研评估（七类页面+同行三态）", today)
    if status == "已评估-入围":
        return ("挖联系人（仅A/B档，S4）", today)
    if status == "已挖联系人":
        return ("写首封开发信并 submit-review 出确认卡", today)
    if status == "信待审核":
        return ("确认点②：逐封展示确认卡，用户批准后 approve-email", today)
    anchor = lead.get("thread_first_sent_date") or lead.get("first_email_date") or today
    if status == "已发送":
        return ("跟进1（本轮首封 +3 天）", add_days(anchor, 3))
    if status == "跟进1":
        return ("跟进2（本轮首封 +7 天）", add_days(anchor, 7))
    if status == "跟进2":
        return ("跟进3（本轮首封 +14 天）", add_days(anchor, 14))
    if status == "跟进3":
        return ("宽限期（3天）后仍无回复则转已放弃-无回复", add_days(anchor, 17))
    if status == "已回复":
        return ("整理需求，确认点③报价拍板（decide-quote）", add_days(today, 1))
    if status == "报价中":
        return ("跟进报价结果", add_days(today, 3))
    if status == "暂停":
        return ("暂停到期：确认恢复或继续暂停", lead.get("pause_until") or "") if lead.get("pause_until") else ("", "")
    return ("", "")


def _load_draft_for(lead_id, draft_obj=None, draft_arg=""):
    if isinstance(draft_obj, dict):
        d = dict(draft_obj)
    elif draft_arg == "-":
        d = json.loads(sys.stdin.read())
    elif draft_arg:
        p = Path(draft_arg)
        d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    else:
        p = DATA / "drafts" / (lead_id + ".json")
        d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    if d is not None:
        d = dict(d)
        if d.get("lead_id") and d["lead_id"] != lead_id:
            fail({"error": "draft_lead_mismatch", "lead_id": lead_id, "draft_lead_id": d["lead_id"]})
        d["lead_id"] = lead_id
    return d


def _review_readiness(lead, draft, contacts, sup, date_str):
    issues = []
    website = lead.get("website") or (("https://" + lead["domain"]) if lead.get("domain") else None)
    overview = lead.get("main_business") or lead.get("one_liner")
    if not website:
        issues.append({"issue": "missing_website"})
    if not overview:
        issues.append({"issue": "missing_overview", "hint": "回 S2/S3 补 main_business 或 one_liner"})
    lint = _email_lint(draft) if draft else {"ok": False, "word_count": 0, "issues": [{"issue": "draft_missing"}]}
    if draft:
        if not lint["ok"]:
            issues.append({"issue": "email_lint_failed", "codes": [i.get("issue") for i in lint["issues"] if i.get("severity") != "warn"]})
        if draft.get("draft_status", "needs_review") not in ("needs_review", None):
            issues.append({"issue": "draft_blocked", "draft_status": draft.get("draft_status")})
    if draft and draft.get("contact_id"):
        contact = next((c for c in contacts if c.get("lead_id") == lead.get("lead_id") and c.get("contact_id") == draft["contact_id"]), None)
        if not contact:
            issues.append({"issue": "draft_contact_not_found", "contact_id": draft["contact_id"]})
    else:
        cs = [c for c in contacts if c.get("lead_id") == lead.get("lead_id")]
        contact = _lead_primary(contacts, lead.get("lead_id")) or (cs[0] if cs else None)
        if not contact:
            issues.append({"issue": "no_contact"})
    if contact:
        if not contact.get("email"):
            issues.append({"issue": "contact_email_missing"})
        elif not _contact_eligible_now(contact, date_str, sup):
            reasons = []
            if contact.get("email_status") not in ELIGIBLE_EMAIL or not contact.get("outreach_eligible"):
                reasons.append("email_status_not_eligible:" + str(contact.get("email_status")))
            if not _is_contact_fresh(contact, date_str):
                reasons.append("checked_at_missing_or_older_than_90d")
            if _email_suppressed(contact.get("email"), sup):
                reasons.append("recipient_in_suppression_list")
            issues.append({"issue": "contact_not_outreach_eligible", "reasons": reasons})
    if draft and draft.get("draft_status") in (None, "needs_review") and lint.get("ok") and contact and contact.get("email"):
        body_h = sha256_text(draft.get("body") or "")
        rec_em = contact.get("email", "").lower()
        for a in _all_acts():
            p = a.get("payload") or {}
            if a.get("activity_type") == "status_changed" and p.get("to") == "已发送" and p.get("body_hash") == body_h and str(p.get("recipient", "")).lower() == rec_em:
                try:
                    delta = (dt.date.fromisoformat(date_str[:10]) - dt.date.fromisoformat(a["activity_date"][:10])).days
                    if 0 <= delta <= 30:
                        issues.append({"issue": "same_body_sent_within_30d", "activity_date": a.get("activity_date")})
                        break
                except Exception:
                    pass
    return {"ok": not issues, "issues": issues, "lint": lint, "contact": contact}


def _apply_status_locked(lead, to, date_str, acts, reason="", until="", next_action="", next_date="",
                         force=False, operator="agent", amount=None, draft=None, contacts=None, sup=None, allow_same=False):
    cur = lead.get("status", "待筛选")
    if to not in STATUS_ORDER:
        fail({"error": "unknown_status", "to": to, "allowed": STATUS_ORDER})
    if to == cur and not (allow_same or force):
        if next_action:
            lead["next_action"] = next_action
        if next_date:
            lead["next_action_date"] = next_date
        lead["last_updated"] = date_str
        return {"updated": lead["lead_id"], "from": cur, "to": to, "unchanged": True,
                "next_action": lead.get("next_action"), "next_action_date": lead.get("next_action_date")}
    allowed = [lead.get("paused_from") or "待筛选", "已放弃"] if cur == "暂停" else list(TRANSITIONS.get(cur, []))
    if to not in allowed and not force:
        fail({"error": "illegal_transition", "from": cur, "to": to, "allowed": allowed})
    if force and not reason:
        fail({"error": "force_reason_required", "hint": "--force 必须附 --reason 写入审计流水"})

    contacts = _all_contacts() if contacts is None else contacts
    sup = _active_suppressions() if sup is None else sup
    payload_extra = {"from": cur, "to": to}

    if to == "信待审核":
        d = _load_draft_for(lead["lead_id"], draft_obj=draft, draft_arg=draft if isinstance(draft, str) else "")
        ready = _review_readiness(lead, d, contacts, sup, date_str)
        if not ready["ok"] and not force:
            fail({"error": "review_gate_blocked", "lead_id": lead["lead_id"], "readiness": ready["issues"],
                  "lint": ready["lint"]})
        if d:
            _atomic_write_json(DRAFTS_DIR() / (lead["lead_id"] + ".json"), d)
            lead["active_contact_id"] = ready["contact"]["contact_id"] if ready.get("contact") else d.get("contact_id")
            lead["active_draft_hash"] = _draft_hash(d)
            acts.append(_act(lead, "email_drafted", "开发信草稿已生成并通过提交校验",
                             date_str, {"contact_id": lead.get("active_contact_id"), "draft_hash": lead["active_draft_hash"],
                                        "subject": d.get("subject"), "word_count": ready["lint"].get("word_count")},
                             operator, lead.get("active_contact_id")))
            payload_extra["draft_hash"] = lead["active_draft_hash"]

    elif to == "已发送":
        if cur == "暂停":
            # 从暂停恢复已发送状态：不是新发邮件，只做恢复，不重跑发送门禁/不重置本轮首封日期与跟进排期
            payload_extra["resumed_from_pause"] = True
        else:
            d = draft if isinstance(draft, dict) else _load_draft_for(lead["lead_id"])
            ready = _review_readiness(lead, d, contacts, sup, date_str)
            if not force:
                gate_issues = list(ready["issues"])
                dh = _draft_hash(d) if d else None
                if not d or dh != lead.get("active_draft_hash"):
                    gate_issues.append({"issue": "draft_not_submitted_or_changed_since_review"})
                approved = any(a.get("lead_id") == lead["lead_id"] and a.get("activity_type") == "email_approved" and
                               (a.get("payload") or {}).get("draft_hash") == dh and (a.get("payload") or {}).get("approved", True)
                               for a in _all_acts() + acts)
                if not approved:
                    gate_issues.append({"issue": "confirm2_approval_missing", "hint": "确认点②逐封展示确认卡，用户批准后运行 crm approve-email"})
                if gate_issues:
                    fail({"error": "send_gate_blocked", "lead_id": lead["lead_id"], "issues": gate_issues})
            if d:
                payload_extra.update({"subject": d.get("subject"), "body_hash": sha256_text(d.get("body") or ""),
                                      "recipient": (ready.get("contact") or {}).get("email") or lead.get("contact_email"),
                                      "contact_id": lead.get("active_contact_id")})
            if not lead.get("first_email_date"):
                lead["first_email_date"] = date_str
            lead["thread_first_sent_date"] = date_str
            lead["followup1_date"] = None
            lead["followup2_date"] = None
            lead["followup3_date"] = None

    elif to in ("跟进1", "跟进2", "跟进3"):
        if cur != "暂停":
            lead[{"跟进1": "followup1_date", "跟进2": "followup2_date", "跟进3": "followup3_date"}[to]] = date_str
    elif to == "已回复":
        lead.setdefault("reply_date", date_str)
    elif to == "报价中":
        if amount is not None:
            lead["quote_amount_usd"] = amount
        if lead.get("quote_amount_usd") in (None, "") and not force:
            fail({"error": "quote_decision_required", "lead_id": lead["lead_id"],
                  "hint": "确认点③：先运行 crm decide-quote 或带 --amount 报价金额"})
        lead.setdefault("quote_date", date_str)
    elif to == "已成交":
        if amount is not None:
            lead["order_amount_usd"] = amount
        lead.setdefault("order_date", date_str)

    if to == "已放弃":
        if not reason or reason not in LOST_REASONS:
            fail({"error": "lost_reason_invalid_or_required", "reason": reason, "options": LOST_REASONS})
        lead["lost_reason"] = reason
        payload_extra["lost_reason"] = reason
    old_paused = cur == "暂停"
    saved_na, saved_nd = lead.get("paused_next_action"), lead.get("paused_next_action_date")
    if to == "暂停":
        if not reason:
            fail({"error": "pause_reason_required"})
        lead["paused_from"] = cur if cur != "暂停" else lead.get("paused_from", "待筛选")
        lead["paused_next_action"] = lead.get("next_action") or ""
        lead["paused_next_action_date"] = lead.get("next_action_date") or ""
        lead["pause_reason"] = reason
        lead["pause_until"] = until or ""
        payload_extra.update({"pause_reason": reason, "pause_until": until or ""})

    old = lead.get("status", "待筛选")
    lead["status"] = to
    lead["last_updated"] = date_str
    if old_paused and to != "已放弃":
        lead.pop("pause_reason", None)
        lead.pop("pause_until", None)

    if old_paused and to != "已放弃" and not next_action and not next_date:
        na, nd = saved_na or "", saved_nd or ""
    else:
        na, nd = _next_dates(to, date_str, lead)
    if next_action:
        na = next_action
    if next_date:
        nd = next_date
    if to in TERMINAL or to == "已评估-剔除":
        na, nd = "", ""
    lead["next_action"], lead["next_action_date"] = na, nd
    if force:
        payload_extra["force"] = True
        payload_extra["force_reason"] = reason
    elif reason and to != "暂停":
        payload_extra["reason"] = reason
    acts.append(_act(lead, "status_changed", "%s → %s%s" % (old, to, (" (" + reason + ")") if reason else ""),
                     date_str, payload_extra, operator))
    norm_lead = _normalize_lead_record(lead)
    lead.clear()
    lead.update(norm_lead)
    _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
    return {"updated": lead["lead_id"], "from": old, "to": to, "next_action": na, "next_action_date": nd}


def DRAFTS_DIR():
    return DATA / "drafts"


# =====================================================================  CRM commands
def cmd_crm_dedupe(args):
    with data_lock():
        dom = norm_domain(args.domain)
        if not dom:
            fail({"error": "empty_or_invalid_domain"})
        sup = _active_suppressions()
        if _domain_suppressed(dom, sup):
            emit({"domain": dom, "status": "suppressed", "note": "域名在禁发名单中，禁止开发"})
            return
        for r in _all_leads():
            if norm_domain(r.get("domain") or r.get("website")) == dom:
                emit({"domain": dom, "status": "existing", "lead_id": r.get("lead_id"), "company": r.get("company_name"),
                      "lead_status": r.get("status"), "note": "已在线索库，不重复建档；补充证据用 update-lead"})
                return
        if dom in _historical_domains():
            emit({"domain": dom, "status": "historical", "note": "在历史已开发清单，默认不再开发"})
            return
        emit({"domain": dom, "status": "new", "note": "可建档"})


def _campaign_from_input(d):
    if isinstance(d, dict) and isinstance(d.get("campaign_record"), dict):
        merged = dict(d["campaign_record"])
        for k in ("keyword_matrix", "component_hypotheses", "taxonomy_match", "notes"):
            if k in d and k not in merged:
                merged[k] = d[k]
        return merged
    return d if isinstance(d, dict) else {}


def cmd_crm_add_campaign(args):
    with data_lock():
        d = _campaign_from_input(_read_json_arg(args.input))
        req = ["campaign_id", "product_sold", "region_target", "region_codes", "industry_l1", "scenario_code", "market_path", "keyword_matrix"]
        missing = [k for k in req if d.get(k) in (None, "", [])]
        if missing:
            fail({"error": "missing_required", "fields": missing})
        rules = _load_json("search_rules.json")
        mchk = _matrix_check(d.get("keyword_matrix"), rules)
        if not mchk["ok"]:
            fail({"error": "keyword_matrix_invalid", "matrix_check": mchk})
        rec = dict(d)
        rec.pop("gate1_confirmed", None)
        rec.setdefault("app_code", rec["scenario_code"])
        rec.setdefault("created_date", today_str())
        rec.setdefault("instruction_raw", "%s × %s" % (rec["product_sold"], rec["region_target"]))
        rec.setdefault("keyword_source", "%s + 矩阵自检" % rec["scenario_code"])
        rec.setdefault("target_count", 30)
        rec["status"] = "进行中"
        rec["matrix_self_check"] = now_iso()
        _assert_schema(rec, "campaign_brief.v3.schema.json", rec["campaign_id"])
        camps = [c for c in _all_camps() if c.get("campaign_id") != rec["campaign_id"]]
        camps.append(rec)
        _write_jsonl(campaign_path(), camps)
        emit({"saved": "campaign", "campaign_id": rec["campaign_id"], "status": rec["status"],
              "matrix_self_check": rec["matrix_self_check"],
              "matrix_check": {"ok": True, "count": mchk["count"], "classes": mchk["classes"], "customer_types": mchk["customer_types"]}})


def _add_leads_txn(items, owner_default, allow_historical=False):
    leads, contacts, sup = _all_leads(), _all_contacts(), _active_suppressions()
    camps = {c.get("campaign_id"): c for c in _all_camps()}
    hist = _historical_domains()
    seen_dom_batch = set()
    prepared, mapping, skipped = [], {}, []
    batch_base = list(leads)
    for idx, raw in enumerate(items):
        if not isinstance(raw, dict):
            fail({"error": "lead_item_must_be_object", "index": idx})
        if raw.get("lead_id"):
            fail({"error": "lead_id_is_tool_generated", "index": idx, "hint": "不要在 add-lead 输入里传 lead_id"})
        if raw.get("status") not in (None, "待筛选"):
            fail({"error": "initial_status_must_be_pending", "index": idx, "hint": "新线索只能以 待筛选 入库，状态变更走 crm status"})
        dom = norm_domain(raw.get("domain") or raw.get("website"))
        if not dom:
            fail({"error": "missing_domain", "index": idx})
        if dom in seen_dom_batch:
            skipped.append({"domain": dom, "reason": "duplicate_in_batch"})
            continue
        seen_dom_batch.add(dom)
        if any(norm_domain(r.get("domain") or r.get("website")) == dom for r in leads):
            ex = next(r for r in leads if norm_domain(r.get("domain") or r.get("website")) == dom)
            skipped.append({"domain": dom, "reason": "duplicate_domain", "existing_lead_id": ex.get("lead_id")})
            continue
        if dom in hist:
            skipped.append({"domain": dom, "reason": "historical_duplicate"})
            continue
        if _domain_suppressed(dom, sup):
            skipped.append({"domain": dom, "reason": "domain_suppressed"})
            continue
        cid = raw.get("campaign_id")
        camp = camps.get(cid)
        if camp is None:
            fail({"error": "campaign_not_found", "campaign_id": cid,
                  "hint": "必须先通过 crm add-campaign 自检建档（杜绝伪造 campaign_id 绕过矩阵自检）"})
        if not camp.get("matrix_self_check"):
            fail({"error": "campaign_matrix_not_checked", "campaign_id": cid})
        req = ["campaign_id", "company_name", "country", "source_channel", "query_used", "lead_source_url", "evidence"]
        missing = [k for k in req if raw.get(k) in (None, "", [])]
        if missing:
            fail({"error": "missing_required", "index": idx, "fields": missing})
        rec = dict(raw)
        cd = rec.get("created_date") or today_str()
        try:
            dt.date.fromisoformat(cd)
        except Exception:
            fail({"error": "invalid_created_date", "value": cd})
        rec["domain"] = dom
        rec["lead_id"] = _next_lead_id(batch_base + prepared, cd)
        rec.setdefault("created_date", cd)
        rec["last_updated"] = today_str()
        rec.setdefault("owner", owner_default)
        rec.setdefault("dedup_status", "唯一")
        rec["status"] = "待筛选"
        rec.setdefault("website", "https://" + dom)
        rec.setdefault("scenario_code", camp.get("scenario_code"))
        rec.setdefault("segment_l3", rec.get("scenario_code"))
        rec.setdefault("industry_l1", camp.get("industry_l1"))
        rec.setdefault("market_path", camp.get("market_path"))
        if rec.get("demand_evidence") == "待核实":
            rec.pop("demand_evidence", None)
        rec = _normalize_lead_record(rec)
        if not rec.get("next_action_date"):
            na, nd = _next_dates("待筛选", cd, rec)
            rec["next_action"], rec["next_action_date"] = na, nd
        _assert_schema(rec, "lead_record.v3.schema.json", rec["lead_id"])
        prepared.append(rec)
        mapping[dom] = rec["lead_id"]
    if prepared:
        all_leads = leads + prepared
        _write_jsonl(lead_path(), all_leads)
        act_date = today_str()
        _append_activities_locked([
            {"lead_id": r["lead_id"], "campaign_id": r["campaign_id"], "activity_type": "search", "activity_date": act_date,
             "summary": "S2 候选线索入库（去重后）", "operator": owner_default,
             "payload": {"domain": r["domain"], "query_used": r.get("query_used")}}
            for r in prepared
        ], act_date)
    return prepared, skipped, mapping


def cmd_crm_add_lead(args):
    with data_lock():
        d = _read_json_arg(args.input)
        items = d if isinstance(d, list) else [d]
        if not items:
            emit({"saved": "leads", "count": 0, "items": []})
            return
        prepared, skipped, mapping = _add_leads_txn(items, args.owner, args.allow_historical)
        if isinstance(d, dict):
            if not prepared:
                sk = skipped[0] if skipped else {}
                fail({"error": sk.get("reason", "lead_not_saved"), "detail": sk}, 2)
            r = prepared[0]
            emit({"saved": "lead", "lead_id": r["lead_id"], "domain": r["domain"], "status": r["status"]})
        else:
            emit({"saved": "leads", "count": len(prepared), "skipped": skipped,
                  "items": [{"lead_id": r["lead_id"], "domain": r["domain"], "company_name": r["company_name"], "status": r["status"]} for r in prepared]})


def _merge_lead_patch(lead, patch, allow_protected=False):
    protected = {"lead_id", "domain", "status", "created_date"}
    blocked = [k for k in patch if k in protected]
    if blocked and not allow_protected:
        fail({"error": "protected_fields", "fields": blocked, "hint": "status 走 crm status；lead_id/domain/created_date 不可改"})
    out = dict(lead)
    for k, v in patch.items():
        if k not in protected or allow_protected:
            out[k] = v
    out["last_updated"] = today_str()
    out = _normalize_lead_record(out)
    _assert_schema(out, "lead_record.v3.schema.json", out["lead_id"])
    return out


def cmd_crm_update_lead(args):
    with data_lock():
        patch = _read_json_arg(args.input)
        if not isinstance(patch, dict):
            fail({"error": "patch_must_be_object"})
        leads = _all_leads()
        idx = next((i for i, r in enumerate(leads) if r.get("lead_id") == args.lead_id), None)
        if idx is None:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        updated = _merge_lead_patch(leads[idx], patch, allow_protected=False)
        leads[idx] = updated
        _write_jsonl(lead_path(), leads)
        emit({"updated": updated["lead_id"], "fields": sorted(patch.keys())})


def _apply_eval_items(items, require_email_brief=True):
    leads, acts = _all_leads(), []
    by_id = {r.get("lead_id"): r for r in leads}
    results = []
    # First compute and validate all items so schema/score errors abort before any write.
    plans = []
    for item in items:
        if not isinstance(item, dict) or not item.get("lead_id"):
            fail({"error": "evaluation_missing_lead_id"})
        lid = item["lead_id"]
        lead = by_id.get(lid)
        if lead is None:
            fail({"error": "lead_not_found", "lead_id": lid})
        dims = item.get("dims") or item.get("score_components")
        sc_in = {"lead_id": lid, "dims": dims, "competitor": item.get("competitor", item.get("competitor_state", "not_competitor")),
                 "cert_gate": item.get("cert_gate") or lead.get("iso_requirement") or "待核实",
                 "user_approved_holds": list(set((lead.get("user_approved_holds") or []) + (item.get("user_approved_holds") or [])))}
        for bf in ("no_metal_need", "no_verifiable_product"):
            if item.get(bf) is not None:
                sc_in[bf] = item[bf]
        s = _compute_score(sc_in)
        merged = dict(lead)
        for k, v in item.items():
            if k in ("lead_id", "status", "domain", "dims", "user_approved_holds"):
                continue
            merged[k] = v
        merged["score_components"] = s["score_components"]
        merged["total_score"] = s["total_score"]
        merged["fit_score"] = s["total_score"]
        merged["grade"], merged["tier"], merged["decision"] = s["grade"], s["tier"], s["decision"]
        merged["competitor_state"] = s["competitor_state"]
        merged["competitor_flag"] = (s["competitor_state"] != "not_competitor")
        merged["iso_requirement"] = s["cert_gate"]
        merged["holds"] = s["holds"]
        merged["user_approved_holds"] = sc_in["user_approved_holds"]
        merged["rationale"] = item.get("rationale") or "; ".join(s["reasons"])
        if not merged.get("evidence"):
            fail({"error": "evidence_required_for_scoring", "lead_id": lid})
        if require_email_brief and s["decision"] in ("prioritize", "qualify"):
            eb = merged.get("email_brief") or {}
            need = ["their_product", "part_hypothesis", "buying_context", "yongsheng_proof", "hook", "hook_source_url"]
            miss = [k for k in need if not eb.get(k)]
            if miss:
                fail({"error": "email_brief_incomplete_for_ab", "lead_id": lid, "missing": miss,
                      "hint": "A/B 档进开发前必须有完整 6 字段 email_brief（含 hook_source_url）"})
        merged = _normalize_lead_record(merged)
        plans.append((lead, merged, s))

    for orig, merged, s in plans:
        cur = orig.get("status", "待筛选")
        target = s["recommended_status"]
        # S3 evaluation is applied on 待筛选 (or refreshes a pre-outreach evaluation in place on its decision status).
        if cur not in ("待筛选", target):
            if cur == "已评估-入围" and target == "已评估-入围":
                pass
            else:
                fail({"error": "re_evaluation_status_conflict", "lead_id": orig["lead_id"], "current_status": cur,
                      "recommended_status": target, "hint": "先人工核对当前线索阶段，必要时用 crm status 合法流转后再评估"})
        idx = next(i for i, r in enumerate(leads) if r["lead_id"] == orig["lead_id"])
        m = dict(merged)
        m["status"] = target if cur == "待筛选" else cur
        m["last_updated"] = today_str()
        if m["status"] == "待筛选":
            na, nd = _next_dates("待筛选", today_str(), m)
            m["next_action"], m["next_action_date"] = na, nd
        elif m["status"] == "已评估-入围":
            na, nd = _next_dates("已评估-入围", today_str(), m)
            m["next_action"], m["next_action_date"] = na, nd
        else:
            m["next_action"], m["next_action_date"] = "", None
        _assert_schema(m, "lead_record.v3.schema.json", m["lead_id"])
        leads[idx] = m
        acts.append(_act(m, "evaluate", "S3 评估：grade=%s decision=%s status=%s" % (s["grade"], s["decision"], m["status"]),
                         today_str(), {"grade": s["grade"], "total_score": s["total_score"], "decision": s["decision"], "status": m["status"]}))
        row = {k: m.get(k) for k in ("lead_id", "grade", "tier", "total_score", "decision", "status", "next_action", "next_action_date")}
        row["flags"] = s["flags"]
        results.append(row)
    _write_jsonl(lead_path(), leads)
    _append_activities_locked(acts, today_str())
    return results


def cmd_crm_apply_evaluations(args):
    with data_lock():
        d = _read_json_arg(args.input)
        items = d if isinstance(d, list) else [d]
        res = _apply_eval_items(items)
        emit({"evaluated": len(res), "results": res} if isinstance(d, list) else res[0])


def cmd_crm_approve_hold(args):
    with data_lock():
        if args.kind != "cert_gate":
            fail({"error": "unsupported_hold_kind", "hint": "目前可批准 cert_gate；疑似同行请核实主营后用 apply-evaluations 重评"})
        leads = _all_leads()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        sc = lead.get("score_components") or {}
        comp = lead.get("competitor_state") or ("competitor" if lead.get("competitor_flag") and lead.get("account_segment") == "competitor" else "not_competitor")
        item = {"lead_id": lead["lead_id"], "dims": sc, "competitor": comp,
                "cert_gate": lead.get("iso_requirement") or lead.get("cert_gate") or "待核实",
                "user_approved_holds": ["cert_gate"], "rationale": lead.get("rationale")}
        # approve_hold 内部合并 leads，需先把 user_approved_holds 应用到原 lead 后由 apply_eval 合并计算
        lead["user_approved_holds"] = sorted(set((lead.get("user_approved_holds") or []) + ["cert_gate"]))
        item["user_approved_holds"] = lead["user_approved_holds"]
        out = _apply_eval_items([item], require_email_brief=False)
        emit({"approved_hold": "cert_gate", "lead_id": lead["lead_id"], "result": out[0]})


def cmd_crm_add_contact(args):
    with data_lock():
        d = _read_json_arg(args.input)
        items = d if isinstance(d, list) else [d]
        if not items:
            emit({"saved": "contacts", "count": 0, "items": []})
            return
        contacts = _all_contacts()
        leads = _all_leads()
        sup = _active_suppressions()
        changed_lead_ids = set()
        results, merged_ids, new_objs = [], set(), []

        # Validate lead references and required fields first.
        for i, raw in enumerate(items):
            if not isinstance(raw, dict):
                fail({"error": "contact_item_must_be_object", "index": i})
            lid = raw.get("lead_id")
            lead = next((r for r in leads if r.get("lead_id") == lid), None)
            if not lead:
                fail({"error": "lead_not_found", "lead_id": lid})
            if not raw.get("contact_source_url"):
                fail({"error": "missing_required", "fields": ["contact_source_url"], "index": i})
            if not (raw.get("full_name") or raw.get("name") or raw.get("email")):
                fail({"error": "missing_required", "fields": ["full_name/email"], "index": i})
            em = (raw.get("email") or "").strip().lower()
            if em and not EMAIL_RE.match(em):
                fail({"error": "invalid_email_format", "email": em})

        for raw in items:
            lid = raw["lead_id"]
            rec = dict(raw)
            rec.pop("contact_id", None)
            rec["campaign_id"] = next(l for l in leads if l["lead_id"] == lid).get("campaign_id")
            em = (rec.get("email") or "").strip().lower()
            link = (rec.get("linkedin_profile_url") or "").strip().lower()
            existing = [c for c in contacts if c.get("lead_id") == lid]
            dup = None
            if em:
                dup = next((c for c in existing if str(c.get("email") or "").lower() == em), None)
            if dup is None and link:
                dup = next((c for c in existing if str(c.get("linkedin_profile_url") or "").strip().lower() == link), None)
            if dup:
                for k, v in rec.items():
                    if v not in (None, ""):
                        dup[k] = v
                target = _normalize_contact_record(dup)
                others = [c for c in contacts if c.get("lead_id") == lid and c.get("contact_id") != dup.get("contact_id")]
                explicit_primary = raw.get("is_primary") is True
                target["is_primary"] = True if explicit_primary else bool(dup.get("is_primary") or not others)
                merged = True
            else:
                rec["contact_id"] = _next_contact_id(existing, lid)
                target = _normalize_contact_record(rec)
                others = [c for c in contacts if c.get("lead_id") == lid]
                target["is_primary"] = bool(raw.get("is_primary") is True or not others)
                merged = False
            if target["is_primary"]:
                for c in contacts:
                    if c.get("lead_id") == lid and c.get("contact_id") != target.get("contact_id"):
                        c["is_primary"] = False
            if dup:
                dup.clear()
                dup.update(target)
            else:
                contacts.append(target)
                new_objs.append(target)
            changed_lead_ids.add(lid)
            results.append({"contact_id": target["contact_id"], "lead_id": lid,
                            "outreach_eligible": target["outreach_eligible"], "is_primary": target["is_primary"],
                            "merged": merged})

        acts = []
        for lid in changed_lead_ids:
            lead = next(l for l in leads if l.get("lead_id") == lid)
            cs = [c for c in contacts if c.get("lead_id") == lid]
            prim = next((c for c in cs if c.get("is_primary")), None) or (cs[0] if cs else None)
            _sync_lead_contact(lead, prim)
            lead["last_updated"] = today_str()
            if (lead.get("status") == "已评估-入围" and lead.get("grade") in ("A", "B")
                    and prim and _contact_eligible_now(prim, today_str(), sup)):
                _apply_status_locked(lead, "已挖联系人", today_str(), acts, contacts=contacts, sup=sup)
            norm_lead = _normalize_lead_record(lead)
            lead.clear()
            lead.update(norm_lead)
            _assert_schema(lead, "lead_record.v3.schema.json", lid)
        for c in contacts:
            if c.get("contact_id") in {r["contact_id"] for r in results}:
                _assert_schema(c, "contact.v3.schema.json", c["contact_id"])
        _write_jsonl(contact_path(), contacts)
        _write_jsonl(lead_path(), leads)
        if new_objs:
            _append_activities_locked(acts, today_str())
        elif acts:
            _append_activities_locked(acts, today_str())
        if isinstance(d, dict):
            emit(results[0])
        else:
            emit({"saved": "contacts", "count": len(results), "items": results})


def cmd_crm_update_contact(args):
    with data_lock():
        patch = _read_json_arg(args.input)
        if not isinstance(patch, dict):
            fail({"error": "patch_must_be_object"})
        contacts, leads = _all_contacts(), _all_leads()
        c = next((x for x in contacts if x.get("contact_id") == args.contact_id), None)
        if not c:
            fail({"error": "contact_not_found", "contact_id": args.contact_id})
        for k in ("contact_id", "lead_id"):
            if k in patch:
                fail({"error": "protected_fields", "fields": [k]})
        em = patch.get("email")
        if em and not EMAIL_RE.match(str(em)):
            fail({"error": "invalid_email_format", "email": em})
        merged = _normalize_contact_record({**c, **patch})
        if merged["is_primary"]:
            for o in contacts:
                if o.get("lead_id") == merged["lead_id"] and o.get("contact_id") != merged["contact_id"]:
                    o["is_primary"] = False
        else:
            others = [o for o in contacts if o.get("lead_id") == merged["lead_id"] and o.get("contact_id") != merged["contact_id"]]
            if c.get("is_primary") and not any(o.get("is_primary") for o in others) and others:
                others[0]["is_primary"] = True
        for i, o in enumerate(contacts):
            if o["contact_id"] == merged["contact_id"]:
                contacts[i] = merged
        for o in contacts:
            if o.get("lead_id") == merged["lead_id"]:
                _assert_schema(o, "contact.v3.schema.json", o["contact_id"])
        lead = next(l for l in leads if l.get("lead_id") == merged["lead_id"])
        cs = [o for o in contacts if o.get("lead_id") == merged["lead_id"]]
        prim = next((o for o in cs if o.get("is_primary")), None)
        _sync_lead_contact(lead, prim)
        lead["last_updated"] = today_str()
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(contact_path(), contacts)
        _write_jsonl(lead_path(), leads)
        _append_activities_locked([_act(lead, "note", "更新联系人 %s" % merged["contact_id"], today_str(),
                                       {"event": "contact_updated", "contact_id": merged["contact_id"], "fields": sorted(patch.keys())})], today_str())
        emit({"updated": merged["contact_id"], "lead_id": merged["lead_id"], "is_primary": merged["is_primary"],
              "outreach_eligible": merged["outreach_eligible"], "email_status": merged["email_status"]})


def cmd_crm_status(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        date_str = args.date or today_str()
        try:
            dt.date.fromisoformat(date_str)
        except Exception:
            fail({"error": "invalid_date", "value": date_str})
        draft_obj = _load_draft_for(lead["lead_id"], draft_arg=args.draft) if args.draft else None
        out = _apply_status_locked(lead, args.to, date_str, acts, reason=args.reason, until=args.until,
                                   next_action=args.next_action, next_date=args.next_date, force=args.force,
                                   operator=args.operator, amount=args.amount, draft=draft_obj,
                                   contacts=contacts, sup=_active_suppressions())
        _write_jsonl(lead_path(), leads)
        _append_activities_locked(acts, date_str)
        emit(out)


def cmd_crm_reassign_contact(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        sup = _active_suppressions()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        if not args.reason:
            fail({"error": "reason_required", "hint": "换联系人/开新线程必须记录原因（如 邮箱退信 / 原联系人离职）"})
        cs = [c for c in contacts if c.get("lead_id") == lead["lead_id"]]
        if args.contact_id:
            target = next((c for c in cs if c.get("contact_id") == args.contact_id), None)
            if not target:
                fail({"error": "contact_not_found_for_lead", "contact_id": args.contact_id})
        else:
            cur_prim = _lead_primary(contacts, lead["lead_id"])
            cands = sorted(cs, key=lambda c: (0 if (c.get("buying_role") in ("decision_maker", "procurement", "sourcing")) else 1,
                                            0 if c.get("outreach_eligible") else 1))
            target = next((c for c in cands if _contact_eligible_now(c, today_str(), sup) and c is not cur_prim), None)
        if not target or not _contact_eligible_now(target, today_str(), sup):
            fail({"error": "no_eligible_replacement_contact", "lead_id": lead["lead_id"]})
        old_prim = _lead_primary(contacts, lead["lead_id"])
        old_status = lead.get("status")
        for c in cs:
            c["is_primary"] = (c.get("contact_id") == target.get("contact_id"))
        target["outreach_eligible"] = True
        _sync_lead_contact(lead, target)
        lead["active_contact_id"] = target["contact_id"]
        lead["status"] = "已挖联系人"
        lead["last_updated"] = today_str()
        na, nd = _next_dates("已挖联系人", today_str(), lead)
        lead["next_action"], lead["next_action_date"] = na, nd
        lead["notes"] = ((lead.get("notes") or "") + ("\n" if lead.get("notes") else "") + "换联系人(%s): %s" % (today_str(), args.reason)).strip()
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _assert_schema(target, "contact.v3.schema.json", target["contact_id"])
        for c in cs:
            _assert_schema(c, "contact.v3.schema.json", c["contact_id"])
        _write_jsonl(contact_path(), contacts)
        _write_jsonl(lead_path(), leads)
        _append_activities_locked([_act(lead, "status_changed", "换联系人开新线程：%s → 已挖联系人 (%s)" % (old_status, args.reason),
                                       today_str(), {"from": old_status, "to": "已挖联系人", "reason": args.reason,
                                                     "from_contact_id": (old_prim or {}).get("contact_id"),
                                                     "to_contact_id": target["contact_id"], "new_thread": True})], today_str())
        emit({"lead_id": lead["lead_id"], "from": old_status, "to": "已挖联系人",
              "contact_id": target["contact_id"], "email": target.get("email")})


def _build_review_card(lead, draft, contacts, camp, ready):
    cs = [c for c in contacts if c.get("lead_id") == lead.get("lead_id")]
    contact = ready.get("contact")
    if not contact:
        contact = next((c for c in cs if c.get("is_primary")), None) or (cs[0] if cs else None)
    cblk = None
    if contact:
        st = contact.get("email_status")
        age = None
        try:
            age = (dt.date.today() - dt.date.fromisoformat(str(contact.get("checked_at"))[:10])).days
        except Exception:
            pass
        cblk = {"contact_id": contact.get("contact_id"), "name": contact.get("full_name"),
                "title": contact.get("job_title"), "email": contact.get("email"), "email_status": st,
                "confidence": EMAIL_CONF_ZH.get(st), "outreach_eligible": contact.get("outreach_eligible"),
                "checked_at": contact.get("checked_at"), "checked_age_days": age,
                "email_source_url": contact.get("email_source_url"),
                "contact_source_url": contact.get("contact_source_url"),
                "linkedin_profile_url": contact.get("linkedin_profile_url"),
                "phone": contact.get("phone"), "whatsapp": contact.get("whatsapp")}
    eb = lead.get("email_brief") or {}
    opps = []
    for o in (lead.get("component_opportunities") or [])[:3]:
        if isinstance(o, dict):
            opps.append({"component": o.get("component_name") or o.get("component"), "fit": o.get("fit_level")})
        elif o:
            opps.append(o)
    ev = [{"claim": e.get("claim"), "source_url": e.get("source_url")}
          for e in (lead.get("evidence") or [])[:3] if isinstance(e, dict)]
    dblk = None
    if draft:
        dblk = {k: draft.get(k) for k in ("lead_id", "contact_id", "language", "subject", "alt_subjects", "body", "followups", "draft_status")}
    return {
        "lead_id": lead.get("lead_id"), "campaign_id": lead.get("campaign_id"), "status": lead.get("status"),
        "company": {
            "name": lead.get("company_name"),
            "website": lead.get("website") or (("https://" + lead["domain"]) if lead.get("domain") else None),
            "country": lead.get("country"),
            "overview": lead.get("main_business") or lead.get("one_liner") or None,
            "customer_type": " / ".join(x for x in [lead.get("upstream_role"), lead.get("account_segment")] if x) or lead.get("customer_type_guess"),
            "source": {"channel": lead.get("source_channel"), "query": lead.get("query_used"), "url": lead.get("lead_source_url")},
        },
        "scenario": {"code": lead.get("scenario_code") or lead.get("segment_l3") or (camp or {}).get("scenario_code"),
                     "market_path": lead.get("market_path") or (camp or {}).get("market_path"),
                     "search_language": (camp or {}).get("search_language")},
        "evaluation": {
            "grade": lead.get("grade"), "total_score": lead.get("total_score"), "tier": lead.get("tier"),
            "decision": lead.get("decision"), "pages_checked": lead.get("pages_checked"),
            "their_product": eb.get("their_product"), "part_hypothesis": eb.get("part_hypothesis"),
            "buying_context": eb.get("buying_context"), "yongsheng_proof": eb.get("yongsheng_proof"),
            "hook": lead.get("hook") or eb.get("hook"),
            "hook_source_url": lead.get("hook_source_url") or eb.get("hook_source_url"),
            "opportunities": opps, "evidence": ev, "why": lead.get("rationale"),
        },
        "contact": cblk or {"name": lead.get("contact_name"), "email": lead.get("contact_email"), "outreach_eligible": False},
        "draft": dblk, "lint": ready.get("lint"), "readiness": {"ok": ready["ok"], "issues": ready["issues"]},
    }


def _card_for_lead(lead, draft, contacts, camps=None, sup=None, date_str=None):
    camps = camps if camps is not None else _all_camps()
    camp = next((c for c in camps if c.get("campaign_id") == lead.get("campaign_id")), None)
    ready = _review_readiness(lead, draft, contacts, sup if sup is not None else _active_suppressions(), date_str or today_str())
    return _build_review_card(lead, draft, contacts, camp, ready)


CONFIRM_LINE = "请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。"


def _cv(x):
    if x is None or x == "" or x == [] or x == {}:
        return "—"
    if isinstance(x, bool):
        return "是" if x else "否"
    return str(x)


def _render_card_md(card):
    """把确认卡 JSON 渲染为固定五段 Markdown 文本（与技能 §确认点② 口径一致）。"""
    co = card.get("company") or {}
    sc = card.get("scenario") or {}
    ev = card.get("evaluation") or {}
    ct = card.get("contact") or {}
    dr = card.get("draft") or {}
    ln = card.get("lint") or {}
    src = co.get("source") or {}
    out = []
    out.append("#### 【%s】%s｜%s｜%s档 %s分｜%s" % (
        _cv(card.get("lead_id")), _cv(co.get("name")), _cv(co.get("country")),
        _cv(ev.get("grade")), _cv(ev.get("total_score")), _cv(card.get("status"))))
    out.append("**① 公司**：%s｜官网 %s｜%s｜概况：%s｜客户类型：%s｜来源：%s｜搜索词：`%s`｜首见链接：%s｜场景：%s%s" % (
        _cv(co.get("name")), _cv(co.get("website")), _cv(co.get("country")), _cv(co.get("overview")),
        _cv(co.get("customer_type")), _cv(src.get("channel")), _cv(src.get("query")), _cv(src.get("url")),
        _cv(sc.get("code")), ("｜" + str(sc.get("market_path"))) if sc.get("market_path") else ""))
    opps = "；".join("%s(%s)" % (_cv(o.get("component")), _cv(o.get("fit")))
                     for o in (ev.get("opportunities") or []) if isinstance(o, dict))
    evs = "；".join("[%s](%s)" % (_cv(e.get("claim")), _cv(e.get("source_url")))
                    for e in (ev.get("evidence") or []) if isinstance(e, dict))
    out.append("**② 评估**：%s档 / %s分 / %s｜their_product：%s｜part_hypothesis：%s｜buying_context：%s｜yongsheng_proof：%s｜hook：%s（%s）｜零件机会：%s｜证据：%s" % (
        _cv(ev.get("grade")), _cv(ev.get("total_score")), _cv(ev.get("decision")),
        _cv(ev.get("their_product")), _cv(ev.get("part_hypothesis")), _cv(ev.get("buying_context")),
        _cv(ev.get("yongsheng_proof")), _cv(ev.get("hook")), _cv(ev.get("hook_source_url")),
        opps or "—", evs or "—"))
    c3 = "**③ 联系人**：%s｜%s｜%s｜%s（%s）｜checked_at：%s｜联系人来源：%s｜邮箱来源：%s" % (
        _cv(ct.get("name")), _cv(ct.get("title")), _cv(ct.get("email")), _cv(ct.get("confidence")),
        _cv(ct.get("email_status")), _cv(ct.get("checked_at")), _cv(ct.get("contact_source_url")),
        _cv(ct.get("email_source_url")))
    extra = []
    if ct.get("phone"):
        extra.append("电话：" + str(ct.get("phone")))
    if ct.get("whatsapp"):
        extra.append("WhatsApp：" + str(ct.get("whatsapp")))
    if ct.get("linkedin_profile_url"):
        extra.append("LinkedIn：" + str(ct.get("linkedin_profile_url")))
    if ct.get("contact_id"):
        extra.append("contact_id：" + str(ct.get("contact_id")))
    if ct.get("outreach_eligible") is not None:
        extra.append("outreach_eligible：" + _cv(ct.get("outreach_eligible")))
    out.append(c3 + ("｜" + "｜".join(extra) if extra else ""))
    alt = dr.get("alt_subjects") or []
    out.append("**④ 邮件**（%s，默认无签名，词数 %s，lint.ok=%s）" % (
        _cv(dr.get("language")), _cv(ln.get("word_count")), _cv(ln.get("ok"))))
    out.append("主标题：%s｜备选1：%s｜备选2：%s" % (
        _cv(dr.get("subject")),
        _cv(alt[0] if len(alt) > 0 else None),
        _cv(alt[1] if len(alt) > 1 else None)))
    out.append("正文：")
    for line in str(dr.get("body") or "").splitlines():
        out.append("> " + line)
    out.append("**⑤ 跟进**：")
    for f in (dr.get("followups") or []):
        if isinstance(f, dict):
            out.append("- Day %s：%s" % (_cv(f.get("day")), _cv(f.get("body"))))
    if card.get("draft_hash"):
        out.append("draft_hash：%s" % card.get("draft_hash"))
    issues = (card.get("readiness") or {}).get("issues") or []
    if issues:
        out.append("readiness.issues：%s" % json.dumps(issues, ensure_ascii=False))
    out.append(CONFIRM_LINE)
    return "\n".join(out)


def cmd_crm_review_card(args):
    with data_lock():
        lead = next((r for r in _all_leads() if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        draft = _load_draft_for(args.lead_id, draft_arg=args.draft)
        card = _card_for_lead(lead, draft, _all_contacts())
    if getattr(args, "markdown", False):
        print(_render_card_md(card))
    else:
        emit(card, args.pretty)


def cmd_crm_review_cards(args):
    cards, missing = [], []
    with data_lock():
        leads = {r.get("lead_id"): r for r in _all_leads()}
        contacts, camps, sup = _all_contacts(), _all_camps(), _active_suppressions()
        for lid in args.lead_ids:
            lead = leads.get(lid)
            if not lead:
                missing.append(lid)
                continue
            cards.append(_card_for_lead(lead, _load_draft_for(lid), contacts, camps, sup))
    if missing:
        fail({"error": "lead_not_found", "lead_ids": missing})
    if getattr(args, "markdown", False):
        print("\n\n".join(_render_card_md(c) for c in cards))
    else:
        emit({"count": len(cards), "cards": cards}, args.pretty)


def cmd_crm_submit_review(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        sup = _active_suppressions()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        if lead.get("status") not in ("已挖联系人", "信待审核"):
            fail({"error": "submit_review_status_invalid", "current_status": lead.get("status"),
                  "allowed": ["已挖联系人", "信待审核"], "hint": "草稿入库审核需处于 已挖联系人/信待审核；换联系人用 reassign-contact"})
        draft = _load_draft_for(args.lead_id, draft_arg=args.draft)
        if not draft:
            fail({"error": "draft_missing", "lead_id": args.lead_id})
        draft.setdefault("draft_status", "needs_review")
        ready = _review_readiness(lead, draft, contacts, sup, today_str())
        if not ready["ok"]:
            fail({"error": "review_gate_blocked", "lead_id": args.lead_id, "readiness": ready["issues"], "lint": ready["lint"]})
        _atomic_write_json(DRAFTS_DIR() / (lead["lead_id"] + ".json"), draft)
        dh = _draft_hash(draft)
        lead["active_contact_id"] = ready["contact"]["contact_id"]
        lead["active_draft_hash"] = dh
        lead["last_updated"] = today_str()
        lead.pop("task_override", None)
        if lead.get("status") == "已挖联系人":
            _apply_status_locked(lead, "信待审核", today_str(), acts, draft=draft, contacts=contacts, sup=sup)
        else:
            na, nd = _next_dates("信待审核", today_str(), lead)
            lead["next_action"], lead["next_action_date"] = na, nd
            acts.append(_act(lead, "email_drafted", "确认点②草稿更新（重新审核）", today_str(),
                             {"contact_id": lead["active_contact_id"], "draft_hash": dh,
                              "subject": draft.get("subject"), "word_count": ready["lint"].get("word_count")},
                             "agent", lead["active_contact_id"]))
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(lead_path(), leads)
        _append_activities_locked(acts, today_str())
        card = _card_for_lead(lead, draft, contacts, sup=sup)
        card["draft_hash"] = dh
    if getattr(args, "markdown", False):
        print(_render_card_md(card))
    else:
        emit(card, args.pretty)


def cmd_crm_approve_email(args):
    with data_lock():
        leads, contacts = _all_leads(), _all_contacts()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        if lead.get("status") != "信待审核":
            fail({"error": "approve_email_status_invalid", "status": lead.get("status"), "expected": "信待审核"})
        draft = _load_draft_for(lead["lead_id"])
        if not draft:
            fail({"error": "draft_missing", "lead_id": lead["lead_id"]})
        dh = _draft_hash(draft)
        ready = _review_readiness(lead, draft, contacts, _active_suppressions(), today_str())
        if not ready["ok"] or dh != lead.get("active_draft_hash"):
            fail({"error": "approve_email_precondition_failed",
                  "readiness": ready["issues"], "draft_hash_matches": dh == lead.get("active_draft_hash")})
        _append_activities_locked([
            _act(lead, "email_approved", "确认点②：用户逐封批准开发信（发送仍由用户手动完成）", today_str(),
                 {"approved": True, "draft_hash": dh, "contact_id": lead["active_contact_id"],
                  "recipient": ready["contact"]["email"], "subject": draft.get("subject")},
                 args.operator or "user", lead["active_contact_id"])
        ], today_str())
        emit({"approved": True, "lead_id": lead["lead_id"], "draft_hash": dh, "contact_id": lead["active_contact_id"],
              "recipient": ready["contact"]["email"],
              "next_step": "请用户在邮箱客户端手动发送；确认发出后运行 crm status %s --to 已发送" % lead["lead_id"]})


def cmd_crm_decide_quote(args):
    with data_lock():
        payload = _read_json_arg(args.input)
        if not isinstance(payload, dict):
            fail({"error": "quote_input_must_be_object"})
        amt = payload.get("quote_amount_usd", payload.get("amount"))
        if isinstance(amt, bool) or not isinstance(amt, (int, float)) or amt <= 0:
            fail({"error": "quote_amount_required", "hint": "确认点③需用户提供正的 quote_amount_usd"})
        leads, acts = _all_leads(), []
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        lead["quote_amount_usd"] = float(amt) if isinstance(amt, float) and not amt.is_integer() else int(amt)
        for k in ("currency", "payment_terms", "moq", "delivery_terms", "quote_note"):
            if payload.get(k) is not None:
                lead[k] = payload[k]
        lead["quote_date"] = args.date or today_str()
        lead["last_updated"] = lead["quote_date"]
        if lead.get("status") == "已回复" and not args.record_only:
            out = _apply_status_locked(lead, "报价中", lead["quote_date"], acts, contacts=_all_contacts(), sup=_active_suppressions())
        else:
            out = {"status": lead.get("status"), "record_only": True}
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(lead_path(), leads)
        new_acts = [_act(lead, "quoted", "确认点③报价拍板：%s USD" % lead["quote_amount_usd"], lead["quote_date"],
                         dict(payload, quote_amount_usd=lead["quote_amount_usd"]), "user")] + acts
        _append_activities_locked(new_acts, lead["quote_date"])
        emit({"lead_id": lead["lead_id"], "quote_amount_usd": lead["quote_amount_usd"], "quote_date": lead["quote_date"],
              "status": lead.get("status"), "transition": out})


def _add_suppression_locked(value, reason, kind="auto", source_lead_id=None):
    value = (value or "").strip().lower()
    if kind == "auto":
        kind = "email" if "@" in value else "domain"
    value = norm_domain(value) if kind == "domain" else value
    if kind not in ("email", "domain") or not value:
        fail({"error": "invalid_suppression_value", "value": value})
    rows = _load_jsonl(suppression_path())
    for r in rows:
        if r.get("active", True) and r.get("type") == kind and r.get("value") == value:
            return r, False
    rec = {"suppression_id": "SUP-" + uuid.uuid4().hex[:10], "type": kind, "value": value,
           "reason": reason or "unspecified", "source_lead_id": source_lead_id,
           "created_at": now_iso(), "active": True}
    rows.append(rec)
    _write_jsonl(suppression_path(), rows)
    return rec, True


def cmd_crm_suppress(args):
    with data_lock():
        rec, created = _add_suppression_locked(args.value, args.reason, args.kind)
        emit({"suppressed": True, "created": created, "record": rec})


def cmd_crm_unsuppress(args):
    with data_lock():
        value = args.value.strip().lower()
        rows = _load_jsonl(suppression_path())
        n = 0
        for r in rows:
            if r.get("active", True) and (str(r.get("value", "")).lower() == value or norm_domain(value) == r.get("value")):
                r["active"] = False
                r["deactivated_at"] = now_iso()
                r["deactivated_reason"] = args.reason or "manual"
                n += 1
        if n:
            _write_jsonl(suppression_path(), rows)
        emit({"unsuppressed": n, "value": value})


def cmd_crm_suppressions(args):
    with data_lock():
        rows = _load_jsonl(suppression_path())
        if not args.all:
            rows = [r for r in rows if r.get("active", True)]
        emit({"count": len(rows), "items": rows})


def cmd_crm_log_reply(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        sup = _active_suppressions()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        t = (args.type or "").strip().lower()
        date_str = args.date or today_str()
        prim = next((c for c in contacts if c.get("contact_id") == args.contact_id and c.get("lead_id") == lead["lead_id"]), None) if args.contact_id else _lead_primary(contacts, lead["lead_id"])
        recip = (args.email or (prim or {}).get("email") or lead.get("contact_email") or "").strip().lower()

        if t in ("auto", "自动回复"):
            lead["last_updated"] = date_str
            _write_jsonl(lead_path(), leads)
            _append_activities_locked([_act(lead, "replied", "收到自动回复（不中断跟进序列）：" + (args.summary or ""), date_str,
                                           {"reply_type": "自动回复", "auto_reply": True, "email": recip}, args.operator, (prim or {}).get("contact_id"))], date_str)
            emit({"lead_id": lead["lead_id"], "reply_type": "自动回复", "auto_reply": True, "status": lead["status"]})
            return

        if t in ("bounce", "退信", "bounce_back"):
            old_status = lead.get("status")
            if prim:
                idx_c = next(i for i, c in enumerate(contacts) if c.get("contact_id") == prim["contact_id"])
                c2 = dict(contacts[idx_c])
                c2["email_status"], c2["outreach_eligible"] = "invalid", False
                contacts[idx_c] = c2
                _assert_schema(c2, "contact.v3.schema.json", c2["contact_id"])
            lead["reply_date"] = date_str
            lead["reply_type"] = "无效回复"
            rep_result = None
            try:
                rep_result = _reassign_internal(lead, contacts, None, "邮箱退信自动切换备选联系人", date_str)
            except ReassignUnavailable:
                lead["task_override"] = "邮箱退信且无备选可用邮箱：补挖/验证联系人"
                lead["next_action"] = lead["task_override"]
                lead["next_action_date"] = date_str
            if recip:
                _add_suppression_locked(recip, "bounce", "email", lead["lead_id"])
            _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
            _write_jsonl(contact_path(), contacts)
            _write_jsonl(lead_path(), leads)
            evs = [_act(lead, "replied", "邮件退信（%s）：%s" % (recip, args.summary or ""), date_str,
                        {"bounce": True, "email": recip, "replacement": rep_result}, args.operator)]
            if rep_result and old_status != "已挖联系人":
                evs.append(_act(lead, "status_changed", "退信换联系人新线程：%s → 已挖联系人" % old_status, date_str,
                                {"from": old_status, "to": "已挖联系人", "reason": "邮箱退信", "new_thread": True,
                                 "to_contact_id": rep_result["contact_id"]}, args.operator))
            _append_activities_locked(evs, date_str)
            emit({"lead_id": lead["lead_id"], "bounce": True, "email": recip, "status": lead["status"],
                  "replacement": rep_result, "task_override": lead.get("task_override")})
            return

        mapping = {
            "positive": ("正面询价", "已回复", None), "正面询价": ("正面询价", "已回复", None),
            "info": ("索要更多资料", "已回复", None), "索要更多资料": ("索要更多资料", "已回复", None),
            "no_need": ("暂无需求", "已放弃", "其他"), "暂无需求": ("暂无需求", "已放弃", "其他"),
            "reject": ("婉拒", "已放弃", "明确拒绝"), "negative": ("婉拒", "已放弃", "明确拒绝"), "婉拒": ("婉拒", "已放弃", "明确拒绝"),
            "unsubscribe": ("婉拒", "已放弃", "明确拒绝"), "退订": ("婉拒", "已放弃", "明确拒绝"),
        }
        if t not in mapping:
            fail({"error": "unknown_reply_type", "type": args.type,
                  "options": ["positive/正面询价", "info/索要更多资料", "no_need/暂无需求", "reject/negative/婉拒", "unsubscribe/退订", "bounce/退信", "auto/自动回复"]})
        reply_type, target_status, lost_reason = mapping[t]
        lead["reply_date"] = date_str
        lead["reply_type"] = reply_type
        lead.pop("task_override", None)
        if target_status != lead.get("status"):
            cur_st = lead.get("status", "待筛选")
            need_force = target_status not in TRANSITIONS.get(cur_st, []) and cur_st != "暂停"
            _apply_status_locked(lead, target_status, date_str, acts, reason=(lost_reason if not need_force else "客户回复自动归位（原状态 %s）" % cur_st),
                                 next_action="", contacts=contacts, sup=sup, force=need_force)
        else:
            lead["last_updated"] = date_str
        suppressed_email = False
        if t in ("reject", "negative", "婉拒", "unsubscribe", "退订"):
            if recip:
                _add_suppression_locked(recip, "unsubscribe_or_reject", "email", lead["lead_id"])
                suppressed_email = True
            if args.suppress_domain and lead.get("domain"):
                _add_suppression_locked(lead["domain"], "domain_opt_out", "domain", lead["lead_id"])
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(lead_path(), leads)
        new_acts = [_act(lead, "replied", "客户回复（%s）：%s" % (reply_type, args.summary or ""), date_str,
                         {"reply_type": reply_type, "email": recip, "suppressed": suppressed_email}, args.operator)] + acts
        _append_activities_locked(new_acts, date_str)
        emit({"lead_id": lead["lead_id"], "reply_type": reply_type, "status": lead["status"],
              "suppressed_email": suppressed_email,
              "next_action": lead.get("next_action"), "next_action_date": lead.get("next_action_date")})


def _reassign_internal(lead, contacts, contact_id, reason, date_str):
    sup = _active_suppressions()
    cs = [c for c in contacts if c.get("lead_id") == lead["lead_id"]]
    if contact_id:
        target = next((c for c in cs if c.get("contact_id") == contact_id), None)
    else:
        old_prim = _lead_primary(contacts, lead["lead_id"])
        cands = sorted(cs, key=lambda c: (0 if c.get("buying_role") in ("decision_maker", "procurement", "sourcing") else 1))
        target = next((c for c in cands if _contact_eligible_now(c, date_str, sup) and c.get("contact_id") != (old_prim or {}).get("contact_id")), None)
    if not target or not _contact_eligible_now(target, date_str, sup):
        raise ReassignUnavailable()
    for c in cs:
        c["is_primary"] = (c.get("contact_id") == target.get("contact_id"))
    _sync_lead_contact(lead, target)
    lead["active_contact_id"] = target["contact_id"]
    lead["status"] = "已挖联系人"
    lead.pop("task_override", None)
    lead["next_action"], lead["next_action_date"] = _next_dates("已挖联系人", date_str, lead)
    return {"contact_id": target["contact_id"], "email": target.get("email")}


class ReassignUnavailable(Exception):
    pass


def cmd_crm_log_event(args):
    """记录非状态类业务事件（搜索/写信/回复备注等），禁止手工追加 activities.jsonl。"""
    with data_lock():
        d = _read_json_arg(args.input)
        if not isinstance(d, dict):
            fail({"error": "event_must_be_object"})
        lead = next((r for r in _all_leads() if r.get("lead_id") == d.get("lead_id")), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": d.get("lead_id")})
        rec = dict(d)
        rec.pop("activity_id", None)
        rec["campaign_id"] = rec.get("campaign_id") or lead.get("campaign_id")
        rec.setdefault("activity_date", today_str())
        rec.setdefault("summary", rec.get("activity_type", "note"))
        rec.setdefault("operator", "agent")
        rec.setdefault("activity_type", "note")
        if rec["activity_type"] not in _schema("activity.v3.schema.json")["properties"]["activity_type"]["enum"]:
            rec["payload"] = dict(rec.get("payload") or {}, original_type=rec["activity_type"])
            rec["activity_type"] = "note"
        saved = _append_activities_locked([rec], rec["activity_date"])[0]
        emit({"logged": True, "activity_id": saved["activity_id"], "activity_type": saved["activity_type"]})


def cmd_crm_import_historical(args):
    with data_lock():
        p = Path(args.file)
        if not p.exists():
            fail({"error": "file_not_found", "file": str(p)})
        doms = []
        if p.suffix.lower() == ".csv":
            with open(p, encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    val = row.get("domain") or next(iter(row.values()), "")
                    d = norm_domain(val or "")
                    if d:
                        doms.append(d)
        else:
            for line in p.read_text(encoding="utf-8-sig").splitlines():
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if s.lower().startswith("domain,"):
                    continue
                if "," in s:
                    s = s.split(",", 1)[0]
                d = norm_domain(s)
                if d:
                    doms.append(d)
        existing_lines = dedupe_path().read_text(encoding="utf-8").splitlines() if dedupe_path().exists() else []
        keep = [l for l in existing_lines if l.strip()]
        have = _historical_domains()
        added = []
        for d in doms:
            if d not in have:
                have.add(d)
                added.append(d)
                keep.append(d)
        if added:
            _atomic_write_text(dedupe_path(), "\n".join(keep) + "\n")
        emit({"imported_new": len(added), "skipped_already_listed": len(doms) - len(added), "total_historical": len(have)})


TODAY_ACTIONS = {
    "已挖联系人": "写首封并提交确认卡", "信待审核": "确认点②审核开发信",
    "已发送": "发跟进1", "跟进1": "发跟进2", "跟进2": "发跟进3",
    "跟进3": "收尾：宽限期满无回复则放弃", "已回复": "推进报价（确认点③）", "报价中": "跟进报价结果",
}


def cmd_crm_today(args):
    with data_lock():
        today = args.date or today_str()
        leads, contacts, sup = _all_leads(), _all_contacts(), _active_suppressions()
        prim = {}
        for c in contacts:
            if c.get("is_primary"):
                prim[c["lead_id"]] = c
        cs_by_lead = {}
        for c in contacts:
            cs_by_lead.setdefault(c.get("lead_id"), []).append(c)
        tasks = []
        for r in leads:
            st = r.get("status", "")
            if st in TERMINAL:
                continue
            if st == "暂停":
                pu = r.get("pause_until") or ""
                if pu and pu <= today:
                    tasks.append({"lead_id": r["lead_id"], "company": r.get("company_name"),
                                  "website": r.get("website"), "country": r.get("country_iso2") or r.get("country"),
                                  "status": st, "action": "暂停到期：确认恢复或继续暂停", "next_action": r.get("next_action") or "",
                                  "due": pu, "overdue": pu < today, "recipient": "", "send_ready": False})
                continue
            nd = r.get("next_action_date") or ""
            if not nd or nd > today:
                continue
            due = True
            if r.get("task_override"):
                action = r["task_override"]
            elif st == "待筛选":
                if r.get("decision") == "nurture":
                    action = "C档人工复核/培育（暂不挖联系人）"
                elif r.get("decision") == "needs_manual_review":
                    action = "人工复核/补证（见 next_action）"
                else:
                    action = "S3 评估"
            else:
                action = TODAY_ACTIONS.get(st) or "检查线索下一步（见 next_action）"
            cs = cs_by_lead.get(r["lead_id"], [])
            chosen = prim.get(r["lead_id"])
            if st in ("已挖联系人", "信待审核") and r.get("active_contact_id"):
                ac = next((c for c in cs if c.get("contact_id") == r["active_contact_id"]), None)
                chosen = ac or chosen
            send_state = st in ("已挖联系人", "信待审核", "已发送", "跟进1", "跟进2")
            recip, send_ready = "", None
            if send_state:
                ok_c = chosen if _contact_eligible_now(chosen, today, sup) else None
                if not ok_c:
                    ok_c = next((c for c in cs if _contact_eligible_now(c, today, sup)), None)
                if ok_c:
                    recip, send_ready = ok_c.get("email") or "", True
                else:
                    recip, send_ready = "", False
                    if st in ("已挖联系人", "信待审核"):
                        action = "无当前可发邮箱：先补验证/切换联系人"
            elif st in ("已回复", "报价中"):
                recip = (chosen or {}).get("email") or r.get("contact_email") or ""
            tasks.append({"lead_id": r["lead_id"], "company": r.get("company_name"), "website": r.get("website"),
                          "country": r.get("country_iso2") or r.get("country"), "status": st, "action": action,
                          "next_action": r.get("next_action") or "", "due": nd, "overdue": nd < today,
                          "recipient": recip, "contact_id": (chosen or {}).get("contact_id") if not send_state else
                          (chosen["contact_id"] if chosen and send_ready and chosen.get("email") == recip else None),
                          "send_ready": send_ready})
        tasks.sort(key=lambda x: (not x["overdue"], x["due"], x["lead_id"]))
        if getattr(args, "compact", False):
            by_action, by_status = {}, {}
            short = []
            for t in tasks:
                by_action[t["action"]] = by_action.get(t["action"], 0) + 1
                by_status[t["status"]] = by_status.get(t["status"], 0) + 1
                short.append({k: t.get(k) for k in ("lead_id", "company", "website", "status", "action",
                                                     "due", "overdue", "send_ready", "recipient")})
            emit({"date": today, "count": len(tasks), "overdue_count": sum(1 for t in tasks if t["overdue"]),
                  "by_action": by_action, "by_status": by_status, "tasks": short}, args.pretty)
            return
        emit({"date": today, "count": len(tasks), "tasks": tasks}, args.pretty)


def _ever_status_sets(leads, acts):
    """返回每条线索曾到达状态集合（含当前状态与 status_changed 历史，剔除新线程假回退歧义）。"""
    ever = {r.get("lead_id"): set() for r in leads}
    for r in leads:
        s = ever.setdefault(r.get("lead_id"), set())
        if r.get("status"):
            s.add(r.get("status"))
        if r.get("first_email_date"):
            s.add("已发送")
        if r.get("reply_date") and r.get("reply_type") in ("正面询价", "索要更多资料"):
            s.add("已回复")
    for a in acts:
        lid = a.get("lead_id")
        if lid not in ever:
            continue
        p = a.get("payload") or {}
        for k in ("from", "to"):
            v = p.get(k)
            if isinstance(v, str):
                ever[lid].add(v)
        if a.get("activity_type") == "replied" and not p.get("auto_reply") and not p.get("bounce"):
            if p.get("reply_type") in ("正面询价", "索要更多资料"):
                ever[lid].add("已回复")
    return ever


QUALIFIED_STS = {"已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
CONTACT_FOUND_STS = {"已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
SENT_STS = {"已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
REPLIED_STS = {"已回复", "报价中", "已成交"}
QUOTED_STS = {"报价中", "已成交"}


def _funnel_metrics(leads, acts):
    ever = _ever_status_sets(leads, acts)
    won, quoted, replied, sent, cf, qual = set(), set(), set(), set(), set(), set()
    for l in leads:
        lid = l.get("lead_id")
        s = set(ever.get(lid) or set())
        if l.get("grade") in ("A", "B") and l.get("status") != "已评估-剔除" and l.get("decision") not in ("exclude", "low_priority"):
            s |= QUALIFIED_STS & {"已评估-入围"}
        if ("已成交" in s) or l.get("order_date"):
            won.add(lid)
        if (s & QUOTED_STS) or lid in won or l.get("quote_date"):
            quoted.add(lid)
        # 曾到达 已回复/报价中/已成交（s 中的 已回复 仅由当前状态或正面询价/资料类回复事件写入，婉拒/退订/暂无需求不算销售询盘回复）
        manual_reply = bool(s & REPLIED_STS) or lid in quoted
        if manual_reply or lid in quoted:
            replied.add(lid)
        if (s & SENT_STS) or l.get("first_email_date") or lid in replied:
            sent.add(lid)
        if (s & CONTACT_FOUND_STS) or lid in sent:
            cf.add(lid)
        if (s & QUALIFIED_STS) or l.get("grade") in ("A", "B") and l.get("decision") not in ("exclude", "low_priority") or lid in cf:
            qual.add(lid)
    # 强制漏斗单调包含关系，保证转化率在 0..100% 区间且口径自洽
    replied |= quoted
    sent |= replied
    cf |= sent
    qual |= cf
    q, c, s, rp = len(qual), len(cf), len(sent), len(replied)
    n = len(leads)

    cur_excl = sum(1 for l in leads if l.get("status") == "已评估-剔除")
    cur_lost = sum(1 for l in leads if l.get("status") == "已放弃")
    lost_after_reply = sum(1 for l in leads if l.get("status") == "已放弃" and l.get("lead_id") in replied)
    needs_rev = sum(1 for l in leads if l.get("decision") == "needs_manual_review" and l.get("status") == "待筛选")
    by_q = {}
    for l in leads:
        raw_q = (l.get("query_used") or "(none)").strip()
        base_q = re.sub(r"\s*@p\d+\b", "", raw_q, flags=re.I).strip() or "(none)"
        d = by_q.setdefault(base_q, {"n": 0, "qualified": 0})
        d["n"] += 1
        if l.get("lead_id") in qual:
            d["qualified"] += 1
    wasted_pairs = sorted([(k, v) for k, v in by_q.items() if v["n"] >= 3 and v["qualified"] == 0], key=lambda kv: -kv[1]["n"])
    today = today_str()
    overdue_a = [l for l in leads if l.get("grade") == "A" and l.get("status") not in (TERMINAL | {"暂停", "已评估-剔除"})
                 and (l.get("next_action_date") or "") and l["next_action_date"] < today]

    def pct(a, b):
        return round(100.0 * a / b, 1) if b else None
    return {
        "funnel": {"candidates": n, "qualified": q, "contact_found": c, "contacted": s, "sent": s, "replied": rp,
                   "quoted": len(quoted), "won": len(won), "excluded": cur_excl, "lost": cur_lost,
                   "lost_after_reply": lost_after_reply, "paused": sum(1 for l in leads if l.get("status") == "暂停"),
                   "needs_manual_review": needs_rev},
        "conversion_pct": {"cand_to_qualified": pct(q, n), "qualified_to_contact_found": pct(c, q),
                           "qualified_to_contacted": pct(c, q), "contact_found_to_sent": pct(s, c),
                           "contacted_to_sent": pct(s, c), "sent_to_replied": pct(rp, s)},
        "wasted_keywords": [k for k, _ in wasted_pairs[:10]],
        "wasted_keyword_stats": [{"query_base": k, "leads": v["n"]} for k, v in wasted_pairs[:5]],
        "overdue_a_leads": [l["lead_id"] for l in overdue_a],
        "overdue_a_details": [{"lead_id": l["lead_id"], "company": l.get("company_name"), "website": l.get("website"),
                               "due": l.get("next_action_date")} for l in overdue_a[:5]],
        "keywords_total": len(by_q),
    }


def cmd_crm_review(args):
    with data_lock():
        leads = _all_leads()
        if args.campaign:
            leads = [r for r in leads if r.get("campaign_id") == args.campaign]
        out = _funnel_metrics(leads, _all_acts())
        out["campaign"] = args.campaign or "ALL"
        out["date"] = args.date or today_str()
        emit(out, args.pretty)


def cmd_crm_migrate(args):
    with data_lock():
        files = {"leads": (lead_path(), _all_leads()), "contacts": (contact_path(), _all_contacts()),
                 "campaigns": (campaign_path(), _all_camps()), "activities": (activity_path(), _all_acts())}
        new_leads = []
        for r in files["leads"][1]:
            x = dict(r)
            x["lead_id"] = x.get("lead_id")
            x.setdefault("created_date", today_str())
            for dk in ("created_date", "last_updated"):
                val = str(x.get(dk) or today_str())[:10]
                try:
                    dt.date.fromisoformat(val)
                    x[dk] = val
                except Exception:
                    x[dk] = today_str()
            if x.get("next_action_date"):
                nd = str(x["next_action_date"])[:10]
                try:
                    dt.date.fromisoformat(nd)
                    x["next_action_date"] = nd
                except Exception:
                    x.pop("next_action_date", None)
            if isinstance(x.get("fit_score"), (int, float)) and not isinstance(x["fit_score"], bool):
                x["fit_score"] = int(x["fit_score"])
            if x.get("grade") not in ("A", "B", "C", "D"):
                x.pop("grade", None)
            if x.get("tier") not in ("S", "A", "B", "C"):
                x.pop("tier", None)
            if x.get("decision") not in ("prioritize", "qualify", "nurture", "needs_manual_review", "low_priority", "exclude"):
                x.pop("decision", None)
            if x.get("account_segment") not in ("direct_buyer", "potential_buyer", "channel_partner", "competitor", "unknown"):
                x.pop("account_segment", None)
            x["competitor_flag"] = bool(x.get("competitor_flag"))
            if isinstance(x.get("component_opportunities"), list):
                co = []
                for o in x["component_opportunities"]:
                    if isinstance(o, str) and o:
                        co.append({"component_name": o, "fit_level": "medium"})
                    elif isinstance(o, dict) and (o.get("component_name") or o.get("component")):
                        co.append({"component_name": o.get("component_name") or o.get("component"),
                                   "fit_level": o.get("fit_level") if o.get("fit_level") in ("high", "medium", "low", "unknown") else "medium"})
                x["component_opportunities"] = co
            if isinstance(x.get("email_brief"), dict):
                eb = dict(x["email_brief"])
                for k in ("their_product", "part_hypothesis", "buying_context", "yongsheng_proof", "hook", "hook_source_url"):
                    eb[k] = str(eb.get(k) or "")
                x["email_brief"] = eb
            else:
                x.pop("email_brief", None)
            x = _normalize_lead_record(x)
            if x.get("status") not in STATUS_ORDER:
                x["status"] = "待筛选"
            if not x.get("next_action_date") and x["status"] not in (TERMINAL | {"已评估-剔除"}):
                na, nd = _next_dates(x["status"], x["created_date"], x)
                x["next_action"] = x.get("next_action") or na
                if nd:
                    x["next_action_date"] = nd
            new_leads.append(x)

        # Contacts: normalize, ensure <=1 primary per lead.
        new_contacts = []
        for c in files["contacts"][1]:
            x = dict(c)
            x["contact_id"] = str(x.get("contact_id") or "")
            x = _normalize_contact_record(x)
            for role_field, allowed in (("decision_role", ["决策人(Founder/CEO)", "采购/供应链", "技术/工程", "产品", "运营/商务", "客服(兜底)", "其他"]),
                                        ("buying_role", ["decision_maker", "procurement", "sourcing", "technical_evaluator", "engineering_influencer", "general_contact", "unknown"])):
                if role_field in x and x[role_field] not in allowed:
                    x.pop(role_field, None)
            new_contacts.append(x)
        seen_prim = set()
        for c in sorted(new_contacts, key=lambda c: (not c.get("outreach_eligible"), c.get("contact_id"))):
            if c.get("is_primary"):
                if c["lead_id"] in seen_prim:
                    c["is_primary"] = False
                else:
                    seen_prim.add(c["lead_id"])
        for lid in {c["lead_id"] for c in new_contacts}:
            if lid not in seen_prim:
                cand = next((c for c in new_contacts if c["lead_id"] == lid and c.get("outreach_eligible")),
                            next(c for c in new_contacts if c["lead_id"] == lid))
                cand["is_primary"] = True
        cs_by_lead = {}
        for c in new_contacts:
            cs_by_lead.setdefault(c["lead_id"], []).append(c)
        for l in new_leads:
            prim = next((c for c in cs_by_lead.get(l["lead_id"], []) if c.get("is_primary")), None)
            if prim:
                _sync_lead_contact(l, prim)

        new_camps = []
        for cp in files["campaigns"][1]:
            x = dict(cp)
            if x.get("status") == "待确认":
                x["status"] = "进行中"
            msc = x.get("matrix_self_check")
            if isinstance(msc, str) and len(msc) == 10:
                x["matrix_self_check"] = msc + "T00:00:00"
            if not x.get("matrix_self_check") and x.get("keyword_matrix"):
                x["matrix_self_check"] = now_iso()
            x.setdefault("app_code", x.get("scenario_code"))
            x.setdefault("instruction_raw", "%s × %s" % (x.get("product_sold"), x.get("region_target")))
            x.setdefault("keyword_source", x.get("scenario_code", ""))
            x.setdefault("created_date", today_str())
            new_camps.append(x)

        # Activities: unique IDs, valid enum/date/payload.
        new_acts, used_aid, seq_by_day = [], set(), {}
        for a in files["activities"][1]:
            x = dict(a)
            ds = str(x.get("activity_date") or today_str())[:10]
            try:
                dt.date.fromisoformat(ds)
            except Exception:
                ds = today_str()
            x["activity_date"] = ds
            at = x.get("activity_type")
            if at not in _schema("activity.v3.schema.json")["properties"]["activity_type"]["enum"]:
                x["payload"] = dict(x.get("payload") or {}, original_type=at)
                x["activity_type"] = "note"
            if not isinstance(x.get("payload"), dict) and "payload" in x:
                x["payload"] = {"value": x["payload"]}
            x["summary"] = str(x.get("summary") or x["activity_type"])
            x["operator"] = str(x.get("operator") or "agent")
            aid = str(x.get("activity_id") or "")
            day = ds.replace("-", "")
            seq_by_day[day] = seq_by_day.get(day, 0) + 1
            if not aid or aid in used_aid:
                aid = "ACT-%s-M%04d" % (day, seq_by_day[day])
                while aid in used_aid:
                    seq_by_day[day] += 1
                    aid = "ACT-%s-M%04d" % (day, seq_by_day[day])
            used_aid.add(aid)
            x["activity_id"] = aid
            new_acts.append(x)

        schema_errors = {"leads": [], "contacts": [], "campaigns": [], "activities": []}
        for label, rows, sn in (("leads", new_leads, "lead_record.v3.schema.json"),
                                ("contacts", new_contacts, "contact.v3.schema.json"),
                                ("campaigns", new_camps, "campaign_brief.v3.schema.json"),
                                ("activities", new_acts, "activity.v3.schema.json")):
            for i, r in enumerate(rows):
                es = validate_schema(r, _schema(sn))
                if es:
                    schema_errors[label].append({"row": i + 1, "id": r.get("lead_id") or r.get("contact_id") or r.get("campaign_id"), "errors": es[:5]})
        total_err = sum(len(v) for v in schema_errors.values())
        summary = {"dry_run": not args.apply, "counts": {k: len(v[1]) for k, v in files.items()},
                   "schema_errors_after_migration": schema_errors, "ready_to_apply": total_err == 0}
        if not args.apply:
            emit(summary)
            return
        if total_err:
            fail(dict(summary, error="migration_validation_failed", hint="未写入任何文件，请先查看 schema_errors_after_migration"))
        backup_dir = DATA / "backups" / ("pre-v3.1-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
        backup_dir.mkdir(parents=True, exist_ok=True)
        for key, (p, _) in files.items():
            if p.exists():
                shutil.copy2(p, backup_dir / p.name)
        _write_jsonl(lead_path(), new_leads)
        _write_jsonl(contact_path(), new_contacts)
        _write_jsonl(campaign_path(), new_camps)
        _write_jsonl(activity_path(), new_acts)
        summary["applied"] = True
        summary["backup_dir"] = str(backup_dir)
        emit(summary)


# =====================================================================  Excel export (derived view only)
XLSX_VALUE_MAP = {
    "iso_requirement": {"其他": "其他认证", "HAF601": "其他认证", "ASME/PED": "其他认证"},
    "upstream_role": {"纯机加工厂": "其他"},
    "lost_reason": {"价格不合": "价格不匹配", "无需求": "其他", "联系不上": "其他"},
}
LEAD_DROPDOWN_GROUPS = {
    "owner": "opt_owner", "dedup_status": "opt_dedup", "industry_l1": "opt_l1", "upstream_role": "opt_role",
    "demand_evidence": "opt_evid", "iso_requirement": "opt_iso", "tier": "opt_tier", "source_channel": "opt_channel",
    "contact_email_status": "opt_email", "status": "opt_status", "reply_type": "opt_reply", "lost_reason": "opt_lost",
}
EMAIL_XLSX = {"published_official": "已验证", "published_business_contact": "已验证", "third_party_listed": "已验证",
              "pattern_inferred": "未验证", "unverified": "未验证", "not_found": "未验证", "invalid": "失效"}


def _xlsx_dropdown_value(field, raw, groups):
    if raw in (None, ""):
        return None, None
    if field == "contact_email_status" and raw in EMAIL_XLSX:
        raw = EMAIL_XLSX[raw]
    raw = XLSX_VALUE_MAP.get(field, {}).get(raw, raw)
    opts = groups.get(field) or []
    if raw in opts:
        return raw, None
    s = str(raw)
    for o in opts:
        o = str(o)
        if o.split(" ")[0] == s or o.startswith(s + " "):
            return o, None
    return None, {"field": field, "value": raw, "reason": "not_in_template_dropdown_options"}


def _campaign_stats_map(leads, acts):
    out = {}
    camps = sorted({l.get("campaign_id") for l in leads if l.get("campaign_id")})
    for cid in camps:
        sub = [l for l in leads if l.get("campaign_id") == cid]
        m = _funnel_metrics(sub, [a for a in acts if a.get("lead_id") in {x["lead_id"] for x in sub}])
        out[cid] = {"achieved_count": m["funnel"]["qualified"], "replied_count": m["funnel"]["replied"]}
    return out


def cmd_crm_export_xlsx(args):
    try:
        from openpyxl import load_workbook
    except Exception:
        fail({"error": "openpyxl_missing", "hint": "pip install openpyxl（仅导出 xlsx 需要；CRM 本身零第三方依赖）"})
    tpl = _find_template(args.template)
    if tpl is None:
        fail({"error": "template_not_found", "template": args.template or "",
              "hint": "用 --template 指定 xlsx 模板，或把模板放到 <pack>/templates/*.xlsx"})
    with data_lock():
        leads_all, contacts_all, camps_all = _all_leads(), _all_contacts(), _all_camps()
        acts_all = _all_acts()
        leads, contacts, camps = leads_all, contacts_all, camps_all
        if args.campaign:
            leads = [l for l in leads if l.get("campaign_id") == args.campaign]
            ids = {l["lead_id"] for l in leads}
            contacts = [c for c in contacts if c.get("lead_id") in ids]
            camps = [c for c in camps_all if c.get("campaign_id") == args.campaign]
        wb = load_workbook(str(tpl))
        tf = _read_json_file(SCHEMA_DIR / "template_fields.json")
        tm = _read_json_file(SCHEMA_DIR / "template_to_v3_mapping.json")
        enums = tf.get("enums", {})
        groups = {field: enums.get(g, []) for field, g in LEAD_DROPDOWN_GROUPS.items()}
        stats_map = _campaign_stats_map(leads_all, acts_all)
        warnings = []

        # 清值不 delete_rows：保留模板第 3..1002 行的数据验证 sqref 与漏斗看板固定区间公式。
        def clear_data(ws):
            max_c = ws.max_column
            for rr in range(3, ws.max_row + 1):
                for cc in range(1, max_c + 1):
                    ws.cell(row=rr, column=cc).value = None

        ws = wb["线索库"]
        keys = [ws.cell(row=2, column=c).value for c in range(1, ws.max_column + 1)]
        clear_data(ws)
        for r, l in enumerate(leads, start=3):
            for c, k in enumerate(keys, start=1):
                if not k:
                    continue
                v = l.get(k)
                if isinstance(v, (list, dict)):
                    v = json.dumps(v, ensure_ascii=False)
                warn = None
                if k in LEAD_DROPDOWN_GROUPS:
                    v, warn = _xlsx_dropdown_value(k, v, groups)
                if warn:
                    warnings.append(dict(warn, sheet="线索库", row=r, lead_id=l.get("lead_id")))
                if isinstance(v, bool):
                    v = "是" if v else "否"
                ws.cell(row=r, column=c, value=v if v not in ("",) else None)

        ws2 = wb["联系人"]
        keys2 = [ws2.cell(row=2, column=c).value for c in range(1, ws2.max_column + 1)]
        clear_data(ws2)
        alias = {"name": ("full_name", "name"), "title": ("job_title", "title"),
                 "linkedin": ("linkedin_profile_url", "linkedin"), "source_url": ("contact_source_url", "source_url")}
        for r, c_ in enumerate(contacts, start=3):
            for col, k in enumerate(keys2, start=1):
                if not k:
                    continue
                v = None
                for cand in alias.get(k, (k,)):
                    if c_.get(cand) not in (None, ""):
                        v = c_[cand]
                        break
                if k == "email_status" and isinstance(v, str):
                    v = EMAIL_XLSX.get(v, v)
                if k == "decision_role" and v == "客服(兜底)":
                    v = "客服/通用"
                if isinstance(v, bool):
                    v = "是" if v else "否"
                ws2.cell(row=r, column=col, value=v)

        ws3 = wb["战役"]
        keys3 = [ws3.cell(row=2, column=c).value for c in range(1, ws3.max_column + 1)]
        clear_data(ws3)
        cmap = (tm.get("tables", {}).get("campaigns", {}).get("map") or {})
        for r, cp in enumerate(camps, start=3):
            st = stats_map.get(cp.get("campaign_id"), {"achieved_count": 0, "replied_count": 0})
            for col, k in enumerate(keys3, start=1):
                if not k:
                    continue
                v = cp.get(k)
                m = cmap.get(k)
                if m and m.get("mode") == "derived":
                    v = st.get(k, st.get(m.get("v3"), 0))
                elif m and isinstance(m.get("v3"), str) and not m["v3"].startswith("campaigns.jsonl"):
                    src = m["v3"].split(".")[-1]
                    v = cp.get(src, cp.get(k))
                if isinstance(v, (list, dict)):
                    v = json.dumps(v, ensure_ascii=False)
                ws3.cell(row=r, column=col, value=v if v != "" else None)

        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(out))
        emit({"exported": str(out), "leads": len(leads), "contacts": len(contacts), "campaigns": len(camps),
              "dropdown_warnings": warnings[:20], "dropdown_warnings_total": len(warnings)})


# =====================================================================  knowledge patch proposals, approval & atomic merge
INDEX_FIELDS = ["code", "name", "l1", "l2", "tier", "origin", "buyers", "titles", "product_terms", "parts_zh", "shapes",
                "trigger", "entry_barrier", "cert_gate", "competition", "edge", "risk", "regions", "langs", "channels",
                "fairs", "signals", "base_query", "negatives", "why", "runs", "status", "l3_code", "aliases_zh", "identity_terms_en"]
PATCH_TYPES = {"add_scenario", "update_search_template", "downgrade_tier", "add_component", "deprecate_keyword", "update_cert_gate"}
CERT_VALUES = ["无强制认证", "ISO9001", "ISO13485", "IATF16949", "AS9100", "HAF601", "ASME/PED", "其他", "待核实"]


def _validate_patch(p):
    errs = []
    if p.get("change_type") not in PATCH_TYPES:
        errs.append("invalid change_type %r" % p.get("change_type"))
    if not p.get("code"):
        errs.append("missing code")
    if not p.get("evidence"):
        errs.append("missing evidence")
    ct = p.get("change_type")
    nv = p.get("new_value")
    if ct == "update_search_template":
        if p.get("field") != "base_query" or not isinstance(nv, str):
            errs.append("update_search_template requires field=base_query and string new_value")
        else:
            for iss in _lint_one_query(nv, _load_json("search_rules.json")):
                errs.append("base_query lint: " + iss.get("issue", ""))
    elif ct == "downgrade_tier" and nv not in ("S", "A", "B", "C", "D"):
        errs.append("downgrade_tier new_value must be S/A/B/C/D")
    elif ct == "update_cert_gate" and nv not in CERT_VALUES:
        errs.append("update_cert_gate new_value invalid")
    elif ct == "add_component" and p.get("field") not in ("parts", "parts_zh", "shapes"):
        errs.append("add_component field must be parts/parts_zh/shapes")
    elif ct == "deprecate_keyword" and p.get("field") not in ("negatives", "product_terms"):
        errs.append("deprecate_keyword field must be negatives or product_terms")
    elif ct == "add_scenario":
        if not isinstance(nv, dict) or not nv.get("name") or not nv.get("base_query"):
            errs.append("add_scenario new_value must include name and base_query")
        else:
            for iss in _lint_one_query(nv["base_query"], _load_json("search_rules.json")):
                errs.append("new scenario base_query lint: " + iss.get("issue", ""))
    return errs


def cmd_kb_propose_patches(args):
    with data_lock():
        d = _read_json_arg(args.input)
        items = d if isinstance(d, list) else [d]
        if not items:
            fail({"error": "empty_patches"})
        existing = _load_jsonl(DATA / "patches.jsonl")
        used_ids = {p.get("patch_id") for p in existing}
        seq = len(existing) + 1
        staged = []
        for p in items:
            if not isinstance(p, dict):
                fail({"error": "patch_must_be_object"})
            errs = _validate_patch(p)
            if errs:
                fail({"error": "patch_validation_failed", "patch": p.get("code"), "issues": errs})
            pid = p.get("patch_id")
            if not pid or pid in used_ids:
                while True:
                    cand = "PATCH-%s-%03d" % (today_str().replace("-", ""), seq)
                    seq += 1
                    if cand not in used_ids:
                        pid = cand
                        break
            used_ids.add(pid)
            rec = {k: p[k] for k in ("change_type", "code", "field", "new_value", "evidence") if k in p}
            rec.update({"patch_id": pid, "old_value": p.get("old_value"), "proposed_at": today_str(),
                        "proposed_by": p.get("proposed_by") or "taxonomy-curator", "status": "pending_review"})
            staged.append(rec)
        _write_jsonl(DATA / "patches.jsonl", existing + staged)
        emit({"proposed": len(staged), "patch_ids": [r["patch_id"] for r in staged], "knowledge_modified": False})


def cmd_kb_approve_patches(args):
    with data_lock():
        ids = [x.strip() for x in (args.ids or "").split(",") if x.strip()]
        if not ids or not args.approved_by:
            fail({"error": "ids_and_approved_by_required"})
        rows = _load_jsonl(DATA / "patches.jsonl")
        by_id = {r.get("patch_id"): r for r in rows}
        missing = [i for i in ids if i not in by_id]
        if missing:
            fail({"error": "patch_not_found", "ids": missing})
        for i in ids:
            r = by_id[i]
            if r.get("status") not in ("pending_review", "needs_more_evidence", "approved"):
                fail({"error": "patch_not_approvable", "patch_id": i, "status": r.get("status")})
            r["status"], r["approved_by"], r["approved_at"] = "approved", args.approved_by, today_str()
        _write_jsonl(DATA / "patches.jsonl", rows)
        emit({"approved": ids, "knowledge_modified": False})


def _norm_neg_item(x):
    s = str(x or "").strip()
    if not s:
        return ""
    if s.startswith("-"):
        return s
    return '-"%s"' % s if " " in s else "-" + s


def _apply_one_patch(p, index, tax, cat):
    code, ct, field, nv = p["code"], p["change_type"], p.get("field"), p.get("new_value")
    if ct == "add_scenario":
        if any(r["code"] == code for r in index):
            fail({"error": "scenario_code_already_exists", "code": code})
        l1s = {x["id"] for x in tax["l1"]}
        l2n = next((x for x in tax["l2"] if x["id"] == nv.get("l2")), None)
        if nv.get("l1") not in l1s or not l2n or l2n.get("l1") != nv.get("l1"):
            fail({"error": "invalid_l1_l2_for_new_scenario", "code": code, "l1": nv.get("l1"), "l2": nv.get("l2")})
        row = {k: nv.get(k) for k in INDEX_FIELDS}
        row.update({
            "code": code, "name": nv["name"], "l1": nv["l1"], "l2": nv["l2"], "tier": nv.get("tier") or "B",
            "origin": "curated", "buyers": nv.get("buyers") or [], "titles": nv.get("titles") or [],
            "product_terms": nv.get("product_terms") or [], "parts_zh": nv.get("parts_zh") or [],
            "shapes": nv.get("shapes") or [], "trigger": nv.get("trigger") or "",
            "entry_barrier": nv.get("entry_barrier") or "", "cert_gate": nv.get("cert_gate") or "无强制认证",
            "competition": nv.get("competition") or "", "edge": nv.get("edge") or "", "risk": nv.get("risk") or "",
            "regions": nv.get("regions") or [], "langs": nv.get("langs") or [], "channels": nv.get("channels") or [],
            "fairs": nv.get("fairs") or [], "signals": _clean_list(nv.get("signals"), 8),
            "base_query": nv["base_query"], "negatives": [_norm_neg_item(x) for x in (nv.get("negatives") or []) if _norm_neg_item(x)],
            "why": nv.get("why") or nv.get("evidence", ""), "runs": 0, "status": "untested", "l3_code": "",
            "aliases_zh": nv.get("aliases_zh") or [re.sub(r"[（(].*?[)）]", "", nv["name"]).strip()],
            "identity_terms_en": nv.get("identity_terms_en") or [],
        })
        index.append(row)
        l2n.setdefault("scenarios", []).append(code)
        l2n["scenario_count"] = len(l2n["scenarios"])
        cat.setdefault("by_scenario", {})[code] = {"parts": list(row["parts_zh"]), "shapes": list(row["shapes"])}
        return {"op": "add_scenario", "code": code}

    r = next((x for x in index if x["code"] == code), None)
    if not r:
        fail({"error": "scenario_not_found_in_index", "code": code})
    old = r.get(field if field != "parts_zh" else "parts_zh")
    if ct == "update_search_template":
        r["base_query"] = _ensure_query_negatives(nv, r.get("negatives") or [])
    elif ct == "downgrade_tier":
        rank = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4}
        if rank[nv] < rank.get(r.get("tier"), 0):
            fail({"error": "downgrade_only_cannot_raise_tier", "code": code, "current": r.get("tier"), "proposed": nv})
        r["tier"] = nv
    elif ct == "update_cert_gate":
        r["cert_gate"] = nv
    elif ct == "add_component":
        vals = [nv] if isinstance(nv, str) else list(nv or [])
        target = "shapes" if field == "shapes" else "parts"
        entry = cat.setdefault("by_scenario", {}).setdefault(code, {"parts": [], "shapes": []})
        entry[target] = list(dict.fromkeys(list(entry.get(target) or []) + [v for v in vals if v]))
        if target == "parts":
            r["parts_zh"] = list(dict.fromkeys(list(r.get("parts_zh") or []) + [v for v in vals if v]))
    elif ct == "deprecate_keyword":
        if field == "negatives":
            vals = [nv] if isinstance(nv, str) else list(nv or [])
            negs = [_norm_neg_item(x) for x in vals]
            r["negatives"] = list(dict.fromkeys(list(r.get("negatives") or []) + negs))
            r["base_query"] = _ensure_query_negatives(r.get("base_query"), negs)
            lerrs = _lint_one_query(r["base_query"], _load_json("search_rules.json"))
            if lerrs:
                fail({"error": "deprecate_negative_breaks_base_query", "code": code, "issues": lerrs})
        else:
            vals = {str(nv)} if isinstance(nv, str) else {str(x) for x in (nv or [])}
            if any(v in (r.get("base_query") or "") for v in vals):
                fail({"error": "term_in_base_query_needs_template_patch", "code": code,
                      "hint": "该词出现在 base_query 中，请先提交 update_search_template 补丁，避免只删 product_terms 不生效"})
            r["product_terms"] = [t for t in (r.get("product_terms") or []) if t not in vals]
            if not r["product_terms"]:
                fail({"error": "cannot_deprecate_all_product_terms", "code": code})
    return {"op": ct, "code": code, "field": field, "old_value": old, "new_value": nv}


def cmd_kb_apply_patches(args):
    with data_lock():
        rows = _load_jsonl(DATA / "patches.jsonl")
        ids = {x.strip() for x in (args.ids or "").split(",") if x.strip()}
        targets = [r for r in rows if (r.get("status") == "approved" or (not args.apply and r.get("status") == "pending_review"))
                   and (not ids or r.get("patch_id") in ids)]
        if args.apply and not args.approved_by:
            fail({"error": "approved_by_required_for_apply"})
        if not targets:
            emit({"dry_run": not args.apply, "applied_count": 0, "note": "没有匹配的 approved 补丁（需先 kb propose-patches 再 kb approve-patches）"})
            return
        index = [dict(r) for r in load_index()]
        tax = json.loads(json.dumps(load_tax(), ensure_ascii=False))
        cat = json.loads(json.dumps(load_catalog(), ensure_ascii=False))
        applied_info = []
        for p in targets:
            errs = _validate_patch(p)
            if errs:
                fail({"error": "patch_invalid", "patch_id": p.get("patch_id"), "issues": errs})
            applied_info.append(_apply_one_patch(p, index, tax, cat))
        # Global invariants
        codes = [r["code"] for r in index]
        if len(codes) != len(set(codes)):
            fail({"error": "duplicate_scenario_codes_after_merge"})
        for r in index:
            if r.get("l2") not in {x["id"] for x in tax["l2"]}:
                fail({"error": "orphan_l2_after_merge", "code": r["code"]})
            missing_fields = [k for k in INDEX_FIELDS if k not in r]
            if missing_fields:
                fail({"error": "row_missing_index_fields", "code": r["code"], "fields": missing_fields})
        if args.apply:
            bdir = DATA / "backups" / ("kb-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
            bdir.mkdir(parents=True, exist_ok=True)
            for fn in ("acquisition_index.jsonl", "market_taxonomy.json", "component_catalog.json"):
                shutil.copy2(kb_dir() / fn, bdir / fn)
            if (DATA / "patches.jsonl").exists():
                shutil.copy2(DATA / "patches.jsonl", bdir / "patches.jsonl")
            _write_jsonl(kb_dir() / "acquisition_index.jsonl", index)
            _atomic_write_text(kb_dir() / "market_taxonomy.json", json.dumps(tax, ensure_ascii=False, indent=2) + "\n")
            _atomic_write_text(kb_dir() / "component_catalog.json", json.dumps(cat, ensure_ascii=False, indent=2) + "\n")
            applied_ids = {p.get("patch_id") for p in targets}
            for r in rows:
                if r.get("patch_id") in applied_ids:
                    r["status"], r["applied_at"] = "applied", today_str()
            _write_jsonl(DATA / "patches.jsonl", rows)
            # Refresh in-process cache so subsequent in-process calls see merged data.
            _CACHE.clear()
        emit({"dry_run": not args.apply, "applied_count": len(targets) if args.apply else 0,
              "previewed_count": len(targets), "changes": applied_info[:20],
              "knowledge_modified": bool(args.apply), "backup_dir": str(bdir) if args.apply else None})


# =====================================================================  argparse
def cmd_doctor(args):
    """环境与包自检：Python、知识库、Schema、技能 frontmatter、模板、数据目录可写与锁。"""
    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:200]})

    add("python>=3.9", sys.version_info >= (3, 9), sys.version.split()[0])
    add("entry", (SCRIPT_PACK / "tools" / "yslg.py").is_file(), str(SCRIPT_PACK))
    for f in ("acquisition_index.jsonl", "market_taxonomy.json", "component_catalog.json",
              "company_profile.json", "buyer_profiles.json", "search_rules.json"):
        try:
            p = kb_dir() / f
            if f.endswith(".jsonl"):
                rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
                add("knowledge:" + f, len(rows) > 0, "%d rows" % len(rows))
            else:
                json.loads(p.read_text(encoding="utf-8"))
                add("knowledge:" + f, True, "ok")
        except Exception as e:
            add("knowledge:" + f, False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    for f in ("campaign_brief.v3.schema.json", "lead_record.v3.schema.json", "contact.v3.schema.json",
              "activity.v3.schema.json", "template_fields.json", "template_to_v3_mapping.json"):
        try:
            json.loads((SCHEMA_DIR / f).read_text(encoding="utf-8"))
            add("schema:" + f, True, "ok")
        except Exception as e:
            add("schema:" + f, False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    skill_bad = []
    for name in SHARED_SKILLS + ["yongsheng-leadgen"]:
        cand = [HOME / "skills" / name / "SKILL.md", SCRIPT_PACK / "skills" / name / "SKILL.md",
                SCRIPT_PACK / "hermes" / name / "SKILL.md"]
        p = next((x for x in cand if x.is_file()), None)
        if not p:
            skill_bad.append("missing:" + name)
            continue
        txt = p.read_text(encoding="utf-8")
        parts = txt.split("---", 2)
        if len(parts) < 3 or ("name: " + name) not in parts[1] or "description:" not in parts[1]:
            skill_bad.append("bad_frontmatter:" + name)
    add("skills(9)", not skill_bad, "ok" if not skill_bad else "; ".join(skill_bad))
    tpl = _find_template(getattr(args, "template", "") or "")
    add("template", tpl is not None, str(tpl or "missing templates/*.xlsx (only export-xlsx needs it)"))
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        probe = DATA / (".doctor-" + uuid.uuid4().hex[:6])
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        add("data_writable", True, str(DATA))
    except Exception as e:
        add("data_writable", False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    try:
        with data_lock():
            pass
        add("data_lock", True, "ok")
    except SystemExit:
        add("data_lock", False, "lock failed")
    except Exception as e:
        add("data_lock", False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    try:
        for nm, fn in (("leads", _all_leads), ("contacts", _all_contacts), ("campaigns", _all_camps)):
            add("crm:" + nm, True, "%d rows" % len(fn()))
    except SystemExit:
        add("crm:jsonl", False, "corrupt data jsonl")
    try:
        import openpyxl  # noqa: F401
        add("openpyxl(optional)", True, "available")
    except Exception:
        add("openpyxl(optional)", True, "not installed (only export-xlsx needs it)")
    ok = all(c["ok"] for c in checks)
    emit({"ok": ok, "version": "3.1", "pack": str(SCRIPT_PACK), "home": str(HOME), "checks": checks}, args.pretty)
    if not ok:
        sys.exit(1)


def build_parser():
    p = argparse.ArgumentParser(prog="yslg.py", description="Yongsheng lead-generation deterministic toolkit v3.1 (stdlib only)")
    sub = p.add_subparsers(dest="cmd", required=True)

    kb = sub.add_parser("kb", help="knowledge base queries")
    kbs = kb.add_subparsers(dest="kbcmd", required=True)
    r = kbs.add_parser("resolve"); r.add_argument("text"); r.add_argument("--top", type=int, default=3); r.set_defaults(fn=cmd_kb_resolve)
    r = kbs.add_parser("scenario"); r.add_argument("code"); r.add_argument("--short", action="store_true"); r.set_defaults(fn=cmd_kb_scenario)
    r = kbs.add_parser("terms"); r.add_argument("code"); r.add_argument("--region", default=""); r.add_argument("--n", type=int, default=3); r.set_defaults(fn=cmd_kb_terms)
    r = kbs.add_parser("pack"); r.add_argument("text"); r.add_argument("--region", default=""); r.add_argument("--top", type=int, default=2); r.set_defaults(fn=cmd_kb_pack)
    r = kbs.add_parser("profile"); r.add_argument("--section", default="summary"); r.set_defaults(fn=cmd_kb_profile)
    r = kbs.add_parser("rules"); r.add_argument("--set", choices=["search", "buyers"], default="search"); r.add_argument("--compact", action="store_true"); r.set_defaults(fn=cmd_kb_rules)
    r = kbs.add_parser("propose-patches"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_kb_propose_patches)
    r = kbs.add_parser("approve-patches"); r.add_argument("--ids", required=True); r.add_argument("--approved-by", required=True); r.set_defaults(fn=cmd_kb_approve_patches)
    r = kbs.add_parser("apply-patches"); r.add_argument("--apply", action="store_true"); r.add_argument("--approved-by", default=""); r.add_argument("--ids", default=""); r.set_defaults(fn=cmd_kb_apply_patches)

    sc = sub.add_parser("score", help="deterministic scoring & decision (strict input validation)")
    sc.add_argument("--input", default="-"); sc.set_defaults(fn=cmd_score)

    crm = sub.add_parser("crm", help="CRM store (locked atomic JSONL transactions)")
    crms = crm.add_subparsers(dest="crmcmd", required=True)
    r = crms.add_parser("dedupe"); r.add_argument("domain"); r.set_defaults(fn=cmd_crm_dedupe)
    r = crms.add_parser("add-campaign"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_campaign)
    r = crms.add_parser("add-lead"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--owner", default="liyonggui", choices=OWNERS); r.add_argument("--allow-historical", action="store_true"); r.set_defaults(fn=cmd_crm_add_lead)
    r = crms.add_parser("update-lead"); r.add_argument("lead_id"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--force", action="store_true"); r.set_defaults(fn=cmd_crm_update_lead)
    r = crms.add_parser("apply-evaluations", aliases=["apply-evaluation"]); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_apply_evaluations)
    r = crms.add_parser("approve-hold"); r.add_argument("lead_id"); r.add_argument("kind"); r.set_defaults(fn=cmd_crm_approve_hold)
    r = crms.add_parser("add-contact"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_contact)
    r = crms.add_parser("update-contact"); r.add_argument("contact_id"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_update_contact)
    r = crms.add_parser("status"); r.add_argument("lead_id"); r.add_argument("--to", required=True); r.add_argument("--reason", default=""); r.add_argument("--until", default=""); r.add_argument("--date", default=""); r.add_argument("--next-action", default=""); r.add_argument("--next-date", default=""); r.add_argument("--operator", default="agent"); r.add_argument("--force", action="store_true"); r.add_argument("--draft", default=""); r.add_argument("--amount", type=float, default=None); r.set_defaults(fn=cmd_crm_status)
    r = crms.add_parser("submit-review"); r.add_argument("lead_id"); r.add_argument("draft", nargs="?", default=""); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_submit_review)
    r = crms.add_parser("approve-email"); r.add_argument("lead_id"); r.add_argument("--operator", default="user"); r.set_defaults(fn=cmd_crm_approve_email)
    r = crms.add_parser("review-card"); r.add_argument("lead_id"); r.add_argument("draft", nargs="?", default=""); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_review_card)
    r = crms.add_parser("review-cards"); r.add_argument("lead_ids", nargs="+"); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_review_cards)
    r = crms.add_parser("decide-quote"); r.add_argument("lead_id"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--date", default=""); r.add_argument("--record-only", action="store_true"); r.set_defaults(fn=cmd_crm_decide_quote)
    r = crms.add_parser("log-reply"); r.add_argument("lead_id"); r.add_argument("--type", required=True); r.add_argument("--summary", default=""); r.add_argument("--contact-id", default=""); r.add_argument("--email", default=""); r.add_argument("--date", default=""); r.add_argument("--operator", default="user"); r.add_argument("--suppress-domain", action="store_true"); r.set_defaults(fn=cmd_crm_log_reply)
    r = crms.add_parser("log-event"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_log_event)
    r = crms.add_parser("reassign-contact"); r.add_argument("lead_id"); r.add_argument("--contact-id", default=""); r.add_argument("--reason", required=True); r.set_defaults(fn=cmd_crm_reassign_contact)
    r = crms.add_parser("suppress"); r.add_argument("value"); r.add_argument("--reason", default=""); r.add_argument("--kind", choices=["auto", "email", "domain"], default="auto"); r.set_defaults(fn=cmd_crm_suppress)
    r = crms.add_parser("unsuppress"); r.add_argument("value"); r.add_argument("--reason", default=""); r.set_defaults(fn=cmd_crm_unsuppress)
    r = crms.add_parser("suppressions"); r.add_argument("--all", action="store_true"); r.set_defaults(fn=cmd_crm_suppressions)
    r = crms.add_parser("import-historical"); r.add_argument("file"); r.set_defaults(fn=cmd_crm_import_historical)
    r = crms.add_parser("migrate"); r.add_argument("--apply", action="store_true"); r.set_defaults(fn=cmd_crm_migrate)
    r = crms.add_parser("today"); r.add_argument("--date", default=""); r.add_argument("--compact", action="store_true"); r.set_defaults(fn=cmd_crm_today)
    r = crms.add_parser("review"); r.add_argument("--campaign", default=""); r.add_argument("--date", default=""); r.set_defaults(fn=cmd_crm_review)
    r = crms.add_parser("export-xlsx"); r.add_argument("output"); r.add_argument("--template", default=""); r.add_argument("--campaign", default=""); r.set_defaults(fn=cmd_crm_export_xlsx)

    lt = sub.add_parser("lint", help="quality lints")
    lts = lt.add_subparsers(dest="lintcmd", required=True)
    r = lts.add_parser("terms"); r.add_argument("--query", action="append"); r.add_argument("--file", default=""); r.set_defaults(fn=cmd_lint_terms)
    r = lts.add_parser("matrix"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_lint_matrix)
    r = lts.add_parser("email"); r.add_argument("input", nargs="*", default=None); r.set_defaults(fn=cmd_lint_email)

    d = sub.add_parser("doctor", help="environment & pack self-check")
    d.add_argument("--template", default="")
    d.set_defaults(fn=cmd_doctor)
    return p


def main():
    raw_argv = sys.argv[1:]
    pretty = "--pretty" in raw_argv
    argv = [a for a in raw_argv if a != "--pretty"]
    p = build_parser()
    args = p.parse_args(argv)
    args.pretty = pretty
    try:
        args.fn(args)
    except SystemExit:
        raise
    except Exception as e:
        fail({"error": "unexpected_tool_error", "type": type(e).__name__, "detail": str(e)[:300]})


if __name__ == "__main__":
    main()

