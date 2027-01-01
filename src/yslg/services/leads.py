# -*- coding: utf-8 -*-
"""lead dedupe/add/update/evaluation/import/migrate use cases."""
from pathlib import Path
import csv
import datetime as dt
import shutil

from yslg.config import DATA, activity_path, campaign_path, contact_path, dedupe_path, lead_path
from yslg.contracts.schema import _assert_schema, _schema
from yslg.contracts.validate import validate_schema
from yslg.domain.records import _normalize_contact_record, _normalize_lead_record, _sync_lead_contact
from yslg.domain.rules import STATUS_ORDER, TERMINAL, _next_dates
from yslg.domain.scoring import _compute_score
from yslg.domain.suppression import _domain_suppressed
from yslg.output import emit, fail
from yslg.services.crm_core import _act, _active_suppressions, _all_acts, _all_camps, _all_contacts, _all_leads, _append_activities_locked, _historical_domains, _merge_lead_patch, _next_lead_id
from yslg.store.jsonl import _atomic_write_text, _write_jsonl, data_lock
from yslg.util import _read_json_arg, norm_domain, now_iso, today_str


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
