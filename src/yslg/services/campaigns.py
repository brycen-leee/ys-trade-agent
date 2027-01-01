# -*- coding: utf-8 -*-
"""campaign creation use case."""

from yslg.config import campaign_path
from yslg.contracts.schema import _assert_schema
from yslg.domain.lint import _matrix_check
from yslg.knowledge.loader import _load_json
from yslg.output import emit, fail
from yslg.services.crm_core import _all_camps
from yslg.store.jsonl import _write_jsonl, data_lock
from yslg.util import _read_json_arg, now_iso, today_str


def _campaign_from_input(d):
    if isinstance(d, dict) and isinstance(d.get("campaign_record"), dict):
        merged = dict(d["campaign_record"])
        for k in ("keyword_matrix", "component_hypotheses", "taxonomy_match", "notes"):
            if k in d and k not in merged:
                merged[k] = d[k]
        return merged
    return d if isinstance(d, dict) else {}


def cmd_crm_add_campaign(args):
    with data_lock():
        d = _campaign_from_input(_read_json_arg(args.input))
        req = ["campaign_id", "product_sold", "region_target", "region_codes", "industry_l1", "scenario_code", "market_path", "keyword_matrix"]
        missing = [k for k in req if d.get(k) in (None, "", [])]
        if missing:
            fail({"error": "missing_required", "fields": missing})
        rules = _load_json("search_rules.json")
        mchk = _matrix_check(d.get("keyword_matrix"), rules)
        if not mchk["ok"]:
            fail({"error": "keyword_matrix_invalid", "matrix_check": mchk})
        rec = dict(d)
        rec.pop("gate1_confirmed", None)
        rec.setdefault("app_code", rec["scenario_code"])
        rec.setdefault("created_date", today_str())
        rec.setdefault("instruction_raw", "%s × %s" % (rec["product_sold"], rec["region_target"]))
        rec.setdefault("keyword_source", "%s + 矩阵自检" % rec["scenario_code"])
        rec.setdefault("target_count", 30)
        rec["status"] = "进行中"
        rec["matrix_self_check"] = now_iso()
        _assert_schema(rec, "campaign_brief.v3.schema.json", rec["campaign_id"])
        camps = [c for c in _all_camps() if c.get("campaign_id") != rec["campaign_id"]]
        camps.append(rec)
        _write_jsonl(campaign_path(), camps)
        emit({"saved": "campaign", "campaign_id": rec["campaign_id"], "status": rec["status"],
              "matrix_self_check": rec["matrix_self_check"],
              "matrix_check": {"ok": True, "count": mchk["count"], "classes": mchk["classes"], "customer_types": mchk["customer_types"]}})
