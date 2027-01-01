# -*- coding: utf-8 -*-
"""Run args-based command handlers in-process, capturing emit() stdout and fail() SystemExit.

Shared by the MCP and HTTP adapters so both surfaces expose identical results and error payloads.
"""
import contextlib
import io
import json
from types import SimpleNamespace


class ToolError(Exception):
    def __init__(self, payload):
        self.payload = payload if isinstance(payload, dict) else {"error": str(payload)}
        super().__init__(json.dumps(self.payload, ensure_ascii=False)[:300])


def parse_json(text):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        return None


def run(fn, *args, **kwargs):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            result = fn(*args, **kwargs)
    except SystemExit:
        payload = parse_json(buf.getvalue())
        raise ToolError(payload or {"error": "tool_failed"})
    if result is not None:
        return result
    payload = parse_json(buf.getvalue())
    if payload is None:
        raise ToolError({"error": "empty_tool_output", "raw": buf.getvalue()[:300]})
    return payload


def invoke(handler, **params):
    params.setdefault("pretty", False)
    return run(handler, SimpleNamespace(**params))
