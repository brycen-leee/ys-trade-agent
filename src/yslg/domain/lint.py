# -*- coding: utf-8 -*-
"""query matrix / email draft lints (pure)."""
from pathlib import Path
import re
import sys

from yslg.knowledge.loader import _load_json
from yslg.knowledge.resolve import _neg_tokens
from yslg.output import emit
from yslg.util import _read_json_arg


MATRIX_REQUIRED = ["no", "class", "query", "negative", "source", "customer_type", "expected_yield"]


MATRIX_CLASSES = ["base", "identity", "signal", "scene", "channel"]


MATRIX_SOURCES = ["Google", "展会名录", "众筹平台", "行业目录", "LinkedIn", "App Store", "海关数据"]


GENERIC_CT = {"manufacturer", "manufacturers", "supplier", "suppliers", "company", "factory", "vendor", "brand"}


def _strip_negatives(q):
    return re.sub(r'(?:^|\s)-\s*(?:"[^"]*"|[^\s"]+)', " ", q or "")


def _banned_hits(query, rules):
    pos = _strip_negatives(query).lower()
    hits = []
    for b in rules.get("banned_positive_terms", []):
        bl = b.lower()
        pat = r"(?<![a-z0-9])" + re.escape(bl) + r"(?![a-z0-9])" if re.search(r"[a-z]", bl) else re.escape(bl)
        if re.search(pat, pos):
            hits.append(b)
    return hits


def _lint_one_query(q, rules):
    issues = []
    if not isinstance(q, str) or not q.strip():
        return [{"issue": "empty_query"}]
    for b in _banned_hits(q, rules):
        issues.append({"issue": "banned_positive_term", "term": b})
    pos_txt = _strip_negatives(q)
    if re.search(r'["\'(]\s*[—–]\s*["\')]', q) or "—" in pos_txt:
        issues.append({"issue": "placeholder_term_in_query", "hint": "关键词中出现 '—' 占位符，不能作为搜索词"})
    negs = re.findall(r'(?:^|\s)-\s*(?:"[^"]+"|[A-Za-z0-9][^\s"]*)', q)
    if not negs:
        issues.append({"issue": "no_negative_terms", "hint": "query 本身必须包含 -alibaba / -\"machine shop\" 等排除项"})
    return issues


def _matrix_check(matrix, rules):
    if isinstance(matrix, dict):
        matrix = matrix.get("keyword_matrix")
    if not isinstance(matrix, list):
        return {"ok": False, "count": 0, "classes": {}, "customer_types": 0, "issues": [{"issue": "matrix_not_array"}]}
    issues, seen_q, ctypes, classes, seen_no = [], set(), set(), {}, set()
    n = len(matrix)
    if n < 8 or n > 12:
        issues.append({"issue": "group_count_out_of_range", "count": n, "allowed": "8-12"})
    for i, g in enumerate(matrix, 1):
        if not isinstance(g, dict):
            issues.append({"no": i, "issue": "group_not_object"})
            continue
        miss = [k for k in MATRIX_REQUIRED if g.get(k) in (None, "")]
        if miss:
            issues.append({"no": i, "issue": "missing_fields", "fields": miss})
        no = g.get("no")
        if no in seen_no:
            issues.append({"no": i, "issue": "duplicate_no", "value": no})
        seen_no.add(no)
        cls = g.get("class") or ""
        if cls:
            classes[cls] = classes.get(cls, 0) + 1
            if cls not in MATRIX_CLASSES:
                issues.append({"no": i, "issue": "invalid_class", "value": cls})
        src = g.get("source") or ""
        if src and src not in MATRIX_SOURCES:
            issues.append({"no": i, "issue": "invalid_source", "value": src})
        q = (g.get("query") or "").strip() if isinstance(g.get("query"), str) else ""
        if q:
            key = re.sub(r"\s+", " ", q.lower())
            if key in seen_q:
                issues.append({"no": i, "issue": "duplicate_query"})
            seen_q.add(key)
            for iss in _lint_one_query(q, rules):
                d = dict(iss)
                d["no"] = i
                issues.append(d)
            neg_field = str(g.get("negative") or "").strip()
            if neg_field:
                missing_neg = [t for t in _neg_tokens(neg_field) if t.lower() not in q.lower()]
                if missing_neg:
                    issues.append({"no": i, "issue": "negative_field_not_in_query", "missing": missing_neg[:5],
                                   "hint": "negative 字段中的排除词必须实际拼进 query"})
        ct = str(g.get("customer_type") or "").strip()
        if ct:
            base = re.split(r"[（(/]", ct)[0].strip().lower()
            if base in GENERIC_CT:
                issues.append({"no": i, "issue": "customer_type_too_generic", "value": ct})
            elif base:
                ctypes.add(base)
        y = str(g.get("expected_yield") or "").strip()
        m = re.search(r"\d+", y)
        if not y or not m:
            issues.append({"no": i, "issue": "expected_yield_missing_or_invalid", "value": y})
        elif int(m.group()) < 5:
            issues.append({"no": i, "issue": "expected_yield_too_low", "value": y})
    if n and len(ctypes) < 3:
        issues.append({"issue": "too_few_customer_types", "distinct": len(ctypes), "min": 3})
    if classes.get("base", 0) + classes.get("identity", 0) == 0:
        issues.append({"issue": "missing_base_or_identity"})
    return {"ok": not issues, "count": n, "classes": classes, "customer_types": len(ctypes), "issues": issues[:40]}


def cmd_lint_matrix(args):
    d = _read_json_arg(args.input)
    matrix = d.get("keyword_matrix") if isinstance(d, dict) else d
    out = _matrix_check(matrix, _load_json("search_rules.json"))
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)


def cmd_lint_terms(args):
    rules = _load_json("search_rules.json")
    queries = list(args.query or [])
    if args.file:
        queries += [x.strip() for x in Path(args.file).read_text(encoding="utf-8").splitlines() if x.strip()]
    issues = []
    for i, q in enumerate(queries, 1):
        for iss in _lint_one_query(q, rules):
            d = {"index": i, "query": q[:140]}
            d.update(iss)
            issues.append(d)
    emit({"ok": not issues, "checked": len(queries), "issues": issues}, args.pretty)
    if issues:
        sys.exit(1)


CERT_RE = re.compile(r"\b(iso\s*9001|iso\s*13485|iatf\s*16949|as\s*9100|as9100|nadcap|ndcap|iso\s*14001|haf\s*601)\b", re.I)


PLACEHOLDER_RE = re.compile(r"\{\{[^{}]+\}\}|\{[A-Za-z_][A-Za-z0-9_]*\}|\[(?:name|first|last|company|sender_name|first_name)\]", re.I)


def _word_count(text):
    if re.search(r"[\u4e00-\u9fff]", text or ""):
        cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
        other = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", text))
        return cjk + other
    return len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", text or "", re.UNICODE))


def _opt_out_ok(text):
    low = (text or "").lower()
    pats = [r"unsubscribe", r"opt[- ]out", r"not interested", r"isn'?t relevant", r"is not relevant", r"reply\s+[\"']?no",
            r"nicht relevant", r"kein interesse", r"abbestellen", r"pas intéressé", r"désabonner",
            r"no le interesa", r"no está interesado", r"cancelar suscripción", r"غير مهتم", r"إلغاء"]
    return any(re.search(p, low) for p in pats)


def _body_redline_issues(text, scope):
    issues, low = [], (text or "").lower()
    for p in ["dear sir", "dear madam", "to whom it may concern", "leading manufacturer", "world-class",
              "world class", "high quality", "best price", "precision cnc machining services", "best cnc manufacturer"]:
        if p in low:
            issues.append({"issue": "banned_phrase", "phrase": p, "scope": scope})
    for t in sorted(set(m.group(0).strip().lower() for m in CERT_RE.finditer(text or ""))):
        issues.append({"issue": "unverified_certification_claim", "term": t, "scope": scope})
    if "0.005" in low:
        over_pat = re.search(r"(guarantee[ds]?|holding)\s+(?:to\s+|within\s+)?±?\s*0\.005|±\s*0\.005\s*mm[^.\n]{0,25}(guarantee|guaranteed)", low)
        if over_pat or "positioning accuracy" not in low:
            issues.append({"issue": "tolerance_overclaim", "scope": scope})
    if re.search(r"ra\s*0\.4", low) and not ("small" in low and "turn" in low):
        issues.append({"issue": "roughness_overclaim", "scope": scope})
    if PLACEHOLDER_RE.search(text or ""):
        issues.append({"issue": "unfilled_placeholder", "scope": scope})
    if "<" in (text or "") and re.search(r"<[a-z/][^>]*>", text or "", re.I):
        issues.append({"issue": "html_in_body", "scope": scope})
    return issues


def _email_lint(d):
    if not isinstance(d, dict):
        return {"ok": False, "word_count": 0, "issues": [{"issue": "draft_must_be_object"}]}
    body = d.get("body") or ""
    subject = d.get("subject") or ""
    alt = d.get("alt_subjects") or []
    m = re.search(r"(?im)^\s*(best regards|kind regards|regards|sincerely)\s*[,.]?\s*$", body)
    main = body[:m.start()] if m else body
    words = _word_count(main)
    issues = []
    if words > 100:
        issues.append({"issue": "body_too_long", "words": words, "limit": 100})
    if not isinstance(subject, str) or not subject.strip():
        issues.append({"issue": "missing_subject"})
    else:
        if len(subject) > 60:
            issues.append({"issue": "subject_too_long", "length": len(subject), "limit": 60})
        if re.search(r"\bfree\b", subject, re.I) or "!" in subject:
            issues.append({"issue": "subject_spam_trigger"})
        if subject.isupper() and len(subject) > 6:
            issues.append({"issue": "subject_all_caps"})
    clean_alt = [a for a in alt if isinstance(a, str) and a.strip()]
    if len(clean_alt) < 2:
        issues.append({"issue": "need_2_alt_subjects", "found": len(clean_alt)})
    for a in clean_alt[:2]:
        if len(a) > 60:
            issues.append({"issue": "alt_subject_too_long", "value": a[:40]})
        if re.search(r"\bfree\b", a, re.I) or "!" in a or (a.isupper() and len(a) > 6):
            issues.append({"issue": "alt_subject_spam_trigger", "value": a[:40]})
    issues.extend(_body_redline_issues(subject + "\n" + " ".join(clean_alt) + "\n" + main, "main"))
    if not _opt_out_ok(main):
        issues.append({"issue": "no_opt_out_line",
                       "hint": "末尾加一句 'If this isn't relevant, just reply \"no\" and I won't follow up.'"})

    fups = d.get("followups")
    limits = {3: 50, 7: 40, 14: 40}
    if not isinstance(fups, list) or len(fups) != 3:
        issues.append({"issue": "need_3_followups", "found": len(fups) if isinstance(fups, list) else 0})
    else:
        days = [f.get("day") for f in fups if isinstance(f, dict)]
        if sorted(days) != [3, 7, 14]:
            issues.append({"issue": "followup_days_must_be_3_7_14", "found": days})
        for f in fups:
            if not isinstance(f, dict):
                continue
            day, fb = f.get("day"), (f.get("body") or "")
            if not fb.strip():
                issues.append({"issue": "empty_followup", "day": day})
                continue
            wc = _word_count(fb)
            lim = limits.get(day, 50)
            if wc > lim:
                issues.append({"issue": "followup_too_long", "day": day, "words": wc, "limit": lim})
            issues.extend(_body_redline_issues(fb, "followup_%s" % day))
            if not _opt_out_ok(fb):
                issues.append({"issue": "followup_no_opt_out_line", "severity": "warn", "day": day,
                               "hint": "建议加简短退出句，如 Not relevant? Reply \"no\"."})
    hard = [i for i in issues if i.get("severity") != "warn"]
    return {"ok": not hard, "word_count": words, "issues": issues}


def cmd_lint_email(args):
    inputs = getattr(args, "input", None) or ["-"]
    if len(inputs) == 1:
        out = _email_lint(_read_json_arg(inputs[0]))
        emit(out, args.pretty)
        if not out["ok"]:
            sys.exit(1)
        return
    results = []
    for inp in inputs:
        r = _email_lint(_read_json_arg(inp))
        results.append({"file": inp, "ok": r["ok"], "word_count": r["word_count"], "issues": r["issues"]})
    out = {"ok": all(r["ok"] for r in results), "count": len(results),
           "failed": sum(1 for r in results if not r["ok"]), "results": results}
    emit(out, args.pretty)
    if not out["ok"]:
        sys.exit(1)
