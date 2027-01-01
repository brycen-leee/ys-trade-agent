# -*- coding: utf-8 -*-
"""environment and pack self-check."""
import json
import sys
import uuid

from yslg.config import DATA, HOME, SCHEMA_DIR, SCRIPT_PACK, SHARED_SKILLS, _find_template, kb_dir
from yslg.output import emit
from yslg.services.crm_core import _all_camps, _all_contacts, _all_leads
from yslg.store.jsonl import data_lock


def cmd_doctor(args):
    """环境与包自检：Python、知识库、Schema、技能 frontmatter、模板、数据目录可写与锁。"""
    checks = []

    def add(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:200]})

    add("python>=3.9", sys.version_info >= (3, 9), sys.version.split()[0])
    add("entry", (SCRIPT_PACK / "tools" / "yslg.py").is_file(), str(SCRIPT_PACK))
    for f in ("acquisition_index.jsonl", "market_taxonomy.json", "component_catalog.json",
              "company_profile.json", "buyer_profiles.json", "search_rules.json"):
        try:
            p = kb_dir() / f
            if f.endswith(".jsonl"):
                rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
                add("knowledge:" + f, len(rows) > 0, "%d rows" % len(rows))
            else:
                json.loads(p.read_text(encoding="utf-8"))
                add("knowledge:" + f, True, "ok")
        except Exception as e:
            add("knowledge:" + f, False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    for f in ("campaign_brief.v3.schema.json", "lead_record.v3.schema.json", "contact.v3.schema.json",
              "activity.v3.schema.json", "template_fields.json", "template_to_v3_mapping.json"):
        try:
            json.loads((SCHEMA_DIR / f).read_text(encoding="utf-8"))
            add("schema:" + f, True, "ok")
        except Exception as e:
            add("schema:" + f, False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    skill_bad = []
    for name in SHARED_SKILLS + ["yongsheng-leadgen"]:
        cand = [HOME / "skills" / name / "SKILL.md", SCRIPT_PACK / "skills" / name / "SKILL.md",
                SCRIPT_PACK / "hermes" / name / "SKILL.md"]
        p = next((x for x in cand if x.is_file()), None)
        if not p:
            skill_bad.append("missing:" + name)
            continue
        txt = p.read_text(encoding="utf-8")
        parts = txt.split("---", 2)
        if len(parts) < 3 or ("name: " + name) not in parts[1] or "description:" not in parts[1]:
            skill_bad.append("bad_frontmatter:" + name)
    add("skills(9)", not skill_bad, "ok" if not skill_bad else "; ".join(skill_bad))
    tpl = _find_template(getattr(args, "template", "") or "")
    add("template", tpl is not None, str(tpl or "missing templates/*.xlsx (only export-xlsx needs it)"))
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        probe = DATA / (".doctor-" + uuid.uuid4().hex[:6])
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        add("data_writable", True, str(DATA))
    except Exception as e:
        add("data_writable", False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    try:
        with data_lock():
            pass
        add("data_lock", True, "ok")
    except SystemExit:
        add("data_lock", False, "lock failed")
    except Exception as e:
        add("data_lock", False, "%s: %s" % (type(e).__name__, str(e)[:100]))
    try:
        for nm, fn in (("leads", _all_leads), ("contacts", _all_contacts), ("campaigns", _all_camps)):
            add("crm:" + nm, True, "%d rows" % len(fn()))
    except SystemExit:
        add("crm:jsonl", False, "corrupt data jsonl")
    try:
        import openpyxl  # noqa: F401
        add("openpyxl(optional)", True, "available")
    except Exception:
        add("openpyxl(optional)", True, "not installed (only export-xlsx needs it)")
    ok = all(c["ok"] for c in checks)
    emit({"ok": ok, "version": "3.2.0.dev0", "pack": str(SCRIPT_PACK), "home": str(HOME), "checks": checks}, args.pretty)
    if not ok:
        sys.exit(1)
