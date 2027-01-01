# -*- coding: utf-8 -*-
"""pack/data paths and shared config (v3.1: monolith header globals)."""
import os
from pathlib import Path


def _resolve_pack_root():
    """Pack root: YSLG_PACK env, else nearest ancestor with knowledge/ + schemas/."""
    env = os.environ.get("YSLG_PACK")
    if env:
        return Path(env).resolve()
    here = Path(__file__).resolve()
    for cand in here.parents:
        if (cand / "schemas").is_dir() and (cand / "knowledge").is_dir():
            return cand
    return here.parents[2] if len(here.parents) > 2 else here


SCRIPT_PACK = _resolve_pack_root()


HOME = Path(os.environ.get("YSLG_HOME") or SCRIPT_PACK).resolve()


DATA = HOME / "data"


SCHEMA_DIR = (HOME / "schemas") if (HOME / "schemas").is_dir() else (SCRIPT_PACK / "schemas")


_CACHE = {}


def kb_dir():
    d = HOME / "knowledge"
    return d if d.is_dir() else (SCRIPT_PACK / "knowledge")


SHARED_SKILLS = ["lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
                 "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator"]


def _find_template(arg=""):
    """模板解析顺序：--template 显式路径 → <HOME>/templates/*.xlsx → <PACK>/templates/*.xlsx。"""
    if arg:
        p = Path(arg)
        return p if p.is_file() else None
    for base in (HOME, SCRIPT_PACK):
        tdir = base / "templates"
        if tdir.is_dir():
            cands = sorted(tdir.glob("*.xlsx"))
            if cands:
                return cands[0]
    return None


def lead_path():
    return DATA / "leads.jsonl"


def contact_path():
    return DATA / "contacts.jsonl"


def activity_path():
    return DATA / "activities.jsonl"


def campaign_path():
    return DATA / "campaigns.jsonl"


def suppression_path():
    return DATA / "suppression.jsonl"


def dedupe_path():
    return DATA / "dedupe_domains.txt"


def DRAFTS_DIR():
    return DATA / "drafts"


def workbench_url(lead_id=""):
    """Base URL of the local workbench for card deep links ('' when not configured)."""
    base = (os.environ.get("YSLG_WORKBENCH_URL") or "").strip().rstrip("/")
    if not base:
        return None
    return base + ("/app/leads/" + lead_id if lead_id else "/app/today")
