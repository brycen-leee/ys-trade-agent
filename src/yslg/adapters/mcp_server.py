# -*- coding: utf-8 -*-
"""MCP stdio server: exposes the deterministic core to coding agents (zcode / Kimi Code / DeepSeek Harness).

Every tool is a thin adapter over the existing services; all gates (schema validation, review
gate, draft hash, suppression, confirm-gate credentials) stay enforced by the core.
"""
import contextlib
import io
import json
import os
import tempfile
from types import SimpleNamespace

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent

from yslg import __version__
from yslg.adapters.render.card_md import render_card_md, render_queue_md
from yslg.domain.lint import _email_lint
from yslg.domain.scoring import _compute_score
from yslg.knowledge.queries import cmd_kb_pack, cmd_kb_resolve
from yslg.services import campaigns as svc_campaigns
from yslg.services import contacts as svc_contacts
from yslg.services import leads as svc_leads
from yslg.services import quote as svc_quote
from yslg.services import reply as svc_reply
from yslg.services import review as svc_review
from yslg.services.cards import get_card as _get_card
from yslg.services.cards import tick as _tick
from yslg.services.cards import today_cards as _today_cards


class _ToolError(Exception):
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, dict) else {"error": str(payload)}
        super().__init__(json.dumps(self.payload, ensure_ascii=False)[:300])


def _parse_json(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def _run(fn, *args, **kwargs):
    """Call a library function or args-based command handler, capturing emit()/fail() stdout."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            result = fn(*args, **kwargs)
    except SystemExit:
        payload = _parse_json(buf.getvalue())
        raise _ToolError(payload or {"error": "tool_failed"})
    if result is not None:
        return result
    payload = _parse_json(buf.getvalue())
    if payload is None:
        raise _ToolError({"error": "empty_tool_output", "raw": buf.getvalue()[:300]})
    return payload


def _invoke(handler, **params):
    params.setdefault("pretty", False)
    return _run(handler, SimpleNamespace(**params))


@contextlib.contextmanager
def _input_file(payload):
    fd, path = tempfile.mkstemp(prefix="yslg-mcp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        yield path
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _ok(structured, md=None):
    text = md if md is not None else json.dumps(structured, ensure_ascii=False)
    return CallToolResult(content=[TextContent(type="text", text=text)],
                          structured_content=structured if isinstance(structured, dict) else {"result": structured})


def _err(payload):
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
                          structured_content=payload if isinstance(payload, dict) else {"error": str(payload)},
                          is_error=True)


def _guarded(fn):
    try:
        return fn()
    except _ToolError as e:
        return _err(e.payload)
    except SystemExit as e:
        return _err({"error": "tool_failed", "exit": getattr(e, "code", 1)})
    except Exception as e:
        return _err({"error": "unexpected_tool_error", "type": type(e).__name__, "detail": str(e)[:300]})


INSTRUCTIONS = """甬升外贸获客工作台（yslg）MCP 工具。
卡片字段由内核计算：lifecycle（生命周期）、sequence_step（序列步序）、followup_day（距首封第几天）、
next_touch_at（下次跟进日）、overdue（是否逾期）、schedule（D+3/7/14 序列完成情况）。
铁律：所有写操作都经过工具内部门禁（schema 校验、确认点② draft_hash + approve_email、确认点③
decide_quote、suppression）。未过审草稿不能切到已发送；先 today/tick 看队列，再 get_card 看卡片。"""

server = MCPServer(
    name="yslg",
    title="甬升外贸获客工作台",
    version=__version__,
    instructions=INSTRUCTIONS,
)


# --------------------------------------------------------------------- knowledge / deterministic checks
@server.tool(description="知识库检索：把产品/品类词解析到 L1/L2/L3 场景码（APP-xxx）候选。只读。")
def kb_resolve(text: str, top: int = 3) -> CallToolResult:
    return _guarded(lambda: _ok(_invoke(cmd_kb_resolve, text=text, top=top)))


@server.tool(description="一次返回 S1 定位+场景+关键词变体（替代 resolve/scenario/terms 三次往返）。只读。")
def kb_pack(text: str, region: str = "", top: int = 2) -> CallToolResult:
    return _guarded(lambda: _ok(_invoke(cmd_kb_pack, text=text, region=region, top=top)))


@server.tool(description=(
    "确定性五维评分。payload: dims{manufacturing_demand≤30, outsourcing_likelihood≤25, "
    "process_capability_fit≤20, scale_and_repeatability≤15, contactability≤10, 可传 'unknown'}，"
    "competitor: not_competitor|suspected|competitor；cert_gate；no_metal_need/no_verifiable_product。"))
def score(payload: dict) -> CallToolResult:
    return _guarded(lambda: _ok(_run(_compute_score, payload)))


@server.tool(description="开发信 lint（≤100 词、2 备选标题、3 封跟进 D+3/7/14、退出句、红线词/夸大精度）。")
def lint_email(draft: dict) -> CallToolResult:
    return _guarded(lambda: _ok(_run(_email_lint, draft)))


# --------------------------------------------------------------------- cards / queue / clock
@server.tool(description="线索卡片（Markdown + structured CardView）：状态/跟进第几天/下次跟进/是否逾期/序列。")
def get_card(lead_id: str, date: str = "") -> CallToolResult:
    def go():
        card = _run(_get_card, lead_id, date or None)
        return _ok(card, render_card_md(card))
    return _guarded(go)


@server.tool(description="今日队列/到期跟进，输出 Markdown 卡片列表（只读、幂等）。date 省略=今天。")
def today(date: str = "") -> CallToolResult:
    def go():
        data = _run(_today_cards, date or None)
        return _ok(data, render_queue_md(data))
    return _guarded(go)


@server.tool(description="跟进时钟 tick：到期/逾期队列（与 today 同源，供调度器/Agent 定时调用，只读幂等）。")
def tick(date: str = "") -> CallToolResult:
    def go():
        data = _run(_tick, date or None)
        return _ok(data, render_queue_md(data))
    return _guarded(go)


@server.tool(description="S5 确认卡（review-card）：五段确认卡 + readiness（缺项/闸门），返回 Markdown + structured。")
def review_lead(lead_id: str) -> CallToolResult:
    def go():
        card = _invoke(svc_review.cmd_crm_review_card, lead_id=lead_id, draft="", markdown=False)
        return _ok(card, svc_review._render_card_md(card))
    return _guarded(go)


# --------------------------------------------------------------------- write tools (gated by core)
@server.tool(description="S1 建档：campaign（含 keyword_matrix 8-12 组；写前自动 lint matrix 自检）。")
def add_campaign(campaign: dict) -> CallToolResult:
    def go():
        with _input_file(campaign) as p:
            return _ok(_invoke(svc_campaigns.cmd_crm_add_campaign, input=p))
    return _guarded(go)


@server.tool(description="S2 线索入库：lead 对象（domain 去重主键、lead_source_url、evidence 必填）。")
def add_lead(lead: dict, owner: str = "liyonggui", allow_historical: bool = False) -> CallToolResult:
    def go():
        with _input_file(lead) as p:
            return _ok(_invoke(svc_leads.cmd_crm_add_lead, input=p, owner=owner, allow_historical=allow_historical))
    return _guarded(go)


@server.tool(description="补证/修订线索非保护字段（force=true 时写审计原因需自行说明）。")
def update_lead(lead_id: str, patch: dict, force: bool = False) -> CallToolResult:
    def go():
        with _input_file(patch) as p:
            return _ok(_invoke(svc_leads.cmd_crm_update_lead, lead_id=lead_id, input=p, force=force))
    return _guarded(go)


@server.tool(description="S3 评估落地：{lead_id, dims, competitor, email_brief, ...}（写入算分/档位/推荐状态）。")
def apply_evaluations(payload: dict) -> CallToolResult:
    def go():
        with _input_file(payload) as p:
            return _ok(_invoke(svc_leads.cmd_crm_apply_evaluations, input=p))
    return _guarded(go)


@server.tool(description="S4 联系人入库（单个对象或数组）；outreach_eligible 由内核按 email_status 强制重算。")
def add_contact(contact: dict | list) -> CallToolResult:
    def go():
        with _input_file(contact) as p:
            return _ok(_invoke(svc_contacts.cmd_crm_add_contact, input=p))
    return _guarded(go)


@server.tool(description="S5 提交草稿审核：draft 对象（lead_id/contact_id/subject/alt_subjects/body/followups）。入 信待审核 并返回确认卡。")
def submit_review(lead_id: str, draft: dict) -> CallToolResult:
    def go():
        with _input_file(draft) as p:
            card = _invoke(svc_review.cmd_crm_submit_review, lead_id=lead_id, draft=p, markdown=False)
            return _ok(card, svc_review._render_card_md(card))
    return _guarded(go)


@server.tool(description="确认点②：用户逐封批准（hash 必须与当前草稿一致）；批准后用户手动发信，再 status 到 已发送。")
def approve_email(lead_id: str, operator: str = "user") -> CallToolResult:
    return _guarded(lambda: _ok(_invoke(svc_review.cmd_crm_approve_email, lead_id=lead_id, operator=operator)))


@server.tool(description=(
    "状态流转（带门禁）：已发送需已批准草稿（先 approve_email）；已放弃需 reason 取 LOST_REASONS；"
    "报价中需 decide_quote/amount（确认点③）；暂停需 reason。date 可补录业务日期。"))
def set_status(lead_id: str, to: str, reason: str = "", until: str = "", date: str = "", next_action: str = "",
               next_date: str = "", operator: str = "agent", force: bool = False, amount: float | None = None) -> CallToolResult:
    def go():
        out = _invoke(svc_review.cmd_crm_status, lead_id=lead_id, to=to, reason=reason, until=until, date=date,
                      next_action=next_action, next_date=next_date, operator=operator, force=force,
                      draft="", amount=amount)
        return _ok(out)
    return _guarded(go)


@server.tool(description="回复/退信/退订分流入库：reply_type=positive|info|no_need|unsubscribe|bounce|auto_reply。")
def log_reply(lead_id: str, reply_type: str, summary: str = "", contact_id: str = "", email: str = "",
              date: str = "", operator: str = "user", suppress_domain: bool = False) -> CallToolResult:
    def go():
        return _ok(_invoke(svc_reply.cmd_crm_log_reply, lead_id=lead_id, type=reply_type, summary=summary,
                           contact_id=contact_id, email=email, date=date, operator=operator,
                           suppress_domain=suppress_domain))
    return _guarded(go)


@server.tool(description="确认点③：报价拍板。quote: {quote_amount_usd, ...}，落 报价中 状态。")
def decide_quote(lead_id: str, quote: dict, date: str = "", record_only: bool = False) -> CallToolResult:
    def go():
        with _input_file(quote) as p:
            return _ok(_invoke(svc_quote.cmd_crm_decide_quote, lead_id=lead_id, input=p, date=date, record_only=record_only))
    return _guarded(go)


# --------------------------------------------------------------------- resources (Markdown cards)
@server.resource("yslg://today", name="today", description="今日跟进队列（Markdown 卡片）", mime_type="text/markdown")
def resource_today() -> str:
    try:
        data = _run(_today_cards, None)
        return render_queue_md(data)
    except _ToolError as e:
        return "错误：" + json.dumps(e.payload, ensure_ascii=False)


@server.resource("yslg://lead/{lead_id}", name="lead_card", description="单条线索卡片（Markdown）", mime_type="text/markdown")
def resource_lead(lead_id: str) -> str:
    try:
        return render_card_md(_run(_get_card, lead_id, None))
    except _ToolError as e:
        return "错误：" + json.dumps(e.payload, ensure_ascii=False)


@server.resource("yslg://review/{lead_id}", name="review_card", description="S5 确认卡（Markdown）", mime_type="text/markdown")
def resource_review(lead_id: str) -> str:
    try:
        card = _invoke(svc_review.cmd_crm_review_card, lead_id=lead_id, draft="", markdown=False)
        return svc_review._render_card_md(card)
    except _ToolError as e:
        return "错误：" + json.dumps(e.payload, ensure_ascii=False)


def main():
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
