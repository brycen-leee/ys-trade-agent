# -*- coding: utf-8 -*-
"""follow-up sequence config + due-date clock (pure; config is passed in by callers)."""
from yslg.domain.scoring import HIGH_CERT
from yslg.util import add_days


DEFAULT_SEQUENCES = {
    "followups": [{"step": "跟进1", "day": 3}, {"step": "跟进2", "day": 7}, {"step": "跟进3", "day": 14}],
    "grace_days": 3,
    "reply_next_days": 1,
    "quote_next_days": 3,
}


def normalize_sequences(raw):
    """Merge a raw sequences.json object with the defaults; invalid parts fall back silently."""
    out = {
        "followups": [dict(x) for x in DEFAULT_SEQUENCES["followups"]],
        "grace_days": DEFAULT_SEQUENCES["grace_days"],
        "reply_next_days": DEFAULT_SEQUENCES["reply_next_days"],
        "quote_next_days": DEFAULT_SEQUENCES["quote_next_days"],
    }
    if not isinstance(raw, dict):
        return out
    fups = raw.get("followups")
    if isinstance(fups, list) and fups and all(
            isinstance(f, dict) and f.get("step") and isinstance(f.get("day"), int)
            and not isinstance(f.get("day"), bool) and f["day"] > 0 for f in fups):
        out["followups"] = sorted([{"step": str(f["step"]), "day": int(f["day"])} for f in fups],
                                  key=lambda x: x["day"])
    for k in ("grace_days", "reply_next_days", "quote_next_days"):
        v = raw.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
            out[k] = v
    return out


def followup_plan(anchor_date, seq=None):
    """Due date for every follow-up step, relative to the first-send anchor date."""
    s = normalize_sequences(seq)
    if not anchor_date:
        return [{"step": f["step"], "day": f["day"], "due": None} for f in s["followups"]]
    return [{"step": f["step"], "day": f["day"], "due": add_days(anchor_date, f["day"])} for f in s["followups"]]


def next_dates(status, today, lead=None, seq=None):
    lead = lead or {}
    s = normalize_sequences(seq)
    fups = s["followups"]
    if status == "待筛选":
        dec = lead.get("decision")
        if dec == "needs_manual_review":
            holds = lead.get("holds") or (["cert_gate"] if lead.get("cert_gate") in HIGH_CERT and "cert_gate" not in (lead.get("user_approved_holds") or []) else [])
            if "cert_gate" in holds:
                return ("确认点前置：确认高认证门槛是否投入（approve-hold cert_gate）", today)
            if "suspected_competitor" in (lead.get("holds") or []) or lead.get("competitor_state") == "suspected":
                return ("人工判定是否同行（主营卖产品还是卖加工）后重评", today)
            return ("人工复核/补证待筛选线索（含维度依据，带官网）", today)
        if dec == "nurture":
            return ("C档人工复核/培育（确认后再进 S4）", today)
        return ("S3 调研评估（七类页面+同行三态）", today)
    if status == "已评估-入围":
        return ("挖联系人（仅A/B档，S4）", today)
    if status == "已挖联系人":
        return ("写首封开发信并 submit-review 出确认卡", today)
    if status == "信待审核":
        return ("确认点②：逐封展示确认卡，用户批准后 approve-email", today)
    anchor = lead.get("thread_first_sent_date") or lead.get("first_email_date") or today
    step_names = [f["step"] for f in fups]
    if status == "已发送" and fups:
        f = fups[0]
        return ("%s（本轮首封 +%d 天）" % (f["step"], f["day"]), add_days(anchor, f["day"]))
    if status in step_names:
        i = step_names.index(status)
        if i + 1 < len(fups):
            nf = fups[i + 1]
            return ("%s（本轮首封 +%d 天）" % (nf["step"], nf["day"]), add_days(anchor, nf["day"]))
        return ("宽限期（%d天）后仍无回复则转已放弃-无回复" % s["grace_days"],
                add_days(anchor, fups[-1]["day"] + s["grace_days"]))
    if status == "已回复":
        return ("整理需求，确认点③报价拍板（decide-quote）", add_days(today, s["reply_next_days"]))
    if status == "报价中":
        return ("跟进报价结果", add_days(today, s["quote_next_days"]))
    if status == "暂停":
        return ("暂停到期：确认恢复或继续暂停", lead.get("pause_until") or "") if lead.get("pause_until") else ("", "")
    return ("", "")
