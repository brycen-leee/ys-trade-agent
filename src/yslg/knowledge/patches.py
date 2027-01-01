# -*- coding: utf-8 -*-
"""knowledge curator patch propose/approve/apply workflow."""
import datetime as dt
import json
import re
import shutil

from yslg.config import DATA, _CACHE, kb_dir
from yslg.domain.lint import _lint_one_query
from yslg.knowledge.loader import _load_json, load_catalog, load_index, load_tax
from yslg.knowledge.resolve import _clean_list, _ensure_query_negatives
from yslg.output import emit, fail
from yslg.store.jsonl import _atomic_write_text, _load_jsonl, _write_jsonl, data_lock
from yslg.util import _read_json_arg, today_str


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
