import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search, X } from "lucide-react";
import { api } from "../api";
import type { ContactRow } from "../types";
import { LeadDrawer } from "../components/LeadDrawer";
import { Banner, Chip, Empty, ErrorView, StatusPill } from "../components/ui";
import { useUI } from "../ui-context";

export function ContactsPage() {
  const { date, refreshKey, bump } = useUI();
  const [sp, setSp] = useSearchParams();
  const q = sp.get("q") || "";
  const outreach = sp.get("outreach") || "";
  const [qInput, setQInput] = useState(q);
  const [data, setData] = useState<{ count: number; total: number; contacts: ContactRow[] } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [openLead, setOpenLead] = useState<string | null>(null);

  function update(patch: Record<string, string | null>) {
    const next = new URLSearchParams(sp);
    Object.entries(patch).forEach(([k, v]) => {
      if (v == null || v === "") next.delete(k);
      else next.set(k, v);
    });
    setSp(next, { replace: true });
  }

  useEffect(() => {
    setQInput(q);
  }, [q]);

  useEffect(() => {
    const t = setTimeout(() => {
      if (qInput.trim() !== q) update({ q: qInput.trim() || null });
    }, 250);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [qInput]);

  useEffect(() => {
    let live = true;
    setError(null);
    api
      .contacts({ q, outreach })
      .then((d) => live && setData(d))
      .catch((e) => live && setError(e.payload || String(e)));
    return () => {
      live = false;
    };
  }, [q, outreach, refreshKey]);

  return (
    <>
      <div className="panel">
        <div className="toolbar">
          <div className="search-wrap">
            <Search size={14} />
            <input
              className="search-input"
              placeholder="搜索姓名 / 职位 / 邮箱 / 公司 / 线索ID…"
              value={qInput}
              onChange={(e) => setQInput(e.target.value)}
            />
          </div>
          <span className="count">{data ? `显示 ${data.count} / 共 ${data.total}` : ""}</span>
        </div>
        {(q || outreach === "1") && (
          <div className="filterbar">
            {q && (
              <span className="fchip">
                搜索: {q}
                <button
                  onClick={() => {
                    update({ q: null });
                    setQInput("");
                  }}
                >
                  <X size={12} />
                </button>
              </span>
            )}
            {outreach === "1" && (
              <span className="fchip">
                仅可发联系人
                <button onClick={() => update({ outreach: null })}>
                  <X size={12} />
                </button>
              </span>
            )}
          </div>
        )}
        {error != null && (
          <div style={{ padding: 12 }}>
            <ErrorView error={error} />
          </div>
        )}
        {!data ? (
          <div className="spin">加载中…</div>
        ) : data.contacts.length === 0 ? (
          <Empty>
            <b>没有匹配的联系人</b>
            联系人由 S4 contact-finder 写入，或在 MCP/CLI 用 add_contact 添加。
          </Empty>
        ) : (
          <div className="table-scroll">
            <table className="tbl fixed">
              <colgroup>
                <col style={{ width: 210 }} />
                <col style={{ width: 260 }} />
                <col style={{ width: 260 }} />
                <col style={{ width: 120 }} />
                <col style={{ width: 150 }} />
                <col style={{ width: 30 }} />
              </colgroup>
              <thead>
                <tr>
                  <th>联系人</th>
                  <th>邮箱</th>
                  <th>公司 / 线索状态</th>
                  <th>核查时间</th>
                  <th>来源</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {data.contacts.map((c) => (
                  <tr key={c.contact_id} onClick={() => setOpenLead(c.lead_id)}>
                    <td className="lead-first-cell">
                      <div className="cell-co">
                        {c.full_name || "—"} {c.is_primary ? <Chip tone="blue">主联系人</Chip> : null}
                      </div>
                      <div className="cell-mut">{c.job_title || "—"}</div>
                    </td>
                    <td>
                      <div>{c.email || "—"}</div>
                      <div style={{ display: "flex", gap: 4, marginTop: 2, flexWrap: "wrap" }}>
                        <Chip tone={c.email_confidence && c.email_confidence !== "推测未验证" ? "ok" : undefined}>
                          {c.email_confidence || c.email_status || "—"}
                        </Chip>
                        <Chip tone={c.outreach_eligible ? "ok" : "muted"}>{c.outreach_eligible ? "可发" : "不可发"}</Chip>
                      </div>
                    </td>
                    <td>
                      <div className="cell-co">{c.company_name || "—"}</div>
                      <div style={{ display: "flex", gap: 6, alignItems: "center", marginTop: 2 }}>
                        <span className="mono">{c.lead_id}</span>
                        {c.lead_lifecycle ? <StatusPill lifecycle={c.lead_lifecycle} /> : null}
                      </div>
                    </td>
                    <td>{c.checked_at || <span className="cell-mut">—</span>}</td>
                    <td>
                      {c.contact_source_url ? (
                        <a
                          href={c.contact_source_url}
                          target="_blank"
                          rel="noopener"
                          style={{ color: "var(--accent)" }}
                          onClick={(e) => e.stopPropagation()}
                        >
                          官网来源
                        </a>
                      ) : (
                        <span className="cell-mut">—</span>
                      )}
                    </td>
                    <td />
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {openLead && (
        <LeadDrawer leadId={openLead} date={date} refreshKey={refreshKey} onClose={() => setOpenLead(null)} onChanged={bump} />
      )}
    </>
  );
}
