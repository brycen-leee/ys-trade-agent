#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""yslg.py — 甬升机械获客工作台的确定性工具层（仅标准库，Python 3.8+）。

设计原则（对应 optimized_advice.md）：
  - Skill 只告诉 Agent 怎么做；检索、去重、评分判定、状态机、导出由本脚本执行，不靠 LLM 模拟。
  - 知识只按需检索：每次只返回命中 1-3 条，输出压缩为单行 JSON，不整表加载。
  - CRM 唯一事实来源是 data/*.jsonl；xlsx 模板由 export-xlsx 派生。

用法（在任意目录运行）：
  python yslg.py kb resolve "wheel hub Germany" [--top 3]
  python yslg.py kb scenario APP-HUB-002
  python yslg.py kb terms APP-HUB-002 --region Germany
  python yslg.py kb profile --section guardrails
  python yslg.py kb rules --set search
  python yslg.py score --input sub_scores.json
  python yslg.py crm dedupe acmewheel.com
  python yslg.py crm add-lead lead.json
  python yslg.py crm add-contact contact.json
  python yslg.py crm status LEAD-20261220-001 --to 信待审核
  python yslg.py crm today [--date 2026-12-20]
  python yslg.py crm review-card LEAD-20261220-001 draft.json   # 确认点②前的信息确认卡
  python yslg.py crm review [--campaign CAM-US-HUB-01]
  python yslg.py crm export-xlsx out.xlsx [--template path.xlsx]
  python yslg.py lint terms --query '...'
  python yslg.py lint matrix campaign.json
  python yslg.py lint email draft.json
"""
import argparse, datetime as dt, io, json, os, re, sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

HOME = Path(os.environ.get("YSLG_HOME") or Path(__file__).resolve().parent.parent)
KB = HOME / "knowledge"
DATA = HOME / "data"

def _load_json(name):
    with open(KB / name, encoding="utf-8") as f:
        return json.load(f)

def _load_jsonl(path):
    if not Path(path).exists():
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

def _append_jsonl(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def _write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

def emit(obj, pretty=False):
    if pretty:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))

def today_str():
    return dt.date.today().isoformat()

def add_days(base, n):
    if isinstance(base, str):
        base = dt.date.fromisoformat(base)
    return (base + dt.timedelta(days=n)).isoformat()

def now_iso():
    return dt.datetime.now().replace(microsecond=0).isoformat()

# =====================================================================  knowledge access
_CACHE = {}

def load_index():
    if "idx" not in _CACHE:
        _CACHE["idx"] = _load_jsonl(KB / "acquisition_index.jsonl")
    return _CACHE["idx"]

def load_tax():
    if "tax" not in _CACHE:
        _CACHE["tax"] = _load_json("market_taxonomy.json")
    return _CACHE["tax"]

def load_catalog():
    if "cat" not in _CACHE:
        _CACHE["cat"] = _load_json("component_catalog.json")
    return _CACHE["cat"]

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
    """phrase hit in raw text > token overlap (longer phrase / higher overlap => higher score)."""
    s, hit = 0.0, []
    for t in terms or []:
        tl = str(t).lower().strip()
        if len(tl) < 2:
            continue
        if tl in text_lower:
            s += 3.0 * (1.0 + min(len(tl), 30) / 30.0)
            hit.append(t)
            continue
        parts = [p for p in re.split(r"[^a-z0-9\u4e00-\u9fff]+", tl) if len(p) >= 3]
        if not parts:
            continue
        overlap = [p for p in parts if p in toks]
        if overlap and (len(overlap) >= 2 or len(overlap) / len(parts) >= 0.5):
            s += 2.0 * len(overlap) / len(parts) + 0.5 * len(overlap)
            hit.append(t)
    return s, hit

def cmd_kb_resolve(args):
    q = args.text
    ql = q.lower()
    toks = set(_tokens(q))
    tax = load_tax()
    l1_by_id = {x["id"]: x for x in tax["l1"]}
    l2_by_id = {x["id"]: x for x in tax["l2"]}
    idx = load_index()

    scen_scores = []
    for r in idx:
        l2 = l2_by_id.get(r["l2"], {})
        terms = list(r.get("product_terms", [])) + list(r.get("signals", [])) + \
                [r.get("name", ""), l2.get("en", ""), l2.get("zh", "")] + list(r.get("parts_zh", []))
        s, hit = _score_terms(terms, ql, toks)
        if r["code"].lower() in ql:
            s += 10
        if s > 0:
            scen_scores.append((s, r, hit))
    scen_scores.sort(key=lambda x: (-x[0], x[1]["code"]))

    # L2 / L1 direct matches
    node_scores = []
    for n in tax["l2"]:
        s, hit = _score_terms([n["zh"], n["en"]], ql, toks)
        if s > 0:
            node_scores.append((s, n, hit))
    node_scores.sort(key=lambda x: -x[0])

    cat = load_catalog()["by_scenario"]
    top = scen_scores[: max(1, args.top)]
    results = []
    for s, r, hit in top:
        l2 = l2_by_id.get(r["l2"], {})
        results.append({
            "code": r["code"], "name": r["name"], "l1": r["l1"], "l2": r["l2"],
            "l2_en": l2.get("en"), "tier": r["tier"], "origin": r["origin"],
            "matched": list(dict.fromkeys(hit))[:5],
            "parts": cat.get(r["code"], {}).get("parts", [])[:6],
        })

    # L2 candidates not covered by scenarios
    l2_out = []
    for s, n, hit in node_scores[: args.top]:
        l2_out.append({"id": n["id"], "zh": n["zh"], "en": n["en"], "l1": n["l1"],
                       "top_tier": n.get("top_tier"), "scenarios": n["scenarios"][:6]})
    # also derive L1 hits for scenarios
    l1_hit = {}
    for s, r, hit in top:
        l1_hit.setdefault(r["l1"], 0)
        l1_hit[r["l1"]] += s
    l1_out = [{"id": k, "zh": l1_by_id.get(k, {}).get("zh"), "en": l1_by_id.get(k, {}).get("en")}
              for k, _ in sorted(l1_hit.items(), key=lambda x: -x[1])[:3]]

    out = {"query": q, "scenarios": results, "l2_candidates": l2_out, "l1": l1_out}
    if not results and not l2_out:
        out["hint"] = "知识库未命中：按 campaign-brief 流程新建 L3 草稿（taxonomy-curator 复盘），不要自造编码。"
    emit(out, args.pretty)

def cmd_kb_scenario(args):
    idx = load_index()
    code = args.code.strip().upper()
    for r in idx:
        if r["code"].upper() == code:
            if not args.short:
                emit(r, args.pretty)
            else:
                emit({k: r[k] for k in ("code", "name", "tier", "origin", "l1", "l2", "cert_gate",
                                        "buyers", "titles", "product_terms", "parts_zh", "shapes",
                                        "base_query", "negatives", "regions", "langs", "channels", "fairs")}, args.pretty)
            return
    emit({"error": "scenario_not_found", "code": code}, args.pretty)
    sys.exit(2)

def _neg_join(negs):
    seen, out = set(), []
    for n in negs:
        if n not in seen:
            seen.add(n); out.append(n)
    return " ".join(out)

def cmd_kb_terms(args):
    idx = load_index()
    rules = _load_json("search_rules.json")
    code = args.code.strip().upper()
    r = next((x for x in idx if x["code"].upper() == code), None)
    if not r:
        emit({"error": "scenario_not_found", "code": code}); sys.exit(2)
    region = (args.region or "").strip()
    negs = list(r.get("negatives") or []) or (rules["negative_defaults"]["platforms"] + rules["negative_defaults"]["service_terms"])
    neg = _neg_join(negs)

    def qq(*groups):
        pos = " ".join(g for g in groups if g)
        return (pos + " " + neg + (" " + region if region else "")).strip()

    pt = [p for p in r.get("product_terms", []) if p][:4]
    sig = [x for x in r.get("signals", []) if x][:3]
    prod_or = " OR ".join('"%s"' % p for p in pt[:3]) if pt else ""
    variants = []
    if r.get("base_query"):
        bq = r["base_query"]
        if region and region.lower() not in bq.lower():
            bq = bq + " " + region
        variants.append({"type": "base", "query": bq})
    if prod_or:
        variants.append({"type": "identity", "query": qq("(%s)" % prod_or,
                          '(brand OR manufacturer OR OEM OR "product development")',
                          '(sourcing OR "private label" OR supplier OR "new product")')})
    if sig:
        sig_or = " OR ".join('"%s"' % x for x in sig[:3])
        variants.append({"type": "signal", "query": qq("(%s)" % sig_or,
                          '(sourcing OR "second source" OR procurement OR "new supplier")')})
    out = {
        "code": r["code"], "name": r["name"], "region": region or None,
        "negative": neg, "variants": variants[: args.n],
        "buyers_zh": r.get("buyers"), "titles": r.get("titles"),
        "channels": r.get("channels"), "fairs": r.get("fairs"),
        "tier": r["tier"], "cert_gate": r.get("cert_gate"), "origin": r.get("origin"),
    }
    if r.get("origin") == "legacy":
        out["note"] = "legacy 场景：base 的 buyer-block 是通用占位，优先用 identity/signal 变体或按 buyers/titles 改写后再搜。"
    emit(out, args.pretty)

def cmd_kb_profile(args):
    p = _load_json("company_profile.json")
    sec = args.section
    if sec == "all":
        emit(p, args.pretty); return
    if sec == "summary":
        emit({
            "identity": p["identity"],
            "equipment": [e["value"] + " " + e["item"] for e in p["capabilities"]["equipment"]],
            "precision": [e["value"] for e in p["capabilities"]["precision"]],
            "inspection": [e["value"] for e in p["capabilities"]["inspection"]],
            "markets": p["markets_served"]["value"],
            "contacts": p["contacts"]["official_for_outbound"],
            "note": "详细事实与限定语用 --section capabilities / guardrails / contacts / opens",
        }, args.pretty); return
    if sec == "guardrails":
        emit(p["claim_guardrails"], args.pretty); return
    if sec == "capabilities":
        emit({"capabilities": p["capabilities"]}, args.pretty); return
    if sec == "contacts":
        emit(p["contacts"], args.pretty); return
    if sec == "opens":
        emit(p["open_verifications"], args.pretty); return
    if sec in p.get("capabilities", {}):
        emit({sec: p["capabilities"][sec]}, args.pretty); return
    emit({"sections": ["summary", "identity", "capabilities", "equipment", "precision", "materials", "processes",
                       "batch_profile", "lead_time", "inspection", "guardrails", "contacts", "opens", "all"]})

def cmd_kb_rules(args):
    if args.set == "search":
        emit(_load_json("search_rules.json"), args.pretty)
    elif args.set == "buyers":
        emit(_load_json("buyer_profiles.json"), args.pretty)
    else:
        emit({"sets": ["search", "buyers"]})

# =====================================================================  scoring (deterministic)
DIMS = [("manufacturing_demand", 30), ("outsourcing_likelihood", 25), ("process_capability_fit", 20),
        ("scale_and_repeatability", 15), ("contactability", 10)]
HIGH_CERT = {"ISO13485", "IATF16949", "AS9100", "HAF601"}
MED_CERT = {"ISO9001", "ASME/PED", "其他"}

def _band(total):
    if total >= 80:
        return "A"
    if total >= 65:
        return "B"
    if total >= 50:
        return "C"
    return "D"

def _tier(total, grade):
    if grade == "A":
        return "S" if total >= 85 else "A"
    if grade == "B":
        return "B"
    return "C"

def cmd_score(args):
    raw = Path(args.input).read_text(encoding="utf-8") if args.input and args.input != "-" else sys.stdin.read()
    d = json.loads(raw)
    dims = d.get("dims") or d.get("score_components") or {}
    errs, unknown = [], []
    subs, total = {}, 0
    for k, mx in DIMS:
        v = dims.get(k)
        if v is None or (isinstance(v, str) and v.strip().lower() in ("", "unknown", "na", "n/a")):
            unknown.append(k); subs[k] = "unknown"; continue
        if isinstance(v, str) and v.strip().lower() in ("unknown",):
            unknown.append(k); subs[k] = "unknown"; continue
        try:
            iv = int(v)
        except Exception:
            errs.append("%s not int/unknown: %r" % (k, v)); subs[k] = v; continue
        if iv < 0 or iv > mx:
            errs.append("%s out of range 0..%d: %d" % (k, mx, iv))
        iv = max(0, min(mx, iv))
        subs[k] = iv; total += iv

    comp = str(d.get("competitor") or "not_competitor").lower()
    cert = str(d.get("cert_gate") or "待核实").strip()
    flags, reasons = [], []
    excluded = False
    if comp == "competitor":
        excluded = True; reasons.append("确认同行：主营业务为对外加工服务，硬性排除")
    if d.get("no_metal_need"):
        excluded = True; reasons.append("看过产品与应用页后确认无非标金属件需求，硬性排除")
    if d.get("no_verifiable_product"):
        excluded = True; reasons.append("无可靠经营主体/相关产品，硬性排除")

    grade, tier, decision, provisional = None, None, None, False
    if excluded:
        grade, tier, decision = "D", "C", "exclude"
    elif unknown:
        provisional = True
        band = _band(total)
        if band in ("A", "B"):
            band = "C"          # 证据不全不得进 A/B 档，但也绝不按 0 分处理
        grade = band
        tier = _tier(total, grade)
        decision = "needs_manual_review"
        reasons.append("以下维度证据不足(unknown)：%s；不得按 0 分处理，交人工复核或补证" % ",".join(unknown))
    else:
        grade = _band(total)
        tier = _tier(total, grade)
        decision = {"A": "prioritize", "B": "qualify", "C": "nurture", "D": "low_priority"}[grade]

    if not excluded and cert in HIGH_CERT:
        flags.append("cert_gate_high:" + cert)
        reasons.append("认证门槛 %s 属高门槛：档位最高 B，需用户确认后才可投入" % cert)
        if grade == "A":
            grade = "B"; tier = _tier(min(total, 79), "B")
            decision = "qualify"
        elif decision == "prioritize":
            decision = "qualify"
    if not excluded and comp == "suspected":
        flags.append("suspected_competitor")
        reasons.append("疑似同行：不进 A/B 档，decision=needs_manual_review")
        decision = "needs_manual_review"
        if grade in ("A", "B"):
            grade = "C"; tier = "C"
    if not excluded and not unknown and not flags:
        reasons.append({"A": "五维齐全且 ≥80：优先开发", "B": "五维齐全 65–79：正常开发",
                        "C": "五维齐全 50–64：培育/人工复核", "D": "五维齐全 <50：低优先级"}[grade])
    if errs:
        flags += ["input_error:" + e for e in errs]

    rec_status = {"exclude": "已评估-剔除", "low_priority": "已评估-剔除", "needs_manual_review": "待筛选"}.get(decision, "已评估-入围")
    out = {
        "lead_id": d.get("lead_id"),
        "score_components": subs,
        "partial_score": provisional or bool(unknown),
        "total_score": total if not unknown else None,
        "known_subtotal": total if unknown else None,
        "grade": grade, "tier": tier, "decision": decision,
        "recommended_status": rec_status,
        "excluded": excluded, "unknown_dimensions": unknown,
        "cert_gate": cert, "flags": flags, "reasons": reasons,
    }
    emit(out, args.pretty)

# =====================================================================  CRM
STATUS_ORDER = ["待筛选", "已评估-入围", "已评估-剔除", "已挖联系人", "信待审核", "已发送",
                "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交", "已放弃", "暂停"]
FLOW = ["待筛选", "已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"]
TRANSITIONS = {
    "待筛选": ["已评估-入围", "已评估-剔除", "已放弃"],
    "已评估-入围": ["已挖联系人", "已放弃", "暂停"],
    "已评估-剔除": ["已放弃"],
    "已挖联系人": ["信待审核", "已放弃", "暂停"],
    "信待审核": ["已发送", "已挖联系人", "已放弃"],
    "已发送": ["跟进1", "已回复", "已放弃", "暂停"],
    "跟进1": ["跟进2", "已回复", "已放弃", "暂停"],
    "跟进2": ["跟进3", "已回复", "已放弃", "暂停"],
    "跟进3": ["已回复", "已放弃"],
    "已回复": ["报价中", "已放弃", "暂停"],
    "报价中": ["已成交", "已放弃", "暂停"],
    "暂停": [],  # 动态：原状态 或 已放弃
    "已成交": [], "已放弃": [],
}
TERMINAL = {"已成交", "已放弃"}
LOST_REASONS = ["无回复", "同行", "无需求", "明确拒绝", "价格不匹配", "无认证资质", "联系不上", "邮箱失效", "其他"]

def lead_path(): return DATA / "leads.jsonl"
def contact_path(): return DATA / "contacts.jsonl"
def activity_path(): return DATA / "activities.jsonl"
def campaign_path(): return DATA / "campaigns.jsonl"
def dedupe_path(): return DATA / "dedupe_domains.txt"

def norm_domain(d):
    d = (d or "").strip().lower()
    d = re.sub(r"^https?://", "", d)
    d = d.split("/")[0].split("?")[0].split(":")[0]
    if d.startswith("www."):
        d = d[4:]
    return d.rstrip(".")

def _all_leads():
    return _load_jsonl(lead_path())

def _all_contacts():
    return _load_jsonl(contact_path())

def _save_leads(rows): _write_jsonl(lead_path(), rows)
def _save_contacts(rows): _write_jsonl(contact_path(), rows)

def _next_lead_id(date_str):
    prefix = "LEAD-%s-" % date_str.replace("-", "")
    n = 0
    for r in _all_leads():
        lid = str(r.get("lead_id", ""))
        if lid.startswith(prefix):
            try:
                n = max(n, int(lid.rsplit("-", 1)[1]))
            except Exception:
                pass
    return "%s%03d" % (prefix, n + 1)

def cmd_crm_dedupe(args):
    dom = norm_domain(args.domain)
    for r in _all_leads():
        if norm_domain(r.get("domain")) == dom:
            emit({"domain": dom, "status": "existing", "lead_id": r.get("lead_id"), "company": r.get("company_name"), "note": "已在线索库，不重复建档"})
            return
    if dedupe_path().exists():
        hist = {norm_domain(x) for x in dedupe_path().read_text(encoding="utf-8").splitlines() if x.strip()}
        if dom in hist:
            emit({"domain": dom, "status": "historical", "note": "在历史已开发清单，不再开发"})
            return
    emit({"domain": dom, "status": "new", "note": "可建档"})

def _read_json_arg(path):
    raw = sys.stdin.read() if (not path or path == "-") else Path(path).read_text(encoding="utf-8")
    return json.loads(raw)

def cmd_crm_add_lead(args):
    d = _read_json_arg(args.input)
    dom = norm_domain(d.get("domain") or d.get("website"))
    if not dom:
        emit({"error": "missing domain/website"}); sys.exit(2)
    for r in _all_leads():
        if norm_domain(r.get("domain")) == dom:
            emit({"error": "duplicate_domain", "existing_lead_id": r.get("lead_id"), "domain": dom}); sys.exit(2)
    if dedupe_path().exists():
        hist = {norm_domain(x) for x in dedupe_path().read_text(encoding="utf-8").splitlines() if x.strip()}
        if dom in hist and not args.allow_historical:
            emit({"error": "historical_duplicate", "domain": dom, "hint": "历史已开发域名；如确需建档加 --allow-historical"}); sys.exit(2)
    req = ["campaign_id", "company_name", "country", "source_channel", "query_used", "lead_source_url", "evidence"]
    missing = [k for k in req if not d.get(k)]
    if missing:
        emit({"error": "missing_required", "fields": missing}); sys.exit(2)
    camp = next((c for c in _load_jsonl(campaign_path()) if c.get("campaign_id") == d.get("campaign_id")), None)
    if camp is not None and not camp.get("matrix_self_check"):
        emit({"error": "campaign_matrix_not_checked", "campaign_id": d.get("campaign_id"),
              "hint": "先 crm add-campaign 完成关键词矩阵自检（lint matrix），再入库线索"}); sys.exit(2)
    cd = d.get("created_date") or today_str()
    rec = dict(d)
    rec["domain"] = dom
    rec.setdefault("lead_id", _next_lead_id(cd))
    rec.setdefault("created_date", cd)
    rec.setdefault("last_updated", today_str())
    rec.setdefault("owner", args.owner)
    rec.setdefault("dedup_status", "唯一")
    rec.setdefault("status", "待筛选")
    rec.setdefault("website", "https://" + dom)
    _append_jsonl(lead_path(), rec)
    emit({"saved": "lead", "lead_id": rec["lead_id"], "domain": dom, "status": rec["status"]})

def cmd_crm_add_contact(args):
    d = _read_json_arg(args.input)
    leads = _all_leads()
    lead = next((r for r in leads if r.get("lead_id") == d.get("lead_id")), None)
    if not lead:
        emit({"error": "lead_not_found", "lead_id": d.get("lead_id")}); sys.exit(2)
    req = ["lead_id", "contact_source_url"]
    missing = [k for k in req if not d.get(k)]
    if not (d.get("full_name") or d.get("name") or d.get("email")):
        missing.append("full_name/email")
    if missing:
        emit({"error": "missing_required", "fields": missing}); sys.exit(2)
    existing = [c for c in _all_contacts() if c.get("lead_id") == d["lead_id"]]
    rec = dict(d)
    rec.setdefault("contact_id", "%s-C%d" % (d["lead_id"], len(existing) + 1))
    rec.setdefault("campaign_id", lead.get("campaign_id"))
    rec.setdefault("checked_at", today_str())
    if not d.get("outreach_eligible"):
        rec["outreach_eligible"] = d.get("email_status") in ("published_official", "published_business_contact", "third_party_listed")
    if not any(c.get("is_primary") for c in existing):
        rec.setdefault("is_primary", True)
    _append_jsonl(contact_path(), rec)
    # 同步公司表的主联系人摘要列（模板兼容）
    if rec.get("is_primary"):
        for r in leads:
            if r.get("lead_id") == d["lead_id"]:
                r["contact_name"] = rec.get("full_name") or rec.get("name")
                r["contact_title"] = rec.get("job_title") or rec.get("title")
                r["contact_email"] = rec.get("email")
                r["contact_email_status"] = rec.get("email_status")
                r["last_updated"] = today_str()
                if r.get("status") == "已评估-入围" and rec.get("outreach_eligible"):
                    r["status"] = "已挖联系人"
                    r["next_action"], r["next_action_date"] = "发首封开发信", today_str()
        _save_leads(leads)
    emit({"saved": "contact", "contact_id": rec["contact_id"], "lead_id": rec["lead_id"], "outreach_eligible": rec["outreach_eligible"]})

def cmd_crm_add_campaign(args):
    d = _read_json_arg(args.input)
    req = ["campaign_id", "product_sold", "region_target", "region_codes", "industry_l1",
           "scenario_code", "app_code", "market_path", "keyword_matrix"]
    missing = [k for k in req if not d.get(k)]
    if missing:
        emit({"error": "missing_required", "fields": missing}); sys.exit(2)
    # 关键词矩阵自检（替代人工确认点①）：不过 lint matrix 不建档、不进入搜索
    rules = _load_json("search_rules.json")
    mchk = _matrix_check(d.get("keyword_matrix"), rules)
    if not mchk["ok"]:
        emit({"error": "keyword_matrix_invalid", "matrix_check": mchk}); sys.exit(2)
    rec = dict(d)
    rec.pop("gate1_confirmed", None)  # 旧字段兼容：v3.0 以 matrix_self_check 取代
    rec.setdefault("created_date", today_str())
    rec.setdefault("status", "进行中")
    rec.setdefault("target_count", 30)
    if not rec.get("matrix_self_check"):
        rec["matrix_self_check"] = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    camps = _load_jsonl(campaign_path())
    camps = [c for c in camps if c.get("campaign_id") != rec["campaign_id"]]
    camps.append(rec)
    _write_jsonl(campaign_path(), camps)
    emit({"saved": "campaign", "campaign_id": rec["campaign_id"], "status": rec["status"],
          "matrix_self_check": rec["matrix_self_check"],
          "matrix_check": {"ok": True, "count": mchk["count"], "classes": mchk["classes"], "customer_types": mchk["customer_types"]}})

def cmd_crm_update_lead(args):
    patch = _read_json_arg(args.input)
    if not isinstance(patch, dict):
        emit({"error": "patch_must_be_object"}); sys.exit(2)
    leads = _all_leads()
    lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
    if not lead:
        emit({"error": "lead_not_found", "lead_id": args.lead_id}); sys.exit(2)
    protected = {"lead_id", "domain", "status"}
    blocked = [k for k in patch if k in protected and not args.force]
    if blocked:
        emit({"error": "protected_fields", "fields": blocked, "hint": "status 走 crm status；lead_id/domain 不可改"}); sys.exit(2)
    for k, v in patch.items():
        if k not in protected:
            lead[k] = v
    lead["last_updated"] = today_str()
    _save_leads(leads)
    emit({"updated": lead["lead_id"], "fields": sorted(k for k in patch if k not in protected)})

def _next_dates(status, today):
    if status == "已评估-入围": return ("挖联系人（按角色优先级）", add_days(today, 1))
    if status == "已挖联系人": return ("发首封开发信", today)
    if status == "信待审核": return ("人工审核开发信（确认点②）后发送", today)
    if status == "已发送": return ("跟进1（+3 天）", add_days(today, 3))
    if status == "跟进1": return ("跟进2（第 7 天）", add_days(today, 4))
    if status == "跟进2": return ("跟进3（第 14 天）", add_days(today, 7))
    if status == "跟进3": return ("无回复则转已放弃-无回复", add_days(today, 0))
    if status == "已回复": return ("整理需求，确认点③报价", add_days(today, 1))
    if status == "报价中": return ("跟进报价结果", add_days(today, 3))
    return ("", "")

def cmd_crm_status(args):
    leads = _all_leads()
    lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
    if not lead:
        emit({"error": "lead_not_found", "lead_id": args.lead_id}); sys.exit(2)
    cur, to = lead.get("status", "待筛选"), args.to
    if to not in STATUS_ORDER:
        emit({"error": "unknown_status", "to": to, "allowed": STATUS_ORDER}); sys.exit(2)
    allowed = list(TRANSITIONS.get(cur, []))
    if cur == "暂停":
        allowed = [lead.get("paused_from") or "暂停", "已放弃"]
    if to not in allowed and not args.force:
        emit({"error": "illegal_transition", "from": cur, "to": to, "allowed": allowed}); sys.exit(2)
    if to == "已放弃":
        if not args.reason:
            emit({"error": "lost_reason_required", "hint": "转已放弃必填 --reason", "options": LOST_REASONS}); sys.exit(2)
        lead["lost_reason"] = args.reason
    if to == "暂停":
        if not args.reason:
            emit({"error": "pause_reason_required"}); sys.exit(2)
        lead.setdefault("paused_from", cur)
        lead["pause_reason"] = args.reason
        lead["pause_until"] = args.until or ""
    old = cur
    lead["status"] = to
    today = args.date or today_str()
    lead["last_updated"] = today
    na, nd = _next_dates(to, today)
    if args.next_action: na = args.next_action
    if args.next_date: nd = args.next_date
    if to in TERMINAL:
        na, nd = "", ""
    lead["next_action"], lead["next_action_date"] = na, nd
    if to == "已发送" and not lead.get("first_email_date"):
        lead["first_email_date"] = today
    _save_leads(leads)
    _append_jsonl(activity_path(), {
        "activity_id": "ACT-%s-%s" % (today.replace("-", ""), lead["lead_id"][-3:]),
        "lead_id": lead["lead_id"], "activity_type": "status_changed", "activity_date": today,
        "summary": "%s → %s%s" % (old, to, (" (" + args.reason + ")") if args.reason else ""),
        "operator": args.operator, "payload": {"from": old, "to": to},
    })
    emit({"updated": lead["lead_id"], "from": old, "to": to, "next_action": na, "next_action_date": nd})

TODAY_ACTIONS = {
    "已评估-入围": "挖联系人",
    "已挖联系人": "发首封",
    "信待审核": "审核开发信并发送（确认点②）",
    "已发送": "发跟进1",
    "跟进1": "发跟进2",
    "跟进2": "发跟进3",
    "跟进3": "收尾：无回复则转已放弃",
    "已回复": "推进报价（确认点③）",
    "报价中": "跟进报价结果",
}

def cmd_crm_today(args):
    today = args.date or today_str()
    leads = _all_leads()
    contacts = _all_contacts()
    prim = {}
    for c in contacts:
        if c.get("is_primary"):
            prim[c["lead_id"]] = c
    tasks = []
    for r in leads:
        st = r.get("status", "")
        if st in TERMINAL:
            continue
        nd = r.get("next_action_date") or ""
        if not nd:
            continue
        due = nd <= today
        action = TODAY_ACTIONS.get(st) if due else None
        if not action and nd < today:
            action = "超期未跟进"
        if action:
            c = prim.get(r["lead_id"], {})
            tasks.append({"lead_id": r["lead_id"], "company": r.get("company_name"), "country": r.get("country_iso2") or r.get("country"),
                          "status": st, "action": action, "due": nd, "overdue": nd < today,
                          "recipient": c.get("email") or r.get("contact_email") or ""})
    tasks.sort(key=lambda x: (x["due"] or "9999", x["lead_id"]))
    emit({"date": today, "count": len(tasks), "tasks": tasks}, args.pretty)

def cmd_crm_review(args):
    leads = _all_leads()
    if args.campaign:
        leads = [r for r in leads if r.get("campaign_id") == args.campaign]
    n = len(leads)
    def has(l, sts): return l.get("status") in sts
    qualified_states = {"已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
    contacted_states = {"已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
    sent_states = {"已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}
    replied_states = {"已回复", "报价中", "已成交"}
    cand = n
    q = sum(1 for l in leads if has(l, qualified_states))
    c = sum(1 for l in leads if has(l, contacted_states))
    s = sum(1 for l in leads if has(l, sent_states))
    rp = sum(1 for l in leads if has(l, replied_states))
    won = sum(1 for l in leads if l.get("status") == "已成交")
    quoted = sum(1 for l in leads if l.get("status") in ("报价中", "已成交"))
    lost = sum(1 for l in leads if l.get("status") == "已放弃")
    excl = sum(1 for l in leads if l.get("status") == "已评估-剔除")
    by_q = {}
    for l in leads:
        k = l.get("query_used") or "(none)"
        d = by_q.setdefault(k, {"n": 0, "qualified": 0})
        d["n"] += 1
        if has(l, qualified_states):
            d["qualified"] += 1
    wasted = sorted([k for k, v in by_q.items() if v["n"] >= 3 and v["qualified"] == 0],
                    key=lambda k: -by_q[k]["n"])
    today = args.date or today_str()
    overdue_a = [l["lead_id"] for l in leads
                 if l.get("grade") == "A" and l.get("status") not in TERMINAL and (l.get("next_action_date") or "") and l["next_action_date"] < today]
    def pct(a, b): return round(100.0 * a / b, 1) if b else None
    out = {
        "campaign": args.campaign or "ALL",
        "funnel": {"candidates": cand, "qualified": q, "contacted": c, "sent": s, "replied": rp, "quoted": quoted, "won": won, "excluded": excl, "lost": lost},
        "conversion_pct": {"cand_to_qualified": pct(q, cand), "qualified_to_contacted": pct(c, q), "contacted_to_sent": pct(s, c), "sent_to_replied": pct(rp, s)},
        "wasted_keywords": wasted[:10],
        "overdue_a_leads": overdue_a,
        "keywords_total": len(by_q),
    }
    emit(out, args.pretty)

def cmd_crm_export_xlsx(args):
    try:
        from openpyxl import load_workbook
    except Exception:
        emit({"error": "openpyxl_missing", "hint": "pip install openpyxl（仅导出 xlsx 需要；CRM 本身用 jsonl）"}); sys.exit(2)
    tpl = Path(args.template) if args.template else Path(r"D:\CNC_Foreign_Trade\【Template-Concise】NingboYongshengMechinery_lead_generation.xlsx")
    if not tpl.exists():
        emit({"error": "template_not_found", "template": str(tpl)}); sys.exit(2)
    wb = load_workbook(tpl)
    leads, contacts, camps = _all_leads(), _all_contacts(), _load_jsonl(campaign_path())
    if args.campaign:
        leads = [l for l in leads if l.get("campaign_id") == args.campaign]
        ids = {l["lead_id"] for l in leads}
        contacts = [c for c in contacts if c.get("lead_id") in ids]
    # 线索库：第 1 行中文名，第 2 行 key，第 3 行起数据
    # 导出到模板中文枚举列时的口径映射（仅影响 xlsx 视图，不改 jsonl）
    XLSX_VAL = {
        "iso_requirement": {"其他": "其他认证"},
        "lost_reason": {"价格不合": "价格不匹配"},
    }
    ws = wb["线索库"]
    keys = [ws.cell(row=2, column=c).value for c in range(1, ws.max_column + 1)]
    # 清空旧数据行
    if ws.max_row >= 3:
        ws.delete_rows(3, ws.max_row - 2 + 1)
    r = 3
    for l in leads:
        for c, k in enumerate(keys, start=1):
            if not k:
                continue
            v = l.get(k)
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            if isinstance(v, str) and k in XLSX_VAL:
                v = XLSX_VAL[k].get(v, v)
            ws.cell(row=r, column=c, value=v if v not in (None, "") else None)
        r += 1
    ws2 = wb["联系人"]
    keys2 = [ws2.cell(row=2, column=c).value for c in range(1, ws2.max_column + 1)]
    if ws2.max_row >= 3:
        ws2.delete_rows(3, ws2.max_row - 2 + 1)
    alias = {"name": ("full_name", "name"), "title": ("job_title", "title"), "decision_role": ("decision_role",),
             "email_format": ("email_format",), "email_source": ("email_source",), "linkedin": ("linkedin_profile_url", "linkedin"),
             "phone": ("phone",), "whatsapp": ("whatsapp",), "is_primary": ("is_primary",), "source_url": ("contact_source_url", "source_url"),
             "notes": ("notes",), "contact_id": ("contact_id",), "lead_id": ("lead_id",), "campaign_id": ("campaign_id",),
             "email": ("email",), "email_status": ("email_status",)}
    ES_MAP = {"published_official": "已验证", "published_business_contact": "已验证",
              "third_party_listed": "已验证", "pattern_inferred": "未验证", "unverified": "未验证",
              "not_found": "", "invalid": "失效"}
    DR_MAP = {"客服(兜底)": "客服/通用"}
    r = 3
    for c_ in contacts:
        for col, k in enumerate(keys2, start=1):
            if not k:
                continue
            v = None
            for cand in alias.get(k, (k,)):
                if c_.get(cand) not in (None, ""):
                    v = c_[cand]; break
            if k == "email_status" and isinstance(v, str):
                v = ES_MAP.get(v, v)
            if k == "decision_role" and isinstance(v, str):
                v = DR_MAP.get(v, v)
            if isinstance(v, bool):
                v = "是" if v else "否"
            ws2.cell(row=r, column=col, value=v)
        r += 1
    ws3 = wb["战役"]
    keys3 = [ws3.cell(row=2, column=c).value for c in range(1, ws3.max_column + 1)]
    if ws3.max_row >= 3:
        ws3.delete_rows(3, ws3.max_row - 2 + 1)
    r = 3
    for cp in camps:
        for col, k in enumerate(keys3, start=1):
            if not k:
                continue
            v = cp.get(k)
            if isinstance(v, (list, dict)):
                v = json.dumps(v, ensure_ascii=False)
            if v not in (None, ""):
                ws3.cell(row=r, column=col, value=v)
        r += 1
    out = Path(args.output)
    wb.save(out)
    emit({"exported": str(out), "leads": len(leads), "contacts": len(contacts), "campaigns": len(camps)})

# =====================================================================  lint
def _strip_negatives(q):
    return re.sub(r'-\s*"[^"]+"|-\S+', " ", q or "")

MATRIX_REQUIRED = ["no", "class", "query", "negative", "source", "customer_type"]
MATRIX_CLASSES = ["base", "identity", "signal", "scene", "channel"]
MATRIX_SOURCES = ["Google", "展会名录", "众筹平台", "行业目录", "LinkedIn", "App Store", "海关数据"]
GENERIC_CT = {"manufacturer", "manufacturers", "supplier", "suppliers", "company", "factory", "vendor", "brand"}

def _matrix_check(matrix, rules):
    banned = [b.lower() for b in rules["banned_positive_terms"]]
    issues = []
    if not isinstance(matrix, list):
        return {"ok": False, "count": 0, "classes": {}, "customer_types": 0, "issues": [{"issue": "matrix_not_array"}]}
    n = len(matrix)
    if n < 8 or n > 12:
        issues.append({"issue": "group_count_out_of_range", "count": n, "allowed": "8-12"})
    seen_q = set(); ctypes = set(); classes = {}
    for i, g in enumerate(matrix, 1):
        if not isinstance(g, dict):
            issues.append({"no": i, "issue": "group_not_object"}); continue
        miss = [k for k in MATRIX_REQUIRED if g.get(k) in (None, "")]
        if miss:
            issues.append({"no": i, "issue": "missing_fields", "fields": miss})
        cls = g.get("class") or ""
        if cls:
            classes[cls] = classes.get(cls, 0) + 1
            if cls not in MATRIX_CLASSES:
                issues.append({"no": i, "issue": "invalid_class", "value": cls})
        src = g.get("source") or ""
        if src and src not in MATRIX_SOURCES:
            issues.append({"no": i, "issue": "invalid_source", "value": src})
        q = (g.get("query") or "").strip()
        if q:
            key = q.lower()
            if key in seen_q:
                issues.append({"no": i, "issue": "duplicate_query"})
            seen_q.add(key)
            pos = _strip_negatives(q).lower()
            for b in banned:
                if b in pos:
                    issues.append({"no": i, "issue": "banned_positive_term", "term": b})
            if "-" not in q and not (g.get("negative") or "").strip():
                issues.append({"no": i, "issue": "no_negative_terms"})
        ct = (g.get("customer_type") or "").strip()
        if ct:
            base = re.split(r"[（(]", ct)[0].strip().lower()
            if base in GENERIC_CT:
                issues.append({"no": i, "issue": "customer_type_too_generic", "value": ct})
            elif base:
                ctypes.add(base)
        y = str(g.get("expected_yield") or "")
        m = re.search(r"\d+", y)
        if y and m and int(m.group()) < 5:
            issues.append({"no": i, "issue": "expected_yield_too_low", "value": y})
    if n and len(ctypes) < 3:
        issues.append({"issue": "too_few_customer_types", "distinct": len(ctypes), "min": 3})
    if classes and classes.get("base", 0) + classes.get("identity", 0) == 0:
        issues.append({"issue": "missing_base_or_identity"})
    return {"ok": not issues, "count": n, "classes": classes, "customer_types": len(ctypes), "issues": issues}

def cmd_lint_matrix(args):
    d = _read_json_arg(args.input)
    matrix = d.get("keyword_matrix") if isinstance(d, dict) else d
    rules = _load_json("search_rules.json")
    out = _matrix_check(matrix, rules)
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)

def cmd_lint_terms(args):
    rules = _load_json("search_rules.json")
    banned = [b.lower() for b in rules["banned_positive_terms"]]
    queries = args.query or []
    if args.file:
        txt = Path(args.file).read_text(encoding="utf-8")
        queries += [x.strip() for x in txt.splitlines() if x.strip()]
    issues = []
    for q in queries:
        pos = _strip_negatives(q).lower()
        for b in banned:
            if b in pos:
                issues.append({"query": q[:80], "issue": "banned_positive_term", "term": b})
        if "-" not in q:
            issues.append({"query": q[:80], "issue": "no_negative_terms", "hint": "每组关键词应带平台站与加工服务排除词"})
    emit({"ok": not issues, "checked": len(queries), "issues": issues}, args.pretty)
    if issues:
        sys.exit(1)

def _email_lint(d):
    body = d.get("body") or ""
    subject = d.get("subject") or ""
    alt = d.get("alt_subjects") or []
    # 只计正文（签名块之前）：首封 ≤100 词；签名留空时按全文计词（无需含签名行）
    m = re.search(r"(?im)^\s*(best regards|best|kind regards|regards|sincerely|thanks|cheers)\s*[,.]?\s*$", body)
    main = body[:m.start()] if m else body
    words = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", main))
    issues = []
    if words > 105:
        issues.append({"issue": "body_too_long", "words": words, "limit": 100})
    if not subject:
        issues.append({"issue": "missing_subject"})
    if len([a for a in alt if a]) < 2:
        issues.append({"issue": "need_2_alt_subjects", "found": len(alt)})
    low = (subject + " " + " ".join(alt) + " " + body).lower()
    for p in ["dear sir", "dear madam", "to whom it may concern", "leading manufacturer", "world-class",
              "world class", "high quality", "best price", "free quote!!!" ]:
        if p in low:
            issues.append({"issue": "banned_phrase", "phrase": p})
    cert_pat = re.compile(r"\b(iso\s*9001|iso\s*13485|iatf\s*16949|as9100|nadcap|iso\s*14001)\b", re.I)
    for m in set(x.lower() for x in cert_pat.findall(subject + " " + body)):
        issues.append({"issue": "unverified_certification_claim", "term": m})
    if re.search(r"±\s*0\.005\s*mm\s*(guarantee|tolerance guaranteed|accuracy guaranteed)", low):
        issues.append({"issue": "tolerance_overclaim"})
    if "<" in body and re.search(r"<[a-z/][^>]*>", body, re.I):
        issues.append({"issue": "html_in_body"})
    if "{{" in body or "[" in body and "]" in body and re.search(r"\[(name|company|first|last)", low):
        issues.append({"issue": "unfilled_placeholder"})
    if subject and subject.isupper() and len(subject) > 6:
        issues.append({"issue": "subject_all_caps"})
    if not re.search(r"unsubscribe|opt[- ]out|not interested|isn'?t relevant|is not relevant|reply\s+[\"']?no", low):
        issues.append({"issue": "no_opt_out_line", "severity": "warn", "hint": "末尾加一句 'If this isn't relevant, just reply \"no\" and I won't follow up.'"})
    return {"ok": not [i for i in issues if i.get("severity") != "warn"], "word_count": words, "issues": issues}

def cmd_lint_email(args):
    d = _read_json_arg(args.input)
    out = _email_lint(d)
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)

# =====================================================================  CRM review card
EMAIL_CONF_ZH = {
    "published_official": "已验证", "published_business_contact": "已验证", "third_party_listed": "已验证",
    "pattern_inferred": "未验证", "unverified": "未验证", "not_found": "未找到", "invalid": "失效",
}

def _prune_empty(obj):
    if isinstance(obj, dict):
        return {k: _prune_empty(v) for k, v in obj.items() if v not in (None, "", [], {})}
    if isinstance(obj, list):
        return [_prune_empty(x) for x in obj]
    return obj

def cmd_crm_review_card(args):
    lead = next((r for r in _all_leads() if r.get("lead_id") == args.lead_id), None)
    if not lead:
        emit({"error": "lead_not_found", "lead_id": args.lead_id}); sys.exit(2)
    draft = None
    if args.draft == "-":
        draft = json.loads(sys.stdin.read())
    elif args.draft:
        draft = json.loads(Path(args.draft).read_text(encoding="utf-8"))
    else:
        dp = DATA / "drafts" / (args.lead_id + ".json")
        if dp.exists():
            draft = json.loads(dp.read_text(encoding="utf-8"))
    if draft and draft.get("lead_id") and draft.get("lead_id") != args.lead_id:
        emit({"error": "draft_lead_mismatch", "lead_id": args.lead_id, "draft_lead_id": draft.get("lead_id")}); sys.exit(2)
    contacts = [c for c in _all_contacts() if c.get("lead_id") == args.lead_id]
    contact = None
    if draft and draft.get("contact_id"):
        contact = next((c for c in contacts if c.get("contact_id") == draft["contact_id"]), None)
    if contact is None:
        contact = next((c for c in contacts if c.get("is_primary")), None) or (contacts[0] if contacts else None)
    camp = next((c for c in _load_jsonl(campaign_path()) if c.get("campaign_id") == lead.get("campaign_id")), {})
    eb = lead.get("email_brief") or {}
    if contact:
        st = contact.get("email_status") or lead.get("contact_email_status")
        cblk = {
            "contact_id": contact.get("contact_id"),
            "name": contact.get("full_name") or lead.get("contact_name"),
            "title": contact.get("job_title") or lead.get("contact_title"),
            "email": contact.get("email") or lead.get("contact_email"),
            "email_status": st,
            "confidence": EMAIL_CONF_ZH.get(st),
            "outreach_eligible": contact.get("outreach_eligible"),
            "email_source": contact.get("email_source"),
            "email_source_url": contact.get("email_source_url"),
            "contact_source_url": contact.get("contact_source_url"),
            "linkedin_profile_url": contact.get("linkedin_profile_url"),
            "phone": contact.get("phone"),
            "whatsapp": contact.get("whatsapp"),
        }
    else:
        st = lead.get("contact_email_status")
        cblk = {
            "name": lead.get("contact_name"), "title": lead.get("contact_title"),
            "email": lead.get("contact_email"), "email_status": st,
            "confidence": EMAIL_CONF_ZH.get(st), "contact_source_url": lead.get("contact_source_url"),
        }
    opps = []
    for o in (lead.get("component_opportunities") or [])[:3]:
        if isinstance(o, dict):
            opps.append({"component": o.get("component_name") or o.get("component"), "fit": o.get("fit_level")})
        elif o:
            opps.append(o)
    ev = [{"claim": e.get("claim"), "source_url": e.get("source_url")}
          for e in (lead.get("evidence") or [])[:3] if isinstance(e, dict)]
    card = {
        "lead_id": lead.get("lead_id"),
        "campaign_id": lead.get("campaign_id"),
        "company": {
            "name": lead.get("company_name"),
            "website": lead.get("website") or (("https://" + lead["domain"]) if lead.get("domain") else None),
            "country": lead.get("country"),
            "overview": lead.get("main_business") or lead.get("one_liner"),
            "customer_type": " / ".join(x for x in [lead.get("upstream_role"), lead.get("account_segment")] if x) or lead.get("customer_type_guess"),
            "source": {"channel": lead.get("source_channel"), "query": lead.get("query_used"), "url": lead.get("lead_source_url")},
        },
        "scenario": {
            "code": lead.get("scenario_code") or camp.get("scenario_code"),
            "market_path": lead.get("market_path") or camp.get("market_path"),
            "search_language": camp.get("search_language"),
        },
        "evaluation": {
            "grade": lead.get("grade"), "total_score": lead.get("total_score"), "tier": lead.get("tier"),
            "decision": lead.get("decision"), "pages_checked": lead.get("pages_checked"),
            "their_product": eb.get("their_product"), "part_hypothesis": eb.get("part_hypothesis"),
            "buying_context": eb.get("buying_context"), "yongsheng_proof": eb.get("yongsheng_proof"),
            "hook": lead.get("hook") or eb.get("hook"),
            "hook_source_url": lead.get("hook_source_url") or eb.get("hook_source_url"),
            "opportunities": opps, "evidence": ev, "why": lead.get("rationale"),
        },
        "contact": cblk,
    }
    if draft:
        card["draft"] = {
            "contact_id": draft.get("contact_id"),
            "language": draft.get("language"),
            "subject": draft.get("subject"),
            "alt_subjects": draft.get("alt_subjects"),
            "body": draft.get("body"),
            "followups": draft.get("followups"),
            "draft_status": draft.get("draft_status"),
        }
        card["lint"] = _email_lint(draft)
    emit(_prune_empty(card), args.pretty)

# =====================================================================  argparse
def build_parser():
    p = argparse.ArgumentParser(prog="yslg.py", description="Yongsheng lead-generation toolkit (stdlib only)")
    p.add_argument("--pretty", action="store_true", default=False, help="pretty-print JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    kb = sub.add_parser("kb", help="knowledge base queries")
    kbs = kb.add_subparsers(dest="kbcmd", required=True)
    r = kbs.add_parser("resolve"); r.add_argument("text"); r.add_argument("--top", type=int, default=3); r.set_defaults(fn=cmd_kb_resolve)
    r = kbs.add_parser("scenario"); r.add_argument("code"); r.add_argument("--short", action="store_true"); r.set_defaults(fn=cmd_kb_scenario)
    r = kbs.add_parser("terms"); r.add_argument("code"); r.add_argument("--region", default=""); r.add_argument("--n", type=int, default=3); r.set_defaults(fn=cmd_kb_terms)
    r = kbs.add_parser("profile"); r.add_argument("--section", default="summary"); r.set_defaults(fn=cmd_kb_profile)
    r = kbs.add_parser("rules"); r.add_argument("--set", choices=["search", "buyers"], default="search"); r.set_defaults(fn=cmd_kb_rules)

    sc = sub.add_parser("score", help="deterministic scoring & decision")
    sc.add_argument("--input", default="-"); sc.set_defaults(fn=cmd_score)

    crm = sub.add_parser("crm", help="CRM store")
    crms = crm.add_subparsers(dest="crmcmd", required=True)
    r = crms.add_parser("dedupe"); r.add_argument("domain"); r.set_defaults(fn=cmd_crm_dedupe)
    r = crms.add_parser("add-campaign"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_campaign)
    r = crms.add_parser("add-lead"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--owner", default="liyonggui"); r.add_argument("--allow-historical", action="store_true"); r.set_defaults(fn=cmd_crm_add_lead)
    r = crms.add_parser("update-lead"); r.add_argument("lead_id"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--force", action="store_true"); r.set_defaults(fn=cmd_crm_update_lead)
    r = crms.add_parser("add-contact"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_contact)
    r = crms.add_parser("status"); r.add_argument("lead_id"); r.add_argument("--to", required=True); r.add_argument("--reason", default=""); r.add_argument("--until", default=""); r.add_argument("--date", default=""); r.add_argument("--next-action", default=""); r.add_argument("--next-date", default=""); r.add_argument("--operator", default="agent"); r.add_argument("--force", action="store_true"); r.set_defaults(fn=cmd_crm_status)
    r = crms.add_parser("today"); r.add_argument("--date", default=""); r.set_defaults(fn=cmd_crm_today)
    r = crms.add_parser("review"); r.add_argument("--campaign", default=""); r.add_argument("--date", default=""); r.set_defaults(fn=cmd_crm_review)
    r = crms.add_parser("review-card"); r.add_argument("lead_id"); r.add_argument("draft", nargs="?", default=""); r.set_defaults(fn=cmd_crm_review_card)
    r = crms.add_parser("export-xlsx"); r.add_argument("output"); r.add_argument("--template", default=""); r.add_argument("--campaign", default=""); r.set_defaults(fn=cmd_crm_export_xlsx)

    lt = sub.add_parser("lint", help="quality lints")
    lts = lt.add_subparsers(dest="lintcmd", required=True)
    r = lts.add_parser("terms"); r.add_argument("--query", action="append"); r.add_argument("--file", default=""); r.set_defaults(fn=cmd_lint_terms)
    r = lts.add_parser("matrix"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_lint_matrix)
    r = lts.add_parser("email"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_lint_email)
    return p

def main():
    p = build_parser()
    args = p.parse_args()
    args.fn(args)

if __name__ == "__main__":
    main()
