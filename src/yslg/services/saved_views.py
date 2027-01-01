# -*- coding: utf-8 -*-
"""saved views: named lead-list filter presets persisted in data/saved_views.json."""
import datetime as dt
import json
import uuid

from yslg.config import DATA
from yslg.output import fail
from yslg.store.jsonl import _atomic_write_json, data_lock

VIEW_PARAM_KEYS = ("q", "lifecycle", "sort", "overdue", "tier", "outreach", "campaign", "grouped", "view")


def _views_path():
    return DATA / "saved_views.json"


def _load_views():
    p = _views_path()
    if not p.is_file():
        return []
    try:
        rows = json.loads(p.read_text(encoding="utf-8"))
        return rows if isinstance(rows, list) else []
    except Exception:
        return []


def _clean_params(params):
    out = {}
    if not isinstance(params, dict):
        return out
    for k in VIEW_PARAM_KEYS:
        v = params.get(k)
        if isinstance(v, str) and v.strip():
            out[k] = v.strip()[:120]
    return out


def list_views():
    with data_lock():
        rows = _load_views()
    rows.sort(key=lambda r: (str(r.get("created_at") or ""), str(r.get("id") or "")), reverse=True)
    return {"count": len(rows), "views": rows}


def save_view(name, params):
    name = str(name or "").strip()
    if not name:
        fail({"error": "view_name_required"})
    if len(name) > 40:
        name = name[:40]
    clean = _clean_params(params)
    if not clean:
        fail({"error": "view_params_required", "hint": "至少需要一个筛选/排序条件"})
    with data_lock():
        rows = _load_views()
        existing = next((r for r in rows if r.get("name") == name), None)
        vid = existing.get("id") if existing else "VIEW-" + uuid.uuid4().hex[:8]
        rec = {"id": vid, "name": name, "params": clean,
               "created_at": (existing or {}).get("created_at") or dt.datetime.now().astimezone().replace(microsecond=0).isoformat(),
               "updated_at": dt.datetime.now().astimezone().replace(microsecond=0).isoformat()}
        rows = [r for r in rows if r.get("id") != vid] + [rec]
        _atomic_write_json(_views_path(), rows)
    return rec


def delete_view(view_id):
    with data_lock():
        rows = _load_views()
        keep = [r for r in rows if r.get("id") != view_id]
        if len(keep) == len(rows):
            fail({"error": "view_not_found", "id": view_id})
        _atomic_write_json(_views_path(), keep)
    return {"deleted": view_id}
