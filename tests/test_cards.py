#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M2 卡片与跟进时钟测试：生命周期投影、可配置序列、card/tick/today --format md（纯标准库 unittest）。"""
import json
import shutil
import sys
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PACK = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(PACK / "src"))

from test_v31 import BaseTest, good_dims, good_draft, good_eb  # noqa: E402


class TestLifecycleProjection(unittest.TestCase):
    def test_status_maps_to_lifecycle_and_step(self):
        from yslg.domain.state_machine import lifecycle_of, sequence_step_of, allowed_targets
        self.assertEqual(lifecycle_of("待筛选"), "待筛选")
        self.assertEqual(lifecycle_of("信待审核"), "信待审核")
        for st in ("已发送", "跟进1", "跟进2", "跟进3"):
            self.assertEqual(lifecycle_of(st), "联系中")
        self.assertEqual(lifecycle_of("暂停"), "暂停")
        self.assertEqual(lifecycle_of("已成交"), "已成交")
        self.assertEqual(sequence_step_of("已发送"), "首封已发")
        self.assertEqual(sequence_step_of("跟进2"), "跟进2")
        self.assertIsNone(sequence_step_of("已回复"))
        self.assertIn("跟进1", allowed_targets("已发送"))
        self.assertEqual(allowed_targets("暂停", {"paused_from": "报价中"}), ["报价中", "已放弃"])

    def test_sequence_config_controls_next_dates(self):
        from yslg.domain.schedule import next_dates, normalize_sequences
        lead = {"thread_first_sent_date": "2027-01-01"}
        self.assertEqual(next_dates("已发送", "2027-01-05", lead)[1], "2027-01-04")
        custom = {"followups": [{"step": "跟进1", "day": 2}, {"step": "跟进2", "day": 5},
                                {"step": "跟进3", "day": 10}], "grace_days": 4}
        self.assertEqual(next_dates("已发送", "2027-01-05", lead, custom)[1], "2027-01-03")
        self.assertEqual(next_dates("跟进1", "2027-01-05", lead, custom)[1], "2027-01-06")
        self.assertEqual(next_dates("跟进3", "2027-01-05", lead, custom)[1], "2027-01-15")
        # invalid config falls back to defaults
        bad = normalize_sequences({"followups": [{"step": "跟进1", "day": "x"}], "grace_days": -1})
        self.assertEqual([f["day"] for f in bad["followups"]], [3, 7, 14])
        self.assertEqual(bad["grace_days"], 3)

    def test_build_card_derives_followup_day_and_overdue(self):
        from yslg.domain.cards import build_card
        lead = {"lead_id": "LEAD-20270101-001", "company_name": "Acme", "country": "Germany",
                "status": "跟进1", "thread_first_sent_date": "2027-01-01",
                "followup1_date": "2027-01-04", "next_action_date": "2027-01-08", "next_action": "跟进2（本轮首封 +7 天）",
                "grade": "A", "tier": "S", "fit_score": 86, "contact_name": "Jane", "contact_email": "jane@acme.de",
                "contact_email_status": "published_official", "hook": "multi-fitment wheels"}
        card = build_card(lead, "2027-01-05")
        self.assertEqual(card["lifecycle"], "联系中")
        self.assertEqual(card["sequence_step"], "跟进1")
        self.assertEqual(card["followup_day"], 4)
        self.assertEqual(card["next_touch_at"], "2027-01-08")
        self.assertFalse(card["overdue"])
        self.assertTrue(card["contact"]["outreach_ready"])
        self.assertEqual([s["day"] for s in card["schedule"]], [3, 7, 14])
        self.assertTrue(card["schedule"][0]["done"])
        self.assertFalse(card["schedule"][1]["done"])
        self.assertEqual(card["schedule"][1]["due"], "2027-01-08")
        late = build_card(lead, "2027-01-10")
        self.assertTrue(late["overdue"])
        self.assertEqual(late["overdue_days"], 2)
        self.assertEqual(late["followup_day"], 9)


class TestCardCommands(BaseTest):
    def _lead_to_sent(self, dom="card-test.de"):
        self.seed_camp()
        lid = self.seed_lead(dom)["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor",
                "dims": good_dims(), "email_brief": good_eb()})
        c, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "Jane",
                         "email": "jane@" + dom, "email_status": "published_official",
                         "contact_source_url": "https://" + dom + "/contact"})
        self.call(["crm", "submit-review", lid, "-"], good_draft(lid, c["contact_id"]))
        self.call(["crm", "approve-email", lid])
        self.call(["crm", "status", lid, "--to", "已发送", "--date", "2027-03-01", "--operator", "user"])
        return lid

    def test_card_cli_json_and_markdown(self):
        lid = self._lead_to_sent()
        card, _ = self.call(["card", lid, "--date", "2027-03-04"])
        self.assertEqual(card["lead_id"], lid)
        self.assertEqual(card["lifecycle"], "联系中")
        self.assertEqual(card["sequence_step"], "首封已发")
        self.assertEqual(card["followup_day"], 3)
        self.assertEqual(card["touch_anchor"], "2027-03-01")
        self.assertEqual(card["next_touch_at"], "2027-03-04")
        self.assertFalse(card["overdue"])
        self.assertEqual(card["contact"]["email"], "jane@card-test.de")
        self.assertTrue(card["contact"]["outreach_ready"])
        self.assertTrue(card["recent_activities"])
        d, p = self.call(["card", lid, "--date", "2027-03-06", "--format", "md"], rc=0)
        md = p.stdout
        self.assertIn("【%s】" % lid, md)
        self.assertIn("状态：联系中", md)
        self.assertIn("第5天", md)
        self.assertIn("下次跟进：2027-03-04", md)
        self.assertIn("已逾期2天", md)
        self.assertIn("序列：跟进1 D+3（2027-03-04） ·", md)

    def test_followup_advance_keeps_anchor_and_card_reflects_step(self):
        lid = self._lead_to_sent("adv.de")
        s, _ = self.call(["crm", "status", lid, "--to", "跟进1", "--date", "2027-03-05", "--operator", "user"])
        self.assertEqual(s["next_action_date"], "2027-03-08")
        card, _ = self.call(["card", lid, "--date", "2027-03-05"])
        self.assertEqual(card["lifecycle"], "联系中")
        self.assertEqual(card["sequence_step"], "跟进1")
        self.assertEqual(card["followup_day"], 4)
        self.assertEqual(card["next_touch_at"], "2027-03-08")
        self.assertTrue(card["schedule"][0]["done"])
        self.assertEqual(card["schedule"][1]["due"], "2027-03-08")

    def test_tick_and_today_md_queue(self):
        lid = self._lead_to_sent("queue.de")
        early, _ = self.call(["tick", "--date", "2027-03-03"])
        self.assertEqual(early["count"], 0)
        due, _ = self.call(["tick", "--date", "2027-03-04"])
        self.assertEqual(due["count"], 1)
        c = due["cards"][0]
        self.assertEqual(c["lead_id"], lid)
        self.assertEqual(c["task_action"], "发跟进1")
        self.assertFalse(c["task_overdue"])
        overdue, _ = self.call(["tick", "--date", "2027-03-06"])
        self.assertEqual(overdue["overdue_count"], 1)
        self.assertTrue(overdue["cards"][0]["task_overdue"])
        # idempotent: repeated tick returns identical payload
        again, _ = self.call(["tick", "--date", "2027-03-06"])
        self.assertEqual(overdue, again)
        # today --format md renders the same queue as cards
        d, p = self.call(["crm", "today", "--date", "2027-03-06", "--format", "md"], rc=0)
        self.assertIn("今日队列 2027-03-06（1 项，逾期 1）", p.stdout)
        self.assertIn("今日动作：发跟进1（逾期）", p.stdout)

    def test_sequences_json_in_home_overrides_clock(self):
        shutil.copytree(PACK / "knowledge", self.home / "knowledge")
        (self.home / "knowledge" / "sequences.json").write_text(json.dumps({
            "followups": [{"step": "跟进1", "day": 2}, {"step": "跟进2", "day": 5}, {"step": "跟进3", "day": 10}],
            "grace_days": 4, "reply_next_days": 1, "quote_next_days": 3}, ensure_ascii=False), encoding="utf-8")
        self.seed_camp()
        lid = self.seed_lead("seq-test.de")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor",
                "dims": good_dims(), "email_brief": good_eb()})
        c, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "Jane",
                         "email": "jane@seq-test.de", "email_status": "published_official",
                         "contact_source_url": "https://seq-test.de/contact"})
        self.call(["crm", "submit-review", lid, "-"], good_draft(lid, c["contact_id"]))
        self.call(["crm", "approve-email", lid])
        s, _ = self.call(["crm", "status", lid, "--to", "已发送", "--date", "2027-04-01", "--operator", "user"])
        self.assertEqual(s["next_action_date"], "2027-04-03")
        card, _ = self.call(["card", lid, "--date", "2027-04-03"])
        self.assertEqual([x["day"] for x in card["schedule"]], [2, 5, 10])
        self.assertEqual(card["schedule"][0]["due"], "2027-04-03")
        self.assertEqual(card["next_touch_at"], "2027-04-03")


if __name__ == "__main__":
    unittest.main()
