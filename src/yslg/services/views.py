# -*- coding: utf-8 -*-
"""read-only projections for the local workbench: board / calendar / review queue / campaigns / patches."""
import datetime as dt

from yslg.config import DATA
from yslg.domain.rules import EMAIL_CONF_ZH, TERMINAL
from yslg.domain.state_machine import LIFECYCLE_ORDER, lifecycle_of
from yslg.services.cards import lead_card
from yslg.services.crm_core import _all_acts, _all_camps, _all_contacts, _all_leads
from yslg.store.jsonl import _load_jsonl, data_lock
from yslg.util import today_str

HIDDEN_FROM_QUEUE = TERMINAL | {"已评估-剔除"}


def board(date_str=None):
    date = date_str or today_str()
    with data_lock():
        leads, acts = _all_leads(), _all_acts()
    cols = {lc: [] for lc in LIFECYCLE_ORDER}
    for lead in leads:
        card = lead_card(lead, acts, date)
        cols.setdefault(card["lifecycle"], []).append(card)
    for lc in cols:
        cols[lc].sort(key=lambda c: (c.get("overdue") is not True, c.get("next_touch_at") or "9999", c["lead_id"]))
    return {"date": date, "columns": [{"lifecycle": lc, "count": len(cols[lc]), "cards": cols[lc]}
                                      for lc in cols]}


def calendar(date_str=None, days=14):
    date_str = date_str or today_str()
    try:
        start = dt.date.fromisoformat(date_str)
    except Exception:
        start = dt.date.today()
    days = max(0, min(int(days or 14), 60))
    end = start + dt.timedelta(days=days)
    with data_lock():
        leads, acts = _all_leads(), _all_acts()
    buckets, overdue = {}, []
    for lead in leads:
        card = lead_card(lead, acts, start.isoformat())
        if card["status"] in HIDDEN_FROM_QUEUE:
            continue
        nt = card.get("next_touch_at")
        if not nt:
            continue
        try:
            d = dt.date.fromisoformat(str(nt)[:10])
        except Exception:
            continue
        if d < start:
            overdue.append(card)
        elif d <= end:
            buckets.setdefault(d.isoformat(), []).append(card)
    overdue.sort(key=lambda c: (c.get("next_touch_at") or "", c["lead_id"]))
    day_list = []
    for i in range(days + 1):
        iso = (start + dt.timedelta(days=i)).isoformat()
        day_list.append({"date": iso, "cards": buckets.get(iso, [])})
    return {"start": start.isoformat(), "end": end.isoformat(), "days": day_list, "overdue": overdue}


def review_queue(date_str=None):
    date = date_str or today_str()
    with data_lock():
        leads, acts = _all_leads(), _all_acts()
    cards = [lead_card(lead, acts, date) for lead in leads if lead.get("status") == "信待审核"]
    cards.sort(key=lambda c: (c.get("next_touch_at") or "", c["lead_id"]))
    return {"date": date, "count": len(cards), "cards": cards}


def campaign_list():
    with data_lock():
        camps, leads = _all_camps(), _all_leads()
    counts = {}
    for l in leads:
        cid = l.get("campaign_id")
        counts[cid] = counts.get(cid, 0) + 1
    return {"campaigns": [{"campaign_id": c.get("campaign_id"), "product_sold": c.get("product_sold"),
                           "region_target": c.get("region_target"), "scenario_code": c.get("scenario_code"),
                           "status": c.get("status"), "leads": counts.get(c.get("campaign_id"), 0)}
                          for c in camps]}


def patch_list():
    with data_lock():
        rows = _load_jsonl(DATA / "patches.jsonl")
    rows = sorted(rows, key=lambda r: (str(r.get("proposed_at") or ""), str(r.get("patch_id") or "")), reverse=True)
    return {"count": len(rows), "patches": rows}


SORT_KEYS = ("next_touch", "overdue", "followup", "company", "updated")


def _sort_cards(cards, sort):
    if sort == "overdue":
        return sorted(cards, key=lambda c: (not c.get("overdue"), c.get("next_touch_at") or "9999", c["lead_id"]))
    if sort == "followup":
        return sorted(cards, key=lambda c: (c.get("followup_day") is None, -(c.get("followup_day") or 0), c["lead_id"]))
    if sort == "company":
        return sorted(cards, key=lambda c: ((c.get("company_name") or "").lower(), c["lead_id"]))
    if sort == "updated":
        return sorted(cards, key=lambda c: (str(c.get("last_updated") or ""), c["lead_id"]), reverse=True)
    # default: next_touch (overdue first, then due date)
    return sorted(cards, key=lambda c: (not c.get("overdue"), c.get("next_touch_at") or "9999", c["lead_id"]))


def leads_index(date_str=None, q="", lifecycle="", sort="next_touch", campaign="", overdue="", tier="", outreach=""):
    """All leads as cards with search / field-level filters / sort."""
    date = date_str or today_str()
    ql = (q or "").strip().lower()
    sort = sort if sort in SORT_KEYS else "next_touch"
    with data_lock():
        leads, acts = _all_leads(), _all_acts()
    cards = []
    for lead in leads:
        if lifecycle and lifecycle_of(lead.get("status") or "待筛选") != lifecycle:
            continue
        if campaign and (lead.get("campaign_id") or "") != campaign:
            continue
        card = lead_card(lead, acts, date)
        if overdue in ("1", "0") and bool(card.get("overdue")) != (overdue == "1"):
            continue
        if tier and (card.get("tier") or "") != tier:
            continue
        if outreach == "1" and not (card.get("contact") or {}).get("outreach_ready"):
            continue
        if ql:
            ct = card.get("contact") or {}
            hay = " ".join(str(x or "") for x in (
                card.get("lead_id"), card.get("company_name"), card.get("domain"), card.get("country"),
                ct.get("name"), ct.get("email"), card.get("hook"), card.get("next_action"),
                card.get("campaign_id"))).lower()
            if ql not in hay:
                continue
        cards.append(card)
    cards = _sort_cards(cards, sort)
    return {"date": date, "query": q or "", "lifecycle": lifecycle or "", "sort": sort,
            "campaign": campaign or "", "overdue": overdue or "", "tier": tier or "", "outreach": outreach or "",
            "count": len(cards), "total": len(leads), "lifecycles": LIFECYCLE_ORDER, "cards": cards}


def timeline(lead_id, limit=50):
    with data_lock():
        acts = _all_acts()
    rows = [a for a in acts if a.get("lead_id") == lead_id]
    rows.sort(key=lambda a: (str(a.get("activity_date") or ""), str(a.get("activity_id") or "")), reverse=True)
    return [{"activity_id": a.get("activity_id"), "date": a.get("activity_date"), "type": a.get("activity_type"),
             "summary": a.get("summary"), "operator": a.get("operator"), "payload": a.get("payload")}
            for a in rows[:limit]]


def contacts_list(q="", outreach=""):
    """All contacts with joined lead context (People view)."""
    ql = (q or "").strip().lower()
    with data_lock():
        leads, contacts = _all_leads(), _all_contacts()
    leads_by = {l.get("lead_id"): l for l in leads}
    out = []
    for c in contacts:
        lead = leads_by.get(c.get("lead_id")) or {}
        rec = {
            "contact_id": c.get("contact_id"),
            "lead_id": c.get("lead_id"),
            "full_name": c.get("full_name"),
            "job_title": c.get("job_title"),
            "email": c.get("email"),
            "email_status": c.get("email_status"),
            "email_confidence": EMAIL_CONF_ZH.get(c.get("email_status")) if c.get("email_status") else None,
            "outreach_eligible": bool(c.get("outreach_eligible")),
            "is_primary": bool(c.get("is_primary")),
            "checked_at": c.get("checked_at"),
            "contact_source_url": c.get("contact_source_url"),
            "email_source_url": c.get("email_source_url"),
            "phone": c.get("phone"),
            "linkedin_profile_url": c.get("linkedin_profile_url"),
            "company_name": lead.get("company_name"),
            "domain": lead.get("domain"),
            "country": lead.get("country"),
            "lead_lifecycle": lifecycle_of(lead.get("status") or "待筛选") if lead else None,
            "lead_status": lead.get("status"),
        }
        if outreach == "1" and not rec["outreach_eligible"]:
            continue
        if ql:
            hay = " ".join(str(x or "") for x in (
                rec["full_name"], rec["job_title"], rec["email"], rec["company_name"],
                rec["domain"], rec["lead_id"], rec["contact_id"])).lower()
            if ql not in hay:
                continue
        out.append(rec)
    out.sort(key=lambda r: (not r["is_primary"], (r.get("company_name") or "").lower(), r.get("contact_id") or ""))
    return {"query": q or "", "outreach": outreach or "", "count": len(out), "total": len(contacts), "contacts": out}
