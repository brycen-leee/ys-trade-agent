# -*- coding: utf-8 -*-
"""yslg — 外贸获客工作台内核（v3.1 yslg.py 的分层实现）。"""
__version__ = "3.2.0.dev0"

# v3.1 compat surface: tools/yslg.py shim and legacy tests read these attributes.
from yslg.contracts.schema import _schema  # noqa: E402,F401
from yslg.contracts.validate import validate_schema  # noqa: E402,F401
from yslg.domain.lint import _matrix_check  # noqa: E402,F401
from yslg.knowledge.loader import _load_json  # noqa: E402,F401
from yslg.knowledge.patches import INDEX_FIELDS  # noqa: E402,F401
from yslg.util import add_days, today_str  # noqa: E402,F401
