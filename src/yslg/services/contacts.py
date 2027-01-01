# -*- coding: utf-8 -*-
"""contact add/update/reassign use cases."""

from yslg.config import contact_path, lead_path
from yslg.contracts.schema import _assert_schema
from yslg.domain.records import _contact_eligible_now, _lead_primary, _normalize_contact_record, _normalize_lead_record, _sync_lead_contact
from yslg.domain.rules import EMAIL_RE, _next_dates
from yslg.output import emit, fail
from yslg.services.crm_core import _act, _active_suppressions, _all_contacts, _all_leads, _append_activities_locked, _apply_status_locked, _next_contact_id
from yslg.store.jsonl import _write_jsonl, data_lock
from yslg.util import _read_json_arg, today_str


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
