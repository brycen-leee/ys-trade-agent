import type { Card } from "../types";
import { Chip, LifecycleChip } from "./ui";
import { ChevronRight } from "lucide-react";

export function LeadTable({
  cards,
  showTask,
  onOpen,
}: {
  cards: Card[];
  showTask?: boolean;
  onOpen: (id: string) => void;
}) {
  return (
    <table className="tbl">
      <thead>
        <tr>
          <th style={{ width: showTask ? "24%" : "26%" }}>线索</th>
          <th style={{ width: "16%" }}>状态</th>
          <th style={{ width: "8%" }}>跟进</th>
          <th style={{ width: showTask ? "17%" : "20%" }}>下次跟进</th>
          {showTask && <th style={{ width: "15%" }}>今日动作</th>}
          <th style={{ width: "9%" }}>评级</th>
          <th style={{ width: "13%" }}>联系人</th>
          <th style={{ width: "26px" }} />
        </tr>
      </thead>
      <tbody>
        {cards.map((c) => (
          <tr key={c.lead_id} className={c.overdue ? "row-overdue" : ""} onClick={() => onOpen(c.lead_id)}>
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
              <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                <LifecycleChip lifecycle={c.lifecycle} />
                {c.sequence_step ? <Chip>{c.sequence_step}</Chip> : null}
              </div>
            </td>
            <td>{c.followup_day != null ? <span>第{c.followup_day}天</span> : <span className="cell-mut">—</span>}</td>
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
                    {c.task_overdue ? <div className="cell-mut" style={{ color: "var(--danger)" }}>已逾期</div> : null}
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
        ))}
      </tbody>
    </table>
  );
}
