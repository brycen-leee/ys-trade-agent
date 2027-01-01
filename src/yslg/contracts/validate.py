# -*- coding: utf-8 -*-
"""lightweight JSON Schema subset validator (moved verbatim from v3.1)."""
import datetime as dt
import re


def _check_type(inst, t):
    if t == "object":
        return isinstance(inst, dict)
    if t == "array":
        return isinstance(inst, list)
    if t == "string":
        return isinstance(inst, str)
    if t == "integer":
        return isinstance(inst, int) and not isinstance(inst, bool)
    if t == "number":
        return isinstance(inst, (int, float)) and not isinstance(inst, bool)
    if t == "boolean":
        return isinstance(inst, bool)
    if t == "null":
        return inst is None
    return True


def validate_schema(inst, sch, path="$"):
    errs = []
    if "type" in sch:
        ts = sch["type"] if isinstance(sch["type"], list) else [sch["type"]]
        if not any(_check_type(inst, t) for t in ts):
            return ["%s: type expected %s, got %s" % (path, "/".join(ts), type(inst).__name__)]
    if "enum" in sch and inst is not None and inst not in sch["enum"]:
        errs.append("%s: not in enum (%r)" % (path, inst if len(str(inst)) < 40 else str(inst)[:37] + "..."))
    if "const" in sch and inst != sch["const"]:
        errs.append("%s: expected const %r" % (path, sch["const"]))
    if isinstance(inst, str):
        if "pattern" in sch and not re.search(sch["pattern"], inst):
            errs.append("%s: pattern mismatch %r" % (path, inst[:60]))
        if "minLength" in sch and len(inst) < sch["minLength"]:
            errs.append("%s: minLength %s" % (path, sch["minLength"]))
        if "maxLength" in sch and len(inst) > sch["maxLength"]:
            errs.append("%s: maxLength %s" % (path, sch["maxLength"]))
        fmt = sch.get("format")
        if fmt == "date":
            try:
                dt.date.fromisoformat(inst)
            except Exception:
                errs.append("%s: invalid date %r" % (path, inst))
        elif fmt == "date-time":
            try:
                dt.datetime.fromisoformat(inst)
            except Exception:
                errs.append("%s: invalid date-time %r" % (path, inst))
    if isinstance(inst, (int, float)) and not isinstance(inst, bool):
        if "minimum" in sch and inst < sch["minimum"]:
            errs.append("%s: below minimum %s" % (path, sch["minimum"]))
        if "maximum" in sch and inst > sch["maximum"]:
            errs.append("%s: above maximum %s" % (path, sch["maximum"]))
    if isinstance(inst, list):
        if "minItems" in sch and len(inst) < sch["minItems"]:
            errs.append("%s: minItems %s" % (path, sch["minItems"]))
        if "maxItems" in sch and len(inst) > sch["maxItems"]:
            errs.append("%s: maxItems %s" % (path, sch["maxItems"]))
        if "items" in sch:
            for i, x in enumerate(inst):
                errs.extend(validate_schema(x, sch["items"], "%s[%d]" % (path, i)))
    if isinstance(inst, dict):
        for r in sch.get("required", []):
            if r not in inst:
                errs.append("%s: missing required '%s'" % (path, r))
        for k, sub in sch.get("properties", {}).items():
            if k in inst:
                errs.extend(validate_schema(inst[k], sub, "%s.%s" % (path, k)))
        if sch.get("additionalProperties") is False:
            allowed = set(sch.get("properties", {}))
            for k in sorted(set(inst) - allowed):
                errs.append("%s: additional property '%s' not allowed" % (path, k))
    return errs
