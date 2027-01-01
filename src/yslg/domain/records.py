# -*- coding: utf-8 -*-
"""lead/contact record normalization and eligibility rules (pure)."""
import datetime as dt

from yslg.domain.rules import DEMAND_EVIDENCE, ELIGIBLE_EMAIL, EMAIL_RE, EMAIL_STATUSES, EVIDENCE_PAGES, EVIDENCE_TYPES, LOST_REASONS, OWNERS, _norm_source_channel
from yslg.domain.suppression import _email_suppressed
from yslg.util import today_str


def _normalize_lead_record(rec):
    r = dict(rec)
    r["source_channel"] = _norm_source_channel(r.get("source_channel"))
    bn = r.get("batch_no")
    if bn is not None and (isinstance(bn, bool) or not isinstance(bn, int)):
        if isinstance(bn, str) and bn.strip().isdigit():
            r["batch_no"] = int(bn.strip())
        else:
            r["batch_label"] = str(bn)
            r.pop("batch_no", None)
    for dk in ("created_date", "last_updated"):
        val = str(r.get(dk) or today_str())[:10]
        try:
            dt.date.fromisoformat(val)
            r[dk] = val
        except Exception:
            r[dk] = today_str()
    nd = r.get("next_action_date")
    if not nd:
        r.pop("next_action_date", None)
    else:
        nd_s = str(nd)[:10]
        try:
            dt.date.fromisoformat(nd_s)
            r["next_action_date"] = nd_s
        except Exception:
            r.pop("next_action_date", None)
    if r.get("owner") not in OWNERS:
        r["owner"] = "liyonggui"
    de = r.get("demand_evidence")
    if de is not None and de not in DEMAND_EVIDENCE:
        txt = str(de).strip()
        if txt and not r.get("custom_part_demand_evidence"):
            r["custom_part_demand_evidence"] = txt
        r.pop("demand_evidence", None)
    iso = r.get("iso_requirement")
    cert9 = ("ISO13485", "IATF16949", "AS9100", "HAF601", "ASME/PED", "ISO9001", "无强制认证", "其他认证", "待核实")
    if isinstance(iso, str) and iso.strip():
        matched_c = next((c for c in cert9 if iso.strip().startswith(c)), None)
        if matched_c:
            canon = "其他" if matched_c == "其他认证" else matched_c
            if canon != iso.strip() and not r.get("iso_requirement_note"):
                r["iso_requirement_note"] = iso.strip()
            r["iso_requirement"] = canon
        else:
            r["iso_requirement_note"] = iso.strip()
            r["iso_requirement"] = "待核实"
    elif iso is not None:
        r.pop("iso_requirement", None)
    lr = r.get("lost_reason")
    if lr and lr not in LOST_REASONS:
        legacy_map = {"无需求": "其他", "联系不上": "其他", "价格不合": "价格不匹配"}
        r["lost_reason_detail"] = str(lr)
        r["lost_reason"] = legacy_map.get(lr, "其他")
    ev = []
    for e in r.get("evidence") or []:
        if not isinstance(e, dict):
            continue
        item = dict(e)
        if not item.get("source_url"):
            continue
        item.setdefault("claim", "来源记录")
        if item.get("source_type") not in EVIDENCE_TYPES:
            item["source_type"] = "other"
        if item.get("confidence") not in ("high", "medium", "low"):
            item.pop("confidence", None)
        if "page" in item and item["page"] not in EVIDENCE_PAGES:
            item["raw_page"] = item["page"]
            item["page"] = "other"
        ev.append(item)
    r["evidence"] = ev
    if isinstance(r.get("country_iso2"), str):
        if len(r["country_iso2"]) == 2:
            r["country_iso2"] = r["country_iso2"].upper()
        else:
            r.pop("country_iso2", None)
    return r


def _normalize_contact_record(c):
    r = dict(c)
    st = r.get("email_status")
    if st not in EMAIL_STATUSES:
        st = "unverified"
        r["email_status"] = st
    if not r.get("full_name"):
        r["full_name"] = (r.get("job_title") or "团队/部门") if r.get("job_title") else "团队/部门"
    if not r.get("email") or not str(r.get("email")).strip():
        r.pop("outreach_eligible", None)
        r["outreach_eligible"] = False
    else:
        r["email"] = str(r["email"]).strip().lower()
        r["outreach_eligible"] = bool(st in ELIGIBLE_EMAIL)
    ca = str(r.get("checked_at") or today_str())[:10]
    try:
        dt.date.fromisoformat(ca)
    except Exception:
        ca = today_str()
    r["checked_at"] = ca
    r["is_primary"] = bool(r.get("is_primary"))
    return r


def _is_contact_fresh(c, date_str=None):
    """邮箱核查年龄按真实当前日期计算（允许 --date 补录历史业务日期）。"""
    try:
        d = dt.date.fromisoformat(str(c.get("checked_at") or "")[:10])
        return -1 <= (dt.date.today() - d).days <= 90
    except Exception:
        return False


def _contact_eligible_now(c, date_str, sup):
    return bool(c and c.get("outreach_eligible") and c.get("email_status") in ELIGIBLE_EMAIL and
                c.get("email") and EMAIL_RE.match(str(c.get("email"))) and
                _is_contact_fresh(c, date_str) and not _email_suppressed(c.get("email"), sup))


def _lead_primary(contacts, lead_id):
    cs = [c for c in contacts if c.get("lead_id") == lead_id]
    return next((c for c in cs if c.get("is_primary")), None) or (cs[0] if cs else None)


def _sync_lead_contact(lead, primary):
    if primary:
        lead["contact_name"] = primary.get("full_name")
        lead["contact_title"] = primary.get("job_title")
        lead["contact_email"] = primary.get("email")
        lead["contact_email_status"] = primary.get("email_status")
        lead["contact_source_url"] = primary.get("contact_source_url")
