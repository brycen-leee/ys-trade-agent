# -*- coding: utf-8 -*-
"""Lead card projection: derived status fields (lifecycle, sequence step, follow-up day,
next touch, overdue) computed from lead + sequence config, never from LLM text (pure)."""
import datetime as dt
import re

from yslg.domain.rules import ELIGIBLE_EMAIL, EMAIL_CONF_ZH, TERMINAL
from yslg.domain.schedule import normalize_sequences
from yslg.domain.state_machine import allowed_targets, lifecycle_of, sequence_step_of

DONE_AFTER_REPLY = ("已回复", "报价中", "已成交")
NOT_IN_QUEUE = TERMINAL | {"已评估-剔除"}


def _days_between(date_str, other_str):
    try:
        return (dt.date.fromisoformat(str(date_str)[:10]) - dt.date.fromisoformat(str(other_str)[:10])).days
    except Exception:
        return None


def _step_date_field(step):
    m = re.search(r"(\d+)$", str(step or ""))
    return "followup%s_date" % m.group(1) if m else None


def build_card(lead, date_str, seq=None, recent_activities=None):
    s = normalize_sequences(seq)
    status = lead.get("status") or "待筛选"
    anchor = lead.get("thread_first_sent_date") or lead.get("first_email_date") or None
    followup_day = _days_between(date_str, anchor) if anchor else None
    next_touch_at = lead.get("next_action_date") or None
    in_queue = status not in NOT_IN_QUEUE
    overdue = bool(next_touch_at and next_touch_at < date_str and in_queue)
    overdue_days = _days_between(date_str, next_touch_at) if overdue else None

    step_names = [f["step"] for f in s["followups"]]
    cur_idx = None
    if status == "已发送":
        cur_idx = -1
    elif status in step_names:
        cur_idx = step_names.index(status)
    plan = []
    for i, f in enumerate(s["followups"]):
        due = None
        if anchor:
            due = (dt.date.fromisoformat(str(anchor)[:10]) + dt.timedelta(days=f["day"])).isoformat()
        field = _step_date_field(f["step"])
        done = bool(field and lead.get(field))
        if cur_idx is not None and cur_idx >= 0 and i <= cur_idx:
            done = True
        if status in DONE_AFTER_REPLY:
            done = True
        plan.append({"step": f["step"], "day": f["day"], "due": due, "done": done})

    email_status = lead.get("contact_email_status")
    contact = {
        "name": lead.get("contact_name"),
        "title": lead.get("contact_title"),
        "email": lead.get("contact_email"),
        "email_status": email_status,
        "email_confidence": EMAIL_CONF_ZH.get(email_status) if email_status else None,
        "outreach_ready": bool(email_status in ELIGIBLE_EMAIL and lead.get("contact_email")),
    }
    paused = None
    if status == "暂停":
        paused = {"reason": lead.get("pause_reason"), "until": lead.get("pause_until")}
    eb = lead.get("email_brief") or {}
    return {
        "as_of": date_str,
        "lead_id": lead.get("lead_id"),
        "company_name": lead.get("company_name"),
        "domain": lead.get("domain"),
        "website": lead.get("website"),
        "country": lead.get("country"),
        "campaign_id": lead.get("campaign_id"),
        "owner": lead.get("owner"),
        "lifecycle": lifecycle_of(status),
        "status": status,
        "sequence_step": sequence_step_of(status),
        "allowed_targets": allowed_targets(status, lead),
        "followup_day": followup_day,
        "touch_anchor": anchor,
        "next_touch_at": next_touch_at,
        "overdue": overdue,
        "overdue_days": overdue_days,
        "next_action": lead.get("next_action") or "",
        "tier": lead.get("tier"),
        "grade": lead.get("grade"),
        "fit_score": lead.get("fit_score") if lead.get("fit_score") is not None else lead.get("total_score"),
        "decision": lead.get("decision"),
        "contact": contact,
        "hook": lead.get("hook") or eb.get("hook"),
        "source_url": lead.get("lead_source_url"),
        "schedule": plan,
        "paused": paused,
        "draft_hash": lead.get("active_draft_hash"),
        "last_updated": lead.get("last_updated"),
        "recent_activities": recent_activities or [],
    }
