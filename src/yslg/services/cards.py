# -*- coding: utf-8 -*-
"""lead card / follow-up queue views over the CRM store (read-only projections)."""
import datetime as dt

from yslg.config import workbench_url
from yslg.domain.cards import build_card
from yslg.knowledge.loader import load_sequences
from yslg.output import fail
from yslg.services.crm_core import _all_acts, _all_leads
from yslg.services.queries import build_today_data
from yslg.store.jsonl import data_lock
from yslg.util import today_str


def _recent_acts(acts, lead_id, limit=3):
    rows = [a for a in acts if a.get("lead_id") == lead_id]
    rows.sort(key=lambda a: (str(a.get("activity_date") or ""), str(a.get("activity_id") or "")), reverse=True)
    return [{"date": a.get("activity_date"), "type": a.get("activity_type"),
             "summary": a.get("summary"), "operator": a.get("operator")} for a in rows[:limit]]


def lead_card(lead, acts, date_str):
    card = build_card(lead, date_str, seq=load_sequences(),
                      recent_activities=_recent_acts(acts, lead.get("lead_id")))
    url = workbench_url(lead.get("lead_id") or "")
    if url:
        card["workbench_url"] = url
    return card


def get_card(lead_id, date_str=None):
    date = date_str or today_str()
    _check_date(date)
    with data_lock():
        leads, acts = _all_leads(), _all_acts()
        lead = next((r for r in leads if r.get("lead_id") == lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": lead_id})
        return lead_card(lead, acts, date)


def _check_date(date_str):
    try:
        dt.date.fromisoformat(str(date_str))
    except Exception:
        fail({"error": "invalid_date", "value": date_str})


def _cards_for_tasks(date, data, leads, acts):
    leads_by = {r.get("lead_id"): r for r in leads}
    cards = []
    for t in data["tasks"]:
        lead = leads_by.get(t["lead_id"])
        if not lead:
            continue
        c = lead_card(lead, acts, date)
        c["task_action"] = t.get("action")
        c["task_due"] = t.get("due")
        c["task_overdue"] = t.get("overdue")
        c["send_ready"] = t.get("send_ready")
        c["recipient"] = t.get("recipient")
        cards.append(c)
    return cards


def today_cards(date_str=None):
    """Due queue as of `date` rendered as card projections (read-only, idempotent)."""
    date = date_str or today_str()
    _check_date(date)
    data, leads, acts = build_today_data(date)
    cards = _cards_for_tasks(date, data, leads, acts)
    return {"date": date, "count": len(cards),
            "overdue_count": sum(1 for c in cards if c.get("task_overdue")), "cards": cards}


def tick(date_str=None):
    return today_cards(date_str)
