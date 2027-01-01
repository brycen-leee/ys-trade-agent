# -*- coding: utf-8 -*-
"""schema loading + validation gate."""

from yslg.config import SCHEMA_DIR, _CACHE
from yslg.contracts.validate import validate_schema
from yslg.output import fail
from yslg.util import _read_json_file


def _schema(name):
    key = ("schema", name)
    if key not in _CACHE:
        _CACHE[key] = _read_json_file(SCHEMA_DIR / name)
    return _CACHE[key]


def _assert_schema(inst, schema_name, label):
    errs = validate_schema(inst, _schema(schema_name))
    if errs:
        fail({"error": "schema_validation_failed", "record": label, "schema": schema_name,
              "issues": errs[:20], "total_issues": len(errs)})
