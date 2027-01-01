#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.1 可移植性 / 统一安装器 / 新工具开关测试（纯标准库 unittest，全部写入临时目录）。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TESTS = Path(__file__).resolve().parent
PACK = TESTS.parent
YSLG = str(PACK / "tools" / "yslg.py")
sys.path.insert(0, str(TESTS))
from test_v31 import BaseTest, good_dims, good_eb, good_draft  # noqa: E402

SHARED = ["lead-gen-orchestrator", "campaign-brief", "lead-search", "lead-evaluator",
          "contact-finder", "cold-email-writer", "crm-keeper", "taxonomy-curator"]


def run_install(args, env=None):
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if env:
        e.update(env)
    p = subprocess.run([sys.executable, str(PACK / "install.py")] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", env=e)
    return p, (json.loads(p.stdout) if p.stdout.strip().startswith("{") else None)


def placeholder_files(root: Path):
    hits = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".md", ".json", ".txt", ".py", ".yaml", ".yml"}:
            try:
                if "{{PACK_ROOT}}" in p.read_text(encoding="utf-8"):
                    hits.append(p)
            except UnicodeDecodeError:
                pass
    return hits


class TestPortabilityStatic(unittest.TestCase):
    def test_shared_skills_have_no_machine_paths_or_platform_tools(self):
        for p in sorted((PACK / "skills").rglob("*.md")):
            t = p.read_text(encoding="utf-8")
            for bad in ["D:/CNC", "D:\\CNC", "C:/Users/", "C:\\Users"]:
                self.assertNotIn(bad, t, "%s in %s" % (bad, p))
            if p.name == "SKILL.md":
                self.assertEqual(p.parent.name + "/SKILL.md", "%s/SKILL.md" % p.parent.name)
                self.assertIn("{{PACK_ROOT}}", t, str(p))
                for tool in ["WorkBuddy", "WebSearch", "WebFetch", "web_extract", "delegate_task",
                             "subagent_type", "automation_update"]:
                    self.assertNotIn(tool, t, "%s leaked into shared skill %s" % (tool, p))

    def test_hermes_pack_uses_placeholder_only(self):
        for p in sorted((PACK / "hermes").rglob("*")):
            if p.is_file() and p.suffix in (".md", ".json"):
                t = p.read_text(encoding="utf-8")
                for bad in ["D:/CNC", "D:\\CNC", "C:/Users/", "C:\\Users"]:
                    self.assertNotIn(bad, t, "%s in %s" % (bad, p))
        self.assertIn("{{PACK_ROOT}}/tools/yslg.py",
                      (PACK / "hermes/yongsheng-leadgen/SKILL.md").read_text(encoding="utf-8"))

    def test_manifest_and_capability_map(self):
        m = json.loads((PACK / "pack-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["placeholder"], "{{PACK_ROOT}}")
        self.assertEqual(set(m["skills"]["shared"]), set(SHARED))
        for t in ["workbuddy", "hermes", "claude", "agents", "zcode", "kimicode", "dsh"]:
            self.assertIn(t, m["targets"])
        cmap = (PACK / "workflows/capability_map.md").read_text(encoding="utf-8")
        for word in ["web_search", "web_fetch", "subagent", "ZCode", "Kimi Code", "Hermes", "WorkBuddy"]:
            self.assertIn(word, cmap)
        for a in ["workbuddy.md", "hermes.md", "deepseek_harness.md", "coding_agents.md"]:
            self.assertTrue((PACK / "workflows/adapters" / a).is_file(), a)


class TestInstaller(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_list_targets(self):
        p, d = run_install(["--list-targets"])
        self.assertEqual(p.returncode, 0, p.stderr)
        names = {t["target"] for t in d["targets"]}
        for t in ["workbuddy", "hermes", "claude", "agents", "zcode", "kimicode", "dsh"]:
            self.assertIn(t, names)
        for t in d["targets"]:
            self.assertIn("user_dir", t)
            self.assertIn("detected", t)

    def test_project_level_install_for_supported_targets(self):
        proj = self.tmp / "proj"
        cases = [("claude", ".claude/skills"), ("agents", ".agents/skills"), ("zcode", ".zcode/skills"),
                 ("kimicode", ".kimi-code/skills"), ("workbuddy", ".workbuddy-ai/skills")]
        for target, rel in cases:
            p, d = run_install(["--target", target, "--project-dir", proj])
            self.assertEqual(p.returncode, 0, "%s: %s %s" % (target, p.stdout, p.stderr))
            self.assertEqual(d["count"], 8)
            root = proj / rel
            self.assertTrue((root / "lead-gen-orchestrator/SKILL.md").is_file(), target)
            self.assertTrue(d["verified"], target)
            txt = (root / "lead-gen-orchestrator/SKILL.md").read_text(encoding="utf-8")
            self.assertIn(PACK.as_posix(), txt, target)
            self.assertNotIn("{{PACK_ROOT}}", txt, target)
            self.assertEqual(placeholder_files(root), [], target)
            # second install backs up previous dirs
            p2, d2 = run_install(["--target", target, "--project-dir", proj])
            self.assertEqual(p2.returncode, 0)
            self.assertTrue(all(i["backup_of_old"] for i in d2["items"]), target)

    def test_hermes_install_shape_and_substitution(self):
        hh = self.tmp / "hermes_home"
        p, d = run_install(["--target", "hermes"], env={"HERMES_HOME": str(hh)})
        self.assertEqual(p.returncode, 0, p.stderr)
        root = hh / "skills/leadgen"
        self.assertEqual(d["count"], 8)
        dirs = sorted(x.name for x in root.iterdir() if x.is_dir() and not x.name.startswith("."))
        self.assertEqual(len(dirs), 8)
        self.assertIn("yongsheng-leadgen", dirs)
        self.assertNotIn("lead-gen-orchestrator", dirs)
        self.assertIn(PACK.as_posix(), (root / "yongsheng-leadgen/SKILL.md").read_text(encoding="utf-8"))
        self.assertEqual(placeholder_files(root), [])
        # 备份必须落在技能发现目录之外（否则 Hermes 会把备份里的 SKILL.md 当成重复技能）
        p2, d2 = run_install(["--target", "hermes"], env={"HERMES_HOME": str(hh)})
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertFalse((root / ".leadgen_skill_backups").exists())
        self.assertTrue((hh / ".leadgen_skill_backups" / "leadgen").is_dir())

    def test_custom_dry_run_and_prompt(self):
        dest = self.tmp / "skills_dest"
        p, d = run_install(["--target", "custom", "--dest", dest, "--dry-run"])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(dest.exists(), "dry-run must not create directories")
        p, d = run_install(["--target", "custom", "--dest", dest])
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(d["count"], 8)
        self.assertTrue((dest / "taxonomy-curator/references/patch_format.md").is_file())
        out = self.tmp / "bootstrap.md"
        p, d = run_install(["--target", "prompt", "--out", out])
        self.assertEqual(p.returncode, 0, p.stderr)
        txt = out.read_text(encoding="utf-8")
        self.assertIn("外贸获客总控", txt)
        self.assertIn(PACK.as_posix() + "/tools/yslg.py", txt)
        self.assertNotIn("{{PACK_ROOT}}", txt)

    def test_unknown_target_rejected(self):
        p, _ = run_install(["--target", "no-such-agent"])
        self.assertNotEqual(p.returncode, 0)


class TestDistAndDoctor(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def test_build_dist_excludes_data_and_research(self):
        out = self.tmp / "dist"
        p = subprocess.run([sys.executable, str(PACK / "scripts/build_dist.py"), "--out", str(out), "--clean"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertTrue(d["checks"]["ok"], d["checks"]["issues"])
        dd = Path(d["dist_dir"])
        self.assertTrue((dd / "install.py").is_file())
        self.assertTrue((dd / "pack-manifest.json").is_file())
        self.assertTrue(list((dd / "templates").glob("*.xlsx")))
        for sk in SHARED:
            self.assertTrue((dd / "skills" / sk / "SKILL.md").is_file())
        for bad in ["research", "data/leads.jsonl", "data/campaigns.jsonl", "tests", ".git", "dist"]:
            self.assertFalse((dd / bad).exists(), bad)
        self.assertTrue((dd / "data/README.md").is_file())
        z = Path(d["zip"])
        self.assertTrue(z.is_file())
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
        self.assertTrue(any(n.endswith("/install.py") for n in names))
        self.assertFalse(any("/research/" in n or n.endswith("data/leads.jsonl") for n in names))

    def test_doctor_ok_in_isolated_home(self):
        home = self.tmp / "empty_home"
        home.mkdir()
        env = dict(os.environ, YSLG_HOME=str(home), PYTHONDONTWRITEBYTECODE="1")
        p = subprocess.run([sys.executable, YSLG, "doctor"], capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = json.loads(p.stdout)
        self.assertTrue(d["ok"])
        self.assertTrue(all(c["ok"] for c in d["checks"]))
        self.assertTrue((home / "data").is_dir())


class TestNewToolFlags(BaseTest):
    def _seed_to_draft(self, dom="flag-test.de"):
        self.seed_camp()
        lid = self.seed_lead(dom)["lead_id"]
        self.call(["crm", "apply-evaluations", "-"],
                  {"lead_id": lid, "competitor": "not_competitor", "dims": good_dims(), "email_brief": good_eb()})
        c, _ = self.call(["crm", "add-contact", "-"],
                         {"lead_id": lid, "full_name": "Jane", "email": "jane@" + dom,
                          "email_status": "published_official", "contact_source_url": "https://%s/contact" % dom})
        draft = good_draft(lid, c["contact_id"])
        dp = self.home / "data" / "drafts" / (lid + ".json")
        dp.parent.mkdir(parents=True, exist_ok=True)
        dp.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        return lid, dp, draft

    def _raw(self, args):
        return subprocess.run([sys.executable, YSLG] + [str(a) for a in args],
                              capture_output=True, text=True, encoding="utf-8", env=self.env)

    def test_multi_file_lint_email(self):
        lid, dp, draft = self._seed_to_draft()
        dp2 = self.home / "draft2.json"
        dp2.write_text(json.dumps(dict(good_draft(lid, "X"), lead_id=lid), ensure_ascii=False), encoding="utf-8")
        d, _ = self.call(["lint", "email", str(dp), str(dp2)])
        self.assertTrue(d["ok"])
        self.assertEqual(d["count"], 2)
        self.assertEqual(d["failed"], 0)
        self.assertEqual(len(d["results"]), 2)
        bad = dict(draft, subject="")
        dp3 = self.home / "bad_draft.json"
        dp3.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        d2, _ = self.call(["lint", "email", str(dp), str(dp3)], rc=1)
        self.assertFalse(d2["ok"])
        self.assertEqual(d2["failed"], 1)

    def test_submit_review_and_cards_markdown(self):
        lid, dp, draft = self._seed_to_draft()
        p = self._raw(["crm", "submit-review", lid, "--markdown"])
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        md = p.stdout
        for sec in ["**① 公司**", "**② 评估**", "**③ 联系人**", "**④ 邮件**", "**⑤ 跟进**",
                    "请确认或修改以上内容", "draft_hash："]:
            self.assertIn(sec, md)
        self.assertIn("Spacers for your T6 line", md)
        # 只读：单张 / 批量
        p2 = self._raw(["crm", "review-card", lid, "--markdown"])
        self.assertEqual(p2.returncode, 0)
        self.assertIn("**① 公司**", p2.stdout)
        d3, _ = self.call(["crm", "review-cards", lid])
        self.assertEqual(d3["count"], 1)
        p3 = self._raw(["crm", "review-cards", lid, "--markdown"])
        self.assertEqual(p3.returncode, 0)
        self.assertIn("**⑤ 跟进**", p3.stdout)
        err, _ = self.call(["crm", "review-cards", lid, "LEAD-NOPE"], rc=2)
        self.assertEqual(err["error"], "lead_not_found")

    def test_compact_today_and_export_with_pack_template(self):
        lid, dp, draft = self._seed_to_draft()
        d, _ = self.call(["crm", "today", "--compact"])
        self.assertIn("by_action", d)
        self.assertIn("by_status", d)
        self.assertIn("overdue_count", d)
        self.assertGreaterEqual(d["count"], 1)
        self.assertTrue(all("next_action" not in t for t in d["tasks"]))
        try:
            import openpyxl  # noqa: F401
        except Exception:
            self.skipTest("openpyxl not installed")
        out = self.home / "export.xlsx"
        r, _ = self.call(["crm", "export-xlsx", str(out)])
        self.assertTrue(out.is_file())
        self.assertEqual(r["leads"], 1)


if __name__ == "__main__":
    unittest.main()
