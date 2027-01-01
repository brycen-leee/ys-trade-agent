# -*- coding: utf-8 -*-
"""Local workbench: FastAPI backend + Jinja2 pages + SSE refresh + daemon scheduler.

Binds to 127.0.0.1 by default. Same core/services as CLI and MCP; every write goes through the
same gated handlers (review gate, draft hash, quote gate, suppression).
"""
import asyncio
import contextlib
import datetime as dt
import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from yslg import __version__
from yslg.adapters.capture import ToolError, invoke, run as run_capture
from yslg.config import DATA, HOME, SCRIPT_PACK, kb_dir
from yslg.knowledge.loader import load_sequences
from yslg.scheduler import scheduler_loop
from yslg.services import reply as svc_reply
from yslg.services import review as svc_review
from yslg.services import saved_views as svc_views
from yslg.services.cards import get_card, tick, today_cards
from yslg.services.crm_core import _all_acts, _all_leads
from yslg.services.views import board, calendar, campaign_list, contacts_list, leads_index, patch_list, review_queue, timeline
from yslg.store.jsonl import data_lock
from yslg.util import today_str

TEMPLATES = Path(__file__).resolve().parent / "web" / "templates"
SPA_DIR = Path(__file__).resolve().parent / "web" / "spa"


def _parse_date(date_str):
    if not date_str:
        return today_str()
    try:
        dt.date.fromisoformat(str(date_str))
    except Exception:
        raise HTTPException(400, detail={"error": "invalid_date", "value": date_str})
    return date_str


def _status_for(payload):
    return 404 if payload.get("error") == "lead_not_found" else 400


def _api(fn):
    try:
        return JSONResponse(run_capture(fn))
    except ToolError as e:
        return JSONResponse(e.payload, status_code=_status_for(e.payload))
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse({"error": "unexpected_tool_error", "type": type(e).__name__, "detail": str(e)[:300]}, status_code=500)


def _page(fn):
    try:
        return run_capture(fn)
    except ToolError as e:
        raise HTTPException(_status_for(e.payload), detail=e.payload)


@contextlib.contextmanager
def _input_file(payload):
    fd, path = tempfile.mkstemp(prefix="yslg-api-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        yield path
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _timeline(lead_id, limit=30):
    with data_lock():
        acts = _all_acts()
    rows = [a for a in acts if a.get("lead_id") == lead_id]
    rows.sort(key=lambda a: (str(a.get("activity_date") or ""), str(a.get("activity_id") or "")), reverse=True)
    return [{"activity_id": a.get("activity_id"), "date": a.get("activity_date"), "type": a.get("activity_type"),
             "summary": a.get("summary"), "operator": a.get("operator"), "payload": a.get("payload")}
            for a in rows[:limit]]


def _data_signature():
    sig = []
    if DATA.is_dir():
        for p in sorted(DATA.glob("*.jsonl")):
            try:
                st = p.stat()
                sig.append((p.name, st.st_mtime_ns, st.st_size))
            except OSError:
                pass
        drafts = DATA / "drafts"
        if drafts.is_dir():
            files = sorted(drafts.glob("*.json"))
            sig.append(("drafts", len(files), max((f.stat().st_mtime_ns for f in files), default=0)))
    return tuple(sig)


NEXT_STEP = {"已发送": "跟进1", "跟进1": "跟进2", "跟进2": "跟进3"}


def _run_bulk(payload):
    action = str(payload.get("action") or "")
    lead_ids = [str(x) for x in (payload.get("lead_ids") or []) if str(x).strip()]
    date = payload.get("date") or today_str()
    reply_type = str(payload.get("reply_type") or "")
    reason = str(payload.get("reason") or "")
    until = str(payload.get("until") or "")
    if action not in ("advance_followup", "log_reply", "pause", "abandon"):
        return JSONResponse({"error": "unknown_bulk_action", "action": action,
                             "allowed": ["advance_followup", "log_reply", "pause", "abandon"]}, status_code=400)
    if not lead_ids:
        return JSONResponse({"error": "lead_ids_required"}, status_code=400)
    done, failed = [], []
    for lid in lead_ids[:200]:
        try:
            if action == "advance_followup":
                card = run_capture(get_card, lid, date)
                nxt = NEXT_STEP.get(card.get("status") or "")
                if not nxt:
                    failed.append({"lead_id": lid, "error": "not_advanceable", "status": card.get("status")})
                    continue
                invoke(svc_review.cmd_crm_status, lead_id=lid, to=nxt, reason="", until="", date=date,
                       next_action="", next_date="", operator="user", force=False, draft="", amount=None)
                done.append({"lead_id": lid, "to": nxt})
            elif action == "log_reply":
                invoke(svc_reply.cmd_crm_log_reply, lead_id=lid, type=reply_type, summary="", contact_id="",
                       email="", date=date, operator="user", suppress_domain=False)
                done.append({"lead_id": lid, "reply_type": reply_type})
            elif action == "pause":
                invoke(svc_review.cmd_crm_status, lead_id=lid, to="暂停", reason=reason or "批量暂停", until=until,
                       date=date, next_action="", next_date="", operator="user", force=False, draft="", amount=None)
                done.append({"lead_id": lid, "to": "暂停"})
            elif action == "abandon":
                invoke(svc_review.cmd_crm_status, lead_id=lid, to="已放弃", reason=reason, until="",
                       date=date, next_action="", next_date="", operator="user", force=False, draft="", amount=None)
                done.append({"lead_id": lid, "to": "已放弃"})
        except ToolError as e:
            failed.append({"lead_id": lid, "error": e.payload.get("error", "failed"), "detail": e.payload})
        except Exception as e:  # keep bulk going
            failed.append({"lead_id": lid, "error": "unexpected", "detail": str(e)[:200]})
    return {"action": action, "requested": len(lead_ids), "ok_count": len(done), "failed_count": len(failed),
            "ok": done, "failed": failed}


def create_app(enable_scheduler=False, interval=60):
    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(scheduler_loop(interval)) if enable_scheduler else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(title="yslg workbench", version=__version__, lifespan=lifespan)
    templates = Jinja2Templates(directory=str(TEMPLATES))

    def _leads_total():
        with data_lock():
            return len(_all_leads())

    def render(name, request, **ctx):
        ctx.setdefault("date", today_str())
        ctx.setdefault("version", __version__)
        ctx.setdefault("data_home", str(DATA))
        ctx.setdefault("leads_total", _leads_total())
        return templates.TemplateResponse(request, name, ctx)

    # ------------------------------------------------------------------ API
    @app.get("/api/health")
    def api_health():
        return _api(lambda: {"ok": True, "version": __version__, "home": str(HOME)})

    @app.get("/api/today")
    def api_today(date: str = ""):
        return _api(lambda: today_cards(_parse_date(date)))

    @app.get("/api/tick")
    def api_tick(date: str = ""):
        return _api(lambda: tick(_parse_date(date)))

    @app.get("/api/leads")
    def api_leads(date: str = "", q: str = "", lifecycle: str = "", sort: str = "next_touch",
                  campaign: str = "", overdue: str = "", tier: str = "", outreach: str = ""):
        return _api(lambda: leads_index(_parse_date(date), q=q, lifecycle=lifecycle, sort=sort,
                                        campaign=campaign, overdue=overdue, tier=tier, outreach=outreach))

    @app.get("/api/leads/{lead_id}")
    def api_lead(lead_id: str, date: str = ""):
        return _api(lambda: get_card(lead_id, _parse_date(date)))

    @app.get("/api/leads/{lead_id}/timeline")
    def api_lead_timeline(lead_id: str):
        return _api(lambda: {"lead_id": lead_id, "timeline": timeline(lead_id)})

    @app.get("/api/board")
    def api_board(date: str = ""):
        return _api(lambda: board(_parse_date(date)))

    @app.get("/api/calendar")
    def api_calendar(date: str = "", days: int = 14):
        return _api(lambda: calendar(_parse_date(date), days))

    @app.get("/api/review-queue")
    def api_review_queue(date: str = ""):
        return _api(lambda: review_queue(_parse_date(date)))

    @app.get("/api/review/{lead_id}")
    def api_review(lead_id: str):
        return _api(lambda: invoke(svc_review.cmd_crm_review_card, lead_id=lead_id, draft="", markdown=False))

    @app.post("/api/review/{lead_id}/approve")
    def api_review_approve(lead_id: str, operator: str = "user"):
        return _api(lambda: invoke(svc_review.cmd_crm_approve_email, lead_id=lead_id, operator=operator))

    @app.post("/api/review/{lead_id}/request-changes")
    async def api_review_changes(lead_id: str, request: Request):
        note = request.query_params.get("note") or ""
        if not note:
            raw = (await request.body()).decode("utf-8", "ignore")
            note = raw.strip()[:500]
        payload = {"lead_id": lead_id, "activity_type": "note",
                   "summary": ("工作台：退回修改草稿 " + note).strip()[:300],
                   "payload": {"note": note, "source": "workbench"}}

        def go():
            with _input_file(payload) as p:
                return invoke(svc_reply.cmd_crm_log_event, input=p)
        return _api(go)

    @app.post("/api/leads/{lead_id}/status")
    def api_status(lead_id: str, to: str, reason: str = "", until: str = "", date: str = "",
                   next_action: str = "", next_date: str = "", operator: str = "user",
                   amount: float | None = None):
        def go():
            return invoke(svc_review.cmd_crm_status, lead_id=lead_id, to=to, reason=reason, until=until,
                          date=date, next_action=next_action, next_date=next_date, operator=operator,
                          force=False, draft="", amount=amount)
        return _api(go)

    @app.post("/api/leads/{lead_id}/reply")
    def api_reply(lead_id: str, reply_type: str, summary: str = "", date: str = "", operator: str = "user"):
        def go():
            return invoke(svc_reply.cmd_crm_log_reply, lead_id=lead_id, type=reply_type, summary=summary,
                          contact_id="", email="", date=date, operator=operator, suppress_domain=False)
        return _api(go)

    @app.get("/api/views")
    def api_views():
        return _api(svc_views.list_views)

    @app.post("/api/views")
    def api_view_save(payload: dict):
        return _api(lambda: svc_views.save_view(payload.get("name"), payload.get("params")))

    @app.delete("/api/views/{view_id}")
    def api_view_delete(view_id: str):
        return _api(lambda: svc_views.delete_view(view_id))

    @app.post("/api/bulk")
    def api_bulk(payload: dict):
        try:
            return _run_bulk(payload)
        except Exception as e:
            return JSONResponse({"error": "unexpected_tool_error", "type": type(e).__name__, "detail": str(e)[:300]}, status_code=500)

    @app.get("/api/contacts")
    def api_contacts(q: str = "", outreach: str = ""):
        return _api(lambda: contacts_list(q=q, outreach=outreach))

    @app.get("/api/settings")
    def api_settings():
        return _api(lambda: {"version": __version__, "home": str(HOME), "pack": str(SCRIPT_PACK),
                             "kb": str(kb_dir()), "data": str(DATA), "sequences": load_sequences()})

    @app.get("/api/campaigns")
    def api_campaigns():
        return _api(campaign_list)

    @app.get("/api/patches")
    def api_patches():
        return _api(patch_list)

    @app.get("/events")
    async def events(request: Request):
        async def gen():
            last = _data_signature()
            yield ": connected\n\n"
            idle = 0.0
            while not await request.is_disconnected():
                await asyncio.sleep(1.5)
                idle += 1.5
                cur = _data_signature()
                if cur != last:
                    last = cur
                    yield "event: refresh\ndata: {}\n\n"
                elif idle >= 15:
                    idle = 0.0
                    yield ": ping\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------------------ pages
    spa_ready = (SPA_DIR / "index.html").is_file()
    if spa_ready:
        assets_dir = SPA_DIR / "assets"
        if assets_dir.is_dir():
            app.mount("/app/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

        @app.get("/app", include_in_schema=False)
        @app.get("/app/{rest:path}", include_in_schema=False)
        def spa(rest: str = ""):
            if rest:
                fp = (SPA_DIR / rest).resolve()
                if str(fp).startswith(str(SPA_DIR)) and fp.is_file():
                    return FileResponse(str(fp))
            return FileResponse(str(SPA_DIR / "index.html"))

    @app.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/app/" if spa_ready else "/today")

    @app.get("/today", response_class=HTMLResponse)
    def page_today(request: Request, date: str = ""):
        d = _parse_date(date)

        def go():
            data = today_cards(d)
            return render("today.html", request, date=d, data=data)
        return _page(go)

    @app.get("/leads/{lead_id}", response_class=HTMLResponse)
    def page_lead(request: Request, lead_id: str, date: str = ""):
        d = _parse_date(date)

        def go():
            card = get_card(lead_id, d)
            return render("lead.html", request, date=d, card=card, timeline=_timeline(lead_id))
        return _page(go)

    @app.get("/review", response_class=HTMLResponse)
    def page_review_list(request: Request, date: str = ""):
        d = _parse_date(date)
        return render("review_list.html", request, date=d, data=review_queue(d))

    @app.get("/review/{lead_id}", response_class=HTMLResponse)
    def page_review(request: Request, lead_id: str, date: str = ""):
        d = _parse_date(date)

        def go():
            card = invoke(svc_review.cmd_crm_review_card, lead_id=lead_id, draft="", markdown=False)
            md = svc_review._render_card_md(card)
            return render("review.html", request, date=d, lead_id=lead_id, card=card, md=md)
        return _page(go)

    @app.get("/board", response_class=HTMLResponse)
    def page_board(request: Request, date: str = ""):
        d = _parse_date(date)
        return render("board.html", request, date=d, data=board(d))

    @app.get("/calendar", response_class=HTMLResponse)
    def page_calendar(request: Request, date: str = "", days: int = 14):
        d = _parse_date(date)
        return render("calendar.html", request, date=d, data=calendar(d, days))

    @app.get("/campaigns", response_class=HTMLResponse)
    def page_campaigns(request: Request):
        return render("campaigns.html", request, data=campaign_list())

    @app.get("/patches", response_class=HTMLResponse)
    def page_patches(request: Request):
        return render("patches.html", request, data=patch_list())

    @app.get("/settings", response_class=HTMLResponse)
    def page_settings(request: Request):
        return render("settings.html", request, sequences=load_sequences(), home=str(HOME), pack=str(SCRIPT_PACK),
                      kb=str(kb_dir()))

    return app


def serve(host="127.0.0.1", port=8765, interval=60, enable_scheduler=True):
    import uvicorn
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    os.environ.setdefault("YSLG_WORKBENCH_URL", "http://%s:%s" % (host, port))
    app = create_app(enable_scheduler=enable_scheduler, interval=interval)
    print("yslg workbench: http://%s:%s  (data=%s, kb=%s, scheduler=%s/%ss)"
          % (host, port, DATA, kb_dir(), "on" if enable_scheduler else "off", interval), flush=True)
    uvicorn.run(app, host=host, port=int(port), log_level="info")
