# -*- coding: utf-8 -*-
"""shared CRM transaction internals (ids, activities, status application, readiness)."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import re
import sys
import uuid

from yslg.config import DATA, DRAFTS_DIR, activity_path, campaign_path, contact_path, dedupe_path, lead_path, suppression_path
from yslg.contracts.schema import _assert_schema
from yslg.domain.lint import _email_lint
from yslg.domain.records import _contact_eligible_now, _is_contact_fresh, _lead_primary, _normalize_lead_record, _sync_lead_contact
from yslg.domain.rules import ELIGIBLE_EMAIL, LOST_REASONS, STATUS_ORDER, TERMINAL, TRANSITIONS, _next_dates
from yslg.domain.suppression import _email_suppressed
from yslg.output import fail
from yslg.store.jsonl import _atomic_write_json, _load_jsonl, _write_jsonl
from yslg.util import norm_domain, now_iso, sha256_text, today_str


def _all_leads():
    return _load_jsonl(lead_path())


def _all_contacts():
    return _load_jsonl(contact_path())


def _all_camps():
    return _load_jsonl(campaign_path())


def _all_acts():
    return _load_jsonl(activity_path())


def _active_suppressions(rows=None):
    rows = _load_jsonl(suppression_path()) if rows is None else rows
    return [r for r in rows if r.get("active", True)]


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
