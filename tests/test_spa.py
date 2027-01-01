#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M4b SPA 前端测试：/app 静态托管 + 深链回退 + /api/leads 搜索/筛选/排序 + timeline。"""
import json
import re
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PACK = TESTS.parent
YSLG = str(PACK / "tools" / "yslg.py")
SPA_INDEX = PACK / "src" / "yslg" / "adapters" / "web" / "spa" / "index.html"
sys.path.insert(0, str(TESTS))

from test_v31 import BaseTest  # noqa: E402

try:
    import fastapi  # noqa: F401
    import uvicorn  # noqa: F401
    import jinja2  # noqa: F401
    HAVE_SERVE = True
except Exception:
    HAVE_SERVE = False


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _http(method, url, timeout=10, body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), e.read().decode("utf-8")


@unittest.skipUnless(HAVE_SERVE and SPA_INDEX.is_file(), "serve extra or built SPA not available")
class TestSpaServing(BaseTest):
    def setUp(self):
        super().setUp()
        self._proc, self._log_f, self.base = self._start()

    def tearDown(self):
        try:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=10)
            except Exception:
                self._proc.kill()
        finally:
            self._log_f.close()
        super().tearDown()

    def _start(self):
        port = _free_port()
        log_path = self.home / "spa-serve.log"
        log_f = open(log_path, "a", encoding="utf-8")
        env = dict(self.env)
        env.pop("YSLG_WORKBENCH_URL", None)
        proc = subprocess.Popen([sys.executable, YSLG, "serve", "--port", str(port), "--no-scheduler"],
                                stdout=log_f, stderr=log_f, env=env)
        base = "http://127.0.0.1:%d" % port
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                code, _, _ = _http("GET", base + "/api/health", timeout=1)
                if code == 200:
                    return proc, log_f, base
            except Exception:
                if proc.poll() is not None:
                    raise AssertionError("server exited early:\n" + log_path.read_text(encoding="utf-8")[:2000])
            time.sleep(0.3)
        proc.terminate()
        raise AssertionError("server did not start:\n" + log_path.read_text(encoding="utf-8")[:2000])

    def test_spa_served_with_deeplink_fallback(self):
        code, ctype, body = _http("GET", self.base + "/app/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIn('<div id="root"></div>', body)
        m = re.search(r"/app/assets/index-[A-Za-z0-9_-]+\.js", body)
        self.assertIsNotNone(m, body[:400])
        code, ctype, js = _http("GET", self.base + m.group(0))
        self.assertEqual(code, 200)
        self.assertIn("javascript", ctype)
        self.assertGreater(len(js), 50000)
        # client-side deep link falls back to index.html
        code, _, body = _http("GET", self.base + "/app/leads/LEAD-20270101-001")
        self.assertEqual(code, 200)
        self.assertIn('<div id="root"></div>', body)
        # root redirects to SPA
        req = urllib.request.Request(self.base + "/")
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertTrue(r.geturl().rstrip("/").endswith("/app"))

    def test_leads_api_search_filter_sort_and_timeline(self):
        self.seed_camp()
        l1 = self.seed_lead("acme-alpha.de", company_name="Acme Alpha GmbH")["lead_id"]
        l2 = self.seed_lead("zeta-beta.de", company_name="Zeta Beta Ltd")["lead_id"]
        code, _, body = _http("GET", self.base + "/api/leads?date=2027-01-01")
        self.assertEqual(code, 200, body)
        d = json.loads(body)
        self.assertEqual(d["count"], 2)
        self.assertEqual(d["total"], 2)
        self.assertIn("待筛选", d["lifecycles"])
        # search
        code, _, body = _http("GET", self.base + "/api/leads?date=2027-01-01&q=alpha")
        self.assertEqual(json.loads(body)["count"], 1)
        self.assertEqual(json.loads(body)["cards"][0]["lead_id"], l1)
        # lifecycle filter
        code, _, body = _http("GET", self.base + "/api/leads?date=2027-01-01&lifecycle=" + urllib.parse.quote("待筛选"))
        self.assertEqual(json.loads(body)["count"], 2)
        code, _, body = _http("GET", self.base + "/api/leads?date=2027-01-01&lifecycle=" + urllib.parse.quote("联系中"))
        self.assertEqual(json.loads(body)["count"], 0)
        # sort company
        code, _, body = _http("GET", self.base + "/api/leads?date=2027-01-01&sort=company")
        got = [c["lead_id"] for c in json.loads(body)["cards"]]
        self.assertEqual(got, [l1, l2])
        # timeline endpoint
        code, _, body = _http("GET", self.base + "/api/leads/%s/timeline" % l1)
        self.assertEqual(code, 200, body)
        self.assertIsInstance(json.loads(body)["timeline"], list)
        # deep link on card points at SPA route
        code, _, body = _http("GET", self.base + "/api/leads/%s?date=2027-01-01" % l1)
        self.assertTrue(json.loads(body)["workbench_url"].endswith("/app/leads/" + l1))


    def test_leads_api_field_filters(self):
        import urllib.parse
        from test_v31 import good_dims, good_eb
        self.seed_camp()
        l1 = self.seed_lead("f1.de", company_name="Filter One")["lead_id"]
        l2 = self.seed_lead("f2.de", company_name="Filter Two")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": l1, "competitor": "not_competitor",
                "dims": good_dims(), "email_brief": good_eb()})
        self.call(["crm", "add-contact", "-"], {"lead_id": l1, "full_name": "Jane", "email": "jane@f1.de",
                "email_status": "published_official", "contact_source_url": "https://f1.de/contact"})
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": l2, "competitor": "competitor", "dims": good_dims()})

        def idx(qs):
            code, _, body = _http("GET", self.base + "/api/leads?" + qs)
            self.assertEqual(code, 200, body)
            return json.loads(body)

        d = idx("date=2027-01-01&tier=S")
        self.assertEqual(d["count"], 1)
        self.assertEqual(d["cards"][0]["lead_id"], l1)
        d = idx("date=2027-01-01&outreach=1")
        self.assertEqual([c["lead_id"] for c in d["cards"]], [l1])
        d = idx("date=2027-01-01&lifecycle=" + urllib.parse.quote("已评估-剔除"))
        self.assertEqual([c["lead_id"] for c in d["cards"]], [l2])
        d = idx("date=2027-03-01&overdue=1")
        self.assertEqual([c["lead_id"] for c in d["cards"]], [l1])
        d = idx("date=2027-03-01&overdue=0")
        self.assertEqual([c["lead_id"] for c in d["cards"]], [l2])
        d = idx("date=2027-01-01&campaign=CAM-DE-HUB-01")
        self.assertEqual(d["count"], 2)
        d = idx("date=2027-01-01&campaign=CAM-OTHER")
        self.assertEqual(d["count"], 0)

        # contacts (People view) + settings endpoints
        code, _, body = _http("GET", self.base + "/api/contacts?q=jane")
        self.assertEqual(code, 200, body)
        cd = json.loads(body)
        self.assertEqual(cd["count"], 1)
        self.assertEqual(cd["contacts"][0]["email"], "jane@f1.de")
        self.assertEqual(cd["contacts"][0]["lead_lifecycle"], "已挖联系人")
        code, _, body = _http("GET", self.base + "/api/contacts?outreach=1")
        self.assertEqual(json.loads(body)["count"], 1)
        code, _, body = _http("GET", self.base + "/api/contacts?outreach=1&q=nomatch")
        self.assertEqual(json.loads(body)["count"], 0)
        code, _, body = _http("GET", self.base + "/api/settings")
        self.assertEqual(code, 200, body)
        st = json.loads(body)
        self.assertEqual([f["day"] for f in st["sequences"]["followups"]], [3, 7, 14])
        self.assertIn("data", st)


    def test_allowed_targets_bulk_actions_and_saved_views(self):
        from test_v31 import good_dims, good_eb
        self.seed_camp()
        l1 = self.seed_lead("bulk1.de", company_name="Bulk One")["lead_id"]
        l2 = self.seed_lead("bulk2.de", company_name="Bulk Two")["lead_id"]
        l3 = self.seed_lead("bulk3.de", company_name="Bulk Three")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": l1, "competitor": "not_competitor",
                "dims": good_dims(), "email_brief": good_eb()})

        # allowed_targets exposed on card
        code, _, body = _http("GET", self.base + "/api/leads/%s?date=2027-01-01" % l1)
        self.assertEqual(code, 200)
        tg = json.loads(body)["allowed_targets"]
        self.assertIn("已挖联系人", tg)
        self.assertIn("暂停", tg)
        self.assertIn("已放弃", tg)

        # bulk pause
        code, _, body = _http("POST", self.base + "/api/bulk", body={
            "action": "pause", "lead_ids": [l1, l2], "reason": "客户度假", "date": "2027-01-01"})
        self.assertEqual(code, 200, body)
        rb = json.loads(body)
        self.assertEqual(rb["ok_count"], 2)
        self.assertEqual(rb["failed_count"], 0)
        code, _, body = _http("GET", self.base + "/api/leads/%s?date=2027-01-01" % l1)
        self.assertEqual(json.loads(body)["status"], "暂停")

        # bulk abandon with valid lost reason
        code, _, body = _http("POST", self.base + "/api/bulk", body={
            "action": "abandon", "lead_ids": [l1], "reason": "无回复", "date": "2027-01-01"})
        self.assertEqual(code, 200, body)
        self.assertEqual(json.loads(body)["ok_count"], 1)
        code, _, body = _http("GET", self.base + "/api/leads/%s?date=2027-01-01" % l1)
        self.assertEqual(json.loads(body)["status"], "已放弃")

        # advance_followup on a non-advanceable lead reports failure per lead
        code, _, body = _http("POST", self.base + "/api/bulk", body={
            "action": "advance_followup", "lead_ids": [l1], "date": "2027-01-01"})
        self.assertEqual(code, 200)
        rb = json.loads(body)
        self.assertEqual(rb["failed_count"], 1)
        self.assertEqual(rb["failed"][0]["error"], "not_advanceable")

        # bulk log_reply aligns status (info -> 已回复)
        code, _, body = _http("POST", self.base + "/api/bulk", body={
            "action": "log_reply", "lead_ids": [l3], "reply_type": "info", "date": "2027-01-01"})
        self.assertEqual(code, 200, body)
        self.assertEqual(json.loads(body)["ok_count"], 1)
        code, _, body = _http("GET", self.base + "/api/leads/%s?date=2027-01-01" % l3)
        self.assertEqual(json.loads(body)["status"], "已回复")

        # unknown bulk action rejected
        code, _, body = _http("POST", self.base + "/api/bulk", body={"action": "nope", "lead_ids": [l2]})
        self.assertEqual(code, 400)
        self.assertEqual(json.loads(body)["error"], "unknown_bulk_action")

        # saved views CRUD
        code, _, body = _http("GET", self.base + "/api/views")
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["count"], 0)
        code, _, body = _http("POST", self.base + "/api/views", body={
            "name": "逾期可发", "params": {"overdue": "1", "outreach": "1", "sort": "overdue", "bogus": "x"}})
        self.assertEqual(code, 200, body)
        view = json.loads(body)
        self.assertTrue(view["id"].startswith("VIEW-"))
        self.assertNotIn("bogus", view["params"])
        code, _, body = _http("GET", self.base + "/api/views")
        self.assertEqual(json.loads(body)["count"], 1)
        self.assertEqual(json.loads(body)["views"][0]["name"], "逾期可发")
        code, _, body = _http("DELETE", self.base + "/api/views/" + view["id"])
        self.assertEqual(code, 200, body)
        code, _, body = _http("GET", self.base + "/api/views")
        self.assertEqual(json.loads(body)["count"], 0)


import urllib.parse  # noqa: E402


if __name__ == "__main__":
    unittest.main()
