#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M3 MCP stdio server 测试：以真实 stdio 客户端连 `yslg mcp`，跑通卡片与门禁链路。"""
import asyncio
import json
import os
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PACK = TESTS.parent
YSLG = str(PACK / "tools" / "yslg.py")
sys.path.insert(0, str(TESTS))

from test_v31 import BaseTest, good_dims, good_draft, good_eb, make_campaign  # noqa: E402

try:
    from mcp.client.session import ClientSession  # noqa: F401
    from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: F401
    HAVE_MCP = True
except Exception:
    HAVE_MCP = False


async def _with_session(env, fn):
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client
    params = StdioServerParameters(command=sys.executable, args=[YSLG, "mcp"], env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            return await fn(session)


def _payload(res):
    """CallToolResult -> (is_error, structured_or_text)."""
    if getattr(res, "is_error", False):
        try:
            return True, json.loads(res.content[0].text)
        except Exception:
            return True, {"raw": res.content[0].text}
    sc = getattr(res, "structured_content", None)
    if sc is None:
        sc = getattr(res, "structuredContent", None)
    if sc is not None:
        return False, sc
    try:
        return False, json.loads(res.content[0].text)
    except Exception:
        return False, {"text": res.content[0].text}


@unittest.skipUnless(HAVE_MCP, "mcp extra not installed")
class TestMcpServer(BaseTest):
    def test_tools_and_resources_full_flow(self):
        campaign = make_campaign()
        lead = {"campaign_id": "CAM-DE-HUB-01", "company_name": "Test Wheel mcp-test.de", "domain": "mcp-test.de",
                "country": "Germany", "source_channel": "Google搜索", "query_used": "wheel brand @p1",
                "lead_source_url": "https://mcp-test.de/products", "main_business": "Forged wheels and spacers",
                "evidence": [{"claim": "forged spacers line", "source_url": "https://mcp-test.de/products",
                              "source_type": "official_website", "page": "products"}]}

        async def flow(session):
            out = {}
            tools = await session.list_tools()
            names = [t.name for t in tools.tools]
            for required in ("today", "tick", "get_card", "review_lead", "approve_email", "set_status",
                             "submit_review", "add_campaign", "add_lead", "add_contact", "decide_quote", "log_reply"):
                self.assertIn(required, names)
            out["tools"] = names

            ok, sc = _payload(await session.call_tool("kb_pack", {"text": "轮毂转接法兰", "region": "Germany"}))
            self.assertFalse(ok)
            self.assertTrue(sc["scenario"]["code"].startswith("APP-"))

            ok, sc = _payload(await session.call_tool("score", {"payload": {"dims": good_dims(), "competitor": "not_competitor", "cert_gate": "无强制认证"}}))
            self.assertFalse(ok)
            self.assertEqual(sc["grade"], "A")

            ok, sc = _payload(await session.call_tool("add_campaign", {"campaign": campaign}))
            self.assertFalse(ok, sc)
            self.assertEqual(sc["campaign_id"], "CAM-DE-HUB-01")

            ok, sc = _payload(await session.call_tool("add_lead", {"lead": lead}))
            self.assertFalse(ok, sc)
            lid = sc["lead_id"]
            out["lead_id"] = lid

            ok, sc = _payload(await session.call_tool("apply_evaluations", {"payload": {
                "lead_id": lid, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()}}))
            self.assertFalse(ok, sc)

            ok, sc = _payload(await session.call_tool("add_contact", {"contact": {
                "lead_id": lid, "full_name": "Jane", "email": "jane@mcp-test.de",
                "email_status": "published_official", "contact_source_url": "https://mcp-test.de/contact"}}))
            self.assertFalse(ok, sc)
            cid = sc["contact_id"]

            draft = good_draft(lid, cid)
            ok, sc = _payload(await session.call_tool("lint_email", {"draft": draft}))
            self.assertFalse(ok)
            self.assertTrue(sc["ok"])

            rv = await session.call_tool("submit_review", {"lead_id": lid, "draft": draft})
            self.assertFalse(rv.is_error, rv.content[0].text[:300])
            self.assertIn("① 公司", rv.content[0].text)
            self.assertIn("⑤ 跟进", rv.content[0].text)
            ok, sc = _payload(await session.call_tool("get_card", {"lead_id": lid, "date": "2027-05-01"}))
            self.assertFalse(ok, sc)
            self.assertEqual(sc["status"], "信待审核")

            # Gate: 已发送 must fail before approve_email
            ok, sc = _payload(await session.call_tool("set_status", {"lead_id": lid, "to": "已发送", "date": "2027-05-01"}))
            self.assertTrue(ok)
            self.assertEqual(sc["error"], "send_gate_blocked")

            ok, sc = _payload(await session.call_tool("approve_email", {"lead_id": lid}))
            self.assertFalse(ok, sc)
            self.assertTrue(sc["approved"])

            ok, sc = _payload(await session.call_tool("set_status", {"lead_id": lid, "to": "已发送", "date": "2027-05-01", "operator": "user"}))
            self.assertFalse(ok, sc)
            self.assertEqual(sc["next_action_date"], "2027-05-04")

            # Card after send: lifecycle/sequence/followup day from the kernel clock
            ok, sc = _payload(await session.call_tool("get_card", {"lead_id": lid, "date": "2027-05-04"}))
            self.assertFalse(ok, sc)
            card = sc
            self.assertEqual(card["lifecycle"], "联系中")
            self.assertEqual(card["sequence_step"], "首封已发")
            self.assertEqual(card["followup_day"], 3)
            self.assertEqual(card["next_touch_at"], "2027-05-04")
            self.assertFalse(card["overdue"])
            self.assertEqual([s["day"] for s in card["schedule"]], [3, 7, 14])

            res = await session.call_tool("get_card", {"lead_id": lid, "date": "2027-05-04"})
            self.assertIn("第3天", res.content[0].text)
            self.assertIn("状态：联系中", res.content[0].text)

            # tick / today markdown queue
            res = await session.call_tool("tick", {"date": "2027-05-06"})
            self.assertIn("今日队列 2027-05-06（1 项，逾期 1）", res.content[0].text)
            ok, sc = _payload(await session.call_tool("today", {"date": "2027-05-04"}))
            self.assertFalse(ok)
            self.assertEqual(sc["count"], 1)
            self.assertEqual(sc["cards"][0]["task_action"], "发跟进1")

            # review_lead returns the S5 confirm card
            res = await session.call_tool("review_lead", {"lead_id": lid})
            self.assertIn("① 公司", res.content[0].text)

            # unknown lead must be a clean tool error, not a crash
            res = await session.call_tool("get_card", {"lead_id": "LEAD-00000000-999"})
            self.assertTrue(res.is_error)
            self.assertEqual(json.loads(res.content[0].text)["error"], "lead_not_found")

            # resources: lead card markdown + today
            tmpls = await session.list_resource_templates()
            uris = [str(t.uri_template) for t in tmpls.resource_templates]
            self.assertIn("yslg://lead/{lead_id}", uris)
            contents = await session.read_resource("yslg://lead/" + lid)
            self.assertIn(lid, contents.contents[0].text)
            contents = await session.read_resource("yslg://today")
            self.assertIn("今日队列", contents.contents[0].text)
            return out

        result = asyncio.run(_with_session(dict(self.env), flow))
        self.assertEqual(result["lead_id"][:5], "LEAD-")


if __name__ == "__main__":
    unittest.main()
