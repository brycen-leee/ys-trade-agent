# -*- coding: utf-8 -*-
"""xlsx template export (optional openpyxl)."""
from pathlib import Path
import json

from yslg.config import SCHEMA_DIR, _find_template
from yslg.output import emit, fail
from yslg.services.crm_core import _all_acts, _all_camps, _all_contacts, _all_leads
from yslg.services.queries import _funnel_metrics
from yslg.store.jsonl import data_lock
from yslg.util import _read_json_file


XLSX_VALUE_MAP = {
    "iso_requirement": {"其他": "其他认证", "HAF601": "其他认证", "ASME/PED": "其他认证"},
    "upstream_role": {"纯机加工厂": "其他"},
    "lost_reason": {"价格不合": "价格不匹配", "无需求": "其他", "联系不上": "其他"},
}


LEAD_DROPDOWN_GROUPS = {
    "owner": "opt_owner", "dedup_status": "opt_dedup", "industry_l1": "opt_l1", "upstream_role": "opt_role",
    "demand_evidence": "opt_evid", "iso_requirement": "opt_iso", "tier": "opt_tier", "source_channel": "opt_channel",
    "contact_email_status": "opt_email", "status": "opt_status", "reply_type": "opt_reply", "lost_reason": "opt_lost",
}


EMAIL_XLSX = {"published_official": "已验证", "published_business_contact": "已验证", "third_party_listed": "已验证",
              "pattern_inferred": "未验证", "unverified": "未验证", "not_found": "未验证", "invalid": "失效"}


def _xlsx_dropdown_value(field, raw, groups):
    if raw in (None, ""):
        return None, None
    if field == "contact_email_status" and raw in EMAIL_XLSX:
        raw = EMAIL_XLSX[raw]
    raw = XLSX_VALUE_MAP.get(field, {}).get(raw, raw)
    opts = groups.get(field) or []
    if raw in opts:
        return raw, None
    s = str(raw)
    for o in opts:
        o = str(o)
        if o.split(" ")[0] == s or o.startswith(s + " "):
            return o, None
    return None, {"field": field, "value": raw, "reason": "not_in_template_dropdown_options"}


def _campaign_stats_map(leads, acts):
    out = {}
    camps = sorted({l.get("campaign_id") for l in leads if l.get("campaign_id")})
    for cid in camps:
        sub = [l for l in leads if l.get("campaign_id") == cid]
        m = _funnel_metrics(sub, [a for a in acts if a.get("lead_id") in {x["lead_id"] for x in sub}])
        out[cid] = {"achieved_count": m["funnel"]["qualified"], "replied_count": m["funnel"]["replied"]}
    return out


def cmd_crm_export_xlsx(args):
    try:
        from openpyxl import load_workbook
    except Exception:
        fail({"error": "openpyxl_missing", "hint": "pip install openpyxl（仅导出 xlsx 需要；CRM 本身零第三方依赖）"})
    tpl = _find_template(args.template)
    if tpl is None:
        fail({"error": "template_not_found", "template": args.template or "",
              "hint": "用 --template 指定 xlsx 模板，或把模板放到 <pack>/templates/*.xlsx"})
    with data_lock():
        leads_all, contacts_all, camps_all = _all_leads(), _all_contacts(), _all_camps()
        acts_all = _all_acts()
        leads, contacts, camps = leads_all, contacts_all, camps_all
        if args.campaign:
            leads = [l for l in leads if l.get("campaign_id") == args.campaign]
            ids = {l["lead_id"] for l in leads}
            contacts = [c for c in contacts if c.get("lead_id") in ids]
            camps = [c for c in camps_all if c.get("campaign_id") == args.campaign]
        wb = load_workbook(str(tpl))
        tf = _read_json_file(SCHEMA_DIR / "template_fields.json")
        tm = _read_json_file(SCHEMA_DIR / "template_to_v3_mapping.json")
        enums = tf.get("enums", {})
        groups = {field: enums.get(g, []) for field, g in LEAD_DROPDOWN_GROUPS.items()}
        stats_map = _campaign_stats_map(leads_all, acts_all)
        warnings = []

        # 清值不 delete_rows：保留模板第 3..1002 行的数据验证 sqref 与漏斗看板固定区间公式。
        def clear_data(ws):
            max_c = ws.max_column
            for rr in range(3, ws.max_row + 1):
                for cc in range(1, max_c + 1):
                    ws.cell(row=rr, column=cc).value = None

        ws = wb["线索库"]
        keys = [ws.cell(row=2, column=c).value for c in range(1, ws.max_column + 1)]
        clear_data(ws)
        for r, l in enumerate(leads, start=3):
            for c, k in enumerate(keys, start=1):
                if not k:
                    continue
                v = l.get(k)
                if isinstance(v, (list, dict)):
                    v = json.dumps(v, ensure_ascii=False)
                warn = None
                if k in LEAD_DROPDOWN_GROUPS:
                    v, warn = _xlsx_dropdown_value(k, v, groups)
                if warn:
                    warnings.append(dict(warn, sheet="线索库", row=r, lead_id=l.get("lead_id")))
                if isinstance(v, bool):
                    v = "是" if v else "否"
                ws.cell(row=r, column=c, value=v if v not in ("",) else None)

        ws2 = wb["联系人"]
        keys2 = [ws2.cell(row=2, column=c).value for c in range(1, ws2.max_column + 1)]
        clear_data(ws2)
        alias = {"name": ("full_name", "name"), "title": ("job_title", "title"),
                 "linkedin": ("linkedin_profile_url", "linkedin"), "source_url": ("contact_source_url", "source_url")}
        for r, c_ in enumerate(contacts, start=3):
            for col, k in enumerate(keys2, start=1):
                if not k:
                    continue
                v = None
                for cand in alias.get(k, (k,)):
                    if c_.get(cand) not in (None, ""):
                        v = c_[cand]
                        break
                if k == "email_status" and isinstance(v, str):
                    v = EMAIL_XLSX.get(v, v)
                if k == "decision_role" and v == "客服(兜底)":
                    v = "客服/通用"
                if isinstance(v, bool):
                    v = "是" if v else "否"
                ws2.cell(row=r, column=col, value=v)

        ws3 = wb["战役"]
        keys3 = [ws3.cell(row=2, column=c).value for c in range(1, ws3.max_column + 1)]
        clear_data(ws3)
        cmap = (tm.get("tables", {}).get("campaigns", {}).get("map") or {})
        for r, cp in enumerate(camps, start=3):
            st = stats_map.get(cp.get("campaign_id"), {"achieved_count": 0, "replied_count": 0})
            for col, k in enumerate(keys3, start=1):
                if not k:
                    continue
                v = cp.get(k)
                m = cmap.get(k)
                if m and m.get("mode") == "derived":
                    v = st.get(k, st.get(m.get("v3"), 0))
                elif m and isinstance(m.get("v3"), str) and not m["v3"].startswith("campaigns.jsonl"):
                    src = m["v3"].split(".")[-1]
                    v = cp.get(src, cp.get(k))
                if isinstance(v, (list, dict)):
                    v = json.dumps(v, ensure_ascii=False)
                ws3.cell(row=r, column=col, value=v if v != "" else None)

        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(out))
        emit({"exported": str(out), "leads": len(leads), "contacts": len(contacts), "campaigns": len(camps),
              "dropdown_warnings": warnings[:20], "dropdown_warnings_total": len(warnings)})
