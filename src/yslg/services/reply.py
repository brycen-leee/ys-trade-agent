# -*- coding: utf-8 -*-
"""reply/bounce logging, suppression list, reassign-contact use cases."""

from yslg.config import contact_path, lead_path, suppression_path
from yslg.contracts.schema import _assert_schema, _schema
from yslg.domain.records import _lead_primary
from yslg.domain.rules import TRANSITIONS
from yslg.output import emit, fail
from yslg.services.crm_core import ReassignUnavailable, _act, _active_suppressions, _add_suppression_locked, _all_contacts, _all_leads, _append_activities_locked, _apply_status_locked, _reassign_internal
from yslg.store.jsonl import _load_jsonl, _write_jsonl, data_lock
from yslg.util import _read_json_arg, norm_domain, now_iso, today_str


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
