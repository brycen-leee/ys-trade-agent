# -*- coding: utf-8 -*-
"""status enums, transitions, next-action scheduling rules (pure)."""
import re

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
    """Delegate to the sequence-configurable clock (defaults: 跟进1/2/3 = D+3/7/14, grace 3d)."""
    from yslg.domain.schedule import next_dates
    from yslg.knowledge.loader import load_sequences
    return next_dates(status, today, lead, load_sequences())
