#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""harness_workflow.py — DeepSeek Harness / 外部 Workflow 环境的可运行编排参考（v3.1，纯标准库）。

不绑定任何虚构的 Harness SDK 名称。集成方只需注入两个回调：
  - spawn_fn(skill_name: str, context: str, output_schema: dict) -> dict
        调用平台子 Agent 跑对应技能并返回结构化 JSON（契约见 handoff_schemas.json）。
  - confirm_fn(gate_name: str, payload: dict) -> str
        人工确认节点（如 Harness interrupt/await_human）。返回值约定见 deepseek_harness.md：
          ②_email_review: "approved_and_sent" / "approved_only" / "changes_requested" / "abort"
          ③_quote_decision: "approved" / "hold"（本模块在 decide_quote 中提供包装）

所有 CRM 写入都由本 runner 在主流程里串行调用 tools/yslg.py 完成，子代理只返回 JSON。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_PACK = Path(__file__).resolve().parent.parent
HANDOFF_PATH = DEFAULT_PACK / "hermes" / "yongsheng-leadgen" / "references" / "handoff_schemas.json"


class ToolCommandError(RuntimeError):
    def __init__(self, args, code, payload):
        self.args_list = args
        self.code = code
        self.payload = payload
        super().__init__("yslg.py %s failed (rc=%s): %s" % (" ".join(args[:3]), code,
                         json.dumps(payload, ensure_ascii=False)[:500]))


class SpawnContractError(RuntimeError):
    pass


class LeadGenWorkflow:
    def __init__(self, pack_dir=str(DEFAULT_PACK), spawn_fn=None, confirm_fn=None, home_dir=None):
        self.pack_dir = Path(pack_dir).resolve()
        self.yslg = self.pack_dir / "tools" / "yslg.py"
        if not self.yslg.exists():
            raise FileNotFoundError("yslg.py not found under pack_dir: %s" % self.yslg)
        self.data_home = Path(home_dir).resolve() if home_dir else self.pack_dir
        self.spawn_fn = spawn_fn
        self.confirm_fn = confirm_fn
        self.env = dict(os.environ, YSLG_HOME=str(self.data_home), PYTHONDONTWRITEBYTECODE="1")
        self.handoff = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------ infra
    def tool(self, args, payload=None, check=True):
        cmd = [sys.executable, str(self.yslg)] + [str(a) for a in args]
        inp = json.dumps(payload, ensure_ascii=False) if payload is not None else None
        p = subprocess.run(cmd, input=inp, capture_output=True, text=True, encoding="utf-8", env=self.env)
        out = None
        try:
            out = json.loads(p.stdout)
        except Exception:
            out = {"raw_stdout": p.stdout[:500], "stderr": p.stderr[:500]}
        if check and p.returncode != 0:
            raise ToolCommandError(args, p.returncode, out)
        return out

    def _work_dir(self, campaign_id):
        d = self.data_home / "data" / "work" / campaign_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _draft_path(self, lead_id):
        d = self.data_home / "data" / "drafts"
        d.mkdir(parents=True, exist_ok=True)
        return d / (lead_id + ".json")

    def spawn(self, skill_name, instruction, input_obj, schema_key, required_top_key):
        if not callable(self.spawn_fn):
            raise RuntimeError("spawn_fn is required for LLM stages (inject platform subagent runner)")
        skill_md = self.pack_dir / "skills" / skill_name / "SKILL.md"
        context = (
            "【角色】你是外贸获客流水线的阶段子代理，只负责「%s」。\n"
            "【必读技能】先完整阅读技能文件 %s ，按其 v3.1 规则执行。\n"
            "【工具】确定性工具绝对路径：python \"%s\" （自动以自身包根目录读写知识/数据）。\n"
            "【输入 JSON】\n%s\n"
            "【特别要求】%s\n"
            "【共同铁律】\n"
            "1. 绝不执行任何写 CRM 的 yslg.py crm 命令（add/update/status/submit-review/approve-email 一律由总控串行跑）。可跑只读 kb / score / lint。\n"
            "2. 写临时 JSON 必须用 UTF-8 文件写入工具或 Python UTF-8 写文件，禁止 PowerShell > 重定向中文 JSON。\n"
            "3. 网页抽取限长（如 web_extract char_limit=2000~2500），不粘贴网页原文，只返回下方 schema 要求的 JSON。\n"
            "4. 所有必需字段给真实非空内容，不留 '...' 或 '{...}' 字面占位；若真无证据按技能规则处理，不编造。\n"
        ) % (instruction, skill_md.as_posix(), self.yslg.as_posix(),
             json.dumps(input_obj, ensure_ascii=False), instruction)
        res = self.spawn_fn(skill_name, context, self.handoff[schema_key])
        if isinstance(res, str):
            try:
                res = json.loads(res)
            except json.JSONDecodeError as e:
                raise SpawnContractError("%s returned non-JSON string: %s" % (skill_name, str(e)))
        if not isinstance(res, dict) or required_top_key not in res:
            raise SpawnContractError("%s result missing top key '%s': %s" % (skill_name, required_top_key, str(res)[:300]))
        return res

    # ------------------------------------------------------------------ stages
    def create_campaign(self, product_sold, region_target, category_hint="", extra=None):
        inp = {"product_sold": product_sold, "region_target": region_target, "category_hint": category_hint}
        if extra:
            inp.update(extra)
        r = self.spawn("campaign-brief", "完成 S1 机会分析并生成 8-12 组通过 lint matrix 的关键词矩阵", inp,
                       "campaign_brief_return", "keyword_matrix")
        cr = dict(r["campaign_record"])
        cid = cr["campaign_id"]
        brief = {
            "campaign_record": cr,
            "component_hypotheses": r.get("component_hypotheses") or [],
            "taxonomy_match": r.get("taxonomy_match") or {},
            "keyword_matrix": r["keyword_matrix"],
        }
        # 本地写一份审计 brief，自检与建档也可直接用文件
        brief_path = self._work_dir(cid) / "brief.json"
        brief_path.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        chk = self.tool(["lint", "matrix", str(brief_path)])
        if not chk.get("ok"):
            raise RuntimeError("lint matrix returned ok=false: %s" % chk)
        created = self.tool(["crm", "add-campaign", str(brief_path)])
        return cr, created

    def search_batch(self, campaign_id, campaign_meta, batch_index=0, keywords_per_child=4, parallel_slices=2):
        """一次编排最多 parallel_slices 个 S2 子代理（同步串行收集其结果，主线程串行写 CRM）。"""
        matrix = campaign_meta["keyword_matrix"]
        k = max(2, min(int(keywords_per_child), 6))
        merged_candidates, all_stats, notes = [], [], []
        for s in range(max(1, parallel_slices)):
            start = (batch_index * parallel_slices * k) + s * k
            if start >= len(matrix):
                break
            sub_kw = matrix[start:start + k]
            scen = self.tool(["kb", "scenario", campaign_meta["scenario_code"], "--short"])
            inp = {"campaign_id": campaign_id, "region_target": campaign_meta["region_target"],
                   "search_language": campaign_meta.get("search_language"), "scenario_code": campaign_meta["scenario_code"],
                   "channels": scen.get("channels"), "fairs": scen.get("fairs"), "keywords": sub_kw}
            res = self.spawn("lead-search", "按分配关键词搜索海外产品公司，返回最多5家带来源证据的候选", inp,
                             "lead_search_return", "candidates")
            merged_candidates.extend(res.get("candidates") or [])
            all_stats.extend(res.get("query_stats") or [])
            if res.get("notes"):
                notes.append(res["notes"])
        if not merged_candidates:
            return [], {"added": 0, "skipped": [], "notes": notes}

        # 总控串行写 CRM（批量原子事务，自动去重与拦截历史/suppression 域名）
        items = []
        for c in merged_candidates:
            d = dict(c)
            d["campaign_id"] = campaign_id
            d.setdefault("main_business", d.get("one_liner") or "")
            hint = d.pop("competitor_hint", None)
            metal = d.get("metal_part_signal") or ""
            extra_note = ("metal_signal: " + metal if metal else "")
            if hint in ("suspected", "competitor"):
                extra_note += ("; " if extra_note else "") + ("疑似同行-待核实" if hint == "suspected" else "初筛疑似加工同行")
            if extra_note:
                d["notes"] = (d.get("notes") + " | " if d.get("notes") else "") + extra_note
            if d.get("metal_part_signal") and d.get("metal_part_signal") != "待核实" and not d.get("demand_evidence"):
                d["demand_evidence"] = "潜在匹配"
            items.append(d)
        saved = self.tool(["crm", "add-lead", "-"], items)
        def _nd(x):
            x = (x or "").lower().strip()
            if "://" in x:
                x = x.split("://", 1)[1]
            x = x.split("/")[0]
            return x[4:] if x.startswith("www.") else x
        src_by_dom = {}
        for d in items:
            key = _nd(d.get("domain")) or _nd(d.get("website"))
            if key not in src_by_dom:
                src_by_dom[key] = d
        enriched = []
        seen_lids = set()
        for m in saved.get("items", []):
            if m["lead_id"] in seen_lids:
                continue
            seen_lids.add(m["lead_id"])
            src_c = src_by_dom.get(_nd(m["domain"]))
            if src_c is not None:
                full = dict(src_c)
                full["lead_id"], full["domain"], full["status"] = m["lead_id"], m["domain"], m["status"]
                enriched.append(full)
        return enriched, {"added": saved.get("count", 0), "skipped": saved.get("skipped", []),
                          "query_stats": all_stats, "notes": notes}

    def evaluate_candidates(self, candidates, campaign_meta):
        if not candidates:
            return [], []
        scen = self.tool(["kb", "scenario", campaign_meta["scenario_code"], "--short"])
        evals = []
        missing_lead_ids = []
        for i in range(0, len(candidates), 5):
            batch = candidates[i:i + 5]
            inp = {"scenario": {"code": campaign_meta["scenario_code"], "cert_gate": scen.get("cert_gate"),
                                "parts": scen.get("parts"), "titles": scen.get("titles")},
                   "candidates": batch}
            res = self.spawn("lead-evaluator", "对最多5家候选做七页取证、同行三态与五维打分并给email_brief",
                             inp, "evaluations", "evaluations")
            got = res.get("evaluations") or []
            evals.extend(got)
            returned_ids = {e.get("lead_id") for e in got}
            missing_lead_ids.extend([c["lead_id"] for c in batch if c["lead_id"] not in returned_ids])
        results = self.tool(["crm", "apply-evaluations", "-"], evals) if evals else {"results": []}
        res_list = results.get("results", []) if isinstance(results, dict) else []
        # S4 只拿工具确认后的 已评估-入围（A/B）线索，把分析后的 main_business / email_brief 合并进候选信息供 S5
        eval_by_id = {e.get("lead_id"): e for e in evals}
        ready_leads = []
        for r in res_list:
            lid = r.get("lead_id")
            full = dict(eval_by_id.get(lid) or {})
            for c in candidates:
                if c.get("lead_id") == lid:
                    base = dict(c)
                    base.update({k: v for k, v in full.items() if v is not None})
                    full = base
                    break
            full.update(r)  # 工具权威 grade/total_score/status 优先
            if r.get("status") == "已评估-入围":
                ready_leads.append(full)
        return res_list, ready_leads

    def find_contacts_and_ready_drafts(self, ready_leads, campaign_meta):
        if not ready_leads:
            return [], []
        inp = {"leads": [{"lead_id": l["lead_id"], "domain": l.get("domain"), "company_name": l.get("company_name"),
                          "website": l.get("website"), "country": l.get("country"), "scenario_code": campaign_meta["scenario_code"],
                          "main_business": l.get("main_business")} for l in ready_leads]}
        res = self.spawn("contact-finder", "为给定 A/B 入围公司查找公开商务联系人（每家<=2人）", inp, "contacts", "contacts")
        contacts_items = res.get("contacts") or []
        contact_results = self.tool(["crm", "add-contact", "-"], contacts_items).get("items") if contacts_items else []
        # 若某线索首选主联系人不可发但同批有其他可发联系人，切主到可发者
        by_lead_res = {}
        for cr in contact_results:
            by_lead_res.setdefault(cr["lead_id"], []).append(cr)
        for lid, crs in by_lead_res.items():
            prim = next((c for c in crs if c.get("is_primary")), None)
            if (not prim or not prim.get("outreach_eligible")) and any(c.get("outreach_eligible") for c in crs):
                alt = next(c for c in crs if c.get("outreach_eligible"))
                self.tool(["crm", "update-contact", alt["contact_id"], "-"], {"is_primary": True})

        leads_by_id = {l["lead_id"]: l for l in ready_leads}
        draft_targets = []
        skipped_no_contact = []
        for l in ready_leads:
            lid = l["lead_id"]
            if lid not in by_lead_res:
                skipped_no_contact.append(lid)
                continue
            card = self.tool(["crm", "review-card", lid])
            # 使用与工具 add-contact 同步的主联系人；若草稿会指定 contact_id 我们在 spawn 后强制对齐该 contact
            cs_resp = self._primary_or_eligible_contact(lid)
            if cs_resp and cs_resp.get("outreach_eligible") and card.get("contact", {}).get("outreach_eligible"):
                target_c = cs_resp
                draft_targets.append((leads_by_id[lid], target_c))
            else:
                skipped_no_contact.append(lid)
        return draft_targets, skipped_no_contact

    def _all_contacts_raw(self, lead_id):
        # 通过 review-card 拿 contact 摘要不够列多联系人，用最小 Python 只读过滤 contacts.jsonl（不经手改）
        p = self.data_home / "data" / "contacts.jsonl"
        if not p.exists():
            return []
        out = []
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                c = json.loads(line)
                if c.get("lead_id") == lead_id:
                    out.append(c)
        return out

    def _primary_or_eligible_contact(self, lead_id):
        cs = self._all_contacts_raw(lead_id)
        prim = next((c for c in cs if c.get("is_primary")), None)
        if prim and prim.get("outreach_eligible"):
            return prim
        return next((c for c in cs if c.get("outreach_eligible")), prim)

    def draft_and_review_gate(self, lead, contact):
        eb = lead.get("email_brief") or {}
        inp = {
            "lead_id": lead["lead_id"],
            "email_brief": {k: eb.get(k) for k in ("their_product", "part_hypothesis", "buying_context", "yongsheng_proof", "hook", "hook_source_url")},
            "primary_contact": {k: contact.get(k) for k in ("contact_id", "full_name", "job_title", "email", "email_status")},
            "language": lead.get("search_language") or "English",
        }
        # 用目标联系人 contact_id 传给 S5，提示词与 JSON 双对齐
        res = self.spawn("cold-email-writer", "写首封与3/7/14跟进并通过 lint email 校验", inp, "draft_email", "draft_email")
        draft = dict(res["draft_email"])
        draft["lead_id"] = lead["lead_id"]
        # 强制把草稿 contact_id 对齐到本次可发联系人，除非返回的 contact_id 本身就是该联系人
        draft["contact_id"] = contact["contact_id"]
        draft["draft_status"] = "needs_review"
        dp = self._draft_path(lead["lead_id"])
        dp.write_text(json.dumps(draft, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        card = self.tool(["crm", "submit-review", lead["lead_id"]])

        # 无人工回调时默认安全停在待审核，绝不代批代发
        decision = self.confirm_fn("②_email_review", card) if callable(self.confirm_fn) else "abort"
        lid = lead["lead_id"]
        base_info = {"lead_id": lid, "company": card.get("company", {}).get("name"), "website": card.get("company", {}).get("website")}
        if decision == "approved_and_sent":
            self.tool(["crm", "approve-email", lid])
            st = self.tool(["crm", "status", lid, "--to", "已发送", "--operator", "user"])
            return dict(base_info, outcome="sent", status=st.get("to"), next_action_date=st.get("next_action_date"))
        if decision == "approved_only":
            self.tool(["crm", "approve-email", lid])
            return dict(base_info, outcome="approved_waiting_manual_send", status="信待审核")
        if decision == "changes_requested":
            return dict(base_info, outcome="changes_requested", status="信待审核")
        return dict(base_info, outcome="aborted", status="信待审核")

    def decide_quote(self, lead_id, quote_draft):
        decision = self.confirm_fn("③_quote_decision", {"lead_id": lead_id, "quote_draft": quote_draft}) if callable(self.confirm_fn) else "hold"
        if decision != "approved":
            return {"lead_id": lead_id, "outcome": "hold"}
        return self.tool(["crm", "decide-quote", lead_id, "-"], quote_draft)

    def run_full_campaign(self, product_sold, region_target, category_hint="", max_s2_batches=1, max_drafts=5):
        cr, created = self.create_campaign(product_sold, region_target, category_hint)
        cid = created["campaign_id"]
        # 用 add-campaign 写库后的完整计划元数据
        matrix = cr["keyword_matrix"]
        campaign_meta = {
            "campaign_id": cid, "scenario_code": cr["scenario_code"], "region_target": cr["region_target"],
            "search_language": cr.get("search_language") or "English", "keyword_matrix": matrix,
        }
        all_new_leads, search_stats = [], []
        for b in range(max(1, max_s2_batches)):
            leads_b, st_b = self.search_batch(cid, campaign_meta, batch_index=b)
            all_new_leads.extend(leads_b)
            search_stats.append(st_b)
        eval_results, ready_leads = self.evaluate_candidates(all_new_leads, campaign_meta)
        draft_targets, skipped_no_contact = self.find_contacts_and_ready_drafts(ready_leads[:max(1, max_drafts)], campaign_meta)
        outcomes = []
        for lead, contact in draft_targets[:max(1, max_drafts)]:
            outcomes.append(self.draft_and_review_gate(lead, contact))
        return {
            "campaign_id": cid,
            "campaign_created": created,
            "leads_added": sum(s.get("added", 0) for s in search_stats),
            "leads_dedup_skipped": sum(len(s.get("skipped", [])) for s in search_stats),
            "evaluated_count": len(eval_results),
            "qualified_ab_count": len(ready_leads),
            "skipped_no_eligible_contact": skipped_no_contact,
            "email_review_outcomes": outcomes,
            "next_step": "确认点②按每条 outcome 处理；approved_waiting_manual_send 的邮件由用户手动发出后运行 crm status <lead_id> --to 已发送。",
        }


def main():
    p = argparse.ArgumentParser(description="Yongsheng v3.1 workflow runner (stdlib)")
    p.add_argument("--pack", default=str(DEFAULT_PACK), help="技能包根目录（含 tools/yslg.py）")
    p.add_argument("--home-dir", default="", help="可选：YSLG_HOME 数据隔离目录（默认与 pack 相同）")
    p.add_argument("--check-env", action="store_true", help="只跑只读自检确认工具与知识库可用")
    args = p.parse_args()
    wf = LeadGenWorkflow(pack_dir=args.pack, home_dir=args.home_dir or None)
    if args.check_env:
        summary = wf.tool(["kb", "profile", "--section", "summary"])
        review = wf.tool(["crm", "review"])
        print(json.dumps({"ok": True, "company": summary["identity"]["name_en"], "crm_funnel": review["funnel"]}, ensure_ascii=False))
    else:
        print(json.dumps({"hint": "请在 Python 中实例化 LeadGenWorkflow(pack_dir=..., spawn_fn=..., confirm_fn=...) 接入 Harness 子代理与人工审批。"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
