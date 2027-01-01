# -*- coding: utf-8 -*-
"""knowledge retrieval: taxonomy/scenario scoring and term building (pure functions)."""
import re

from yslg.knowledge.loader import _load_json, load_catalog, load_index, load_tax


PLACEHOLDER_SIGNALS = {"", "—", "-", "--", "n/a", "na", "none", "null", "待核实", "无"}


GENERIC_LATIN_WORDS = {"equipment", "manufacturer", "manufacturing", "parts", "part", "component", "components",
                       "industrial", "system", "systems", "machine", "machines", "machinery", "supply", "supplier",
                       "suppliers", "brand", "brands", "custom", "product", "products"}


def _clean_list(vals, limit=None):
    out = []
    for v in vals or []:
        s = str(v or "").strip()
        if not s or s.lower() in PLACEHOLDER_SIGNALS or (len(s) <= 2 and not re.search(r"[a-zA-Z\u4e00-\u9fff]{2}", s)):
            continue
        if s not in out:
            out.append(s)
        if limit and len(out) >= limit:
            break
    return out


def _cjk_shingles(text):
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", (text or "").lower()):
        if len(run) == 2:
            out.add(run)
        elif len(run) >= 3:
            out.update(run[i:i + 2] for i in range(len(run) - 1))
    return out


def _tokens(text):
    text = (text or "").lower()
    latin = re.findall(r"[a-z0-9][a-z0-9\-]+", text)
    cjk_runs = re.findall(r"[\u4e00-\u9fff]+", text)
    cjk = []
    for run in cjk_runs:
        cjk.append(run)
        if len(run) > 2:
            cjk += [run[i:i + 2] for i in range(len(run) - 1)]
    return [t for t in latin + cjk if len(t) >= 2]


def _score_terms(terms, text_lower, toks):
    """拉丁短语/词重叠 + 中文子串与二字元包含度。返回 (score, hit_terms)。"""
    s, hit = 0.0, []
    q_sh = _cjk_shingles(text_lower)
    for item in terms or []:
        weight = 1.0
        if isinstance(item, (tuple, list)):
            t, weight = item[0], item[1]
        else:
            t = item
        tl = str(t or "").lower().strip()
        if len(tl) < 2:
            continue
        matched = False
        if tl in text_lower:
            s += weight * 3.0 * (1.0 + min(len(tl), 24) / 24.0)
            matched = True
        else:
            parts = [p for p in re.split(r"[^a-z0-9\u4e00-\u9fff]+", tl) if len(p) >= 3 and re.search(r"[a-z0-9]", p)]
            if parts:
                overlap = [p for p in parts if p in toks]
                specific_overlap = [w for w in overlap if w not in GENERIC_LATIN_WORDS]
                if overlap and specific_overlap and (len(overlap) >= 2 or len(overlap) / len(parts) >= 0.5):
                    s += weight * (2.0 * len(overlap) / len(parts) + 0.5 * len(overlap))
                    matched = True
            if not matched and re.search(r"[\u4e00-\u9fff]", tl):
                t_sh = _cjk_shingles(tl)
                if q_sh and t_sh:
                    inter = len(q_sh & t_sh)
                    ratio = inter / float(min(len(q_sh), len(t_sh)))
                    if inter >= 1 and ratio >= 0.5:
                        s += weight * 2.2 * ratio
                        matched = True
        if matched:
            hit.append(t)
    return s, hit


def _scenario_terms(r, l1_map, l2_map, cat):
    l1 = l1_map.get(r.get("l1"), {})
    l2 = l2_map.get(r.get("l2"), {})
    parts = (cat.get("by_scenario", {}).get(r["code"], {}).get("parts") or [])[:8]
    terms = [(t, 1.35) for t in r.get("product_terms", [])]
    terms += [(t, 1.3) for t in r.get("aliases_zh", [])]
    terms.append((r.get("name", ""), 1.4))
    terms += [(t, 0.95) for t in (r.get("parts_zh") or [])[:8]]
    terms += [(t, 0.85) for t in parts[:6]]
    terms += [(t, 0.7) for t in _clean_list(r.get("signals"), 6)]
    terms += [(t, 0.65) for t in r.get("buyers", [])[:5]]
    for t in [l2.get("zh", ""), l2.get("en", "")] + l2.get("aliases", [])[:4]:
        if t:
            terms.append((t, 0.8))
    for t in [l1.get("zh", ""), l1.get("en", "")] + l1.get("aliases", [])[:4]:
        if t:
            terms.append((t, 0.55))
    return terms


def _resolve_data(text, top=3):
    top = max(1, min(int(top or 3), 5))
    ql = (text or "").lower().strip()
    toks = set(_tokens(ql))
    tax, idx, cat = load_tax(), load_index(), load_catalog()
    l1_map = {x["id"]: x for x in tax.get("l1", [])}
    l2_map = {x["id"]: x for x in tax.get("l2", [])}

    node_scores = []
    for n in tax.get("l2", []):
        terms = [(n.get("zh", ""), 1.3), (n.get("en", ""), 1.2)] + [(a, 1.0) for a in n.get("aliases", [])]
        s, hit = _score_terms(terms, ql, toks)
        if s > 0:
            node_scores.append((s, n, hit))
    node_scores.sort(key=lambda x: (-x[0], x[1]["id"]))

    scen_scores = []
    for r in idx:
        s, hit = _score_terms(_scenario_terms(r, l1_map, l2_map, cat), ql, toks)
        if r.get("code", "").lower() in ql:
            s += 12.0
        for ns, n, _ in node_scores[:3]:
            if n.get("id") == r.get("l2") and r.get("code") in n.get("scenarios", []):
                s += min(ns, 8.0) * 0.45
        if s > 0:
            scen_scores.append((s, r, hit))
    tier_rank = {"S": 0, "A": 1, "B": 2, "C": 3, "D": 4}
    scen_scores.sort(key=lambda x: (-x[0], tier_rank.get(x[1].get("tier"), 5), x[1]["code"]))

    cats = cat.get("by_scenario", {})
    results = []
    for s, r, hit in scen_scores[:top]:
        l2 = l2_map.get(r["l2"], {})
        parts = cats.get(r["code"], {}).get("parts") or r.get("parts_zh") or []
        results.append({
            "code": r["code"], "name": r["name"], "l1": r["l1"], "l2": r["l2"],
            "l2_en": l2.get("en"), "tier": r["tier"], "origin": r.get("origin"),
            "score": round(s, 1), "matched": list(dict.fromkeys(hit))[:5], "parts": parts[:5],
        })
    l2_out = [{"id": n["id"], "zh": n["zh"], "en": n["en"], "l1": n["l1"],
               "top_tier": n.get("top_tier"), "scenarios": n.get("scenarios", [])[:6]}
              for _, n, _ in node_scores[:top]]
    l1_hit = {}
    for s, r, _ in scen_scores[:top]:
        l1_hit[r["l1"]] = l1_hit.get(r["l1"], 0) + s
    l1_out = [{"id": k, "zh": l1_map.get(k, {}).get("zh"), "en": l1_map.get(k, {}).get("en")}
              for k, _ in sorted(l1_hit.items(), key=lambda x: -x[1])[:2]]
    out = {"query": text, "scenarios": results, "l2_candidates": l2_out, "l1": l1_out}
    if not results and not l2_out:
        out["hint"] = "知识库未命中：可换英文/更具体品类词重试，或按 campaign-brief 新建 L3 草稿（origin=new_draft），禁止自造占用编码。"
    return out


def _scenario_short(r):
    cat = load_catalog().get("by_scenario", {}).get(r["code"], {})
    parts = cat.get("parts") or r.get("parts_zh") or []
    return {
        "code": r["code"], "name": r["name"], "tier": r["tier"], "origin": r.get("origin"),
        "l1": r["l1"], "l2": r["l2"], "cert_gate": r.get("cert_gate"),
        "buyers": (r.get("buyers") or [])[:5], "titles": (r.get("titles") or [])[:8],
        "product_terms": (r.get("product_terms") or [])[:6], "parts": parts[:6],
        "shapes": (r.get("shapes") or cat.get("shapes") or [])[:4],
        "signals": _clean_list(r.get("signals"), 4),
        "base_query": r.get("base_query"), "negatives": r.get("negatives") or [],
        "regions": (r.get("regions") or [])[:4], "langs": (r.get("langs") or [])[:4],
        "channels": (r.get("channels") or [])[:5], "fairs": (r.get("fairs") or [])[:4],
    }


def _find_scenario(code):
    cu = (code or "").strip().upper()
    return next((r for r in load_index() if r.get("code", "").upper() == cu), None)


def _neg_join(negs):
    seen, out = set(), []
    for n in negs or []:
        n = str(n).strip()
        if not n or n in ("-shop", "-store"):
            continue
        if n in seen:
            continue
        seen.add(n)
        out.append(n)
    return " ".join(out)


def _neg_tokens(negs):
    txt = negs if isinstance(negs, str) else " ".join(str(x) for x in (negs or []) if str(x).strip() not in ("-shop", "-store"))
    return [m.strip() for m in re.findall(r'(?:^|\s)-\s*(?:"[^"]*"|[^\s"]+)', txt) if m.strip()]


def _region_suffix(region):
    r = (region or "").strip().strip('"')
    if not r:
        return ""
    return r if " " not in r and not re.search(r"[\u4e00-\u9fff]", r) else '"%s"' % r


def _ensure_query_negatives(query, negs):
    q = (query or "").strip()
    extra = [t for t in _neg_tokens(negs) if t.lower() not in q.lower()]
    return (q + (" " + " ".join(extra) if extra else "")).strip()


def _identity_block(r):
    terms = _clean_list(r.get("identity_terms_en"), 4)
    if terms:
        return "(" + " OR ".join(t if " " not in t and not t.startswith('"') else '"%s"' % t.strip('"') for t in terms) + ")"
    return '(brand OR manufacturer OR OEM OR "product development")'


def _build_terms(r, region="", n=3):
    rules = _load_json("search_rules.json")
    negs = r.get("negatives") or (rules["negative_defaults"]["platforms"] + rules["negative_defaults"]["service_terms"])
    neg = _neg_join(negs)
    rs = _region_suffix(region)
    pt = _clean_list(r.get("product_terms"), 4)
    sig = _clean_list(r.get("signals"), 4)

    def qq(*groups):
        pos = " ".join(g for g in groups if g).strip()
        return (pos + " " + neg + (" " + rs if rs else "")).strip()

    prod_or = " OR ".join('"%s"' % p for p in pt[:3]) if pt else ""
    variants = []
    bq = r.get("base_query")
    if bq:
        b = _ensure_query_negatives(bq, negs)
        if rs and rs.strip('"').lower() not in b.lower():
            b = (b + " " + rs).strip()
        still_generic = ("integrator" in bq.lower() and "module supplier" in bq.lower()) or '"—"' in bq
        variants.append({"type": "base", "query": b, "needs_rewrite": bool(still_generic)})
    if prod_or:
        variants.append({"type": "identity", "query": qq("(%s)" % prod_or, _identity_block(r),
                                                           '(sourcing OR "private label" OR supplier OR "new product")'),
                         "needs_rewrite": False})
    if sig and len(pt) >= 2:
        prod2 = " OR ".join('"%s"' % p for p in pt[:2])
        sig_or = " OR ".join('"%s"' % x for x in sig[:3])
        variants.append({"type": "signal", "query": qq("(%s)" % prod2, "(%s)" % sig_or,
                                                       '(sourcing OR "second source" OR procurement)'),
                         "needs_rewrite": False})
    out = {
        "code": r["code"], "name": r["name"], "region": region or None,
        "negative": neg, "variants": variants[:max(1, min(int(n or 3), 5))],
        "buyers_zh": (r.get("buyers") or [])[:6], "titles": (r.get("titles") or [])[:8],
        "channels": (r.get("channels") or [])[:5], "fairs": (r.get("fairs") or [])[:4],
        "tier": r["tier"], "cert_gate": r.get("cert_gate"), "origin": r.get("origin"),
    }
    if r.get("origin") == "legacy":
        out["note"] = "v3.1 已将 legacy base 的通用 integrator 占位买家块替换为场景化买家词；若单组 needs_rewrite=true 仍需按 buyers 改写。"
    return out
