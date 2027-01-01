# -*- coding: utf-8 -*-
"""today queue and funnel review queries."""
import re

from yslg.domain.records import _contact_eligible_now
from yslg.domain.rules import TERMINAL
from yslg.output import emit
from yslg.services.crm_core import _active_suppressions, _all_acts, _all_contacts, _all_leads
from yslg.store.jsonl import data_lock
from yslg.util import today_str


TODAY_ACTIONS = {
    "已挖联系人": "写首封并提交确认卡", "信待审核": "确认点②审核开发信",
    "已发送": "发跟进1", "跟进1": "发跟进2", "跟进2": "发跟进3",
    "跟进3": "收尾：宽限期满无回复则放弃", "已回复": "推进报价（确认点③）", "报价中": "跟进报价结果",
}


def _today_tasks(today, leads, contacts, sup):
    prim = {}
    for c in contacts:
        if c.get("is_primary"):
            prim[c["lead_id"]] = c
    cs_by_lead = {}
    for c in contacts:
        cs_by_lead.setdefault(c.get("lead_id"), []).append(c)
    tasks = []
    for r in leads:
        st = r.get("status", "")
        if st in TERMINAL:
            continue
        if st == "暂停":
            pu = r.get("pause_until") or ""
            if pu and pu <= today:
                tasks.append({"lead_id": r["lead_id"], "company": r.get("company_name"),
                              "website": r.get("website"), "country": r.get("country_iso2") or r.get("country"),
                              "status": st, "action": "暂停到期：确认恢复或继续暂停", "next_action": r.get("next_action") or "",
                              "due": pu, "overdue": pu < today, "recipient": "", "send_ready": False})
            continue
        nd = r.get("next_action_date") or ""
        if not nd or nd > today:
            continue
        due = True
        if r.get("task_override"):
            action = r["task_override"]
        elif st == "待筛选":
            if r.get("decision") == "nurture":
                action = "C档人工复核/培育（暂不挖联系人）"
            elif r.get("decision") == "needs_manual_review":
                action = "人工复核/补证（见 next_action）"
            else:
                action = "S3 评估"
        else:
            action = TODAY_ACTIONS.get(st) or "检查线索下一步（见 next_action）"
        cs = cs_by_lead.get(r["lead_id"], [])
        chosen = prim.get(r["lead_id"])
        if st in ("已挖联系人", "信待审核") and r.get("active_contact_id"):
            ac = next((c for c in cs if c.get("contact_id") == r["active_contact_id"]), None)
            chosen = ac or chosen
        send_state = st in ("已挖联系人", "信待审核", "已发送", "跟进1", "跟进2")
        recip, send_ready = "", None
        if send_state:
            ok_c = chosen if _contact_eligible_now(chosen, today, sup) else None
            if not ok_c:
                ok_c = next((c for c in cs if _contact_eligible_now(c, today, sup)), None)
            if ok_c:
                recip, send_ready = ok_c.get("email") or "", True
            else:
                recip, send_ready = "", False
                if st in ("已挖联系人", "信待审核"):
                    action = "无当前可发邮箱：先补验证/切换联系人"
        elif st in ("已回复", "报价中"):
            recip = (chosen or {}).get("email") or r.get("contact_email") or ""
        tasks.append({"lead_id": r["lead_id"], "company": r.get("company_name"), "website": r.get("website"),
                      "country": r.get("country_iso2") or r.get("country"), "status": st, "action": action,
                      "next_action": r.get("next_action") or "", "due": nd, "overdue": nd < today,
                      "recipient": recip, "contact_id": (chosen or {}).get("contact_id") if not send_state else
                      (chosen["contact_id"] if chosen and send_ready and chosen.get("email") == recip else None),
                      "send_ready": send_ready})
    tasks.sort(key=lambda x: (not x["overdue"], x["due"], x["lead_id"]))
    return tasks


def build_today_data(today):
    """Locked read: (payload, leads, acts) shared by `crm today` and card/tick views."""
    with data_lock():
        leads, contacts, sup = _all_leads(), _all_contacts(), _active_suppressions()
        tasks = _today_tasks(today, leads, contacts, sup)
        return {"date": today, "count": len(tasks), "tasks": tasks}, leads, _all_acts()


def cmd_crm_today(args):
    today = args.date or today_str()
    data, _leads, _acts = build_today_data(today)
    tasks = data["tasks"]
    if getattr(args, "compact", False):
        by_action, by_status = {}, {}
        short = []
        for t in tasks:
            by_action[t["action"]] = by_action.get(t["action"], 0) + 1
            by_status[t["status"]] = by_status.get(t["status"], 0) + 1
            short.append({k: t.get(k) for k in ("lead_id", "company", "website", "status", "action",
                                                 "due", "overdue", "send_ready", "recipient")})
        emit({"date": today, "count": len(tasks), "overdue_count": sum(1 for t in tasks if t["overdue"]),
              "by_action": by_action, "by_status": by_status, "tasks": short}, args.pretty)
        return
    emit(data, args.pretty)

def _ever_status_sets(leads, acts):
    """返回每条线索曾到达状态集合（含当前状态与 status_changed 历史，剔除新线程假回退歧义）。"""
    ever = {r.get("lead_id"): set() for r in leads}
    for r in leads:
        s = ever.setdefault(r.get("lead_id"), set())
        if r.get("status"):
            s.add(r.get("status"))
        if r.get("first_email_date"):
            s.add("已发送")
        if r.get("reply_date") and r.get("reply_type") in ("正面询价", "索要更多资料"):
            s.add("已回复")
    for a in acts:
        lid = a.get("lead_id")
        if lid not in ever:
            continue
        p = a.get("payload") or {}
        for k in ("from", "to"):
            v = p.get(k)
            if isinstance(v, str):
                ever[lid].add(v)
        if a.get("activity_type") == "replied" and not p.get("auto_reply") and not p.get("bounce"):
            if p.get("reply_type") in ("正面询价", "索要更多资料"):
                ever[lid].add("已回复")
    return ever


QUALIFIED_STS = {"已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}


CONTACT_FOUND_STS = {"已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}


SENT_STS = {"已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"}


REPLIED_STS = {"已回复", "报价中", "已成交"}


QUOTED_STS = {"报价中", "已成交"}


def _funnel_metrics(leads, acts):
    ever = _ever_status_sets(leads, acts)
    won, quoted, replied, sent, cf, qual = set(), set(), set(), set(), set(), set()
    for l in leads:
        lid = l.get("lead_id")
        s = set(ever.get(lid) or set())
        if l.get("grade") in ("A", "B") and l.get("status") != "已评估-剔除" and l.get("decision") not in ("exclude", "low_priority"):
            s |= QUALIFIED_STS & {"已评估-入围"}
        if ("已成交" in s) or l.get("order_date"):
            won.add(lid)
        if (s & QUOTED_STS) or lid in won or l.get("quote_date"):
            quoted.add(lid)
        # 曾到达 已回复/报价中/已成交（s 中的 已回复 仅由当前状态或正面询价/资料类回复事件写入，婉拒/退订/暂无需求不算销售询盘回复）
        manual_reply = bool(s & REPLIED_STS) or lid in quoted
        if manual_reply or lid in quoted:
            replied.add(lid)
        if (s & SENT_STS) or l.get("first_email_date") or lid in replied:
            sent.add(lid)
        if (s & CONTACT_FOUND_STS) or lid in sent:
            cf.add(lid)
        if (s & QUALIFIED_STS) or l.get("grade") in ("A", "B") and l.get("decision") not in ("exclude", "low_priority") or lid in cf:
            qual.add(lid)
    # 强制漏斗单调包含关系，保证转化率在 0..100% 区间且口径自洽
    replied |= quoted
    sent |= replied
    cf |= sent
    qual |= cf
    q, c, s, rp = len(qual), len(cf), len(sent), len(replied)
    n = len(leads)

    cur_excl = sum(1 for l in leads if l.get("status") == "已评估-剔除")
    cur_lost = sum(1 for l in leads if l.get("status") == "已放弃")
    lost_after_reply = sum(1 for l in leads if l.get("status") == "已放弃" and l.get("lead_id") in replied)
    needs_rev = sum(1 for l in leads if l.get("decision") == "needs_manual_review" and l.get("status") == "待筛选")
    by_q = {}
    for l in leads:
        raw_q = (l.get("query_used") or "(none)").strip()
        base_q = re.sub(r"\s*@p\d+\b", "", raw_q, flags=re.I).strip() or "(none)"
        d = by_q.setdefault(base_q, {"n": 0, "qualified": 0})
        d["n"] += 1
        if l.get("lead_id") in qual:
            d["qualified"] += 1
    wasted_pairs = sorted([(k, v) for k, v in by_q.items() if v["n"] >= 3 and v["qualified"] == 0], key=lambda kv: -kv[1]["n"])
    today = today_str()
    overdue_a = [l for l in leads if l.get("grade") == "A" and l.get("status") not in (TERMINAL | {"暂停", "已评估-剔除"})
                 and (l.get("next_action_date") or "") and l["next_action_date"] < today]

    def pct(a, b):
        return round(100.0 * a / b, 1) if b else None
    return {
        "funnel": {"candidates": n, "qualified": q, "contact_found": c, "contacted": s, "sent": s, "replied": rp,
                   "quoted": len(quoted), "won": len(won), "excluded": cur_excl, "lost": cur_lost,
                   "lost_after_reply": lost_after_reply, "paused": sum(1 for l in leads if l.get("status") == "暂停"),
                   "needs_manual_review": needs_rev},
        "conversion_pct": {"cand_to_qualified": pct(q, n), "qualified_to_contact_found": pct(c, q),
                           "qualified_to_contacted": pct(c, q), "contact_found_to_sent": pct(s, c),
                           "contacted_to_sent": pct(s, c), "sent_to_replied": pct(rp, s)},
        "wasted_keywords": [k for k, _ in wasted_pairs[:10]],
        "wasted_keyword_stats": [{"query_base": k, "leads": v["n"]} for k, v in wasted_pairs[:5]],
        "overdue_a_leads": [l["lead_id"] for l in overdue_a],
        "overdue_a_details": [{"lead_id": l["lead_id"], "company": l.get("company_name"), "website": l.get("website"),
                               "due": l.get("next_action_date")} for l in overdue_a[:5]],
        "keywords_total": len(by_q),
    }


def cmd_crm_review(args):
    with data_lock():
        leads = _all_leads()
        if args.campaign:
            leads = [r for r in leads if r.get("campaign_id") == args.campaign]
        out = _funnel_metrics(leads, _all_acts())
        out["campaign"] = args.campaign or "ALL"
        out["date"] = args.date or today_str()
        emit(out, args.pretty)
