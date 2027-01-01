# -*- coding: utf-8 -*-
"""CLI adapter: argparse wiring and main entry."""

import argparse
import sys

from yslg.adapters.render.card_md import render_card_md, render_queue_md
from yslg.domain.lint import cmd_lint_email, cmd_lint_matrix, cmd_lint_terms
from yslg.domain.rules import OWNERS
from yslg.domain.scoring import cmd_score
from yslg.knowledge.patches import cmd_kb_apply_patches, cmd_kb_approve_patches, cmd_kb_propose_patches
from yslg.knowledge.queries import cmd_kb_pack, cmd_kb_profile, cmd_kb_resolve, cmd_kb_rules, cmd_kb_scenario, cmd_kb_terms
from yslg.output import emit, fail
from yslg.services.campaigns import cmd_crm_add_campaign
from yslg.services.cards import get_card, tick, today_cards
from yslg.services.contacts import cmd_crm_add_contact, cmd_crm_reassign_contact, cmd_crm_update_contact
from yslg.services.doctor import cmd_doctor
from yslg.services.export import cmd_crm_export_xlsx
from yslg.services.leads import cmd_crm_add_lead, cmd_crm_apply_evaluations, cmd_crm_approve_hold, cmd_crm_dedupe, cmd_crm_import_historical, cmd_crm_migrate, cmd_crm_update_lead
from yslg.services.queries import cmd_crm_review, cmd_crm_today
from yslg.services.quote import cmd_crm_decide_quote
from yslg.services.reply import cmd_crm_log_event, cmd_crm_log_reply, cmd_crm_suppress, cmd_crm_suppressions, cmd_crm_unsuppress
from yslg.services.review import cmd_crm_approve_email, cmd_crm_review_card, cmd_crm_review_cards, cmd_crm_status, cmd_crm_submit_review

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def build_parser():
    p = argparse.ArgumentParser(prog="yslg.py", description="Yongsheng lead-generation deterministic toolkit v3.1 (stdlib only)")
    sub = p.add_subparsers(dest="cmd", required=True)

    kb = sub.add_parser("kb", help="knowledge base queries")
    kbs = kb.add_subparsers(dest="kbcmd", required=True)
    r = kbs.add_parser("resolve"); r.add_argument("text"); r.add_argument("--top", type=int, default=3); r.set_defaults(fn=cmd_kb_resolve)
    r = kbs.add_parser("scenario"); r.add_argument("code"); r.add_argument("--short", action="store_true"); r.set_defaults(fn=cmd_kb_scenario)
    r = kbs.add_parser("terms"); r.add_argument("code"); r.add_argument("--region", default=""); r.add_argument("--n", type=int, default=3); r.set_defaults(fn=cmd_kb_terms)
    r = kbs.add_parser("pack"); r.add_argument("text"); r.add_argument("--region", default=""); r.add_argument("--top", type=int, default=2); r.set_defaults(fn=cmd_kb_pack)
    r = kbs.add_parser("profile"); r.add_argument("--section", default="summary"); r.set_defaults(fn=cmd_kb_profile)
    r = kbs.add_parser("rules"); r.add_argument("--set", choices=["search", "buyers"], default="search"); r.add_argument("--compact", action="store_true"); r.set_defaults(fn=cmd_kb_rules)
    r = kbs.add_parser("propose-patches"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_kb_propose_patches)
    r = kbs.add_parser("approve-patches"); r.add_argument("--ids", required=True); r.add_argument("--approved-by", required=True); r.set_defaults(fn=cmd_kb_approve_patches)
    r = kbs.add_parser("apply-patches"); r.add_argument("--apply", action="store_true"); r.add_argument("--approved-by", default=""); r.add_argument("--ids", default=""); r.set_defaults(fn=cmd_kb_apply_patches)

    sc = sub.add_parser("score", help="deterministic scoring & decision (strict input validation)")
    sc.add_argument("--input", default="-"); sc.set_defaults(fn=cmd_score)

    crm = sub.add_parser("crm", help="CRM store (locked atomic JSONL transactions)")
    crms = crm.add_subparsers(dest="crmcmd", required=True)
    r = crms.add_parser("dedupe"); r.add_argument("domain"); r.set_defaults(fn=cmd_crm_dedupe)
    r = crms.add_parser("add-campaign"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_campaign)
    r = crms.add_parser("add-lead"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--owner", default="liyonggui", choices=OWNERS); r.add_argument("--allow-historical", action="store_true"); r.set_defaults(fn=cmd_crm_add_lead)
    r = crms.add_parser("update-lead"); r.add_argument("lead_id"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--force", action="store_true"); r.set_defaults(fn=cmd_crm_update_lead)
    r = crms.add_parser("apply-evaluations", aliases=["apply-evaluation"]); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_apply_evaluations)
    r = crms.add_parser("approve-hold"); r.add_argument("lead_id"); r.add_argument("kind"); r.set_defaults(fn=cmd_crm_approve_hold)
    r = crms.add_parser("add-contact"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_add_contact)
    r = crms.add_parser("update-contact"); r.add_argument("contact_id"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_update_contact)
    r = crms.add_parser("status"); r.add_argument("lead_id"); r.add_argument("--to", required=True); r.add_argument("--reason", default=""); r.add_argument("--until", default=""); r.add_argument("--date", default=""); r.add_argument("--next-action", default=""); r.add_argument("--next-date", default=""); r.add_argument("--operator", default="agent"); r.add_argument("--force", action="store_true"); r.add_argument("--draft", default=""); r.add_argument("--amount", type=float, default=None); r.set_defaults(fn=cmd_crm_status)
    r = crms.add_parser("submit-review"); r.add_argument("lead_id"); r.add_argument("draft", nargs="?", default=""); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_submit_review)
    r = crms.add_parser("approve-email"); r.add_argument("lead_id"); r.add_argument("--operator", default="user"); r.set_defaults(fn=cmd_crm_approve_email)
    r = crms.add_parser("review-card"); r.add_argument("lead_id"); r.add_argument("draft", nargs="?", default=""); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_review_card)
    r = crms.add_parser("review-cards"); r.add_argument("lead_ids", nargs="+"); r.add_argument("--markdown", action="store_true"); r.set_defaults(fn=cmd_crm_review_cards)
    r = crms.add_parser("decide-quote"); r.add_argument("lead_id"); r.add_argument("input", nargs="?", default="-"); r.add_argument("--date", default=""); r.add_argument("--record-only", action="store_true"); r.set_defaults(fn=cmd_crm_decide_quote)
    r = crms.add_parser("log-reply"); r.add_argument("lead_id"); r.add_argument("--type", required=True); r.add_argument("--summary", default=""); r.add_argument("--contact-id", default=""); r.add_argument("--email", default=""); r.add_argument("--date", default=""); r.add_argument("--operator", default="user"); r.add_argument("--suppress-domain", action="store_true"); r.set_defaults(fn=cmd_crm_log_reply)
    r = crms.add_parser("log-event"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_crm_log_event)
    r = crms.add_parser("reassign-contact"); r.add_argument("lead_id"); r.add_argument("--contact-id", default=""); r.add_argument("--reason", required=True); r.set_defaults(fn=cmd_crm_reassign_contact)
    r = crms.add_parser("suppress"); r.add_argument("value"); r.add_argument("--reason", default=""); r.add_argument("--kind", choices=["auto", "email", "domain"], default="auto"); r.set_defaults(fn=cmd_crm_suppress)
    r = crms.add_parser("unsuppress"); r.add_argument("value"); r.add_argument("--reason", default=""); r.set_defaults(fn=cmd_crm_unsuppress)
    r = crms.add_parser("suppressions"); r.add_argument("--all", action="store_true"); r.set_defaults(fn=cmd_crm_suppressions)
    r = crms.add_parser("import-historical"); r.add_argument("file"); r.set_defaults(fn=cmd_crm_import_historical)
    r = crms.add_parser("migrate"); r.add_argument("--apply", action="store_true"); r.set_defaults(fn=cmd_crm_migrate)
    r = crms.add_parser("today"); r.add_argument("--date", default=""); r.add_argument("--compact", action="store_true"); r.add_argument("--format", choices=["json", "md"], default="json"); r.set_defaults(fn=cmd_today_view)
    r = crms.add_parser("review"); r.add_argument("--campaign", default=""); r.add_argument("--date", default=""); r.set_defaults(fn=cmd_crm_review)
    r = crms.add_parser("export-xlsx"); r.add_argument("output"); r.add_argument("--template", default=""); r.add_argument("--campaign", default=""); r.set_defaults(fn=cmd_crm_export_xlsx)

    lt = sub.add_parser("lint", help="quality lints")
    lts = lt.add_subparsers(dest="lintcmd", required=True)
    r = lts.add_parser("terms"); r.add_argument("--query", action="append"); r.add_argument("--file", default=""); r.set_defaults(fn=cmd_lint_terms)
    r = lts.add_parser("matrix"); r.add_argument("input", nargs="?", default="-"); r.set_defaults(fn=cmd_lint_matrix)
    r = lts.add_parser("email"); r.add_argument("input", nargs="*", default=None); r.set_defaults(fn=cmd_lint_email)

    d = sub.add_parser("doctor", help="environment & pack self-check")
    d.add_argument("--template", default="")
    d.set_defaults(fn=cmd_doctor)

    cd = sub.add_parser("card", help="lead card view (lifecycle / follow-up day / next touch)")
    cd.add_argument("lead_id"); cd.add_argument("--date", default=""); cd.add_argument("--format", choices=["json", "md"], default="json"); cd.set_defaults(fn=cmd_card)
    tk = sub.add_parser("tick", help="follow-up clock: due queue as cards (read-only, idempotent)")
    tk.add_argument("--date", default=""); tk.add_argument("--format", choices=["json", "md"], default="json"); tk.set_defaults(fn=cmd_tick)
    mc = sub.add_parser("mcp", help="run MCP stdio server (needs extra: mcp)")
    mc.set_defaults(fn=cmd_mcp)
    sv = sub.add_parser("serve", help="run local workbench: HTTP API + UI + scheduler (needs extra: serve)")
    sv.add_argument("--host", default="127.0.0.1"); sv.add_argument("--port", type=int, default=8765)
    sv.add_argument("--interval", type=int, default=60); sv.add_argument("--no-scheduler", action="store_true")
    sv.set_defaults(fn=cmd_serve)
    return p


def cmd_mcp(args):
    try:
        from yslg.adapters.mcp_server import main as mcp_main
    except ImportError as e:
        fail({"error": "mcp_dependency_missing", "hint": "uv sync --extra mcp  (or pip install 'yslg[mcp]')",
              "detail": str(e)[:200]})
    mcp_main()


def cmd_serve(args):
    try:
        from yslg.adapters.http_api import serve
    except ImportError as e:
        fail({"error": "serve_dependency_missing", "hint": "uv sync --extra serve  (or pip install 'yslg[serve]')",
              "detail": str(e)[:200]})
    serve(host=args.host, port=args.port, interval=args.interval, enable_scheduler=not args.no_scheduler)


def cmd_card(args):
    card = get_card(args.lead_id, args.date or None)
    if getattr(args, "format", "json") == "md":
        print(render_card_md(card))
    else:
        emit(card, args.pretty)


def cmd_tick(args):
    data = tick(args.date or None)
    if getattr(args, "format", "json") == "md":
        print(render_queue_md(data))
    else:
        emit(data, args.pretty)


def cmd_today_view(args):
    if getattr(args, "format", "json") == "md":
        print(render_queue_md(today_cards(args.date or None)))
    else:
        cmd_crm_today(args)


def main():
    raw_argv = sys.argv[1:]
    pretty = "--pretty" in raw_argv
    argv = [a for a in raw_argv if a != "--pretty"]
    p = build_parser()
    args = p.parse_args(argv)
    args.pretty = pretty
    try:
        args.fn(args)
    except SystemExit:
        raise
    except Exception as e:
        fail({"error": "unexpected_tool_error", "type": type(e).__name__, "detail": str(e)[:300]})


if __name__ == "__main__":
    main()
