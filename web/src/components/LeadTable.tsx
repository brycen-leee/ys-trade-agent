import type { MouseEvent, ReactNode } from "react";
import { ChevronRight } from "lucide-react";
import type { Card } from "../types";
import { Chip, StatusPill } from "./ui";
import { StatusCell } from "./StatusCell";
import type { ColumnMeta } from "./ColumnSettings";

export const LEAD_TABLE_COLUMNS: ColumnMeta[] = [
  { key: "company", label: "线索", width: 280 },
  { key: "status", label: "状态", width: 185 },
  { key: "followup", label: "跟进", width: 84 },
  { key: "next", label: "下次跟进", width: 200 },
  { key: "task", label: "今日动作", width: 170 },
  { key: "tier", label: "评级", width: 104 },
  { key: "contact", label: "联系人", width: 210 },
];

export type Selection = {
  selected: Set<string>;
  toggle: (id: string) => void;
  toggleAll: () => void;
  allSelected: boolean;
};

export type HeaderFilters = Partial<Record<"status" | "next" | "tier" | "contact", ReactNode>>;

export type ColPrefs = {
  isVisible: (key: string) => boolean;
  widths: Record<string, number>;
  setWidth: (key: string, w: number) => void;
};

export function LeadTable({
  cards,
  date,
  showTask,
  onOpen,
  onChanged,
  selection,
  headerFilters,
  colPrefs,
  inlineStatus = true,
}: {
  cards: Card[];
  date: string;
  showTask?: boolean;
  onOpen: (id: string) => void;
  onChanged?: () => void;
  selection?: Selection;
  headerFilters?: HeaderFilters;
  colPrefs?: ColPrefs;
  inlineStatus?: boolean;
}) {
  const isVisible = colPrefs?.isVisible ?? (() => true);
  const widths = colPrefs?.widths ?? {};
  const setWidth = colPrefs?.setWidth;
  const wOf = (k: string) =>
    widths[k] ?? LEAD_TABLE_COLUMNS.find((c) => c.key === k)?.width ?? 120;
  const cols = LEAD_TABLE_COLUMNS.filter(
    (c) => (c.key !== "task" || showTask) && (c.key === "company" || isVisible(c.key))
  );

  function startResize(e: MouseEvent, key: string, startW: number) {
    if (!setWidth) return;
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const move = (ev: globalThis.MouseEvent) => setWidth(key, startW + ev.clientX - startX);
    const up = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
      document.body.style.userSelect = "";
    };
    document.body.style.userSelect = "none";
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  }

  function renderCell(key: string, c: Card) {
    switch (key) {
      case "company":
        return (
          <>
            <div className="cell-co">
              {c.company_name || "—"} <span className="cell-mut">{c.country || ""}</span>
            </div>
            <div className="mono">
              {c.lead_id}
              {c.domain ? " · " + c.domain : ""}
            </div>
          </>
        );
      case "status":
        return (
          <div style={{ display: "flex", gap: 4, flexWrap: "wrap", alignItems: "center" }}>
            {inlineStatus && onChanged ? (
              <StatusCell card={c} date={date} onChanged={onChanged} />
            ) : (
              <StatusPill lifecycle={c.lifecycle} />
            )}
            {c.sequence_step ? <Chip>{c.sequence_step}</Chip> : null}
          </div>
        );
      case "followup":
        return c.followup_day != null ? <span>第{c.followup_day}天</span> : <span className="cell-mut">—</span>;
      case "next":
        return (
          <>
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
          </>
        );
      case "task":
        return c.task_action ? (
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
        );
      case "tier":
        return c.tier ? (
          <span>
            {c.tier}
            {c.grade ? " / " + c.grade + "档" : ""}
            {c.fit_score != null ? " · " + c.fit_score : ""}
          </span>
        ) : (
          <span className="cell-mut">—</span>
        );
      case "contact":
        return c.contact && (c.contact.name || c.contact.email) ? (
          <>
            <div>{c.contact.name || "—"}</div>
            <div className="cell-mut">
              {c.contact.email || "—"}
              {c.contact.outreach_ready ? " · 可发" : ""}
            </div>
          </>
        ) : (
          <span className="cell-mut">—</span>
        );
      default:
        return null;
    }
  }

  return (
    <div className="table-scroll">
      <table className="tbl fixed">
        <colgroup>
          {selection && <col style={{ width: 30 }} />}
          {cols.map((c) => (
            <col key={c.key} style={{ width: wOf(c.key) }} />
          ))}
          <col style={{ width: 30 }} />
        </colgroup>
        <thead>
          <tr>
            {selection && (
              <th className="chk">
                <input type="checkbox" checked={selection.allSelected} onChange={selection.toggleAll} aria-label="全选" />
              </th>
            )}
            {cols.map((c) => (
              <th key={c.key} className={c.key === "followup" ? "num" : ""}>
                <span className="th-inner">
                  {c.label}
                  {c.key === "status" && headerFilters?.status}
                  {c.key === "next" && headerFilters?.next}
                  {c.key === "tier" && headerFilters?.tier}
                  {c.key === "contact" && headerFilters?.contact}
                </span>
                {setWidth && c.key !== "company" && (
                  <span className="col-resize" onMouseDown={(e) => startResize(e, c.key, wOf(c.key))} />
                )}
              </th>
            ))}
            <th />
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
                {cols.map((col) => (
                  <td
                    key={col.key}
                    className={(col.key === "followup" ? "num " : "") + (col.key === "company" ? "lead-first-cell" : "")}
                  >
                    {renderCell(col.key, c)}
                  </td>
                ))}
                <td style={{ textAlign: "right" }}>
                  <ChevronRight size={15} color="#b6b9c0" />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
