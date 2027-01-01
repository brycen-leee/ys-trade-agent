# -*- coding: utf-8 -*-
"""status enums, transitions, next-action scheduling rules (pure)."""
import re

from yslg.domain.scoring import HIGH_CERT
from yslg.util import add_days


STATUS_ORDER = ["待筛选", "已评估-入围", "已评估-剔除", "已挖联系人", "信待审核", "已发送",
                "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交", "已放弃", "暂停"]


FLOW = ["待筛选", "已评估-入围", "已挖联系人", "信待审核", "已发送", "跟进1", "跟进2", "跟进3", "已回复", "报价中", "已成交"]


TRANSITIONS = {
    "待筛选": ["已评估-入围", "已评估-剔除", "暂停", "已放弃"],
    "已评估-入围": ["已挖联系人", "暂停", "已放弃"],
    "已评估-剔除": ["已放弃"],
    "已挖联系人": ["信待审核", "暂停", "已放弃"],
    "信待审核": ["已发送", "已挖联系人", "暂停", "已放弃"],
    "已发送": ["跟进1", "已回复", "暂停", "已放弃"],
    "跟进1": ["跟进2", "已回复", "暂停", "已放弃"],
    "跟进2": ["跟进3", "已回复", "暂停", "已放弃"],
    "跟进3": ["已回复", "暂停", "已放弃"],
    "已回复": ["报价中", "暂停", "已放弃"],
    "报价中": ["已成交", "暂停", "已放弃"],
    "暂停": [],  # dynamic: paused_from or 已放弃
    "已成交": [], "已放弃": [],
}


TERMINAL = {"已成交", "已放弃"}


LOST_REASONS = ["邮箱失效", "无回复", "明确拒绝", "无认证资质", "价格不匹配", "同行", "其他"]


DEMAND_EVIDENCE = ["已核实事实", "强采购信号", "采购信号", "潜在匹配"]


ELIGIBLE_EMAIL = ("published_official", "published_business_contact", "third_party_listed")


EMAIL_STATUSES = ELIGIBLE_EMAIL + ("pattern_inferred", "unverified", "not_found", "invalid")


EMAIL_CONF_ZH = {"published_official": "官网公开", "published_business_contact": "商务公开",
                 "third_party_listed": "第三方公开", "pattern_inferred": "推测未验证",
                 "unverified": "未验证", "not_found": "未找到", "invalid": "失效"}


OWNERS = ["liyonggui", "lizhanzheng"]


SOURCE_CHANNELS = ["Google搜索", "Google Maps", "Europages", "ThomasNet", "Kompass", "展会名录", "众筹平台",
                   "海关数据", "LinkedIn", "B2B平台", "行业目录", "转介绍", "App Store"]


SOURCE_ALIAS = {"google": "Google搜索", "google search": "Google搜索", "google_search": "Google搜索",
                "Google": "Google搜索", "google maps": "Google Maps", "linkedin": "LinkedIn",
                "trade_show": "展会名录", "exhibition": "展会名录", "crowdfunding": "众筹平台",
                "directory": "行业目录", "customs": "海关数据", "app_store": "App Store", "linkedin_search": "LinkedIn", "trade_fair_directory": "展会名录"}


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


EVIDENCE_TYPES = ["official_website", "official_doc", "careers_page", "supplier_page", "crowdfunding",
                  "trade_show", "directory", "linkedin", "news", "app_store", "search_snippet", "other"]


EVIDENCE_PAGES = ["about", "products", "applications", "manufacturing", "supplier", "contact", "careers", "other"]


def _norm_source_channel(v):
    if v in SOURCE_CHANNELS:
        return v
    return SOURCE_ALIAS.get(v, SOURCE_ALIAS.get(str(v or "").lower(), v))


def _next_dates(status, today, lead=None):
    lead = lead or {}
    if status == "待筛选":
        dec = lead.get("decision")
        if dec == "needs_manual_review":
            holds = lead.get("holds") or (["cert_gate"] if lead.get("cert_gate") in HIGH_CERT and "cert_gate" not in (lead.get("user_approved_holds") or []) else [])
            if "cert_gate" in holds:
                return ("确认点前置：确认高认证门槛是否投入（approve-hold cert_gate）", today)
            if "suspected_competitor" in (lead.get("holds") or []) or lead.get("competitor_state") == "suspected":
                return ("人工判定是否同行（主营卖产品还是卖加工）后重评", today)
            return ("人工复核/补证待筛选线索（含维度依据，带官网）", today)
        if dec == "nurture":
            return ("C档人工复核/培育（确认后再进 S4）", today)
        return ("S3 调研评估（七类页面+同行三态）", today)
    if status == "已评估-入围":
        return ("挖联系人（仅A/B档，S4）", today)
    if status == "已挖联系人":
        return ("写首封开发信并 submit-review 出确认卡", today)
    if status == "信待审核":
        return ("确认点②：逐封展示确认卡，用户批准后 approve-email", today)
    anchor = lead.get("thread_first_sent_date") or lead.get("first_email_date") or today
    if status == "已发送":
        return ("跟进1（本轮首封 +3 天）", add_days(anchor, 3))
    if status == "跟进1":
        return ("跟进2（本轮首封 +7 天）", add_days(anchor, 7))
    if status == "跟进2":
        return ("跟进3（本轮首封 +14 天）", add_days(anchor, 14))
    if status == "跟进3":
        return ("宽限期（3天）后仍无回复则转已放弃-无回复", add_days(anchor, 17))
    if status == "已回复":
        return ("整理需求，确认点③报价拍板（decide-quote）", add_days(today, 1))
    if status == "报价中":
        return ("跟进报价结果", add_days(today, 3))
    if status == "暂停":
        return ("暂停到期：确认恢复或继续暂停", lead.get("pause_until") or "") if lead.get("pause_until") else ("", "")
    return ("", "")
