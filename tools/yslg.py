#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/yslg.py — v3.1 entry shim: forwards to the layered package under src/yslg.

Keeps the pack layout contract (pack-manifest entry_tool, harness_workflow.py,
legacy tests importing tools/yslg.py as module `yslg`).
"""
import sys
from pathlib import Path

_PACK = Path(__file__).resolve().parent.parent
_SRC = str(_PACK / "src")

_LEGACY_EXPORTS = ("INDEX_FIELDS", "validate_schema", "_schema", "_matrix_check", "_load_json", "today_str", "add_days")


def _bootstrap_src_path():
    if not (_PACK / "src" / "yslg" / "__init__.py").is_file():
        raise SystemExit("yslg package not found under %s" % (_PACK / "src"))
    if _SRC in sys.path:
        sys.path.remove(_SRC)
    sys.path.insert(0, _SRC)


if __name__ == "__main__":
    _bootstrap_src_path()
    from yslg.adapters.cli import main

    main()
else:
    # Imported as module `yslg` by legacy tests (tools/ on sys.path): release the shim
    # name so the real package loads, then expose the compat surface on both objects.
    _bootstrap_src_path()
    if sys.modules.get("yslg") is sys.modules.get(__name__):
        sys.modules.pop("yslg", None)
    import yslg as _pkg
    from yslg.adapters.cli import build_parser, main  # noqa: F401

    for _k in _LEGACY_EXPORTS:
        globals()[_k] = getattr(_pkg, _k)
