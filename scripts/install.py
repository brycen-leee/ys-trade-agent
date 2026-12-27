#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/install.py — 兼容旧入口：转发到包根目录的统一安装器 install.py。

旧命令 `python scripts/install.py --target workbuddy|hermes|custom ...` 仍然可用；
新目标（claude / agents / zcode / kimicode / dsh / auto / all / prompt）与文档见根目录 install.py。
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
runpy.run_path(str(ROOT / "install.py"), run_name="__main__")
