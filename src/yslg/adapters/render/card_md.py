# -*- coding: utf-8 -*-
"""Markdown rendering for lead cards (shared by CLI and MCP adapters)."""


def _v(x):
    if x is None or x == "" or x == [] or x == {}:
        return "—"
    if isinstance(x, bool):
        return "是" if x else "否"
    return str(x)


def render_card_md(card):
    ct = card.get("contact") or {}
    lines = ["#### 【%s】%s｜%s" % (_v(card.get("lead_id")), _v(card.get("company_name")), _v(card.get("country")))]
    state = [_v(card.get("lifecycle"))]
    if card.get("sequence_step"):
        state.append(str(card["sequence_step"]))
    if card.get("followup_day") is not None:
        state.append("第%d天" % card["followup_day"])
    lines.append("- 状态：%s" % " ｜ ".join(state))
    touch = ["下次跟进：%s" % _v(card.get("next_touch_at"))]
    if card.get("overdue"):
        touch.append("已逾期%s天" % _v(card.get("overdue_days")))
    lines.append("- " + " ｜ ".join(touch))
    if card.get("task_action"):
        lines.append("- 今日动作：%s%s" % (card["task_action"], "（逾期）" if card.get("task_overdue") else ""))
    if card.get("next_action"):
        lines.append("- 下一步：%s" % card["next_action"])
    rating = []
    if card.get("grade"):
        rating.append("%s档" % card["grade"])
    if card.get("fit_score") is not None:
        rating.append("%s分" % card["fit_score"])
    if card.get("tier"):
        rating.append("Tier %s" % card["tier"])
    if rating:
        lines.append("- 评级：%s" % " / ".join(rating))
    if ct.get("name") or ct.get("email"):
        bits = [_v(ct.get("name")), _v(ct.get("email"))]
        if ct.get("email_confidence"):
            bits.append(str(ct["email_confidence"]))
        bits.append("可发" if ct.get("outreach_ready") else "不可发")
        lines.append("- 联系人：%s" % " · ".join(bits))
    if card.get("hook"):
        lines.append("- 切入点：%s" % card["hook"])
    if card.get("source_url"):
        lines.append("- 首见链接：%s" % card["source_url"])
    if card.get("schedule"):
        parts = []
        for s in card["schedule"]:
            mark = "✓" if s.get("done") else "·"
            parts.append("%s D+%s%s %s" % (s.get("step"), _v(s.get("day")), ("（%s）" % s["due"]) if s.get("due") else "", mark))
        lines.append("- 序列：%s" % " ｜ ".join(parts))
    pz = card.get("paused")
    if isinstance(pz, dict):
        lines.append("- 暂停：%s%s" % (_v(pz.get("reason")), ("，至 " + str(pz["until"])) if pz.get("until") else ""))
    acts = card.get("recent_activities") or []
    if acts:
        lines.append("- 最近活动：")
        for a in acts:
            lines.append("  - %s [%s] %s" % (_v(a.get("date")), _v(a.get("type")), _v(a.get("summary"))))
    if card.get("workbench_url"):
        lines.append("- 工作台：%s" % card["workbench_url"])
    return "\n".join(lines)


def render_queue_md(data):
    cards = data.get("cards") or []
    overdue = data.get("overdue_count", sum(1 for c in cards if c.get("task_overdue")))
    head = "#### 今日队列 %s（%d 项，逾期 %d）" % (_v(data.get("date")), len(cards), overdue)
    if not cards:
        return head + "\n\n- 今日无到期事项"
    return head + "\n\n" + "\n\n".join(render_card_md(c) for c in cards)
