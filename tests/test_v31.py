#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.1 回归测试（纯标准库 unittest）。所有写测试均在临时目录运行，不污染仓库 data/ 与 knowledge/。"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
YSLG = str(PACK / "tools" / "yslg.py")
sys.path.insert(0, str(PACK / "tools"))
sys.path.insert(0, str(PACK / "workflows"))
import yslg as tool_mod  # noqa: E402
from harness_workflow import LeadGenWorkflow  # noqa: E402


def load_jsonl(p):
    p = Path(p)
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def make_matrix():
    negs = '-alibaba -made-in-china -"machine shop"'
    cts = ["改装轮毂品牌", "轮毂配件分销商", "越野改装件OEM"]
    arr = []
    for i in range(8):
        arr.append({
            "no": i + 1, "class": ["base", "identity"][i % 2],
            "query": f'("wheel brand" OR "spacer brand") OEM keyword{i} {negs}',
            "negative": negs, "source": "Google", "customer_type": cts[i % 3], "expected_yield": "≥6",
        })
    return arr


def make_campaign(cid="CAM-DE-HUB-01", **kw):
    d = {"campaign_id": cid, "product_sold": "轮毂转接法兰", "region_target": "Germany", "region_codes": ["DE"],
         "industry_l1": "IND-AUTO", "scenario_code": "APP-HUB-002", "app_code": "APP-HUB-002",
         "market_path": "Vehicle Parts > Wheels > Hub Spacers", "search_language": "English, Deutsch",
         "cert_gate": "无强制认证", "fit_tier": "S", "target_count": 20, "keyword_matrix": make_matrix()}
    d.update(kw)
    return d


def good_dims(**kw):
    d = {"manufacturing_demand": 28, "outsourcing_likelihood": 22, "process_capability_fit": 18,
         "scale_and_repeatability": 12, "contactability": 8}
    d.update(kw)
    return d


def good_eb():
    return {"their_product": "T6 forged wheels", "part_hypothesis": "6061 hub spacers in small batches",
            "buying_context": "multi-fitment SKU range", "yongsheng_proof": "machining centers with ±0.005 mm positioning accuracy, final part tolerance confirmed per drawing",
            "hook": "multi-fitment wheels need multiple spacer sizes", "hook_source_url": "https://example.test/products"}


def good_draft(lid, cid, body=None):
    return {"lead_id": lid, "contact_id": cid, "language": "English",
            "subject": "Spacers for your T6 line",
            "alt_subjects": ["Hub adapters small batches", "CNC spacers small runs"],
            "body": body or "Hi Jane, saw your T6 forged line. Multi-fitment wheels need small batches of spacers. We run machining centers with ±0.005 mm positioning accuracy — final part tolerance is confirmed per drawing. Send a drawing for a DFM review. If this isn't relevant, reply \"no\" and I won't follow up.",
            "followups": [
                {"day": 3, "body": "Quick add: we run 35+ CNC lathes. Not relevant? Reply \"no\"."},
                {"day": 7, "body": "Sourcing spacers now? Not interested? Reply \"no\"."},
                {"day": 14, "body": "I'll close the loop here. Not interested? Reply \"no\"."},
            ], "draft_status": "needs_review"}


class BaseTest(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.home = Path(self._td.name) / "home"
        self.home.mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ, YSLG_HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")

    def tearDown(self):
        self._td.cleanup()

    def call(self, args, obj=None, rc=0, env=None):
        p = subprocess.run([sys.executable, YSLG] + [str(a) for a in args],
                           input=json.dumps(obj, ensure_ascii=False) if obj is not None else None,
                           capture_output=True, text=True, encoding="utf-8", env=env or self.env)
        data = None
        try:
            data = json.loads(p.stdout)
        except Exception:
            data = {"raw": p.stdout, "stderr": p.stderr}
        if rc is not None:
            self.assertEqual(p.returncode, rc, msg="args=%s\nstdout=%s\nstderr=%s" % (args, p.stdout[:2000], p.stderr[:2000]))
        return data, p

    def seed_camp(self, cid="CAM-DE-HUB-01"):
        return self.call(["crm", "add-campaign", "-"], make_campaign(cid))[0]

    def seed_lead(self, dom="acme-test.de", cid="CAM-DE-HUB-01", **extra):
        d = {"campaign_id": cid, "company_name": "Test Wheel " + dom, "domain": dom, "country": "Germany",
             "source_channel": "Google搜索", "query_used": "wheel brand @p1", "lead_source_url": "https://" + dom + "/products",
             "main_business": "Forged wheels and spacers", "one_liner": "Forged wheels and spacers",
             "evidence": [{"claim": "forged spacers line", "source_url": "https://" + dom + "/products", "source_type": "official_website", "page": "products"}]}
        d.update(extra)
        return self.call(["crm", "add-lead", "-"], d)[0]


class TestKnowledgeAndRetrieval(BaseTest):
    def test_index_30_fields_and_all_variants_lint_clean(self):
        rows = load_jsonl(PACK / "knowledge/acquisition_index.jsonl")
        self.assertEqual(len(rows), 84)
        self.assertEqual(len({r["code"] for r in rows}), 84)
        self.assertEqual({len(r) for r in rows}, {30})
        expected_keys = set(tool_mod.INDEX_FIELDS) if hasattr(tool_mod, "INDEX_FIELDS") else None
        if expected_keys:
            for r in rows:
                self.assertEqual(set(r), expected_keys, r["code"])
        tax = json.loads((PACK / "knowledge/market_taxonomy.json").read_text(encoding="utf-8"))
        l1s = {x["id"] for x in tax["l1"]}
        l2s = {x["id"]: x for x in tax["l2"]}
        cat = json.loads((PACK / "knowledge/component_catalog.json").read_text(encoding="utf-8"))["by_scenario"]
        linked = set()
        for lid, node in l2s.items():
            for c in node.get("scenarios", []):
                linked.add(c)
        self.assertEqual(linked, {r["code"] for r in rows})
        for r in rows:
            self.assertIn(r["l1"], l1s)
            self.assertIn(r["code"], l2s[r["l2"]]["scenarios"])
            self.assertTrue(r["product_terms"] and r["signals"] and r["parts_zh"], r["code"])
            self.assertNotIn("—", str(r["product_terms"]) + str(r["signals"]) + r["base_query"])
            self.assertNotIn("module supplier", r["base_query"], r["code"])
            self.assertTrue(cat[r["code"]]["parts"])
            td, _ = self.call(["kb", "terms", r["code"], "--region", "United Arab Emirates"])
            self.assertTrue(td["variants"], r["code"])
            for v in td["variants"]:
                self.assertFalse(v.get("needs_rewrite"), (r["code"], v))
                ld, _ = self.call(["lint", "terms", "--query", v["query"]], rc=0)
                self.assertTrue(ld["ok"])

    def test_chinese_and_cross_domain_retrieval(self):
        cases = {"轮毂": "APP-HUB-001", "法兰": "APP-FLG-001", "光伏": "APP-PV-001-B", "发动机曲轴": "APP-AE-001",
                 "美容仪外壳": "APP-BEAUTY-001", "金属档把": "APP-KNOB-001"}
        for q, want in cases.items():
            d, _ = self.call(["kb", "resolve", q])
            got = [s["code"] for s in d["scenarios"]]
            self.assertIn(want, got, (q, got))
        d, _ = self.call(["kb", "resolve", "pump repair parts", "--top", "5"])
        codes = [s["code"] for s in d["scenarios"]]
        self.assertEqual(codes[0], "APP-PV-001")
        self.assertNotIn("APP-PV-001-B", codes)

    def test_kb_pack_profile_and_token_sizes(self):
        d, p = self.call(["kb", "pack", "轮毂转接法兰", "--region", "Germany"])
        self.assertTrue(d["scenario"] and d["terms"]["variants"])
        self.assertLess(len(p.stdout.encode("utf-8")), 4500)
        ident, _ = self.call(["kb", "profile", "--section", "identity"])
        self.assertEqual(ident["identity"]["name_en"], "Ningbo Yongsheng Machinery Co., Ltd.")
        cp = json.loads((PACK / "knowledge/company_profile.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cp["open_verifications"]), 4)
        self.assertTrue(all("{" not in str(v) for preset in cp["contacts"]["signature_presets"].values() for v in preset.values()))
        s_full, p1 = self.call(["kb", "rules", "--set", "search"])
        s_comp, p2 = self.call(["kb", "rules", "--set", "search", "--compact"])
        self.assertLess(len(p2.stdout), len(p1.stdout))
        self.assertIn("matrix_classes", s_comp)

    def test_skill_md_size_reduced_and_frontmatter_valid(self):
        if subprocess.run(["git", "-C", str(PACK), "rev-parse", "--verify", "--quiet", "v3.0"]).returncode != 0:
            self.skipTest("v3.0 baseline git tag not present in this repository")
        names = ["lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
                 "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator"]
        old_bytes, new_bytes = 0, 0
        for n in names:
            old_b = subprocess.check_output(["git", "-C", str(PACK), "show", "v3.0:skills/%s/SKILL.md" % n])
            new_p = PACK / "skills" / n / "SKILL.md"
            new_b = new_p.read_bytes()
            old_bytes += len(old_b)
            new_bytes += len(new_b)
            txt = new_b.decode("utf-8")
            self.assertTrue(txt.startswith("---\n"))
            fm = txt.split("---", 2)[1]
            self.assertIn("name: " + n, fm)
            self.assertIn("agent_created: true", fm)
            self.assertIn("description:", fm)
        self.assertLess(new_bytes, old_bytes * 0.7, f"expected SKILL body reduction >=10pct: {old_bytes} -> {new_bytes}")

    def test_all_kb_variants_and_email_playbook_example_lint(self):
        ep = (PACK / "skills/cold-email-writer/references/email_playbook.md").read_text(encoding="utf-8")
        m = re.search(r"```json\n(\{.*?\})\n```", ep, re.S)
        self.assertIsNotNone(m)
        sample = json.loads(m.group(1))
        res, _ = self.call(["lint", "email", "-"], sample, rc=0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["issues"], [])  # 示例零 warning


class TestLintAndScore(BaseTest):
    def test_email_lint_strict_rules(self):
        base = good_draft("L", "C")
        # 101 words fails (was allowed up to 105 in v3)
        b101 = dict(base, body=("word " * 95) + "If this isn't relevant, reply no.")
        r, _ = self.call(["lint", "email", "-"], b101, rc=1)
        self.assertIn("body_too_long", [i["issue"] for i in r["issues"]])
        # Signature excluded from word count
        sig_body = base["body"] + "\nBest regards,\nLi Yonggui\nNingbo Yongsheng Machinery\nliyonggui@ysjxgs.cn\n"
        r, _ = self.call(["lint", "email", "-"], dict(base, body=sig_body), rc=0)
        self.assertTrue(r["ok"])
        # Placeholders
        for ph in ("{FirstName}", "{{name}}", "{sender_name}"):
            r, _ = self.call(["lint", "email", "-"], dict(base, body=base["body"] + " " + ph), rc=1)
            self.assertIn("unfilled_placeholder", [i["issue"] for i in r["issues"]])
        # Overclaim variants without positioning accuracy context
        for bad in ("holding ±0.005 mm precision", "guaranteed ±0.005 mm parts"):
            r, _ = self.call(["lint", "email", "-"], dict(base, body="Hi Jane, we offer " + bad + ". If this isn't relevant, reply \"no\"."), rc=1)
            self.assertIn("tolerance_overclaim", [i["issue"] for i in r["issues"]])
        # Ra 0.4 qualifier
        r, _ = self.call(["lint", "email", "-"], dict(base, body="Hi Jane, we give Ra 0.4 finish for every part. If this isn't relevant, reply \"no\"."), rc=1)
        self.assertIn("roughness_overclaim", [i["issue"] for i in r["issues"]])
        # Followups checked for cert and length
        fups = [dict(f) for f in base["followups"]]
        fups[0]["body"] = "ISO 9001 certified parts. Reply no if not relevant."
        r, _ = self.call(["lint", "email", "-"], dict(base, followups=fups), rc=1)
        self.assertIn("unverified_certification_claim", [i["issue"] for i in r["issues"]])
        fups2 = [dict(f) for f in base["followups"]]
        fups2[0]["body"] = ("great parts " * 30) + " Reply no if not relevant."
        r, _ = self.call(["lint", "email", "-"], dict(base, followups=fups2), rc=1)
        self.assertIn("followup_too_long", [i["issue"] for i in r["issues"]])
        # Subject FREE / ! / length; missing opt-out hard error
        r, _ = self.call(["lint", "email", "-"], dict(base, subject="FREE quote for spacers"), rc=1)
        self.assertIn("subject_spam_trigger", [i["issue"] for i in r["issues"]])
        r, _ = self.call(["lint", "email", "-"], dict(base, subject="A" * 65 + "a"), rc=1)
        self.assertIn("subject_too_long", [i["issue"] for i in r["issues"]])
        r, _ = self.call(["lint", "email", "-"], dict(base, body="Hi Jane, we make spacers."), rc=1)
        self.assertIn("no_opt_out_line", [i["issue"] for i in r["issues"]])

    def test_matrix_lint_strict(self):
        m = make_matrix()
        self.assertTrue(tool_mod._matrix_check(m, tool_mod._load_json("search_rules.json"))["ok"])
        m2 = [dict(x) for x in m]
        m2[0]["negative"] = "-not-in-query-word"
        res = tool_mod._matrix_check(m2, tool_mod._load_json("search_rules.json"))
        self.assertFalse(res["ok"])
        self.assertIn("negative_field_not_in_query", [i["issue"] for i in res["issues"]])
        m3 = [dict(x) for x in m]
        m3[0].pop("expected_yield")
        res = tool_mod._matrix_check(m3, tool_mod._load_json("search_rules.json"))
        self.assertFalse(res["ok"])
        m4 = [dict(x) for x in m]
        m4[0]["query"] = '"hub-centric" brand OEM'
        res = tool_mod._matrix_check(m4, tool_mod._load_json("search_rules.json"))
        self.assertIn("no_negative_terms", [i["issue"] for i in res["issues"]])
        m5 = [dict(x) for x in m]
        m5[0]["query"] = '("—") (brand) -alibaba'
        res = tool_mod._matrix_check(m5, tool_mod._load_json("search_rules.json"))
        self.assertIn("placeholder_term_in_query", [i["issue"] for i in res["issues"]])

    def test_score_strict_input_and_holds(self):
        self.call(["score", "--input", "-"], {"dims": good_dims(manufacturing_demand="abc")}, rc=2)
        self.call(["score", "--input", "-"], {"dims": good_dims(manufacturing_demand=40)}, rc=2)
        r, _ = self.call(["score", "--input", "-"], {"dims": good_dims(), "competitor": "suspected"})
        self.assertEqual(r["decision"], "needs_manual_review")
        self.assertEqual(r["recommended_status"], "待筛选")
        self.assertIn("suspected_competitor", r["holds"])
        r, _ = self.call(["score", "--input", "-"], {"dims": good_dims(), "cert_gate": "IATF16949"})
        self.assertEqual(r["decision"], "needs_manual_review")
        self.assertIn("cert_gate", r["holds"])
        r, _ = self.call(["score", "--input", "-"], {"dims": good_dims(), "cert_gate": "IATF16949", "user_approved_holds": ["cert_gate"]})
        self.assertEqual(r["grade"], "B")
        self.assertEqual(r["decision"], "qualify")
        self.assertEqual(r["holds"], [])
        r, _ = self.call(["score", "--input", "-"], {"dims": good_dims(manufacturing_demand=15, outsourcing_likelihood=12, process_capability_fit=10)})
        self.assertEqual(r["decision"], "nurture")
        self.assertEqual(r["recommended_status"], "待筛选")


class TestCRMGatesConcurrencyMigration(BaseTest):
    def test_add_lead_gates_and_atomic_batch(self):
        self.seed_camp()
        self.call(["crm", "add-lead", "-"], {"campaign_id": "CAM-FAKE-99", "company_name": "X", "country": "DE",
                  "source_channel": "Google搜索", "query_used": "q -alibaba", "lead_source_url": "https://x.de",
                  "domain": "x.de", "evidence": [{"claim": "x", "source_url": "https://x.de", "source_type": "official_website"}]}, rc=2)
        self.call(["crm", "add-lead", "-"], {"campaign_id": "CAM-DE-HUB-01", "company_name": "X", "domain": "badstatus.de",
                  "country": "DE", "source_channel": "Google搜索", "query_used": "q", "lead_source_url": "https://badstatus.de",
                  "status": "已成交", "evidence": [{"claim": "x", "source_url": "https://badstatus.de", "source_type": "official_website"}]}, rc=2)
        # Batch with 1 duplicate domain inside batch -> skipped not crash, but invalid schema item -> whole batch aborts
        bad_batch = [
            {"campaign_id": "CAM-DE-HUB-01", "company_name": "Good1", "domain": "g1.de", "country": "DE", "source_channel": "Google搜索",
             "query_used": "q", "lead_source_url": "https://g1.de", "evidence": [{"claim": "x", "source_url": "https://g1.de", "source_type": "official_website"}]},
            {"campaign_id": "CAM-DE-HUB-01", "company_name": "BadNoEvidence", "domain": "bad.de", "country": "DE", "source_channel": "Google搜索",
             "query_used": "q", "lead_source_url": "https://bad.de"},
        ]
        self.call(["crm", "add-lead", "-"], bad_batch, rc=2)
        self.assertEqual(len(load_jsonl(self.home / "data/leads.jsonl")), 0)  # 原子回滚
        good_batch = [dict(bad_batch[0]), dict(bad_batch[0], domain="g2.de", company_name="Good2")]
        out, _ = self.call(["crm", "add-lead", "-"], good_batch, rc=0)
        self.assertEqual(out["count"], 2)
        self.assertNotEqual(out["items"][0]["lead_id"], out["items"][1]["lead_id"])
        # Historical domain imported blocks by default
        hist_file = self.home / "hist.csv"
        hist_file.write_text("domain,company_name\nhistco.com,Hist\n", encoding="utf-8")
        self.call(["crm", "import-historical", str(hist_file)])
        d, _ = self.call(["crm", "dedupe", "https://www.histco.com/page"], rc=0)
        self.assertEqual(d["status"], "historical")

    def test_concurrent_writes_no_lost_rows_or_duplicate_ids(self):
        self.seed_camp()
        def add_one(i):
            env = dict(self.env)
            d = {"campaign_id": "CAM-DE-HUB-01", "company_name": "Parallel %d" % i, "domain": "par%d.de" % i, "country": "DE",
                 "source_channel": "Google搜索", "query_used": "q -alibaba", "lead_source_url": "https://par%d.de" % i,
                 "evidence": [{"claim": "x", "source_url": "https://par%d.de" % i, "source_type": "official_website"}]}
            p = subprocess.run([sys.executable, YSLG, "crm", "add-lead", "-"], input=json.dumps(d, ensure_ascii=False),
                               capture_output=True, text=True, encoding="utf-8", env=env)
            return p.returncode, p.stdout
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            results = list(ex.map(add_one, range(12)))
        self.assertTrue(all(rc == 0 for rc, _ in results), [r for r in results if r[0] != 0])
        leads = load_jsonl(self.home / "data/leads.jsonl")
        self.assertEqual(len(leads), 12)
        self.assertEqual(len({r["lead_id"] for r in leads}), 12)
        # Parallel log-event activity ID uniqueness
        lid = leads[0]["lead_id"]
        def log_ev(i):
            ev = {"lead_id": lid, "activity_type": "note", "summary": "parallel note %d" % i, "payload": {"i": i}}
            p = subprocess.run([sys.executable, YSLG, "crm", "log-event", "-"], input=json.dumps(ev),
                               capture_output=True, text=True, encoding="utf-8", env=dict(self.env))
            return p.returncode
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            rcs = list(ex.map(log_ev, range(16)))
        self.assertTrue(all(r == 0 for r in rcs))
        acts = load_jsonl(self.home / "data/activities.jsonl")
        self.assertEqual(len({a["activity_id"] for a in acts}), len(acts))

    def test_contacts_eligibility_primary_idempotent_and_90d(self):
        self.seed_camp()
        lid = self.seed_lead("c-test.de")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()})
        c1, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "P", "email": "p@c-test.de",
                          "email_status": "pattern_inferred", "outreach_eligible": True, "contact_source_url": "https://c-test.de/c"})
        self.assertFalse(c1["outreach_eligible"])
        # Duplicate email merges
        c1b, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "P Updated", "email": "P@c-test.de",
                           "email_status": "pattern_inferred", "contact_source_url": "https://c-test.de/c"})
        self.assertTrue(c1b["merged"])
        self.assertEqual(c1b["contact_id"], c1["contact_id"])
        # Explicit primary switch and invalid status
        c2, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "J", "email": "j@c-test.de",
                          "email_status": "published_official", "contact_source_url": "https://c-test.de/about", "is_primary": True})
        self.assertTrue(c2["is_primary"])
        self.assertTrue(c2["outreach_eligible"])
        contacts = load_jsonl(self.home / "data/contacts.jsonl")
        self.assertEqual(sum(1 for c in contacts if c.get("is_primary")), 1)
        # Old checked_at (>90 days) blocks submit-review
        self.call(["crm", "update-contact", c2["contact_id"], "-"], {"checked_at": "2026-01-01"})
        draft = good_draft(lid, c2["contact_id"])
        self.call(["crm", "submit-review", lid, "-"], draft, rc=2)
        # Fresh checked_at allows; invalid email_status accepted & blocks
        self.call(["crm", "update-contact", c2["contact_id"], "-"], {"checked_at": tool_mod.today_str(), "email_status": "invalid"})
        self.assertFalse(load_jsonl(self.home / "data/contacts.jsonl")[-1]["outreach_eligible"])

    def test_full_review_approval_send_hash_flow_and_pause_resume(self):
        self.seed_camp()
        lid = self.seed_lead("flow-test.de")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()})
        c, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "Jane", "email": "jane@flow-test.de",
                         "email_status": "published_official", "contact_source_url": "https://flow-test.de/contact"})
        self.assertEqual(c["is_primary"], True)
        draft = good_draft(lid, c["contact_id"])
        draft_path = self.home / "input_draft.json"
        draft_path.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        card, _ = self.call(["crm", "submit-review", lid, str(draft_path)], rc=0)
        self.assertEqual(card["status"], "信待审核")
        self.assertTrue(card["readiness"]["ok"])
        # Cannot send before approve-email
        err, _ = self.call(["crm", "status", lid, "--to", "已发送"], rc=2)
        self.assertEqual(err["error"], "send_gate_blocked")
        self.call(["crm", "approve-email", lid])
        # Modify canonical draft after approval -> hash mismatch blocks send
        canon = self.home / "data/drafts" / (lid + ".json")
        modified = dict(draft, subject="Changed subject after approval")
        canon.write_text(json.dumps(modified, ensure_ascii=False), encoding="utf-8")
        self.call(["crm", "status", lid, "--to", "已发送"], rc=2)
        # Re-submit modified draft (refresh from 信待审核), approve, send
        card2, _ = self.call(["crm", "submit-review", lid, str(canon)], rc=0)
        self.assertEqual(card2["status"], "信待审核")
        self.call(["crm", "approve-email", lid])
        today = tool_mod.today_str()
        s, _ = self.call(["crm", "status", lid, "--to", "已发送", "--date", today, "--operator", "user"])
        self.assertEqual(s["next_action_date"], tool_mod.add_days(today, 3))
        # Pause preserves next_action/date and expiry shows in today
        self.call(["crm", "status", lid, "--to", "暂停", "--reason", "客户度假", "--until", tool_mod.add_days(today, 5)])
        pr = load_jsonl(self.home / "data/leads.jsonl")[0]
        self.assertEqual(pr["paused_next_action_date"], tool_mod.add_days(today, 3))
        t1, _ = self.call(["crm", "today", "--date", tool_mod.add_days(today, 5)])
        self.assertTrue(any(x["lead_id"] == lid and "暂停到期" in x["action"] for x in t1["tasks"]))
        self.call(["crm", "status", lid, "--to", "已发送", "--date", tool_mod.add_days(today, 5)])
        r_lead = load_jsonl(self.home / "data/leads.jsonl")[0]
        self.assertEqual(r_lead["next_action_date"], tool_mod.add_days(today, 3))
        # Advance followup1 late on day5 -> followup2 still anchored day7 from first email
        s_f1, _ = self.call(["crm", "status", lid, "--to", "跟进1", "--date", tool_mod.add_days(today, 5)])
        self.assertEqual(s_f1["next_action_date"], tool_mod.add_days(today, 7))
        leads = load_jsonl(self.home / "data/leads.jsonl")[0]
        self.assertEqual(leads["followup1_date"], tool_mod.add_days(today, 5))

    def test_review_funnel_cumulative_and_10d_suppression_reply_branches(self):
        self.seed_camp()
        # Lead 1: sent -> positive reply -> lost after price mismatch (must still count sent=1, replied=1)
        l1 = self.seed_lead("won-then-lost.de", query_used="base wheel query @p1")["lead_id"]
        # Directly seed via apply-eval + contacts + full flow helper
        def get_to_sent(lid, dom):
            self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()})
            c, _ = self.call(["crm", "add-contact", "-"], {"lead_id": lid, "full_name": "Buyer", "email": "buyer@" + dom,
                             "email_status": "published_official", "contact_source_url": "https://" + dom + "/c"})
            draft = good_draft(lid, c["contact_id"])
            self.call(["crm", "submit-review", lid, "-"], draft)
            self.call(["crm", "approve-email", lid])
            self.call(["crm", "status", lid, "--to", "已发送"])
        get_to_sent(l1, "won-then-lost.de")
        self.call(["crm", "log-reply", l1, "--type", "positive"])
        self.call(["crm", "status", l1, "--to", "已放弃", "--reason", "价格不匹配"])
        # Lead 2: sent -> unsubscribe (counts sent, not replied; email suppressed)
        l2 = self.seed_lead("optout.de", query_used="base wheel query @p2")["lead_id"]
        get_to_sent(l2, "optout.de")
        self.call(["crm", "log-reply", l2, "--type", "unsubscribe"])
        # Lead 3: sent -> no reply -> lost after followups (counts sent, not replied)
        l3 = self.seed_lead("silent.de", query_used="other silent query @p1")["lead_id"]
        get_to_sent(l3, "silent.de")
        self.call(["crm", "status", l3, "--to", "已放弃", "--reason", "无回复"])
        rev, _ = self.call(["crm", "review"])
        f = rev["funnel"]
        self.assertEqual(f["sent"], 3)
        self.assertEqual(f["replied"], 1)  # unsubscribe not counted as sales inquiry reply
        self.assertEqual(f["lost_after_reply"], 1)
        self.assertEqual(rev["conversion_pct"]["sent_to_replied"], 33.3)
        # wasted_keywords groups base query ignoring @p1/@p2? l1 had base query with replied so not wasted; test pure query group:
        l4 = self.seed_lead("w1.de", query_used="cold kw @p1")["lead_id"]
        l5 = self.seed_lead("w2.de", query_used="cold kw @p2")["lead_id"]
        l6 = self.seed_lead("w3.de", query_used="cold kw")["lead_id"]
        for lid in (l4, l5, l6):
            self.call(["crm", "apply-evaluations", "-"], {"lead_id": lid, "competitor": "competitor", "dims": good_dims()})
        rev2, _ = self.call(["crm", "review"])
        self.assertIn("cold kw", rev2["wasted_keywords"])
        # Suppression only blocks that email, not whole company domain for other contact
        sup_rows = load_jsonl(self.home / "data/suppression.jsonl")
        self.assertTrue(any(r.get("type") == "email" for r in sup_rows if r.get("active")))
        # Bounce on a fresh 2-contact lead switches primary
        lb = self.seed_lead("bounceco.de")["lead_id"]
        self.call(["crm", "apply-evaluations", "-"], {"lead_id": lb, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()})
        self.call(["crm", "add-contact", "-"], [{"lead_id": lb, "full_name": "A", "email": "a@bounceco.de", "email_status": "published_official", "contact_source_url": "https://bounceco.de", "buying_role": "sourcing"},
                                                {"lead_id": lb, "full_name": "B", "email": "b@bounceco.de", "email_status": "published_official", "contact_source_url": "https://bounceco.de", "is_primary": True}])
        b_res, _ = self.call(["crm", "log-reply", lb, "--type", "bounce"])
        self.assertIsNotNone(b_res["replacement"])
        self.assertNotEqual(b_res["replacement"]["email"], "b@bounceco.de")
        # Quote gate
        lc = self.seed_lead("quote.de")["lead_id"]
        self.call(["crm", "log-reply", lc, "--type", "info"])  # early status auto-aligned to 已回复
        self.assertEqual(load_jsonl(self.home / "data/leads.jsonl")[-1]["status"], "已回复")
        self.call(["crm", "status", lc, "--to", "报价中"], rc=2)
        q, _ = self.call(["crm", "decide-quote", lc, "-"], {"quote_amount_usd": 2500, "payment_terms": "T/T"})
        self.assertEqual(q["status"], "报价中")

    def test_crm_today_never_outputs_ineligible_recipient_for_legacy_row(self):
        # Simulate legacy 信待审核 row with primary pattern_inferred via raw fixture file + migrate
        ddir = self.home / "data"
        ddir.mkdir(parents=True, exist_ok=True)
        lid = "LEAD-20261220-099"
        lead = {"lead_id": lid, "campaign_id": "CAM-X", "company_name": "LegacyCo", "domain": "leg.de", "country": "DE",
                "source_channel": "Google", "query_used": "q", "lead_source_url": "https://leg.de", "status": "信待审核",
                "next_action_date": "2026-12-01", "created_date": "2026-12-01", "last_updated": "2026-12-01",
                "evidence": [{"claim": "x", "source_url": "https://leg.de", "source_type": "official_website"}]}
        (ddir / "leads.jsonl").write_text(json.dumps(lead) + "\n", encoding="utf-8")
        c = {"contact_id": "CT-20261220-099-01", "lead_id": lid, "full_name": "X", "email": "guess@leg.de",
             "email_status": "pattern_inferred", "outreach_eligible": False, "is_primary": True,
             "contact_source_url": "https://leg.de", "checked_at": "2026-12-01"}
        (ddir / "contacts.jsonl").write_text(json.dumps(c) + "\n", encoding="utf-8")
        mig, _ = self.call(["crm", "migrate", "--apply"])
        self.assertTrue(mig["applied"])
        t, _ = self.call(["crm", "today"])
        tasks = [x for x in t["tasks"] if x["lead_id"] == lid]
        self.assertTrue(tasks)
        self.assertEqual(tasks[0]["recipient"], "")
        self.assertFalse(tasks[0]["send_ready"])

    def test_migrate_real_data_dry_run_untouched_and_apply_clean(self):
        real_data = PACK / "data"
        shutil.copytree(real_data, self.home / "data")
        before = {p.name: p.read_bytes() for p in (self.home / "data").glob("*") if p.is_file() and p.suffix in (".jsonl", ".txt")}
        dry, _ = self.call(["crm", "migrate"])
        self.assertTrue(dry["ready_to_apply"], dry)
        after = {p.name: p.read_bytes() for p in (self.home / "data").glob("*") if p.is_file() and p.suffix in (".jsonl", ".txt")}
        self.assertEqual(before, after)  # dry-run 字节级不变
        ap, _ = self.call(["crm", "migrate", "--apply"])
        self.assertTrue(ap["applied"])
        for fn, sn in (("leads.jsonl", "lead_record.v3.schema.json"), ("contacts.jsonl", "contact.v3.schema.json"),
                       ("campaigns.jsonl", "campaign_brief.v3.schema.json"), ("activities.jsonl", "activity.v3.schema.json")):
            rows = load_jsonl(self.home / "data" / fn)
            for r in rows:
                errs = tool_mod.validate_schema(r, tool_mod._schema(sn))
                self.assertEqual(errs, [], (fn, errs))
        # Update one migrated legacy row succeeds without schema failure
        lids = [r["lead_id"] for r in load_jsonl(self.home / "data/leads.jsonl")]
        self.call(["crm", "update-lead", lids[0], "-"], {"notes": "post-migration update ok"})


class TestPatchLifecycle(BaseTest):
    def test_patches_propose_approve_apply_isolated_knowledge(self):
        shutil.copytree(PACK / "knowledge", self.home / "knowledge")
        kfile = self.home / "knowledge/acquisition_index.jsonl"
        orig_bytes = kfile.read_bytes()
        bad_p = [{"change_type": "update_search_template", "code": "APP-HUB-002", "field": "base_query",
                  "new_value": "custom machining -alibaba", "evidence": "bad query"}]
        self.call(["kb", "propose-patches", "-"], bad_p, rc=2)
        self.assertFalse((self.home / "data/patches.jsonl").exists())

        good_p = [{"change_type": "update_search_template", "code": "APP-HUB-002", "field": "base_query",
                   "new_value": '("wheel adapter brand" OR "hub spacer OEM") (sourcing OR procurement) -alibaba -"machine shop"',
                   "evidence": "unit test evidence lead1/2/3"}]
        pr, _ = self.call(["kb", "propose-patches", "-"], good_p)
        pid = pr["patch_ids"][0]
        self.assertEqual(kfile.read_bytes(), orig_bytes)  # 提案不动 knowledge
        # Cannot apply before approved
        ap0, _ = self.call(["kb", "apply-patches", "--apply", "--approved-by", "tester"])
        self.assertEqual(ap0["applied_count"], 0)
        self.assertEqual(kfile.read_bytes(), orig_bytes)
        # Approve -> dry-run -> apply
        self.call(["kb", "approve-patches", "--ids", pid, "--approved-by", "tester"])
        dry, _ = self.call(["kb", "apply-patches", "--ids", pid])
        self.assertTrue(dry["dry_run"])
        self.assertEqual(kfile.read_bytes(), orig_bytes)
        ap, _ = self.call(["kb", "apply-patches", "--apply", "--approved-by", "tester", "--ids", pid])
        self.assertTrue(ap["knowledge_modified"])
        self.assertNotEqual(kfile.read_bytes(), orig_bytes)
        rows = load_jsonl(kfile)
        row = next(r for r in rows if r["code"] == "APP-HUB-002")
        self.assertIn("wheel adapter brand", row["base_query"])
        self.assertTrue(row["base_query"].endswith("-" + row["base_query"].split("-")[-1]) or "-" in row["base_query"])
        # In new subprocess (fresh cache) kb scenario reflects merged value; patch marked applied; second apply 0
        env_fresh = dict(self.env)
        sc, _ = self.call(["kb", "scenario", "APP-HUB-002"], env=env_fresh)
        self.assertIn("wheel adapter brand", sc["base_query"])
        patches = load_jsonl(self.home / "data/patches.jsonl")
        self.assertEqual(patches[0]["status"], "applied")
        self.assertTrue(ap["backup_dir"] and Path(ap["backup_dir"]).exists())
        ap2, _ = self.call(["kb", "apply-patches", "--apply", "--approved-by", "tester", "--ids", pid])
        self.assertEqual(ap2["applied_count"], 0)


class TestHarnessRunnerIntegration(BaseTest):
    def _make_mock_spawn(self, mode="good"):
        def parse_input(context):
            seg = context.split("【输入 JSON】\n", 1)[1].split("\n【特别要求】", 1)[0]
            return json.loads(seg)

        def spawn(skill_name, context, schema):
            self.assertIsInstance(schema, dict)
            inp = parse_input(context)
            if skill_name == "campaign-brief":
                return {
                    "campaign_record": make_campaign("CAM-DE-MCK-01"),
                    "component_hypotheses": [{"component_name": "hub spacer", "synonyms": ["wheel spacer"], "likely_materials": ["6061"],
                                              "likely_processes": ["CNC turning"], "customization_reason": "PCD custom", "fit_level": "high"}],
                    "taxonomy_match": {"scenario_code": "APP-HUB-002", "scenario_name": "轮毂转接法兰与垫片", "l1": "IND-AUTO", "l2": "AU-WHL",
                                       "origin": "user"},
                    "keyword_matrix": make_matrix(),
                }
            if skill_name == "lead-search":
                cands = []
                for i in range(3):
                    dom = f"mockwheel{i}.example"
                    cands.append({"company_name": f"MockWheel {i}", "domain": dom, "website": "https://" + dom,
                                  "country": "Germany", "one_liner": "Forged wheel spacer brand", "customer_type_guess": "终端品牌方",
                                  "metal_part_signal": "6061 spacer product", "query_used": "wheel brand @top8",
                                  "lead_source_url": "https://" + dom + "/products", "source_channel": "Google搜索",
                                  "evidence": [{"claim": "spacer products", "source_url": "https://" + dom + "/products", "source_type": "official_website"}]})
                return {"candidates": cands, "query_stats": [], "notes": "ok"}
            if skill_name == "lead-evaluator":
                evs = []
                for c in inp["candidates"]:
                    eb = good_eb()
                    eb["hook_source_url"] = c["lead_source_url"]
                    evs.append({"lead_id": c["lead_id"], "competitor": "not_competitor", "cert_gate": "无强制认证",
                                "dims": good_dims(), "account_segment": "direct_buyer", "upstream_role": "终端品牌方",
                                "main_business": c["one_liner"], "competitor_reason": None,
                                "pages_checked": ["about", "products", "contact"], "pages_unreachable": ["careers"],
                                "evidence": [{"claim": "products listed", "source_url": c["lead_source_url"], "source_type": "official_website"}],
                                "email_brief": eb, "rationale": "mock good fit"})
                return {"evaluations": evs}
            if skill_name == "contact-finder":
                cs = []
                for i, l in enumerate(inp["leads"]):
                    dom = l["domain"]
                    cs.append({"lead_id": l["lead_id"], "full_name": "Buyer %d" % i, "job_title": "Purchasing Manager",
                               "decision_role": "采购/供应链", "buying_role": "sourcing", "email": "buyer@%s" % dom,
                               "email_status": "published_official", "contact_source_url": l["website"],
                               "is_primary": True, "checked_at": tool_mod.today_str()})
                return {"contacts": cs}
            if skill_name == "cold-email-writer":
                lid = inp["lead_id"]
                contact = inp["primary_contact"]
                d = good_draft(lid, contact["contact_id"])
                return {"draft_email": {k: d[k] for k in ("lead_id", "contact_id", "language", "subject", "alt_subjects", "body", "followups")},
                        "lint": {"ok": True, "word_count": 45}}
            raise AssertionError("unexpected skill " + skill_name)
        return spawn

    def test_runner_full_campaign_with_approved_only_and_manual_send_after(self):
        # home_dir isolated from pack_dir; runner should isolate CRM in self.home/data while using pack knowledge/schemas
        calls = []
        def confirm(gate, payload):
            calls.append((gate, payload["lead_id"], payload["company"]["website"]))
            return "approved_only"  # 用户批准文案但尚未手动发
        wf = LeadGenWorkflow(pack_dir=str(PACK), spawn_fn=self._make_mock_spawn(), confirm_fn=confirm, home_dir=str(self.home))
        summary = wf.run_full_campaign("定制轮毂转接法兰", "Germany", "wheel brand", max_s2_batches=1, max_drafts=2)
        self.assertEqual(summary["leads_added"], 3)
        self.assertEqual(summary["qualified_ab_count"], 3)
        self.assertEqual(len(calls), 2)  # max_drafts=2 只审 2 封
        self.assertTrue(all(o["outcome"] == "approved_waiting_manual_send" for o in summary["email_review_outcomes"]))
        # Isolated in temp home, repo data untouched
        leads = load_jsonl(self.home / "data/leads.jsonl")
        self.assertEqual(len(leads), 3)
        # 用户随后手动发出后补跑状态命令（应成功因为有 approve 凭据）
        lid = summary["email_review_outcomes"][0]["lead_id"]
        st, _ = self.call(["crm", "status", lid, "--to", "已发送"])
        self.assertEqual(st["to"], "已发送")

    def test_runner_confirm_safety_no_confirm_fn_never_sends_and_quote_gate(self):
        wf = LeadGenWorkflow(pack_dir=str(PACK), spawn_fn=self._make_mock_spawn(), confirm_fn=None, home_dir=str(self.home))
        s = wf.run_full_campaign("定制轮毂转接法兰", "Germany", max_s2_batches=1, max_drafts=1)
        self.assertEqual(s["email_review_outcomes"][0]["outcome"], "aborted")
        leads = load_jsonl(self.home / "data/leads.jsonl")
        self.assertTrue(all(l["status"] != "已发送" for l in leads))
        acts = load_jsonl(self.home / "data/activities.jsonl")
        self.assertFalse(any(a["activity_type"] == "email_approved" for a in acts))
        # quote gate hold vs approved on a replied lead
        lid = leads[0]["lead_id"]
        self.call(["crm", "log-reply", lid, "--type", "positive"])
        wf.confirm_fn = lambda g, p: "hold"
        r_hold = wf.decide_quote(lid, {"quote_amount_usd": 2000})
        self.assertEqual(r_hold["outcome"], "hold")
        wf.confirm_fn = lambda g, p: "approved"
        r_ok = wf.decide_quote(lid, {"quote_amount_usd": 2000})
        self.assertEqual(r_ok["status"], "报价中")


class TestInstallerAndTemplateFields(BaseTest):
    def test_template_fields_export_and_verify(self):
        out_json = self.home / "fields.json"
        p = subprocess.run([sys.executable, str(PACK / "scripts/export_template_fields.py"), "--format", "json",
                            "--out", str(out_json), "--verify-template",
                            str(PACK / "templates" / "Template-Concise_NingboYongshengMechinery_lead_generation.xlsx")],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(p.stdout)
        self.assertEqual(res["total_fields"], 78)
        self.assertTrue(res["verification"]["ok"])
        payload = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["fields"]), 78)
        opt = [f for f in payload["fields"] if f["enum_options"]]
        self.assertTrue(opt and all(isinstance(f["enum_options"], list) for f in opt))

    def test_installer_project_copy_and_hermes_temp(self):
        proj = self.home / "proj"
        inst = str(PACK / "scripts/install.py")
        p1 = subprocess.run([sys.executable, inst, "--target", "workbuddy", "--project-dir", str(proj), "--pack", str(PACK), "--mode", "copy"],
                            capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p1.returncode, 0, p1.stderr)
        d1 = json.loads(p1.stdout)
        self.assertEqual(d1["count"], 8)
        self.assertTrue((proj / ".workbuddy-ai/skills/lead-gen-orchestrator/SKILL.md").exists())
        # Second install creates backups
        p2 = subprocess.run([sys.executable, inst, "--target", "workbuddy", "--project-dir", str(proj), "--pack", str(PACK), "--mode", "copy"],
                            capture_output=True, text=True, encoding="utf-8")
        d2 = json.loads(p2.stdout)
        self.assertTrue(all(x["backup_of_old"] for x in d2["items"]))
        # Hermes install into temp HERMES_HOME includes yongsheng-leadgen, not lead-gen-orchestrator
        hh = self.home / "hermes"
        env = dict(os.environ, HERMES_HOME=str(hh))
        p3 = subprocess.run([sys.executable, inst, "--target", "hermes", "--pack", str(PACK), "--mode", "copy"],
                            env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p3.returncode, 0, p3.stderr)
        dst = hh / "skills/leadgen"
        self.assertTrue((dst / "yongsheng-leadgen/SKILL.md").exists())
        self.assertFalse((dst / "lead-gen-orchestrator").exists())
        self.assertEqual(len([x for x in dst.iterdir() if x.is_dir() and not x.name.startswith(".")]), 8)


class TestThreeCategoryMechanicalSmoke(BaseTest):
    """optimized_advice 7.7 三个差异品类（汽车改装、工业液压、消费电子外壳）离线机械冒烟。
    仅用 RFC2606 保留的 .invalid 测试域名验证 S1→S2→S3 链路与工具契约，不冒充真实网页搜索。
    """
    def test_three_categories_s1_s2_s3_offline_chain(self):
        categories = [
            ("汽车改装件", "轮毂转接法兰 wheel tuning", "APP-HUB-002", ["改装轮毂品牌", "轮毂配件分销商", "越野改装件OEM"]),
            ("工业液压件", "液压阀块 manifold block", "APP-HYD-002", ["液压设备制造商", "工程机械OEM", "液压系统分销商"]),
            ("消费电子金属外壳", "铝合金外壳 aluminum enclosure", "APP-CASE-001", ["消费电子品牌方", "智能硬件ODM厂", "电子产品品牌公司"]),
        ]
        for idx_c, (label, q, expected_code, ctypes) in enumerate(categories, 1):
            kd, _ = self.call(["kb", "pack", q, "--region", "Germany"])
            self.assertEqual(kd["matches"][0]["code"], expected_code, (label, kd["matches"]))
            pt = kd["scenario"]["product_terms"][:3]
            p_or = " OR ".join(f'"{p}"' for p in pt)
            negs = '-alibaba -made-in-china -"machine shop"'
            mat = []
            for i in range(8):
                cls = ["base", "identity", "identity", "signal", "signal", "scene", "channel", "identity"][i]
                query = f"({p_or}) (brand OR OEM) (sourcing OR procurement) group{i} {negs}" if cls != "scene" else f"({p_or}) (Kickstarter OR trade show) exhibitors{i} {negs}"
                mat.append({"no": i + 1, "class": cls, "query": query, "negative": negs, "source": "Google" if cls != "scene" else "展会名录",
                            "customer_type": ctypes[i % 3], "expected_yield": "≥6"})
            cid = f"CAM-DE-TES-{idx_c:02d}"  # TES letters, valid pattern 2-6
            r, _ = self.call(["lint", "matrix", "-"], mat, rc=0)
            self.assertTrue(r["ok"])
            camp = make_campaign(cid, keyword_matrix=mat, scenario_code=expected_code, app_code=expected_code,
                                 industry_l1=kd["scenario"]["l1"], cert_gate=kd["scenario"]["cert_gate"], fit_tier=kd["scenario"]["tier"])
            self.call(["crm", "add-campaign", "-"], camp, rc=0)
            dom = f"fixture{idx_c}.invalid"
            lead = {"campaign_id": cid, "company_name": f"Fixture {label}", "domain": dom, "country": "Germany",
                    "source_channel": "Google搜索", "query_used": mat[0]["query"] + " @top8", "lead_source_url": f"https://{dom}/products",
                    "one_liner": "Fixture product company for mechanical test", "main_business": "Fixture product company",
                    "evidence": [{"claim": "fixture evidence", "source_url": f"https://{dom}/products", "source_type": "official_website"}]}
            l, _ = self.call(["crm", "add-lead", "-"], lead, rc=0)
            lid = l["lead_id"]
            ev = {"lead_id": lid, "competitor": "not_competitor", "cert_gate": kd["scenario"]["cert_gate"], "dims": good_dims(), "email_brief": good_eb()}
            out, _ = self.call(["crm", "apply-evaluations", "-"], [ev], rc=0)
            self.assertEqual(out["results"][0]["status"], "已评估-入围", (label, out))
            # 结果必须落盘在隔离测试 home，不污染仓库 data
            all_leads = load_jsonl(self.home / "data/leads.jsonl")
            self.assertTrue(any(x["lead_id"] == lid and x["campaign_id"] == cid for x in all_leads))


if __name__ == "__main__":
    unittest.main(verbosity=2)
