# -*- coding: utf-8 -*-
"""deterministic five-dimension scoring, tiers and holds (pure)."""
from pathlib import Path
import json
import re
import sys

from yslg.output import emit, fail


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
