# -*- coding: utf-8 -*-
"""quote decision use case (confirm gate 3)."""

from yslg.config import lead_path
from yslg.contracts.schema import _assert_schema
from yslg.output import emit, fail
from yslg.services.crm_core import _act, _active_suppressions, _all_contacts, _all_leads, _append_activities_locked, _apply_status_locked
from yslg.store.jsonl import _write_jsonl, data_lock
from yslg.util import _read_json_arg, today_str


def cmd_crm_decide_quote(args):
    with data_lock():
        payload = _read_json_arg(args.input)
        if not isinstance(payload, dict):
            fail({"error": "quote_input_must_be_object"})
        amt = payload.get("quote_amount_usd", payload.get("amount"))
        if isinstance(amt, bool) or not isinstance(amt, (int, float)) or amt <= 0:
            fail({"error": "quote_amount_required", "hint": "确认点③需用户提供正的 quote_amount_usd"})
        leads, acts = _all_leads(), []
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        lead["quote_amount_usd"] = float(amt) if isinstance(amt, float) and not amt.is_integer() else int(amt)
        for k in ("currency", "payment_terms", "moq", "delivery_terms", "quote_note"):
            if payload.get(k) is not None:
                lead[k] = payload[k]
        lead["quote_date"] = args.date or today_str()
        lead["last_updated"] = lead["quote_date"]
        if lead.get("status") == "已回复" and not args.record_only:
            out = _apply_status_locked(lead, "报价中", lead["quote_date"], acts, contacts=_all_contacts(), sup=_active_suppressions())
        else:
            out = {"status": lead.get("status"), "record_only": True}
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(lead_path(), leads)
        new_acts = [_act(lead, "quoted", "确认点③报价拍板：%s USD" % lead["quote_amount_usd"], lead["quote_date"],
                         dict(payload, quote_amount_usd=lead["quote_amount_usd"]), "user")] + acts
        _append_activities_locked(new_acts, lead["quote_date"])
        emit({"lead_id": lead["lead_id"], "quote_amount_usd": lead["quote_amount_usd"], "quote_date": lead["quote_date"],
              "status": lead.get("status"), "transition": out})
