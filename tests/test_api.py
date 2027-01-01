#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M4 本地工作台测试：真实起 `yslg serve` 子进程，走 HTTP API + 页面 + SSE + 调度器冒烟。"""
import json
import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PACK = TESTS.parent
YSLG = str(PACK / "tools" / "yslg.py")
sys.path.insert(0, str(TESTS))

from test_v31 import BaseTest, good_dims, good_draft, good_eb  # noqa: E402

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


def _http(method, url, timeout=10):
    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode("utf-8")
            return r.status, body
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


@unittest.skipUnless(HAVE_SERVE, "serve extra not installed")
class TestWorkbenchApi(BaseTest):
    def _lead_to_review(self, dom, lid=None):
        """lead → 评估 → 联系人 → submit-review（信待审核），返回 (lead_id, draft_path)."""
        self.seed_camp()
        lid = self.seed_lead(dom)["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor",
                "dims": good_dims(), "email_brief": good_eb()})
        c, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "Jane",
                         "email": "jane@" + dom, "email_status": "published_official",
                         "contact_source_url": "https://" + dom + "/contact"})
        draft = good_draft(lid, c["contact_id"])
        self.call(["crm", "submit-review", lid, "-"], draft)
        return lid, draft

    def _start_server(self, interval=5):
        port = _free_port()
        log_path = self.home / "serve.log"
        log_f = open(log_path, "a", encoding="utf-8")
        env = dict(self.env)
        env.pop("YSLG_WORKBENCH_URL", None)
        proc = subprocess.Popen([sys.executable, YSLG, "serve", "--port", str(port), "--interval", str(interval)],
                                stdout=log_f, stderr=log_f, env=env)
        base = "http://127.0.0.1:%d" % port
        deadline = time.time() + 25
        while time.time() < deadline:
            try:
                code, _ = _http("GET", base + "/api/health", timeout=1)
                if code == 200:
                    return proc, base, log_f, log_path
            except Exception:
                if proc.poll() is not None:
                    raise AssertionError("server exited early:\n" + log_path.read_text(encoding="utf-8")[:2000])
            time.sleep(0.3)
        proc.terminate()
        raise AssertionError("server did not start:\n" + log_path.read_text(encoding="utf-8")[:2000])

    def test_api_pages_sse_and_scheduler(self):
        lid_a, _ = self._lead_to_review("api-a.de")          # 信待审核
        lid_b, _ = self._lead_to_review("api-b.de")
        # B: approve + send at 2027-06-01 so card at 2027-06-05 is overdue followup1
        self.call(["crm", "approve-email", lid_b])
        self.call(["crm", "status", lid_b, "--to", "已发送", "--date", "2027-06-01", "--operator", "user"])

        proc, base, log_f, log_path = self._start_server(interval=5)
        try:
            # health
            code, body = _http("GET", base + "/api/health")
            self.assertEqual(code, 200)
            self.assertTrue(json.loads(body)["ok"])

            # card api: overdue + followup_day + workbench_url deep link
            code, body = _http("GET", base + "/api/leads/%s?date=2027-06-05" % lid_b)
            self.assertEqual(code, 200, body)
            card = json.loads(body)
            self.assertEqual(card["lifecycle"], "联系中")
            self.assertEqual(card["sequence_step"], "首封已发")
            self.assertEqual(card["followup_day"], 4)
            self.assertEqual(card["next_touch_at"], "2027-06-04")
            self.assertTrue(card["overdue"])
            self.assertEqual(card["overdue_days"], 1)
            self.assertTrue(card["workbench_url"].startswith(base))

            # today / tick api
            code, body = _http("GET", base + "/api/today?date=2027-06-05")
            self.assertEqual(code, 200, body)
            today = json.loads(body)
            bcard = next(c for c in today["cards"] if c["lead_id"] == lid_b)
            self.assertEqual(bcard["task_action"], "发跟进1")
            self.assertTrue(bcard["task_overdue"])
            code, body = _http("GET", base + "/api/tick?date=2027-06-05")
            self.assertEqual(code, 200)
            self.assertGreaterEqual(json.loads(body)["overdue_count"], 1)

            # review gate through API: 已发送 blocked before approve
            code, body = _http("POST", base + "/api/leads/%s/status?to=%s&date=2027-06-01" %
                               (lid_a, urllib.parse.quote("已发送")))
            self.assertEqual(code, 400, body)
            self.assertEqual(json.loads(body)["error"], "send_gate_blocked")

            # review card + approve + status
            code, body = _http("GET", base + "/api/review/" + lid_a)
            self.assertEqual(code, 200, body)
            self.assertEqual(json.loads(body)["status"], "信待审核")
            code, body = _http("POST", base + "/api/review/%s/approve?operator=user" % lid_a)
            self.assertEqual(code, 200, body)
            self.assertTrue(json.loads(body)["approved"])
            code, body = _http("POST", base + "/api/leads/%s/status?to=%s&date=2027-06-01&operator=user" %
                               (lid_a, urllib.parse.quote("已发送")))
            self.assertEqual(code, 200, body)
            self.assertEqual(json.loads(body)["next_action_date"], "2027-06-04")

            # request-changes logs an activity
            code, body = _http("POST", base + "/api/review/%s/request-changes?note=%s" %
                               (lid_a, urllib.parse.quote("改短一点")))
            self.assertEqual(code, 200, body)

            # unknown lead -> 404 api, clean error
            code, body = _http("GET", base + "/api/leads/LEAD-00000000-999")
            self.assertEqual(code, 404)
            self.assertEqual(json.loads(body)["error"], "lead_not_found")

            # boards / calendar / campaigns / patches / settings
            code, body = _http("GET", base + "/api/board?date=2027-06-05")
            self.assertEqual(code, 200)
            cols = {c["lifecycle"]: c for c in json.loads(body)["columns"]}
            self.assertEqual(cols["联系中"]["count"], 2)
            code, body = _http("GET", base + "/api/calendar?date=2027-06-01&days=14")
            self.assertEqual(code, 200)
            cal = json.loads(body)
            day04 = next(d for d in cal["days"] if d["date"] == "2027-06-04")
            self.assertEqual(len(day04["cards"]), 2)

            # HTML pages
            for path, needle in (("/today?date=2027-06-05", "今日队列"),
                                 ("/leads/%s?date=2027-06-05" % lid_b, "跟进序列"),
                                 ("/leads/%s?date=2027-06-05" % lid_b, "时间线"),
                                 ("/review?date=2027-06-05", "审核队列"),
                                 ("/review/%s?date=2027-06-05" % lid_a, "批准发送"),
                                 ("/board?date=2027-06-05", "线索列表"),
                                 ("/calendar?date=2027-06-01", "跟进日历"),
                                 ("/campaigns", "CAM-DE-HUB-01"),
                                 ("/patches", "知识补丁"),
                                 ("/settings", "跟进序列")):
                code, body = _http("GET", base + path)
                self.assertEqual(code, 200, "%s -> %s\n%s" % (path, code, body[:500]))
                self.assertIn(needle, body, path)

            # SSE endpoint yields connection comment promptly
            resp = urllib.request.urlopen(base + "/events", timeout=5)
            try:
                line = resp.readline().decode("utf-8")
                self.assertIn("connected", line)
            finally:
                resp.close()

            # scheduler tick logged by daemon
            deadline = time.time() + 12
            seen = ""
            while time.time() < deadline:
                seen = log_path.read_text(encoding="utf-8")
                if "tick date=" in seen:
                    break
                time.sleep(0.5)
            self.assertIn("tick date=", seen, seen[:1000])
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                proc.kill()
            log_f.close()


if __name__ == "__main__":
    unittest.main()
