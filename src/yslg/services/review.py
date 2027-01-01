# -*- coding: utf-8 -*-
"""review card rendering, submit-review, approve-email, status transitions."""
import datetime as dt
import json

from yslg.config import DRAFTS_DIR, lead_path
from yslg.contracts.schema import _assert_schema
from yslg.domain.rules import EMAIL_CONF_ZH, _next_dates
from yslg.output import emit, fail
from yslg.services.crm_core import _act, _active_suppressions, _all_camps, _all_contacts, _all_leads, _append_activities_locked, _apply_status_locked, _draft_hash, _load_draft_for, _review_readiness
from yslg.store.jsonl import _atomic_write_json, _write_jsonl, data_lock
from yslg.util import today_str


def cmd_crm_status(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        date_str = args.date or today_str()
        try:
            dt.date.fromisoformat(date_str)
        except Exception:
            fail({"error": "invalid_date", "value": date_str})
        draft_obj = _load_draft_for(lead["lead_id"], draft_arg=args.draft) if args.draft else None
        out = _apply_status_locked(lead, args.to, date_str, acts, reason=args.reason, until=args.until,
                                   next_action=args.next_action, next_date=args.next_date, force=args.force,
                                   operator=args.operator, amount=args.amount, draft=draft_obj,
                                   contacts=contacts, sup=_active_suppressions())
        _write_jsonl(lead_path(), leads)
        _append_activities_locked(acts, date_str)
        emit(out)


def _build_review_card(lead, draft, contacts, camp, ready):
    cs = [c for c in contacts if c.get("lead_id") == lead.get("lead_id")]
    contact = ready.get("contact")
    if not contact:
        contact = next((c for c in cs if c.get("is_primary")), None) or (cs[0] if cs else None)
    cblk = None
    if contact:
        st = contact.get("email_status")
        age = None
        try:
            age = (dt.date.today() - dt.date.fromisoformat(str(contact.get("checked_at"))[:10])).days
        except Exception:
            pass
        cblk = {"contact_id": contact.get("contact_id"), "name": contact.get("full_name"),
                "title": contact.get("job_title"), "email": contact.get("email"), "email_status": st,
                "confidence": EMAIL_CONF_ZH.get(st), "outreach_eligible": contact.get("outreach_eligible"),
                "checked_at": contact.get("checked_at"), "checked_age_days": age,
                "email_source_url": contact.get("email_source_url"),
                "contact_source_url": contact.get("contact_source_url"),
                "linkedin_profile_url": contact.get("linkedin_profile_url"),
                "phone": contact.get("phone"), "whatsapp": contact.get("whatsapp")}
    eb = lead.get("email_brief") or {}
    opps = []
    for o in (lead.get("component_opportunities") or [])[:3]:
        if isinstance(o, dict):
            opps.append({"component": o.get("component_name") or o.get("component"), "fit": o.get("fit_level")})
        elif o:
            opps.append(o)
    ev = [{"claim": e.get("claim"), "source_url": e.get("source_url")}
          for e in (lead.get("evidence") or [])[:3] if isinstance(e, dict)]
    dblk = None
    if draft:
        dblk = {k: draft.get(k) for k in ("lead_id", "contact_id", "language", "subject", "alt_subjects", "body", "followups", "draft_status")}
    return {
        "lead_id": lead.get("lead_id"), "campaign_id": lead.get("campaign_id"), "status": lead.get("status"),
        "company": {
            "name": lead.get("company_name"),
            "website": lead.get("website") or (("https://" + lead["domain"]) if lead.get("domain") else None),
            "country": lead.get("country"),
            "overview": lead.get("main_business") or lead.get("one_liner") or None,
            "customer_type": " / ".join(x for x in [lead.get("upstream_role"), lead.get("account_segment")] if x) or lead.get("customer_type_guess"),
            "source": {"channel": lead.get("source_channel"), "query": lead.get("query_used"), "url": lead.get("lead_source_url")},
        },
        "scenario": {"code": lead.get("scenario_code") or lead.get("segment_l3") or (camp or {}).get("scenario_code"),
                     "market_path": lead.get("market_path") or (camp or {}).get("market_path"),
                     "search_language": (camp or {}).get("search_language")},
        "evaluation": {
            "grade": lead.get("grade"), "total_score": lead.get("total_score"), "tier": lead.get("tier"),
            "decision": lead.get("decision"), "pages_checked": lead.get("pages_checked"),
            "their_product": eb.get("their_product"), "part_hypothesis": eb.get("part_hypothesis"),
            "buying_context": eb.get("buying_context"), "yongsheng_proof": eb.get("yongsheng_proof"),
            "hook": lead.get("hook") or eb.get("hook"),
            "hook_source_url": lead.get("hook_source_url") or eb.get("hook_source_url"),
            "opportunities": opps, "evidence": ev, "why": lead.get("rationale"),
        },
        "contact": cblk or {"name": lead.get("contact_name"), "email": lead.get("contact_email"), "outreach_eligible": False},
        "draft": dblk, "lint": ready.get("lint"), "readiness": {"ok": ready["ok"], "issues": ready["issues"]},
    }


def _card_for_lead(lead, draft, contacts, camps=None, sup=None, date_str=None):
    camps = camps if camps is not None else _all_camps()
    camp = next((c for c in camps if c.get("campaign_id") == lead.get("campaign_id")), None)
    ready = _review_readiness(lead, draft, contacts, sup if sup is not None else _active_suppressions(), date_str or today_str())
    return _build_review_card(lead, draft, contacts, camp, ready)


CONFIRM_LINE = "请确认或修改以上内容，回复后我再继续；未确认前我不会进入下一步。"


def _cv(x):
    if x is None or x == "" or x == [] or x == {}:
        return "—"
    if isinstance(x, bool):
        return "是" if x else "否"
    return str(x)


def _render_card_md(card):
    """把确认卡 JSON 渲染为固定五段 Markdown 文本（与技能 §确认点② 口径一致）。"""
    co = card.get("company") or {}
    sc = card.get("scenario") or {}
    ev = card.get("evaluation") or {}
    ct = card.get("contact") or {}
    dr = card.get("draft") or {}
    ln = card.get("lint") or {}
    src = co.get("source") or {}
    out = []
    out.append("#### 【%s】%s｜%s｜%s档 %s分｜%s" % (
        _cv(card.get("lead_id")), _cv(co.get("name")), _cv(co.get("country")),
        _cv(ev.get("grade")), _cv(ev.get("total_score")), _cv(card.get("status"))))
    out.append("**① 公司**：%s｜官网 %s｜%s｜概况：%s｜客户类型：%s｜来源：%s｜搜索词：`%s`｜首见链接：%s｜场景：%s%s" % (
        _cv(co.get("name")), _cv(co.get("website")), _cv(co.get("country")), _cv(co.get("overview")),
        _cv(co.get("customer_type")), _cv(src.get("channel")), _cv(src.get("query")), _cv(src.get("url")),
        _cv(sc.get("code")), ("｜" + str(sc.get("market_path"))) if sc.get("market_path") else ""))
    opps = "；".join("%s(%s)" % (_cv(o.get("component")), _cv(o.get("fit")))
                     for o in (ev.get("opportunities") or []) if isinstance(o, dict))
    evs = "；".join("[%s](%s)" % (_cv(e.get("claim")), _cv(e.get("source_url")))
                    for e in (ev.get("evidence") or []) if isinstance(e, dict))
    out.append("**② 评估**：%s档 / %s分 / %s｜their_product：%s｜part_hypothesis：%s｜buying_context：%s｜yongsheng_proof：%s｜hook：%s（%s）｜零件机会：%s｜证据：%s" % (
        _cv(ev.get("grade")), _cv(ev.get("total_score")), _cv(ev.get("decision")),
        _cv(ev.get("their_product")), _cv(ev.get("part_hypothesis")), _cv(ev.get("buying_context")),
        _cv(ev.get("yongsheng_proof")), _cv(ev.get("hook")), _cv(ev.get("hook_source_url")),
        opps or "—", evs or "—"))
    c3 = "**③ 联系人**：%s｜%s｜%s｜%s（%s）｜checked_at：%s｜联系人来源：%s｜邮箱来源：%s" % (
        _cv(ct.get("name")), _cv(ct.get("title")), _cv(ct.get("email")), _cv(ct.get("confidence")),
        _cv(ct.get("email_status")), _cv(ct.get("checked_at")), _cv(ct.get("contact_source_url")),
        _cv(ct.get("email_source_url")))
    extra = []
    if ct.get("phone"):
        extra.append("电话：" + str(ct.get("phone")))
    if ct.get("whatsapp"):
        extra.append("WhatsApp：" + str(ct.get("whatsapp")))
    if ct.get("linkedin_profile_url"):
        extra.append("LinkedIn：" + str(ct.get("linkedin_profile_url")))
    if ct.get("contact_id"):
        extra.append("contact_id：" + str(ct.get("contact_id")))
    if ct.get("outreach_eligible") is not None:
        extra.append("outreach_eligible：" + _cv(ct.get("outreach_eligible")))
    out.append(c3 + ("｜" + "｜".join(extra) if extra else ""))
    alt = dr.get("alt_subjects") or []
    out.append("**④ 邮件**（%s，默认无签名，词数 %s，lint.ok=%s）" % (
        _cv(dr.get("language")), _cv(ln.get("word_count")), _cv(ln.get("ok"))))
    out.append("主标题：%s｜备选1：%s｜备选2：%s" % (
        _cv(dr.get("subject")),
        _cv(alt[0] if len(alt) > 0 else None),
        _cv(alt[1] if len(alt) > 1 else None)))
    out.append("正文：")
    for line in str(dr.get("body") or "").splitlines():
        out.append("> " + line)
    out.append("**⑤ 跟进**：")
    for f in (dr.get("followups") or []):
        if isinstance(f, dict):
            out.append("- Day %s：%s" % (_cv(f.get("day")), _cv(f.get("body"))))
    if card.get("draft_hash"):
        out.append("draft_hash：%s" % card.get("draft_hash"))
    issues = (card.get("readiness") or {}).get("issues") or []
    if issues:
        out.append("readiness.issues：%s" % json.dumps(issues, ensure_ascii=False))
    out.append(CONFIRM_LINE)
    return "\n".join(out)


def cmd_crm_review_card(args):
    with data_lock():
        lead = next((r for r in _all_leads() if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        draft = _load_draft_for(args.lead_id, draft_arg=args.draft)
        card = _card_for_lead(lead, draft, _all_contacts())
    if getattr(args, "markdown", False):
        print(_render_card_md(card))
    else:
        emit(card, args.pretty)


def cmd_crm_review_cards(args):
    cards, missing = [], []
    with data_lock():
        leads = {r.get("lead_id"): r for r in _all_leads()}
        contacts, camps, sup = _all_contacts(), _all_camps(), _active_suppressions()
        for lid in args.lead_ids:
            lead = leads.get(lid)
            if not lead:
                missing.append(lid)
                continue
            cards.append(_card_for_lead(lead, _load_draft_for(lid), contacts, camps, sup))
    if missing:
        fail({"error": "lead_not_found", "lead_ids": missing})
    if getattr(args, "markdown", False):
        print("\n\n".join(_render_card_md(c) for c in cards))
    else:
        emit({"count": len(cards), "cards": cards}, args.pretty)


def cmd_crm_submit_review(args):
    with data_lock():
        leads, contacts, acts = _all_leads(), _all_contacts(), []
        sup = _active_suppressions()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        if lead.get("status") not in ("已挖联系人", "信待审核"):
            fail({"error": "submit_review_status_invalid", "current_status": lead.get("status"),
                  "allowed": ["已挖联系人", "信待审核"], "hint": "草稿入库审核需处于 已挖联系人/信待审核；换联系人用 reassign-contact"})
        draft = _load_draft_for(args.lead_id, draft_arg=args.draft)
        if not draft:
            fail({"error": "draft_missing", "lead_id": args.lead_id})
        draft.setdefault("draft_status", "needs_review")
        ready = _review_readiness(lead, draft, contacts, sup, today_str())
        if not ready["ok"]:
            fail({"error": "review_gate_blocked", "lead_id": args.lead_id, "readiness": ready["issues"], "lint": ready["lint"]})
        _atomic_write_json(DRAFTS_DIR() / (lead["lead_id"] + ".json"), draft)
        dh = _draft_hash(draft)
        lead["active_contact_id"] = ready["contact"]["contact_id"]
        lead["active_draft_hash"] = dh
        lead["last_updated"] = today_str()
        lead.pop("task_override", None)
        if lead.get("status") == "已挖联系人":
            _apply_status_locked(lead, "信待审核", today_str(), acts, draft=draft, contacts=contacts, sup=sup)
        else:
            na, nd = _next_dates("信待审核", today_str(), lead)
            lead["next_action"], lead["next_action_date"] = na, nd
            acts.append(_act(lead, "email_drafted", "确认点②草稿更新（重新审核）", today_str(),
                             {"contact_id": lead["active_contact_id"], "draft_hash": dh,
                              "subject": draft.get("subject"), "word_count": ready["lint"].get("word_count")},
                             "agent", lead["active_contact_id"]))
        _assert_schema(lead, "lead_record.v3.schema.json", lead["lead_id"])
        _write_jsonl(lead_path(), leads)
        _append_activities_locked(acts, today_str())
        card = _card_for_lead(lead, draft, contacts, sup=sup)
        card["draft_hash"] = dh
    if getattr(args, "markdown", False):
        print(_render_card_md(card))
    else:
        emit(card, args.pretty)


def cmd_crm_approve_email(args):
    with data_lock():
        leads, contacts = _all_leads(), _all_contacts()
        lead = next((r for r in leads if r.get("lead_id") == args.lead_id), None)
        if not lead:
            fail({"error": "lead_not_found", "lead_id": args.lead_id})
        if lead.get("status") != "信待审核":
            fail({"error": "approve_email_status_invalid", "status": lead.get("status"), "expected": "信待审核"})
        draft = _load_draft_for(lead["lead_id"])
        if not draft:
            fail({"error": "draft_missing", "lead_id": lead["lead_id"]})
        dh = _draft_hash(draft)
        ready = _review_readiness(lead, draft, contacts, _active_suppressions(), today_str())
        if not ready["ok"] or dh != lead.get("active_draft_hash"):
            fail({"error": "approve_email_precondition_failed",
                  "readiness": ready["issues"], "draft_hash_matches": dh == lead.get("active_draft_hash")})
        _append_activities_locked([
            _act(lead, "email_approved", "确认点②：用户逐封批准开发信（发送仍由用户手动完成）", today_str(),
                 {"approved": True, "draft_hash": dh, "contact_id": lead["active_contact_id"],
                  "recipient": ready["contact"]["email"], "subject": draft.get("subject")},
                 args.operator or "user", lead["active_contact_id"])
        ], today_str())
        emit({"approved": True, "lead_id": lead["lead_id"], "draft_hash": dh, "contact_id": lead["active_contact_id"],
              "recipient": ready["contact"]["email"],
              "next_step": "请用户在邮箱客户端手动发送；确认发出后运行 crm status %s --to 已发送" % lead["lead_id"]})
