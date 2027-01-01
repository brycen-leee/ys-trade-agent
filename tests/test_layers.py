#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分层结构守护测试：依赖只能朝内，domain 不碰 IO 层（纯标准库 unittest）。"""
import ast
import sys
import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
SRC = PACK / "src"
sys.path.insert(0, str(SRC))

# layer -> allowed yslg sub-packages it may import (besides itself)
ALLOW = {
    "config": set(),
    "output": set(),
    "util": {"output"},
    "contracts": {"config", "output", "util", "contracts"},
    "domain": {"config", "output", "util", "contracts", "knowledge", "domain"},
    "knowledge": {"config", "output", "util", "contracts", "domain", "store", "knowledge"},
    "store": {"config", "output", "util", "store"},
    "services": {"config", "output", "util", "contracts", "domain", "knowledge", "store", "services"},
    "scheduler": {"config", "output", "util", "contracts", "domain", "knowledge", "store", "services"},
    "adapters": {"config", "output", "util", "contracts", "domain", "knowledge", "store", "services", "scheduler", "adapters"},
}


def layer_of(rel_path: Path):
    parts = rel_path.parts
    if len(parts) == 1:
        return parts[0].replace(".py", "")
    return parts[0]


def yslg_imports(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "yslg":
            mod = node.module.split(".")
            tgt = mod[1] if len(mod) > 1 else ""
            out.append((node.lineno, tgt))
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] == "yslg":
                    parts = a.name.split(".")
                    out.append((node.lineno, parts[1] if len(parts) > 1 else ""))
    return out


class TestLayering(unittest.TestCase):
    def test_imports_only_point_to_lower_layers(self):
        offenders = []
        files = sorted((SRC / "yslg").rglob("*.py"))
        self.assertGreater(len(files), 20)
        for f in files:
            if f.name == "__init__.py":
                continue
            rel = f.relative_to(SRC / "yslg")
            lay = layer_of(rel)
            allowed = ALLOW[lay] | {lay}
            for lineno, tgt in yslg_imports(f):
                if tgt and tgt not in allowed:
                    offenders.append("%s:%d -> yslg.%s" % (rel, lineno, tgt))
        self.assertEqual(offenders, [], "layer violations:\n" + "\n".join(offenders))

    def test_domain_has_no_io_imports(self):
        bad = []
        for f in sorted((SRC / "yslg" / "domain").glob("*.py")):
            if f.name == "__init__.py":
                continue
            tree = ast.parse(f.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                    for nm in names:
                        top = nm.split(".")[0]
                        if top in ("os", "subprocess", "sqlite3", "shutil", "socket", "urllib", "http"):
                            bad.append("%s: %s" % (f.name, nm))
        self.assertEqual(bad, [])

    def test_legacy_command_modules_live_in_services_not_cli(self):
        cli = (SRC / "yslg" / "adapters" / "cli.py").read_text(encoding="utf-8")
        self.assertNotIn("def cmd_crm_", cli)
        self.assertNotIn("def cmd_kb_", cli)
        self.assertIn("def build_parser", cli)
        self.assertIn("if __name__ == \"__main__\":", cli)


class TestPureDomainUnits(unittest.TestCase):
    def test_scoring_unknown_dims_are_not_low_scores(self):
        from yslg.domain.scoring import _compute_score
        r = _compute_score({"dims": {"manufacturing_demand": 30, "outsourcing_likelihood": 25,
                                     "process_capability_fit": 20}, "competitor": "not_competitor",
                            "cert_gate": "无强制认证"})
        self.assertTrue(r["partial_score"])
        self.assertIsNone(r["total_score"])
        self.assertEqual(r["decision"], "needs_manual_review")
        self.assertNotEqual(r["recommended_status"], "已评估-入围")

    def test_scoring_competitor_hard_excludes(self):
        from yslg.domain.scoring import _compute_score
        r = _compute_score({"dims": {"manufacturing_demand": 30, "outsourcing_likelihood": 25,
                                     "process_capability_fit": 20, "scale_and_repeatability": 15,
                                     "contactability": 10}, "competitor": "competitor"})
        self.assertEqual(r["decision"], "exclude")
        self.assertEqual(r["recommended_status"], "已评估-剔除")

    def test_next_dates_anchor_followups_to_first_send(self):
        from yslg.domain.rules import _next_dates
        lead = {"thread_first_sent_date": "2027-01-01"}
        self.assertEqual(_next_dates("已发送", "2027-01-05", lead)[1], "2027-01-04")
        self.assertEqual(_next_dates("跟进1", "2027-01-05", lead)[1], "2027-01-08")
        self.assertEqual(_next_dates("跟进2", "2027-01-05", lead)[1], "2027-01-15")
        self.assertEqual(_next_dates("跟进3", "2027-01-05", lead)[1], "2027-01-18")

    def test_email_suppression_matching_is_pure(self):
        from yslg.domain.suppression import _email_suppressed
        sup = [{"type": "domain", "value": "blocked.test"}, {"type": "email", "value": "a@b.test"}]
        self.assertTrue(_email_suppressed("x@blocked.test", sup))
        self.assertTrue(_email_suppressed("a@b.test", sup))
        self.assertFalse(_email_suppressed("x@ok.test", sup))

    def test_schema_validator_rejects_wrong_types(self):
        from yslg.contracts.validate import validate_schema
        sch = {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer", "minimum": 0}}}
        self.assertEqual(validate_schema({"a": 1}, sch), [])
        self.assertTrue(validate_schema({"a": "x"}, sch))
        self.assertTrue(validate_schema({}, sch))

    def test_config_resolves_pack_root(self):
        from yslg.config import SCRIPT_PACK, kb_dir
        self.assertEqual(SCRIPT_PACK, PACK)
        self.assertTrue((kb_dir() / "acquisition_index.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
