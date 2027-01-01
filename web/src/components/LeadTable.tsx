import type { ReactNode } from "react";
import type { Card } from "../types";
import { Chip, StatusPill } from "./ui";
import { ChevronRight } from "lucide-react";

export type Selection = {
  selected: Set<string>;
  toggle: (id: string) => void;
  toggleAll: () => void;
  allSelected: boolean;
};

export type HeaderFilters = Partial<Record<"status" | "next" | "tier" | "contact", ReactNode>>;

export function LeadTable({
  cards,
  showTask,
  onOpen,
  selection,
  headerFilters,
}: {
  cards: Card[];
  showTask?: boolean;
  onOpen: (id: string) => void;
  selection?: Selection;
  headerFilters?: HeaderFilters;
}) {
  return (
    <table className="tbl">
      <thead>
        <tr>
          {selection && (
            <th className="chk">
              <input type="checkbox" checked={selection.allSelected} onChange={selection.toggleAll} aria-label="全选" />
            </th>
          )}
          <th style={{ width: showTask ? "24%" : "26%" }}>线索</th>
          <th style={{ width: "17%" }}>
            <span className="th-inner">
              状态 {headerFilters?.status}
            </span>
          </th>
          <th style={{ width: "8%" }} className="num">
            跟进
          </th>
          <th style={{ width: showTask ? "16%" : "19%" }}>
            <span className="th-inner">下次跟进 {headerFilters?.next}</span>
          </th>
          {showTask && <th style={{ width: "15%" }}>今日动作</th>}
          <th style={{ width: "9%" }}>
            <span className="th-inner">评级 {headerFilters?.tier}</span>
          </th>
          <th style={{ width: "13%" }}>
            <span className="th-inner">联系人 {headerFilters?.contact}</span>
          </th>
          <th style={{ width: "26px" }} />
        </tr>
      </thead>
      <tbody>
        {cards.map((c) => {
          const sel = selection?.selected.has(c.lead_id) || false;
          return (
            <tr
              key={c.lead_id}
              className={(c.overdue ? "row-overdue " : "") + (sel ? "selected" : "")}
              onClick={() => onOpen(c.lead_id)}
            >
              {selection && (
                <td className="chk">
                  <input
                    type="checkbox"
                    checked={sel}
                    onClick={(e) => e.stopPropagation()}
                    onChange={() => selection.toggle(c.lead_id)}
                    aria-label={"选择 " + c.lead_id}
                  />
                </td>
              )}
              <td>
                <div className="cell-co">
                  {c.company_name || "—"} <span className="cell-mut">{c.country || ""}</span>
                </div>
                <div className="mono">
                  {c.lead_id}
                  {c.domain ? " · " + c.domain : ""}
                </div>
              </td>
              <td>
                <div style={{ display: "flex", gap: 4, flexWrap: "wrap", alignItems: "center" }}>
                  <StatusPill lifecycle={c.lifecycle} />
                  {c.sequence_step ? <Chip>{c.sequence_step}</Chip> : null}
                </div>
              </td>
              <td className="num">
                {c.followup_day != null ? <span>第{c.followup_day}天</span> : <span className="cell-mut">—</span>}
              </td>
              <td>
                <div>
                  {c.next_touch_at || <span className="cell-mut">—</span>}
                  {c.overdue ? (
                    <>
                      {" "}
                      <Chip tone="danger">逾期{c.overdue_days}天</Chip>
                    </>
                  ) : null}
                </div>
                {showTask ? null : c.next_action ? <div className="cell-mut">{c.next_action}</div> : null}
              </td>
              {showTask && (
                <td>
                  {c.task_action ? (
                    <>
                      <div>{c.task_action}</div>
                      {c.task_overdue ? (
                        <div className="cell-mut" style={{ color: "var(--danger)" }}>
                          已逾期
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <span className="cell-mut">—</span>
                  )}
                </td>
              )}
              <td>
                {c.tier ? (
                  <span>
                    {c.tier}
                    {c.grade ? " / " + c.grade + "档" : ""}
                    {c.fit_score != null ? " · " + c.fit_score : ""}
                  </span>
                ) : (
                  <span className="cell-mut">—</span>
                )}
              </td>
              <td>
                {c.contact && (c.contact.name || c.contact.email) ? (
                  <>
                    <div>{c.contact.name || "—"}</div>
                    <div className="cell-mut">
                      {c.contact.email || "—"}
                      {c.contact.outreach_ready ? " · 可发" : ""}
                    </div>
                  </>
                ) : (
                  <span className="cell-mut">—</span>
                )}
              </td>
              <td style={{ textAlign: "right" }}>
                <ChevronRight size={15} color="#b6b9c0" />
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
