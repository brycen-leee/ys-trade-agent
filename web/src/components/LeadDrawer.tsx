import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import type { Activity, Card } from "../types";
import { Banner, Chip, DrawerShell, ErrorView, LifecycleChip } from "./ui";

const NEXT_STEP: Record<string, { to: string; label: string }> = {
  "已发送": { to: "跟进1", label: "标记：跟进1 已发" },
  "跟进1": { to: "跟进2", label: "标记：跟进2 已发" },
  "跟进2": { to: "跟进3", label: "标记：跟进3 已发" },
};

const REPLIES: { type: string; label: string; confirm: string }[] = [
  { type: "positive", label: "回复：正面询价", confirm: "记录：客户正面询价回复？" },
  { type: "info", label: "回复：索要资料", confirm: "记录：客户索要更多资料？" },
  { type: "unsubscribe", label: "回复：婉拒/退订", confirm: "记录：客户婉拒/退订（将自动抑制该邮箱）？" },
  { type: "bounce", label: "退信", confirm: "记录：退信（邮箱失效）？" },
];

export function LeadDrawer({
  leadId,
  date,
  refreshKey,
  onClose,
  onChanged,
}: {
  leadId: string;
  date: string;
  refreshKey: number;
  onClose: () => void;
  onChanged: () => void;
}) {
  const navigate = useNavigate();
  const [card, setCard] = useState<Card | null>(null);
  const [timeline, setTimeline] = useState<Activity[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setLoading(true);
    setError(null);
    Promise.all([api.card(leadId, date), api.timeline(leadId)])
      .then(([c, t]) => {
        if (!live) return;
        setCard(c);
        setTimeline(t.timeline || []);
      })
      .catch((e) => live && setError(e.payload || String(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [leadId, date, refreshKey]);

  async function act(fn: () => Promise<unknown>, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await fn();
      setMsg("已保存");
      onChanged();
    } catch (e: any) {
      setError(e.payload || String(e));
    } finally {
      setBusy(false);
    }
  }

  const ct = card?.contact || {};
  const st = card?.status || "";

  return (
    <DrawerShell
      title={
        <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
          {card?.company_name || leadId}
        </span>
      }
      subtitle={
        <span className="mono">
          {leadId}
          {card?.country ? " · " + card.country : ""}
          {card?.campaign_id ? " · " + card.campaign_id : ""}
        </span>
      }
      onClose={onClose}
      footer={
        card ? (
          <>
            {st === "信待审核" && (
              <>
                <button className="btn primary" disabled={busy} onClick={() => navigate("/review")}>
                  打开确认卡
                </button>
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() => act(() => api.approve(leadId), "确认批准这封开发信？批准后仍需你手动发信")}
                >
                  批准发送
                </button>
              </>
            )}
            {NEXT_STEP[st] && (
              <button
                className="btn primary"
                disabled={busy}
                onClick={() =>
                  act(() => api.setStatus(leadId, { to: NEXT_STEP[st].to, date }), `确认已发出${NEXT_STEP[st].to}？`)
                }
              >
                {NEXT_STEP[st].label}
              </button>
            )}
            {st === "跟进3" && (
              <button
                className="btn danger"
                disabled={busy}
                onClick={() =>
                  act(() => api.setStatus(leadId, { to: "已放弃", reason: "无回复", date }), "宽限期满无回复，确认放弃？")
                }
              >
                放弃（无回复）
              </button>
            )}
            {st !== "已放弃" && st !== "已成交" &&
              REPLIES.map((r) => (
                <button
                  key={r.type}
                  className="btn"
                  disabled={busy}
                  onClick={() => act(() => api.logReply(leadId, r.type, date), r.confirm)}
                >
                  {r.label}
                </button>
              ))}
          </>
        ) : null
      }
    >
      {loading && <div className="spin">加载中…</div>}
      {error != null && <ErrorView error={error} />}
      {msg && <Banner tone="ok">{msg}</Banner>}
      {card && (
        <>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 14 }}>
            <LifecycleChip lifecycle={card.lifecycle} />
            {card.sequence_step ? <Chip>{card.sequence_step}</Chip> : null}
            {card.followup_day != null ? <Chip>第{card.followup_day}天</Chip> : null}
            {card.overdue ? <Chip tone="danger">逾期{card.overdue_days}天</Chip> : null}
            {card.tier ? (
              <Chip tone="blue">
                {card.grade || ""}档 · Tier {card.tier}
                {card.fit_score != null ? " · " + card.fit_score + "分" : ""}
              </Chip>
            ) : null}
          </div>

          <div className="section">
            <h3>关键信息</h3>
            <div className="kv">
              <div className="k">下次跟进</div>
              <div>
                {card.next_touch_at || "—"} {card.next_action ? <span className="cell-mut">（{card.next_action}）</span> : null}
              </div>
              <div className="k">联系人</div>
              <div>
                {ct.name || "—"}
                {ct.title ? `（${ct.title}）` : ""} · {ct.email || "—"}
                <div className="cell-mut">
                  {ct.email_confidence || "—"} · {ct.outreach_ready ? "可发" : "不可发"}
                </div>
              </div>
              <div className="k">切入点</div>
              <div>{card.hook || "—"}</div>
              <div className="k">官网</div>
              <div>{card.website || card.domain || "—"}</div>
              <div className="k">首见链接</div>
              <div style={{ wordBreak: "break-all" }}>
                {card.source_url ? (
                  <a href={card.source_url} target="_blank" rel="noopener" style={{ color: "var(--accent)" }}>
                    {card.source_url}
                  </a>
                ) : (
                  "—"
                )}
              </div>
              <div className="k">owner</div>
              <div>{card.owner || "—"}</div>
              {card.draft_hash ? (
                <>
                  <div className="k">草稿哈希</div>
                  <div className="mono">{card.draft_hash}</div>
                </>
              ) : null}
              {card.paused ? (
                <>
                  <div className="k">暂停</div>
                  <div>
                    {card.paused.reason || "—"}
                    {card.paused.until ? `，至 ${card.paused.until}` : ""}
                  </div>
                </>
              ) : null}
              <div className="k">最近更新</div>
              <div className="cell-mut">{card.last_updated || "—"}</div>
            </div>
          </div>

          {card.schedule && card.schedule.length > 0 && (
            <div className="section">
              <h3>跟进序列（首封锚点 {card.touch_anchor || "—"}）</h3>
              {card.schedule.map((s) => (
                <div className="sched-row" key={s.step}>
                  <span className={"sched-dot" + (s.done ? " done" : "")}>{s.done ? "✓" : ""}</span>
                  <span style={{ minWidth: 52 }}>{s.step}</span>
                  <span className="cell-mut">D+{s.day}</span>
                  <span style={{ marginLeft: "auto" }} className={s.done ? "cell-mut" : ""}>
                    {s.due || "—"}
                  </span>
                </div>
              ))}
            </div>
          )}

          <div className="section">
            <h3>时间线（最近 {timeline.length} 条）</h3>
            {timeline.length === 0 ? (
              <div className="cell-mut">暂无活动记录</div>
            ) : (
              <div className="tl">
                {timeline.map((a, i) => (
                  <div className="tl-item" key={a.activity_id || i}>
                    <div className="tl-head">
                      {a.date || "—"} · {a.type || "—"} · {a.operator || "—"}
                    </div>
                    <div className="tl-body">{a.summary || "—"}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </DrawerShell>
  );
}
