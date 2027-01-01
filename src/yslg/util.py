# -*- coding: utf-8 -*-
"""time/text/domain-normalization helpers (pure, stdlib only)."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import re
import sys

from yslg.output import fail


def today_str():
    return dt.date.today().isoformat()


def now_iso():
    return dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def add_days(base, n):
    if isinstance(base, str):
        base = dt.date.fromisoformat(base[:10])
    return (base + dt.timedelta(days=n)).isoformat()


def sha256_text(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()[:16]


def _read_json_file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _read_json_arg(path):
    raw = sys.stdin.read() if (not path or path == "-") else Path(path).read_text(encoding="utf-8")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        fail({"error": "invalid_json_input", "detail": str(e)})


def norm_domain(d):
    d = (d or "").strip().lower()
    d = re.sub(r"^mailto:", "", d)
    if "@" in d and "://" not in d:
        d = d.split("@", 1)[1]
    d = re.sub(r"^https?://", "", d)
    d = d.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
    if d.startswith("www."):
        d = d[4:]
    return d.rstrip(".")
