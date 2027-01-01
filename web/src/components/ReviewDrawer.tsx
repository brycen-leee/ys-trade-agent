import { useEffect, useState } from "react";
import { api } from "../api";
import type { ReviewCardData } from "../types";
import { Banner, Chip, DrawerShell, ErrorView, LifecycleChip } from "./ui";

export function ReviewDrawer({
  leadId,
  refreshKey,
  onClose,
  onChanged,
}: {
  leadId: string;
  refreshKey: number;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [card, setCard] = useState<ReviewCardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [note, setNote] = useState("");

  useEffect(() => {
    let live = true;
    setLoading(true);
    setError(null);
    api
      .reviewCard(leadId)
      .then((c) => live && setCard(c))
      .catch((e) => live && setError(e.payload || String(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [leadId, refreshKey]);

  async function act(fn: () => Promise<unknown>, okMsg: string, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true);
    setError(null);
    setMsg(null);
    try {
      await fn();
      setMsg(okMsg);
      onChanged();
    } catch (e: any) {
      setError(e.payload || String(e));
    } finally {
      setBusy(false);
    }
  }

  const co = card?.company || {};
  const sc = card?.scenario || {};
  const ev = card?.evaluation || {};
  const ct = card?.contact || {};
  const dr = card?.draft || null;

  return (
    <DrawerShell
      title={co.name || leadId}
      subtitle={
        <span className="mono">
          {leadId}
          {co.website ? " · " + co.website : ""}
          {co.country ? " · " + co.country : ""}
        </span>
      }
      onClose={onClose}
      footer={
        card ? (
          <>
            <button
              className="btn primary"
              disabled={busy}
              onClick={() => act(() => api.approve(leadId), "已批准。请手动发信后把线索标记为「已发送」", "确认批准这封开发信？批准后仍需你手动发信")}
            >
              批准发送
            </button>
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="退回修改说明（可选）"
              style={{ flex: 1, minWidth: 160, padding: "5px 8px", border: "1px solid var(--border)", borderRadius: 6, fontSize: 12.5 }}
            />
            <button
              className="btn"
              disabled={busy}
              onClick={() => act(() => api.requestChanges(leadId, note), "已记录退回修改意见")}
            >
              退回修改
            </button>
          </>
        ) : null
      }
    >
      {loading && <div className="spin">加载中…</div>}
      {error != null && <ErrorView error={error} />}
      {msg && <Banner tone="ok">{msg}</Banner>}
      {card && (
        <>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
            <LifecycleChip lifecycle={card.status === "信待审核" ? "信待审核" : card.status} />
            {card.draft_hash ? <Chip>draft {card.draft_hash}</Chip> : null}
            <Chip tone={card.readiness.ok ? "ok" : "danger"}>
              readiness {card.readiness.ok ? "通过" : "缺项 " + card.readiness.issues.length}
            </Chip>
          </div>
          {!card.readiness.ok && (
            <Banner tone="err">readiness 缺项：{JSON.stringify(card.readiness.issues)}</Banner>
          )}

          <div className="section">
            <h3>① 公司与场景</h3>
            <div className="kv">
              <div className="k">概况</div>
              <div>{co.overview || "—"}</div>
              <div className="k">客户类型</div>
              <div>{co.customer_type || "—"}</div>
              <div className="k">来源</div>
              <div>
                {co.source?.channel || "—"} · 搜索词 <span className="mono">{co.source?.query || "—"}</span>
              </div>
              <div className="k">场景</div>
              <div>
                {sc.code || "—"} {sc.market_path ? "· " + sc.market_path : ""}
              </div>
            </div>
          </div>

          <div className="section">
            <h3>② 评估</h3>
            <div className="kv">
              <div className="k">评级</div>
              <div>
                {ev.grade || "—"}档 · {ev.total_score ?? "—"}分 · {ev.tier || "—"} · {ev.decision || "—"}
              </div>
              <div className="k">their_product</div>
              <div>{ev.their_product || "—"}</div>
              <div className="k">part_hypothesis</div>
              <div>{ev.part_hypothesis || "—"}</div>
              <div className="k">buying_context</div>
              <div>{ev.buying_context || "—"}</div>
              <div className="k">yongsheng_proof</div>
              <div>{ev.yongsheng_proof || "—"}</div>
              <div className="k">hook</div>
              <div>
                {ev.hook || "—"}{" "}
                {ev.hook_source_url ? (
                  <a href={ev.hook_source_url} target="_blank" rel="noopener" style={{ color: "var(--accent)" }}>
                    来源
                  </a>
                ) : null}
              </div>
              {ev.evidence && ev.evidence.length > 0 && (
                <>
                  <div className="k">证据</div>
                  <div>
                    {ev.evidence.map((e, i) => (
                      <div key={i}>
                        <a href={e.source_url || "#"} target="_blank" rel="noopener" style={{ color: "var(--accent)" }}>
                          {e.claim || e.source_url || "—"}
                        </a>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>

          <div className="section">
            <h3>③ 联系人</h3>
            <div className="kv">
              <div className="k">姓名/职位</div>
              <div>
                {ct.name || "—"}
                {ct.title ? `（${ct.title}）` : ""}
              </div>
              <div className="k">邮箱</div>
              <div>
                {ct.email || "—"}
                <div className="cell-mut">
                  {ct.confidence || "—"} · {ct.email_status || "—"} · {ct.outreach_eligible ? "可发" : "不可发"}
                </div>
              </div>
              <div className="k">核查时间</div>
              <div>
                {ct.checked_at || "—"}
                {ct.checked_age_days != null ? `（${ct.checked_age_days} 天前）` : ""}
              </div>
              {ct.phone ? (
                <>
                  <div className="k">电话</div>
                  <div>{ct.phone}</div>
                </>
              ) : null}
            </div>
          </div>

          <div className="section">
            <h3>④ 开发信（{dr?.language || "—"}）</h3>
            {dr ? (
              <>
                <div style={{ marginBottom: 8 }}>
                  <div style={{ fontWeight: 600 }}>{dr.subject || "—"}</div>
                  <div className="cell-mut">
                    备选：{(dr.alt_subjects || []).slice(0, 2).join(" ｜ ") || "—"}
                  </div>
                  <div className="cell-mut">
                    lint ok={String(card.lint?.ok)} · 词数 {card.lint?.word_count ?? "—"}
                  </div>
                </div>
                <pre className="draft-pre">{dr.body || ""}</pre>
                {(dr.followups || []).length > 0 && (
                  <div style={{ marginTop: 10 }}>
                    {(dr.followups || []).map((f, i) => (
                      <div key={i} style={{ padding: "6px 0", borderTop: "1px dashed var(--border)" }}>
                        <Chip>Day {f.day}</Chip> <span style={{ fontSize: 12.5 }}>{f.body}</span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <div className="cell-mut">尚无草稿</div>
            )}
          </div>
        </>
      )}
    </DrawerShell>
  );
}
