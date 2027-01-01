# -*- coding: utf-8 -*-
"""kb query commands (resolve/scenario/terms/pack/profile/rules)."""

from yslg.knowledge.loader import _load_json, load_catalog
from yslg.knowledge.resolve import _build_terms, _find_scenario, _resolve_data, _scenario_short
from yslg.output import emit, fail


def cmd_kb_resolve(args):
    emit(_resolve_data(args.text, args.top), args.pretty)


def cmd_kb_scenario(args):
    r = _find_scenario(args.code)
    if not r:
        fail({"error": "scenario_not_found", "code": args.code}, 2)
    emit(_scenario_short(r) if args.short else r, args.pretty)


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
