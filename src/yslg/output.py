# -*- coding: utf-8 -*-
"""JSON stdout helpers shared by CLI and legacy command handlers."""
import json


def emit(obj, pretty=False):
    if pretty:
        print(json.dumps(obj, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def fail(obj, code=2):
    emit(obj)
    raise SystemExit(code)
