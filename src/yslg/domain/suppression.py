# -*- coding: utf-8 -*-
"""suppression list matching helpers (pure)."""

from yslg.util import norm_domain


def _domain_suppressed(dom, sup):
    dom = norm_domain(dom)
    return any(r.get("type") == "domain" and (dom == r.get("value") or dom.endswith("." + r.get("value", ""))) for r in sup)


def _email_suppressed(email, sup):
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return False
    dom = email.split("@", 1)[1]
    return any((r.get("type") == "email" and email == str(r.get("value", "")).lower()) or
               (r.get("type") == "domain" and dom == r.get("value")) for r in sup)
