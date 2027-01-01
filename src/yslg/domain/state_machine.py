# -*- coding: utf-8 -*-
"""lifecycle × sequence-step projection over the v3.1 status enum (pure)."""
from yslg.domain.rules import FLOW, STATUS_ORDER, TERMINAL, TRANSITIONS

LIFECYCLE_ORDER = ["待筛选", "已评估-入围", "已评估-剔除", "已挖联系人", "信待审核",
                   "联系中", "已回复", "报价中", "已成交", "已放弃", "暂停"]

LIFECYCLE_BY_STATUS = {
    "待筛选": "待筛选",
    "已评估-入围": "已评估-入围",
    "已评估-剔除": "已评估-剔除",
    "已挖联系人": "已挖联系人",
    "信待审核": "信待审核",
    "已发送": "联系中",
    "跟进1": "联系中",
    "跟进2": "联系中",
    "跟进3": "联系中",
    "已回复": "已回复",
    "报价中": "报价中",
    "已成交": "已成交",
    "已放弃": "已放弃",
    "暂停": "暂停",
}

SEQUENCE_STEP_BY_STATUS = {
    "已发送": "首封已发",
    "跟进1": "跟进1",
    "跟进2": "跟进2",
    "跟进3": "跟进3",
}


def lifecycle_of(status):
    return LIFECYCLE_BY_STATUS.get(status, status or "待筛选")


def sequence_step_of(status):
    return SEQUENCE_STEP_BY_STATUS.get(status)


def allowed_targets(status, lead=None):
    """Mirror the transition guard used by services.crm_core._apply_status_locked."""
    lead = lead or {}
    if status == "暂停":
        return [lead.get("paused_from") or "待筛选", "已放弃"]
    return list(TRANSITIONS.get(status, []))
